"""Compila y corre el sondeo del cargador (res_probe.c) para un perfil y un techo de lectura.

Uso: python tools/profile/res_probe.py [perfil] [cap=N] [ids...]
  python tools/profile/res_probe.py psp                 # el disco del perfil, techo por defecto
  python tools/profile/res_probe.py psp cap=180000      # reproduce el comportamiento viejo
  python tools/profile/res_probe.py vita 703 702 2      # ids concretos
Sirve para medir si una imagen grande carga SIN depender de que la escena del guion la este mostrando: asi se
aislo el buffer de 180 KB de platforms/sdl/res.c (3/14 con el techo viejo, 14/14 con la lectura en heap).
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
MSYS = Path(r"C:\msys64\ucrt64\bin")

import platforms.sdl.build as sdlbuild  # noqa: E402

profile = sys.argv[1] if len(sys.argv) > 1 else "psp"
# el techo va con nombre propio para no confundir un id con una cantidad de bytes
cap = None
ids = []
for a in sys.argv[2:]:
    if a.startswith("cap="):
        cap = a.split("=", 1)[1]
    else:
        ids.append(a)

generated = ROOT / "build" / "pc" / "generated"
generated.mkdir(parents=True, exist_ok=True)
(generated / "game_config.h").write_text(
    '#pragma once\n#define VN_SEEN_BYTES 2048\n#define VN_SAVE_TITLE "SNOOT GAME"\n'
    '#define VN_SAVE_PREFIX "BASLUS-99999SNOOT"\n#define VN_SAVE_MAGIC "SNS1"\n',
    encoding="utf-8", newline="\n")

env = os.environ.copy()
env["PATH"] = str(MSYS) + os.pathsep + r"C:\msys64\usr\bin" + os.pathsep + env.get("PATH", "")
cfg = subprocess.run([r"C:\msys64\usr\bin\bash.exe", str(MSYS / "sdl2-config"), "--cflags", "--libs"],
                     check=True, capture_output=True, text=True, encoding="utf-8", env=env)
flags = [f for f in cfg.stdout.split() if f != "-mwindows"]

# todo el backend SDL y el motor, salvo el main del juego (el sondeo trae su propio main)
sources = []
for folder in ("engine/core", "engine/app", "engine/modules", "games/snoot", "platforms/sdl"):
    sources.extend(sorted(p for p in (ROOT / folder).glob("*.c") if p.name != "main.c"))
sources.append(ROOT / "tools" / "profile" / "res_probe.c")

command = [str(MSYS / "gcc.exe"), "-std=c99", "-w", "-O2"]
command.extend(f"-I{ROOT / path}" for path in (
    "engine/core", "engine/platform", "engine/app", "engine/modules", "games/snoot",
    "platforms/sdl", "build/pc/generated"))
if profile != "ps1":
    command.extend(sdlbuild.view_flags(profile))
if cap:
    command.append(f"-DRES_HEAP_MAX={cap}")
command.extend(str(s) for s in sources)
command.extend(flags)
target = ROOT / "build" / "res_probe.exe"
command.extend(["-o", str(target)])
subprocess.run(command, cwd=str(ROOT), env=env, check=True)

disc = ROOT / "build" / "ctl" / (f"ps1-{profile}" if profile != "ps1" else "ps1") / "disc"
env.update({"VN_DATA_DIR": str(disc), "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
print(f"=== perfil {profile} RES_HEAP_MAX={cap or 'defecto'} disco {disc}", flush=True)
subprocess.run([str(target), *ids], cwd=str(ROOT), env=env)
