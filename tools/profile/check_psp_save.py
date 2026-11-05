"""Comprueba el guardado y la carga de una ranura PSP con botones del debugger PPSSPP."""
from __future__ import annotations

import configparser
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ctl import psp  # noqa: E402
from tools.ctl.autotest import autotest_bin  # noqa: E402
from tools.profile.check_psp_playable import connect_input, press  # noqa: E402


def wait_for(log: Path, marker: str, proc: subprocess.Popen, timeout: int = 30) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if log.exists():
            content = log.read_text(encoding="utf-8", errors="replace")
            if marker in content:
                return content
        if proc.poll() is not None:
            raise RuntimeError(f"PPSSPP exited before logging: {marker}")
        time.sleep(0.25)
    raise TimeoutError(f"PPSSPP did not log: {marker}")


def wait_for_count(log: Path, marker: str, count: int, proc: subprocess.Popen, timeout: int = 30) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if log.exists():
            content = log.read_text(encoding="utf-8", errors="replace")
            if content.count(marker) >= count:
                return content
        if proc.poll() is not None:
            raise RuntimeError(f"PPSSPP exited before logging {count} occurrences of {marker}")
        time.sleep(0.25)
    raise TimeoutError(f"PPSSPP did not log {count} occurrences of {marker}")


def checksum(data: bytes) -> int:
    value = 0x5A17
    for byte in data[16:]:
        value = (value * 33 + byte) & 0xFFFFFFFF
    return value


def launch(exe: Path, eboot: Path, log: Path, startup: subprocess.STARTUPINFO) -> subprocess.Popen:
    log.unlink(missing_ok=True)
    return subprocess.Popen(
        [str(exe), str(eboot), f"--log={log}", "--loglevel=4"],
        startupinfo=startup,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=10)


def main() -> None:
    out = ROOT / "build/psp-save-flow-check"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / "platforms/psp/build.py"), "--trace"], cwd=ROOT, check=True)
    eboot = psp.stage_memory_stick(out / "ms", ROOT / "build/psp-data/DATA", autotest_bin([]))
    (eboot.parent / "DATA/AUTOTEST.BIN").unlink()
    exe = psp.stage_ppsspp(out, out / "ms")

    ini = out / "ms/PSP/SYSTEM/ppsspp.ini"
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    if ini.exists():
        config.read(ini, encoding="utf-8-sig")
    for section in ("General", "Graphics", "SystemParam"):
        if not config.has_section(section):
            config.add_section(section)
    config["General"].update({
        "RemoteDebuggerOnStartup": "True", "RemoteDebuggerLocal": "True", "RemoteISOPort": "27318",
        "PauseOnLostFocus": "False", "PauseWhenMinimized": "False",
    })
    config["Graphics"]["SoftwareRenderer"] = "False"
    model = os.environ.get("VN_PSP_MODEL", "0")
    if model not in {"0", "1"}:
        raise ValueError("VN_PSP_MODEL must be 0 (PSP-1000) or 1 (PSP Go)")
    config["SystemParam"]["PSPModel"] = model
    ini.parent.mkdir(parents=True, exist_ok=True)
    with ini.open("w", encoding="utf-8") as stream:
        config.write(stream)

    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    log = out / "log-save.txt"
    proc = launch(exe, eboot, log, startup)
    try:
        wait_for(log, "page=MENU0 ", proc)
        with connect_input(27318) as ws:
            press(ws, "cross")
            wait_for(log, "|SAY|", proc)
            press(ws, "start")
            press(ws, "down")
            press(ws, "down")
            press(ws, "cross")  # abrir ranuras de guardado
            press(ws, "cross")  # guardar en la ranura 1
            content = wait_for(log, "stdout: save: slot=1 ", proc)
            save_events = re.findall(r"save: slot=(\d+) chapter=(\d+) pc=(\d+) result=0", content)
            if not save_events:
                raise RuntimeError("No se confirmó el guardado de la ranura 1")

            press(ws, "cross")  # cerrar el aviso de guardado
            say_count = content.count("|SAY|")
            press(ws, "cross")  # avanzar para que la sobrescritura guarde otra posición
            content = wait_for_count(log, "|SAY|", say_count + 1, proc)
            press(ws, "start")
            press(ws, "down")
            press(ws, "down")
            press(ws, "cross")  # abrir las ranuras de guardado
            press(ws, "cross")  # seleccionar la ranura ocupada
            press(ws, "right")  # elegir Sí en la confirmación de sobrescritura
            press(ws, "cross")
            content = wait_for_count(log, "stdout: save: slot=1 ", 2, proc)
            save_events = re.findall(r"save: slot=(\d+) chapter=(\d+) pc=(\d+) result=0", content)
            if len(save_events) < 2:
                raise RuntimeError("No se confirmó la sobrescritura de la ranura 1")
    finally:
        stop(proc)

    original, overwritten = save_events[0], save_events[-1]
    if original[2] == overwritten[2]:
        raise RuntimeError("La sobrescritura no guardó una posición distinta")
    time.sleep(1)
    restart_log = out / "log-restart.txt"
    proc = launch(exe, eboot, restart_log, startup)
    try:
        wait_for(restart_log, "page=MENU0 ", proc)
        with connect_input(27318) as ws:
            press(ws, "down")  # Continuar
            press(ws, "cross")
            press(ws, "cross")  # cargar la ranura más reciente tras reiniciar la aplicación
            content = wait_for(restart_log, "stdout: load: slot=1 ", proc)
            restarted = re.search(r"load: slot=(\d+) chapter=(\d+) pc=(\d+)", content)
            if not restarted:
                raise RuntimeError("No se restauró la ranura después de reiniciar la aplicación")
    finally:
        stop(proc)

    if restarted.groups() != overwritten:
        raise RuntimeError(f"El reinicio no restauró la sobrescritura: esperado={overwritten} actual={restarted.groups()}")
    header = (ROOT / "build/psp/generated/game_config.h").read_text(encoding="utf-8")
    seen_bytes = int(re.search(r"#define VN_SEEN_BYTES (\d+)", header).group(1))
    slot_offset = 64 + seen_bytes
    save_dir = out / "ms/PSP/GAME/SNOOT/SAVE"
    copies = [p for p in (save_dir / "saveA.bin", save_dir / "saveB.bin") if p.is_file()]
    if len(copies) != 2:
        raise RuntimeError(f"Se esperaban ambas copias alternas; se encontraron {len(copies)}")
    copies.sort(key=lambda path: int.from_bytes(path.read_bytes()[4:8], "little"))
    older, newest = copies
    older_data, newest_data = older.read_bytes(), newest.read_bytes()
    if any(data[:4] != b"SNS1" or int.from_bytes(data[8:12], "little") != checksum(data)
           for data in (older_data, newest_data)):
        raise RuntimeError("Las dos copias alternas deberían tener magic y checksum válidos antes de dañarlas")
    if older_data[slot_offset] != 1 or newest_data[slot_offset] != 1:
        raise RuntimeError("La ranura 1 no está presente en ambas copias alternas")
    older_state = ("1", str(int.from_bytes(older_data[slot_offset + 2:slot_offset + 4], "little")),
                   str(int.from_bytes(older_data[slot_offset + 4:slot_offset + 8], "little")))
    newest_state = ("1", str(int.from_bytes(newest_data[slot_offset + 2:slot_offset + 4], "little")),
                    str(int.from_bytes(newest_data[slot_offset + 4:slot_offset + 8], "little")))
    if older_state != original or newest_state != overwritten:
        raise RuntimeError(f"Las copias no contienen el estado esperado: older={older_state} newest={newest_state}")

    damaged = bytearray(newest_data)
    damaged[8] ^= 1  # invalidar el checksum de la copia más reciente
    newest.write_bytes(damaged)
    recovery_log = out / "log-recovery.txt"
    proc = launch(exe, eboot, recovery_log, startup)
    try:
        wait_for(recovery_log, "page=MENU0 ", proc)
        with connect_input(27318) as ws:
            press(ws, "down")
            press(ws, "cross")
            press(ws, "cross")
            content = wait_for(recovery_log, "stdout: load: slot=1 ", proc)
            recovered = re.search(r"load: slot=(\d+) chapter=(\d+) pc=(\d+)", content)
            if not recovered:
                raise RuntimeError("No se cargó la copia anterior después de dañar la más reciente")
    finally:
        stop(proc)
    if recovered.groups() != original:
        raise RuntimeError(f"La recuperación no eligió la copia anterior: esperado={original} actual={recovered.groups()}")

    result = (
        f"PASS save, overwrite, restart and backup recovery: original={original}, overwritten={overwritten}\n"
        f"Recovered={recovered.groups()} after invalid checksum in {newest.name}; slot offset={slot_offset}\n"
    )
    (out / "result.txt").write_text(result, encoding="utf-8")
    print(result, end="")


if __name__ == "__main__":
    main()
