"""Run one AUTOTEST route in the release EBOOT, with no VN_TRACE instrumentation."""
from __future__ import annotations

import argparse
import configparser
import hashlib
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ctl import psp  # noqa: E402
from tools.ctl.autotest import autotest_bin, scenario_steps  # noqa: E402
from tools.ctl.psp import END_MARKER  # noqa: E402
from tools.ctl.scenario import load_scenario  # noqa: E402


def main() -> None:
    scenarios = sorted(p.stem.removeprefix("snoot-route-") for p in (ROOT / "tests/scenarios").glob("snoot-route-*.yaml"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("route", choices=scenarios)
    parser.add_argument("--model", choices=("0", "1"), default="0",
                        help="PPSSPP model: 0=32 MB PSP-1000, 1=64 MB memory profile (Go approximation)")
    parser.add_argument("--software-renderer", action="store_true",
                        help="use PPSSPP software renderer to isolate GE/GPU-specific failures")
    parser.add_argument("--define", action="append", default=[], metavar="K=V",
                        help="extra compile define for release diagnostics")
    parser.add_argument("--timeout", type=int, default=900, help="wall-clock timeout in seconds (default: 900)")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")

    out = ROOT / "build" / f"psp-release-{args.route}-model{args.model}"
    out.mkdir(parents=True, exist_ok=True)
    build_command = [sys.executable, str(ROOT / "platforms/psp/build.py")]
    for define in args.define:
        build_command.extend(("--define", define))
    subprocess.run(build_command, cwd=ROOT, check=True)
    flags = (ROOT / "build/psp/.flags").read_text(encoding="ascii")
    if "-DVN_TRACE" in flags:
        raise RuntimeError("release build unexpectedly contains VN_TRACE")
    eboot_hash = hashlib.sha256((ROOT / "build/psp/EBOOT.PBP").read_bytes()).hexdigest()
    diagnostics = [define for define in args.define if define.split("=", 1)[0].startswith("VN_PSP_")]

    scenario = load_scenario(ROOT / "tests/scenarios" / f"snoot-route-{args.route}.yaml")
    steps = scenario_steps(scenario)
    shot_names = ",".join(value for _, action, value in steps if action == "shot")
    ms = out / "ms"
    eboot = psp.stage_memory_stick(ms, ROOT / "build/psp-data/DATA", autotest_bin(steps), shot_names)
    exe = psp.stage_ppsspp(out, ms)
    ini = ms / "PSP/SYSTEM/ppsspp.ini"
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    if ini.exists():
        config.read(ini, encoding="utf-8-sig")
    for section in ("Graphics", "SystemParam", "General"):
        if not config.has_section(section):
            config.add_section(section)
    # Use the same backend as the trace-route verifier. PPSSPP cannot always switch to
    # Direct3D11 after startup (it logs "Did not switch failed backend" and keeps OpenGL).
    config["Graphics"].update({
        "GraphicsBackend": "0 (OPENGL)",
        "SoftwareRenderer": str(args.software_renderer),
        "InternalResolution": "1",
    })
    config["SystemParam"]["PSPModel"] = args.model
    config["General"].update({
        "PauseOnLostFocus": "False",
        "PauseWhenMinimized": "False",
        # PPSSPP's default config on this workstation ignored invalid PSP accesses. That can hide a
        # fault which would crash on hardware, so route verification must run with the real fault path.
        "IgnoreBadMemAccess": "False",
    })
    ini.parent.mkdir(parents=True, exist_ok=True)
    with ini.open("w", encoding="utf-8") as stream:
        config.write(stream)

    log = out / "log.txt"
    log.unlink(missing_ok=True)
    (out / "result.txt").unlink(missing_ok=True)
    proc = subprocess.Popen([str(exe), str(eboot), f"--log={log}", "--loglevel=4"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + args.timeout
    reached_end = False
    memory_fault_seen = False
    try:
        while proc.poll() is None and time.monotonic() < deadline:
            if log.exists():
                payload = log.read_bytes()
                if END_MARKER in payload:
                    reached_end = True
                    break
                if b"Bad memory access detected!" in payload:
                    memory_fault_seen = True
                    break
            time.sleep(1)
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           check=False, capture_output=True)
            proc.wait(timeout=10)

    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    game_errors = [line for line in text.splitlines()
                   if "stdout: VM:" in line or "stdout: ERROR:" in line]
    draw_misses = text.count("DRAW_MISS")
    memory_faults = sum("Bad memory access detected" in line for line in text.splitlines())
    menu_loaded = "stdout: menu: original es page=MENU0" in text
    renderer = "software" if args.software_renderer else "ge"
    result = (f"route={args.route} model={args.model} renderer={renderer} release={int(not diagnostics)} "
              f"diagnostics={','.join(diagnostics) or 'none'} eboot_sha256={eboot_hash} "
              f"menu_loaded={int(menu_loaded)} "
              f"SELF-POWERDOWN={int(reached_end)} VM_or_ERROR={len(game_errors)} "
              f"DRAW_MISS={draw_misses} MEMFAULT={memory_faults}\n")
    (out / "result.txt").write_text(result, encoding="utf-8")
    print(result, end="")
    if not reached_end or not menu_loaded or game_errors or draw_misses or memory_faults or memory_fault_seen:
        raise SystemExit("release route verification failed; inspect " + str(log))


if __name__ == "__main__":
    main()
