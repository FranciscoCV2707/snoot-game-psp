"""Comprueba galería PSP con dos CG desbloqueadas en un fixture aislado; no modifica el progreso del usuario."""

from pathlib import Path
import argparse
import base64
import configparser
import ctypes
import hashlib
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
from ctypes import wintypes
from PIL import Image, ImageChops, ImageGrab, ImageStat

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.ctl import psp  # noqa: E402
from tools.ctl.autotest import autotest_bin  # noqa: E402
from tools.snoot_source.compiler.assemble import build_vnb  # noqa: E402
from tools.snoot_source.compiler.opcodes import OPS  # noqa: E402

_WS_PENDING = {}


def connect_debugger(port):
    """Conecta al API debugger de PPSSPP; usa frames WebSocket sin depender de una librería extra."""
    ws = socket.create_connection(("127.0.0.1", port), timeout=10)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (f"GET /debugger HTTP/1.1\r\nHost: localhost:{port}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
               "Sec-WebSocket-Protocol: debugger.ppsspp.org\r\n\r\n")
    ws.sendall(request.encode("ascii"))
    header = b""
    while b"\r\n\r\n" not in header:
        chunk = ws.recv(4096)
        if not chunk:
            raise RuntimeError("PPSSPP cerró el debugger durante el handshake")
        header += chunk
    response, pending = header.split(b"\r\n\r\n", 1)
    accept = base64.b64encode(hashlib.sha1(
        (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest())
    if b"101" not in response.split(b"\r\n", 1)[0] or accept not in response:
        raise RuntimeError("PPSSPP no aceptó la conexión WebSocket debugger")
    ws.settimeout(10)
    _WS_PENDING[ws.fileno()] = bytearray(pending)
    return ws


def ws_send(ws, message):
    payload = json.dumps(message, separators=(",", ":")).encode("utf-8")
    size = len(payload)
    if size < 126:
        header = bytes((0x81, 0x80 | size))
    elif size < 65536:
        header = bytes((0x81, 0xFE)) + struct.pack("!H", size)
    else:
        header = bytes((0x81, 0xFF)) + struct.pack("!Q", size)
    mask = os.urandom(4)
    ws.sendall(header + mask + bytes(value ^ mask[i % 4] for i, value in enumerate(payload)))


def ws_message(ws):
    pending = _WS_PENDING.setdefault(ws.fileno(), bytearray())

    def read_exact(length):
        data = bytearray()
        if pending:
            count = min(length, len(pending))
            data.extend(pending[:count])
            del pending[:count]
        while len(data) < length:
            part = ws.recv(length - len(data))
            if not part:
                raise RuntimeError("PPSSPP cerró el debugger")
            data.extend(part)
        return bytes(data)

    message = bytearray()
    first = True
    while True:
        a, b = read_exact(2)
        fin, opcode = bool(a & 0x80), a & 0x0F
        if opcode == 8:
            raise RuntimeError("PPSSPP cerró el debugger")
        if opcode in (1, 2):
            if not first:
                raise RuntimeError("Frame WebSocket inesperado")
            first = False
        elif opcode != 0:
            continue
        length = b & 0x7F
        if length == 126:
            length = struct.unpack("!H", read_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", read_exact(8))[0]
        mask = read_exact(4) if b & 0x80 else None
        payload = bytearray(read_exact(length))
        if mask:
            for i in range(length):
                payload[i] ^= mask[i % 4]
        message.extend(payload)
        if fin:
            return json.loads(message)


def capture_window(pid, path):
    """Captura el cliente visible de PPSSPP desde el escritorio y normaliza a 480x272."""
    user32 = ctypes.windll.user32
    target = None

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def enum_window(hwnd, _):
        nonlocal target
        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        if process_id.value == pid and user32.IsWindowVisible(hwnd):
            target = hwnd
            return False
        return True

    user32.EnumWindows(enum_window, 0)
    if target is None:
        raise RuntimeError("No se encontró la ventana visible de PPSSPP para captura externa")
    class Rect(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    rect = Rect()
    if not user32.GetClientRect(target, ctypes.byref(rect)):
        raise RuntimeError("No se pudo leer el área de dibujo de PPSSPP")
    origin = wintypes.POINT()
    origin.x, origin.y = rect.left, rect.top
    if not user32.ClientToScreen(target, ctypes.byref(origin)):
        raise RuntimeError("No se pudieron resolver las coordenadas de la ventana PPSSPP")
    box = (origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom)
    frame = ImageGrab.grab(bbox=box, all_screens=True).convert("RGB")
    if frame.width < 480 or frame.height < 272:
        raise RuntimeError(f"Ventana PPSSPP demasiado pequeña para capturar: {frame.size}")
    # El área cliente de PPSSPP puede incluir bandas de ajuste de ventana; su centro mantiene el viewport.
    ratio = 480 / 272
    if frame.width / frame.height > ratio:
        width = round(frame.height * ratio)
        left = (frame.width - width) // 2
        frame = frame.crop((left, 0, left + width, frame.height))
    else:
        height = round(frame.width / ratio)
        top = (frame.height - height) // 2
        frame = frame.crop((0, top, frame.width, top + height))
    frame.resize((480, 272), Image.Resampling.LANCZOS).save(path)


def capture_accelerated(ws, path, pid):
    """Pausa en un punto seguro, solicita el render target activo y reanuda la emulación."""
    ws_send(ws, {"event": "cpu.stepping"})
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        event = ws_message(ws)
        if event.get("event") == "cpu.stepping":
            break
        if event.get("event") == "error":
            raise RuntimeError("Debugger PPSSPP: " + event.get("message", "error"))
    else:
        raise RuntimeError("PPSSPP no pausó la CPU para capturar el render target")
    try:
        error = None
        for ticket, event_name in ((712, "gpu.buffer.renderColor"), (713, "gpu.buffer.screenshot")):
            ws_send(ws, {"event": event_name, "ticket": ticket, "type": "uri"})
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                event = ws_message(ws)
                if event.get("ticket") != ticket:
                    continue
                if event.get("event") == "error":
                    error = event.get("message", "error")
                    break
                uri = event.get("uri", "")
                if not uri.startswith("data:image/png;base64,"):
                    raise RuntimeError(f"PPSSPP devolvió captura no PNG: {list(event)}")
                path.write_bytes(base64.b64decode(uri.partition(",")[2]))
                return
            else:
                raise RuntimeError(f"PPSSPP no respondió a {event_name}")
        if error == "Could not download output":
            capture_window(pid, path)
            print("Captura tomada de la ventana acelerada de PPSSPP (API de GPU sin readback)")
            return
        raise RuntimeError("Captura GPU PPSSPP: " + (error or "sin framebuffer disponible"))
    finally:
        try:
            ws_send(ws, {"event": "cpu.resume"})
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                if ws_message(ws).get("event") == "cpu.resume":
                    break
        except (OSError, RuntimeError, TimeoutError):
            # Si PPSSPP cerró la conexión durante el readback, el proceso de prueba se detendrá en el cleanup.
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--accelerated",
        action="store_true",
        help="usar el renderer acelerado configurado en PPSSPP en vez de SoftwareRenderer",
    )
    args = parser.parse_args()
    subprocess.run(
        [sys.executable, str(ROOT / "platforms/sdl/build.py"), "--trace", "--profile", "psp"], cwd=ROOT, check=True
    )
    subprocess.run(
        [sys.executable, str(ROOT / "platforms/psp/build.py"), "--trace", "--define", "VN_PSP_SNAPSHOT_FROM_VRAM"],
        cwd=ROOT,
        check=True,
    )
    root = ROOT
    mode = "accelerated" if args.accelerated else "software"
    out = root / f"build/psp-gallery-unlocked-{mode}"
    out.mkdir(exist_ok=True)
    metadata = json.loads((root / "build/psp-data/compiled/meta.json").read_text(encoding="utf-8"))
    animation_id = next(entry["id"] for entry in metadata["gallery"] if entry.get("movie"))

    def op(name, *v):
        code, fmt, _ = OPS[name]
        return bytes([code]) + struct.pack("<" + fmt, *v)

    fixture = build_vnb(
        0, op("MARK_SEEN", 4) + op("MARK_SEEN", 6) + op("MARK_SEEN", animation_id) + op("END"), [], 0, 0, b"", 0
    )
    steps = [
        (60, "press", "CROSS"),
        (150, "press", "DOWN"),
        (180, "press", "DOWN"),
        (210, "press", "DOWN"),
        (240, "press", "CROSS"),
        (300, "shot", "grid"),
        (330, "press", "CROSS"),
        (360, "shot", "view0"),
        (390, "press", "RIGHT"),
        (420, "shot", "view1"),
        (450, "press", "SQUARE"),
        (480, "shot", "zoom"),
    ]
    steps += [(f, "press", "DOWN") for f in range(510, 541)]
    steps += [
        (560, "shot", "zoom-scrolled"),
        (590, "press", "SQUARE"),
        (620, "shot", "fit-returned"),
        (650, "press", "CIRCLE"),
        (680, "shot", "returned-grid"),
        (710, "press", "R1"),
        (725, "press", "CROSS"),
        (750, "shot", "animation"),
        (790, "shot", "animation-later"),
        (820, "press", "CIRCLE"),
        (850, "quit", ""),
    ]
    shots = ",".join(arg for _, action, arg in steps if action == "shot")
    eb = psp.stage_memory_stick(out / "ms", root / "build/psp-data/DATA", autotest_bin(steps), shots)
    data = eb.parent / "DATA"
    (data / "C00.VNB").write_bytes(fixture)
    game = bytearray((data / "GAME.BIN").read_bytes())
    struct.pack_into("<HI", game, 4, 0, 0)
    (data / "GAME.BIN").write_bytes(game)
    pc = out / "pc"
    pc.mkdir(exist_ok=True)
    env = dict(
        os.environ,
        VN_FAST="1",
        VN_DATA_DIR=str(data),
        VN_SAVE_DIR=str(pc / "save"),
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        VN_SHOT_DIR=str(pc),
        VN_SHOT_NAMES=shots,
    )
    r = subprocess.run([str(root / "build/pc/snoot.exe")], env=env, capture_output=True, check=True)
    (pc / "stdout.txt").write_bytes(r.stdout + r.stderr)
    exe = psp.stage_ppsspp(out, out / "ms")
    c = configparser.ConfigParser(interpolation=None)
    c.optionxform = str
    c.read(psp.PPSSPP / "memstick/PSP/SYSTEM/ppsspp.ini", encoding="utf-8-sig")
    for section in ["General", "SystemParam", "Graphics"]:
        if not c.has_section(section):
            c.add_section(section)
    c["SystemParam"]["PSPModel"] = "0"
    c["Graphics"]["SoftwareRenderer"] = "False" if args.accelerated else "True"
    c["General"]["PauseOnLostFocus"] = "False"
    c["General"]["PauseWhenMinimized"] = "False"
    c["General"]["RemoteDebuggerOnStartup"] = "True" if args.accelerated else "False"
    if args.accelerated:
        c["General"]["RemoteDebuggerLocal"] = "True"
        c["General"]["RemoteISOPort"] = "27319"
    ini = out / "ms/PSP/SYSTEM/ppsspp.ini"
    ini.parent.mkdir(parents=True, exist_ok=True)
    with ini.open("w", encoding="utf-8") as f:
        c.write(f)
    log = out / "log.txt"
    log.unlink(missing_ok=True)
    start = subprocess.STARTUPINFO()
    start.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    start.wShowWindow = 1 if args.accelerated else 0
    debugger_port = 27319
    command = [str(exe), str(eb), f"--log={log}", "--loglevel=4"]
    p = subprocess.Popen(
        command,
        startupinfo=start,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    gpu_captures = {}
    debugger = None
    seen_shots = set()
    try:
        until = time.monotonic() + 100
        while p.poll() is None and time.monotonic() < until:
            if args.accelerated and debugger is None:
                try:
                    debugger = connect_debugger(debugger_port)
                    ws_send(debugger, {"event": "version", "name": "snoot-gallery-check", "version": "1"})
                except (OSError, RuntimeError):
                    if debugger is not None:
                        debugger.close()
                        debugger = None
            if log.exists() and psp.END_MARKER in log.read_bytes():
                break
            if args.accelerated and debugger is not None and log.exists():
                log_text = log.read_text(encoding="utf-8", errors="replace")
                for line in log_text.splitlines():
                    marker = re.search(r"stdout: shot: name=([A-Za-z0-9_-]+) frame=\d+", line)
                    if marker and marker.group(1) not in seen_shots:
                        name = marker.group(1)
                        seen_shots.add(name)
                        target = out / (name + ".gpu.png")
                        capture_accelerated(debugger, target, p.pid)
                        gpu_captures[name] = target
                        print(f"GPU frame capturado: {name}")
            time.sleep(0.5)
    finally:
        if debugger is not None:
            debugger.close()
        if p.poll() is None:
            p.terminate()
        p.wait(timeout=10)
    for folder in [data, pc]:
        for bmp in folder.glob("*.bmp"):
            target = out / bmp.with_suffix(".png").name if folder == data else bmp.with_suffix(".png")
            Image.open(bmp).convert("RGB").save(target)
    for name, source in gpu_captures.items():
        with Image.open(source) as frame:
            frame.convert("RGB").save(out / (name + ".png"))
    for l in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if "page=" in l:
            print(l)

    text = log.read_text(encoding="utf-8", errors="replace")
    for page in ["G0000", "GV000", "GV001", "G0100"]:
        if "page=" + page + " " not in text:
            raise RuntimeError("No se alcanzó " + page)
    if "DRAW_MISS" in text or "|ERROR|" in text or ("ERRNO_FILE_NOT_FOUND" in text and "DATA/GM" in text):
        raise RuntimeError("Falló la carga de galería")
    if "gallery: animation item=" not in text:
        raise RuntimeError("No se abrió el reproductor de animaciones")
    if args.accelerated:
        missing = sorted({"grid", "view0", "view1", "zoom", "zoom-scrolled", "fit-returned", "returned-grid",
                          "animation", "animation-later"} - gpu_captures.keys())
        if missing:
            raise RuntimeError("No se capturaron estos fotogramas del GPU: " + ", ".join(missing))
    errors = {}
    for name in ["grid", "view0", "view1", "zoom", "zoom-scrolled", "fit-returned", "returned-grid",
                 "animation", "animation-later"]:
        with Image.open(out / (name + ".png")) as a, Image.open(pc / (name + ".png")) as b:
            errors[name] = sum(ImageStat.Stat(ImageChops.difference(a.convert("RGB"), b.convert("RGB"))).mean) / 3
        if errors[name] > 5:
            raise RuntimeError(f"Captura PSP no coincide con PC: {name}: {errors[name]}")
    with Image.open(out / "zoom.png") as a, Image.open(out / "zoom-scrolled.png") as b:
        if ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is None:
            raise RuntimeError("La imagen ampliada no se desplazó")
    with Image.open(out / "animation.png") as a, Image.open(out / "animation-later.png") as b:
        if ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is None:
            raise RuntimeError("La animación no avanzó de fotograma")
    (out / "result.json").write_text(json.dumps(errors, indent=2) + "\n", encoding="utf-8")
    print("PASS: galería, animación de Fang Tail, visor, zoom y desplazamiento; capturas PSP/PC", errors)


if __name__ == "__main__":
    main()
