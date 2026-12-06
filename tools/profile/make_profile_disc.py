"""Genera recursos y guiones desde la copia del juego PC para un perfil Vita.

Uso: python tools/profile/make_profile_disc.py psp|vita

Reutiliza el ensamblado del kit (`snoot-ps1/tools/engine/build_game.py --data`), que es el único que sabe que el
capítulo `STORY` del árbol es el `C39.VNB` que abre el motor y cómo se corta el texto por capítulo. Reimplementar ese
mapeo fue el error que dejó el disco del perfil sin `C39.VNB`: el motor caía en fatal() y giraba en
`video_wait_vblank`, y `ruta-1` no emitía un solo evento (2026-10-30, `reports/T-637.md`).
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KIT = Path(os.environ.get("SNOOT_PS1", r"E:/Dev/snoot-ps1"))
PY = str(KIT / ".venv" / "Scripts" / "python.exe")
profile = sys.argv[1] if len(sys.argv) > 1 else "psp"
if profile == "psp":
    subprocess.run([sys.executable, "-m", "tools.snoot_source"], cwd=REPO, check=True)
    raise SystemExit(0)

env = dict(os.environ, VN_PROFILE=profile, PYTHONPATH=str(KIT))
dst = (REPO / "build" / "ctl" / "vita-source" / "disc" if profile == "vita"
       else REPO / "build" / "ctl" / f"ps1-{profile}" / "disc")


def kit_call(code):
    subprocess.run([PY, "-c", code], cwd=str(KIT), check=True, env=env)


print("compilando guiones con el perfil", profile, flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');"
         "from tools.script_compiler.compile import compile_all;compile_all()")
# La fuente se hornea con el perfil DESPUES de compilar (saca sus codepoints de TEXT_ES.BIN) y ANTES de armar:
# build_game.py mete en el disco el FONT.BIN que haya en el arbol, asi que sin este paso el perfil se llevaba
# la fuente de PS1 en silencio (248 glifos a cuerpo 13 en una pantalla de 480x272).
print("horneando la fuente del perfil", flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');import runpy;"
         f"runpy.run_path(r'{KIT / 'tools' / 'engine' / 'build_font.py'}', run_name='__main__')")
print("convirtiendo imagenes (tarda unos minutos)", flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');"
         "from tools.images import convert;convert.main()")
print("ensamblando el disco con el armador del kit", flush=True)
subprocess.run([PY, str(KIT / "tools" / "engine" / "build_game.py"), "--data", str(dst)],
               cwd=str(KIT), check=True, env=env)
print("disco perfilado:", dst, len(list(dst.glob("*"))), "archivos", flush=True)
