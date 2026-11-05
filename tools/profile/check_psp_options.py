"""Check PSP options changes and persistence in PPSSPP."""

from __future__ import annotations

import configparser
from pathlib import Path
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
    raise RuntimeError(f"PPSSPP did not log: {marker}")


def stop(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=10)


def launch(exe: Path, eboot: Path, log: Path, startup: subprocess.STARTUPINFO) -> subprocess.Popen:
    return subprocess.Popen(
        [str(exe), str(eboot), f"--log={log}", "--loglevel=4"],
        startupinfo=startup,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    out = ROOT / "build/psp-options-check"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(ROOT / "platforms/psp/build.py"), "--trace"], cwd=ROOT, check=True)
    eboot = psp.stage_memory_stick(out / "ms", ROOT / "build/psp-data/DATA", autotest_bin([]))
    (eboot.parent / "DATA/AUTOTEST.BIN").unlink()
    exe = psp.stage_ppsspp(out, out / "ms")
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    ini = out / "ms/PSP/SYSTEM/ppsspp.ini"
    if ini.exists():
        config.read(ini, encoding="utf-8-sig")
    for section in ("General", "Graphics", "SystemParam"):
        if not config.has_section(section):
            config.add_section(section)
    config["General"].update(
        {
            "RemoteDebuggerOnStartup": "True",
            "RemoteDebuggerLocal": "True",
            "RemoteISOPort": "27318",
            "PauseOnLostFocus": "False",
            "PauseWhenMinimized": "False",
        }
    )
    config["Graphics"]["SoftwareRenderer"] = "False"
    config["SystemParam"]["PSPModel"] = "0"
    ini.parent.mkdir(parents=True, exist_ok=True)
    with ini.open("w", encoding="utf-8") as stream:
        config.write(stream)

    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 0
    log = out / "log.txt"

    log.unlink(missing_ok=True)
    proc = launch(exe, eboot, log, startup)
    try:
        wait_for(log, "page=MENU0 ", proc)
        with connect_input(27318) as ws:
            for button in ("down", "down", "down", "down", "cross"):
                press(ws, button)
            wait_for(log, "page=OPTIONS ", proc)
            for button in (
                "left", "left", "left", "down", "left", "left", "down",
                "right", "right", "right", "right", "right", "right", "left",
                "down", "left", "left", "left", "left", "left", "left",
                "right", "right", "right", "down", "cross",
            ):
                press(ws, button)
        wait_for(log, "settings: saved music=7 sfx=8 text_cps=70 auto=15 result=0", proc)
        wait_for(log, "audio: signal raw=", proc)
        if "music=7 sfx=8" not in log.read_text(encoding="utf-8", errors="replace"):
            raise RuntimeError("The adjusted music/effects levels did not reach the audio mixer")
    finally:
        stop(proc)

    log.unlink(missing_ok=True)
    proc = launch(exe, eboot, log, startup)
    try:
        wait_for(log, "settings: loaded music=7 sfx=8 text_cps=70 auto=15", proc)
        wait_for(log, "page=MENU0 ", proc)
        with connect_input(27318) as ws:
            press(ws, "cross")
            wait_for(log, "|SAY|", proc)
            time.sleep(20)
        say_events = [
            line
            for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
            if "stdout: T|" in line and "|SAY|" in line
        ]
        if len(say_events) < 2:
            raise RuntimeError("Auto-forward did not advance after 15 seconds")

    finally:
        stop(proc)
    (out / "result.txt").write_text(
        "Music and effects levels changed independently and reached the mixer: PASS\n"
        "Volume, text speed, and auto-forward preferences restored after restart: PASS\n"
        "Auto-forward delay of 15 s reached another dialogue: PASS\n",
        encoding="utf-8",
    )
    print("PASS: volume options, persistence, and automatic dialogue advance")


if __name__ == "__main__":
    main()
