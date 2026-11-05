"""Prueba botones PSP reales y compara el audio de PPSSPP con el OGG, sin AUTOTEST."""
from __future__ import annotations

import base64
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import struct
import subprocess
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ctl import psp  # noqa: E402
from tools.ctl.autotest import autotest_bin  # noqa: E402


def audio_quality(wav: Path, ogg: Path) -> dict:
    # PPSSPP may leave the WAV size provisional when its process is stopped.
    raw = wav.read_bytes()
    start = raw.index(b"data") + 8
    captured = np.frombuffer(raw[start:start + (len(raw) - start) // 4 * 4], dtype="<i2").reshape(-1, 2)
    captured = captured.astype(np.float64)
    block_frames = 441  # 10 ms: la captura de PPSSPP empieza antes de que arranque la música del menú.
    block_count = len(captured) // block_frames
    if block_count == 0:
        raise RuntimeError("La captura de audio de PPSSPP está vacía")
    blocks = captured[:block_count * block_frames].reshape(block_count, block_frames, 2)
    rms = np.sqrt(np.mean(blocks * blocks, axis=(1, 2)))
    active = np.flatnonzero(rms > 100)
    if not len(active):
        raise RuntimeError("La captura de PPSSPP no contiene audio")
    capture_start = int(active[0]) * block_frames + 22050  # Ignora el fundido de arranque del menú.
    captured = captured[capture_start:capture_start + 44100 * 12]
    if len(captured) < 44100 * 10:
        raise RuntimeError("No hay 10 segundos de música estable en la captura de PPSSPP")
    decoded = subprocess.run([
        "ffmpeg", "-v", "error", "-i", str(ogg), "-t", "13", "-f", "s16le", "-ac", "2", "-ar", "44100", "-",
    ], check=True, capture_output=True).stdout
    reference = np.frombuffer(decoded, dtype="<i2").reshape(-1, 2).astype(np.float64)
    a, b = captured[::8, 0], reference[::8, 0]
    size = 1 << (len(a) + len(b) - 1).bit_length()
    correlation = np.fft.irfft(np.fft.rfft(a, size) * np.conj(np.fft.rfft(b, size)), size)
    peak = int(np.argmax(correlation))
    lag = (peak if peak < len(a) else peak - size) * 8
    best, best_shift = -1.0, 0
    for shift in range(lag - 16, lag + 17):
        left, right = max(0, shift), max(0, -shift)
        count = min(len(captured) - left, len(reference) - right)
        if count < 44100 * 5:
            continue
        score = min(float(np.corrcoef(captured[left:left + count, ch], reference[right:right + count, ch])[0, 1])
                    for ch in (0, 1))
        if score > best:
            best, best_shift = score, shift
    return {"correlation": best, "offset_samples": best_shift, "capture_start_samples": capture_start,
            "near_clipped_fraction": float(np.mean(np.abs(captured) > 32700))}


def connect_input(port: int) -> socket.socket:
    ws = socket.create_connection(("127.0.0.1", port), timeout=5)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    ws.sendall((f"GET /debugger HTTP/1.1\r\nHost: localhost:{port}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    header = b""
    while b"\r\n\r\n" not in header:
        chunk = ws.recv(4096)
        if not chunk:
            raise RuntimeError("PPSSPP cerró el debugger durante la conexión")
        header += chunk
    accept = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
    if b"101" not in header.split(b"\r\n", 1)[0] or accept not in header:
        ws.close()
        raise RuntimeError("PPSSPP no aceptó WebSocket")
    return ws


def send(ws: socket.socket, event: str, **fields) -> None:
    # Only small input messages; outcomes are checked independently in the guest's log.
    payload = json.dumps({"event": event, **fields}, separators=(",", ":")).encode()
    if len(payload) >= 126:
        raise ValueError("Mensaje de entrada demasiado grande")
    mask = os.urandom(4)
    ws.sendall(bytes([0x81, 0x80 | len(payload)]) + mask
               + bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))


def press(ws: socket.socket, button: str) -> None:
    send(ws, "input.buttons.send", buttons={button: True})
    time.sleep(0.15)
    send(ws, "input.buttons.send", buttons={button: False})
    time.sleep(0.35)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", help="probar el EBOOT final sin TRACE")
    args = parser.parse_args()
    out = ROOT / ("build/psp-playable-release" if args.release else "build/psp-playable-check")
    out.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, str(ROOT / "platforms/psp/build.py")]
    if not args.release:
        command.append("--trace")
    subprocess.run(command, cwd=ROOT, check=True)
    eboot = psp.stage_memory_stick(out / "ms", ROOT / "build/psp-data/DATA", autotest_bin([]))
    (eboot.parent / "DATA/AUTOTEST.BIN").unlink()
    exe = psp.stage_ppsspp(out, out / "ms")
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    config.read(psp.PPSSPP / "memstick/PSP/SYSTEM/ppsspp.ini", encoding="utf-8-sig")
    for section in ("General", "Graphics", "SystemParam"):
        if not config.has_section(section):
            config.add_section(section)
    config["General"].update({"RemoteDebuggerOnStartup": "True", "RemoteDebuggerLocal": "True",
                              "RemoteISOPort": "27318", "DumpAudio": "True", "PauseOnLostFocus": "False",
                              "PauseWhenMinimized": "False"})
    config["Graphics"]["SoftwareRenderer"] = "False"
    config["SystemParam"]["PSPModel"] = "0"
    ini = out / "ms/PSP/SYSTEM/ppsspp.ini"
    ini.parent.mkdir(parents=True, exist_ok=True)
    with ini.open("w", encoding="utf-8") as stream:
        config.write(stream)
    log = out / "log.txt"
    log.unlink(missing_ok=True)
    old_wavs = set((out / "ms").rglob("*.wav"))
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    proc = subprocess.Popen([str(exe), str(eboot), f"--log={log}", "--loglevel=4"], startupinfo=startup,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if log.exists() and "page=MENU0 " in log.read_text(encoding="utf-8", errors="replace"):
                break
            time.sleep(0.25)
        else:
            raise RuntimeError("No se alcanzó el título")
        with connect_input(27318) as ws:
            time.sleep(14)
            for button in ("down", "down", "down", "down", "cross", "left", "right", "circle"):
                press(ws, button)
            send(ws, "input.analog.send", x=0, y=-1)
            time.sleep(0.2)
            send(ws, "input.analog.send", x=0, y=0)
            time.sleep(0.4)
            for button in ("up", "down", "down", "down", "cross", "right", "down", "rtrigger",
                           "rtrigger", "ltrigger", "circle", "up", "up", "up",
                           "ltrigger", "rtrigger", "cross"):
                press(ws, button)
            time.sleep(6)
            press(ws, "start")
            press(ws, "circle")
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=10)
    text = log.read_text(encoding="utf-8", errors="replace")
    new_wavs = sorted(set((out / "ms").rglob("*.wav")) - old_wavs)
    for page in ("MENU1", "MENU2", "MENU3", "MENU4", "OPTIONS", "G0000", "G0100", "G0200"):
        if f"page={page} " not in text:
            raise RuntimeError(f"No se alcanzó {page} mediante botones PSP")
    if not args.release:
        for mask in ("0010", "0040", "0080", "0020", "4000", "2000", "0400", "0800", "0008"):
            if f"input: PSP mask={mask}" not in text:
                raise RuntimeError(f"No se leyó el botón nativo {mask}")
        if "|SAY|" not in text:
            raise RuntimeError("No se llegó al primer diálogo mediante Cross")
    elif not new_wavs:
        raise RuntimeError("No se inició el ambiente de la historia mediante Cross")
    wav = new_wavs[0]
    title = struct.unpack_from("<H", (eboot.parent / "DATA/NATIVE.AUD").read_bytes(), 6)[0]
    result = audio_quality(wav, eboot.parent / f"DATA/A{title:04d}.OGG")
    if not args.release:
        beats = re.findall(r"(\d+):(\d+):(\d+).*hb: it=(\d+)", text)
        if len(beats) < 2:
            raise RuntimeError("Faltan medidas de cadencia")
        first, second = ([int(value) for value in beat] for beat in beats[:2])
        elapsed = (second[0] - first[0]) * 60 + second[1] - first[1] + (second[2] - first[2]) / 1000
        result["title_fps"] = (second[3] - first[3]) / elapsed
        if not 50 <= result["title_fps"] <= 65:
            raise RuntimeError(f"Cadencia incorrecta: {result['title_fps']} FPS")
    if result["correlation"] < 0.999 or result["near_clipped_fraction"] > 0.001:
        raise RuntimeError(f"Audio de PPSSPP no coincide con el OGG: {result}")
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: controles PSP, stick, menú e historia sin AUTOTEST; audio {result}")


if __name__ == "__main__":
    main()
