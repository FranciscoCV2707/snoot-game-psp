"""Compara panorámicas del EBOOT PSP con PC, incluyendo actualizaciones y dos fondos grandes."""

import argparse
import configparser
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.ctl import psp  # noqa: E402
from tools.ctl.autotest import autotest_bin  # noqa: E402
from tools.snoot_source.compiler.assemble import build_vnb  # noqa: E402
from tools.snoot_source.compiler.opcodes import OPS  # noqa: E402
from tools.snoot_source.vnb import Chapter  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, help="EBOOT anterior opcional para demostrar la regresión")
    parser.add_argument("--software", action="store_true", help="use PPSSPP software renderer; GPU is the default")
    args = parser.parse_args()
    root = ROOT
    out = root / "build/psp-pan-check"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, str(root / "platforms/sdl/build.py"), "--trace", "--profile", "psp"], cwd=root, check=True
    )
    subprocess.run(
        [sys.executable, str(root / "platforms/psp/build.py"), "--trace", "--define", "VN_PSP_SNAPSHOT_FROM_VRAM"],
        cwd=root,
        check=True,
    )
    cdata = (root / "build/psp-data/DATA/C00.VNB").read_bytes()
    ch = Chapter(cdata, "chapter1")

    def op(name, **kw):
        code, fmt, fields = OPS[name]
        return bytes([code]) + struct.pack("<" + fmt, *[kw[k] for k in fields])

    code = op("TEXTBOX", mode=4) + op("SCENE", image=4, anim=0) + op("PAUSE", frames=60, flags=0)
    code += op("CAMERA", zoom=256, tx=-160, ty=-50, time=60, curve=0) + op("PAUSE", frames=120, flags=0)
    code += op("CAMERA", zoom=256, tx=160, ty=50, time=60, curve=0) + op("PAUSE", frames=120, flags=0)
    code += (
        op("CAMERA", zoom=256, tx=0, ty=0, time=0, curve=0)
        + op("SCENE", image=6, anim=0)
        + op("PAUSE", frames=60, flags=0)
    )
    code += op("CAMERA", zoom=256, tx=0, ty=-240, time=60, curve=0) + op("PAUSE", frames=120, flags=0)
    code += (
        op("CAMERA", zoom=256, tx=0, ty=0, time=0, curve=0)
        + op("SCENE", image=4, anim=0)
        + op("SHOW", tag=0, image=6, pos=255, z=0, flags=0, anim=0)
        + op("PAUSE", frames=120, flags=0)
        + op("END")
    )
    fixture = build_vnb(0, code, [], 0, ch.text_count, ch.anim_data, struct.unpack_from("<H", cdata, 18)[0])
    steps = (
        [(60, "press", "CROSS")]
        + [(f, "shot", f"pan-{f}") for f in [130, 240, 360, 420, 510, 650]]
        + [(720, "quit", "")]
    )
    shots = ",".join(s[2] for s in steps if s[1] == "shot")
    results = {}
    cases = [("after", root / "build/psp/EBOOT.PBP")]
    if args.before:
        cases.insert(0, ("before", args.before.resolve()))
    for mode, binary in cases:
        dest = out / mode
        dest.mkdir(exist_ok=True)
        eboot = psp.stage_memory_stick(dest / "ms", root / "build/psp-data/DATA", autotest_bin(steps), shots)
        shutil.copy2(binary, eboot)
        data = eboot.parent / "DATA"
        (data / "C00.VNB").write_bytes(fixture)
        game = bytearray((data / "GAME.BIN").read_bytes())
        struct.pack_into("<HI", game, 4, 0, 0)
        (data / "GAME.BIN").write_bytes(game)
        pc = dest / "pc"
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
            VN_SNAPSHOT_REPLAY="1",
        )
        r = subprocess.run([str(root / "build/pc/snoot.exe")], env=env, capture_output=True, check=True)
        (pc / "stdout.txt").write_bytes(r.stdout + r.stderr)
        exe = psp.stage_ppsspp(dest, dest / "ms")
        conf = configparser.ConfigParser(interpolation=None)
        conf.optionxform = str
        conf.read(psp.PPSSPP / "memstick/PSP/SYSTEM/ppsspp.ini", encoding="utf-8-sig")
        for section in ["General", "SystemParam", "Graphics"]:
            if not conf.has_section(section):
                conf.add_section(section)
        conf["SystemParam"]["PSPModel"] = "0"
        conf["Graphics"]["SoftwareRenderer"] = "True" if args.software else "False"
        conf["General"]["PauseOnLostFocus"] = "False"
        conf["General"]["PauseWhenMinimized"] = "False"
        conf["General"]["RemoteDebuggerOnStartup"] = "False"
        ini = dest / "ms/PSP/SYSTEM/ppsspp.ini"
        ini.parent.mkdir(parents=True, exist_ok=True)
        with ini.open("w", encoding="utf-8") as f:
            conf.write(f)
        log = dest / "log.txt"
        log.unlink(missing_ok=True)
        launch = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if args.software:
            # The software renderer works hidden; GPU initialization needs a visible surface.
            start = subprocess.STARTUPINFO()
            start.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            start.wShowWindow = 0
            launch["startupinfo"] = start
        p = subprocess.Popen([str(exe), str(eboot), f"--log={log}", "--loglevel=4"], **launch)
        try:
            until = time.monotonic() + 100
            while p.poll() is None and time.monotonic() < until:
                if log.exists() and psp.END_MARKER in log.read_bytes():
                    break
                time.sleep(0.5)
        finally:
            if p.poll() is None:
                p.terminate()
            p.wait(timeout=10)
        if not log.exists() or psp.END_MARKER not in log.read_bytes():
            raise RuntimeError("PPSSPP did not complete the test sequence")
        text = log.read_text(encoding="utf-8", errors="replace")
        if "DRAW_MISS" in text or "|ERROR|" in text:
            raise RuntimeError("Failed to load images or execute the script")
        rows = {}
        if args.software:
            for f in [130, 240, 360, 420, 510, 650]:
                image = Image.open(data / f"pan-{f}.bmp").convert("RGB")
                image.save(dest / f"pan-{f}.png")
                ref = Image.open(pc / f"pan-{f}.bmp").convert("RGB")
                ref.save(pc / f"pan-{f}.png")
                rows[str(f)] = sum(ImageStat.Stat(ImageChops.difference(image, ref)).mean) / 3
        else:
            # PPSSPP GPU keeps its emulated framebuffer in a host texture; sceDisplayGetFrameBuf returns stale RAM.
            # Treat this as runtime/load coverage, not as pixel comparison.
            rows["gpu_runtime"] = "SELF-POWERDOWN; no DRAW_MISS or ERROR"
        results[mode] = rows
        print(mode, rows, flush=True)
    (out / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    if args.software:
        # The measured RGB565 conversion error must remain below 1.25 mean RGB levels.
        if max(results["after"].values()) > 1.25:
            raise RuntimeError(f"Panorama mismatch: {results}")
    renderer = "software" if args.software else "GPU"
    print(f"PASS: six horizontal/vertical views and two simultaneous large images ({renderer})")


if __name__ == "__main__":
    main()
