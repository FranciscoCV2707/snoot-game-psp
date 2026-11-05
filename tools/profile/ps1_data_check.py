"""Regresión de PS1 cuando se toca `convert.py` o `build_game.py` del kit.

Uso: python tools/profile/ps1_data_check.py
Recompila y **reconvierte sin perfil** (lo que `build/disc_hash.py` no ejercita, porque la regeneración reusaba la
caché de imágenes) y compara archivo por archivo contra build/ctl/ps1/disc. Sale con código 1 si algún dato cambia.
Medido el 2026-10-31: 897 idénticos y solo difieren los dos esperados, FILES.BIN (en --data queda la tabla
placeholder) y GAME.BIN (deriva previa del kit). La primera vez que lo corrí después del cambio de tramado marcaba
"FONT.BIN DISTINTO": no era una regresión de PS1, era que **aquí no se horneaba la fuente** y `build_game.py` mete en
el disco el `FONT.BIN` que hubiera en `build/data` — el del último perfil que se corrió (FNT2 de PSP). Por eso este
script reproduce el pipeline sin perfil completo: guiones → fuente → imágenes → ensamblado.
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KIT = Path(os.environ.get("SNOOT_PS1", r"E:/Dev/snoot-ps1"))
PY = str(KIT / ".venv" / "Scripts" / "python.exe")
ref = REPO / "build" / "ctl" / "ps1" / "disc"
dst = REPO / "build" / "ctl" / "ps1-check" / "disc"

env = dict(os.environ, PYTHONPATH=str(KIT))
env.pop("VN_PROFILE", None)


def kit_call(code):
    subprocess.run([PY, "-c", code], cwd=str(KIT), check=True, env=env)


if not ref.is_dir():
    print(f"falta el disco de referencia {ref}; haz primero: python -m tools.ctl run --target ps1 "
          f"--scenario tests/scenarios/snoot-smoke.yaml")
    sys.exit(2)

print("compilando guiones sin perfil (PS1)", flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');"
         "from tools.script_compiler.compile import compile_all;compile_all()")
print("convirtiendo imagenes sin perfil (PS1) - tarda unos minutos", flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');"
         "from tools.images import convert;convert.main()")
# La fuente tambien: build_game.py mete en el disco el FONT.BIN que haya en build/data, y si aqui no se hornea con
# PS1 lo que se compara es el ultimo perfil que se corrio (me dio un 'FONT.BIN DISTINTO' que era eso, no una
# regresion de PS1).
print("horneando la fuente sin perfil (PS1)", flush=True)
kit_call(f"import sys;sys.path.insert(0,r'{KIT}');import runpy;"
         f"runpy.run_path(r'{KIT / 'tools' / 'engine' / 'build_font.py'}', run_name='__main__')")
print("armado con build_game --data", flush=True)
subprocess.run([PY, str(KIT / "tools" / "engine" / "build_game.py"), "--data", str(dst)],
               cwd=str(KIT), check=True, env=env)

a = {p.name: p for p in ref.iterdir() if p.is_file()}
b = {p.name: p for p in dst.iterdir() if p.is_file()}
# FILES.BIN: en --data queda la tabla placeholder (la real se escribe tras armar el ISO).
# GAME.BIN: lo monta el kit a partir de su meta actual; hoy convierte 707 imagenes y el disco congelado trae 706.
EXPECTED = {"FILES.BIN", "GAME.BIN"}
same = [n for n in b if n in a and a[n].read_bytes() == b[n].read_bytes()]
diff = [n for n in b if n in a and a[n].read_bytes() != b[n].read_bytes()]
unexpected = [n for n in diff if n not in EXPECTED]
print(f"\niguales={len(same)} DISTINTOS={len(diff)} solo_nuevo={len([n for n in b if n not in a])} "
      f"solo_referencia={len([n for n in a if n not in b])}")
print("DISTINTOS:", diff[:20])
if unexpected:
    print(f"los DATOS de PS1 cambiaron ({unexpected}): esto es un fallo de regresion")
    sys.exit(1)
print("sin cambios inesperados en los datos de PS1")
