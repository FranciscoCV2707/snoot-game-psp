"""Barre los 14 recorridos con un perfil de consola usando el arnés oficial.

Uso: python tools/profile/sweep_profile.py [perfil] [target]
  perfil vacio + target pc -> PS1 en PC (lo de siempre)
  psp + psp                -> EBOOT y disco de perfil en PPSSPP
  vita + vita              -> VPK y disco de perfil en Vita3K
Guarda cada traza en build/ctl/<target>/traces/<ruta>.trace para comparar sin volver a encender el emulador.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.ctl.scenario import load_scenario  # noqa: E402
from tools.ctl.trace import compare_scenario  # noqa: E402

profile = sys.argv[1] if len(sys.argv) > 1 else "psp"
target = sys.argv[2] if len(sys.argv) > 2 else "pc"
if profile:
    os.environ["VN_PROFILE"] = profile
else:
    os.environ.pop("VN_PROFILE", None)

if target == "psp":
    from tools.ctl.psp import run_scenario
elif target == "vita":
    from tools.ctl.vita import run_scenario
elif target == "pc":
    from tools.ctl.pc import run_scenario
else:
    raise SystemExit(f"target no soportado por este barredor: {target} (pc, psp, vita)")

# Las trazas del perfil van a su propia carpeta: build/ctl/<target>/traces guarda la bateria del sprint anterior
# (sobre datos de PS1) y es la evidencia con la que se comparan estos numeros.
traces = ROOT / "build" / "ctl" / target / (f"traces-{profile}" if profile else "traces")
traces.mkdir(parents=True, exist_ok=True)

routes = sorted(p.stem.replace("snoot-route-", "") for p in
                (ROOT / "tests" / "scenarios").glob("snoot-route-*.yaml"))
print(f"perfil={profile or 'ps1'} target={target}  {len(routes)} recorridos", flush=True)
rows = []
for r in routes:
    scen = load_scenario(ROOT / "tests" / "scenarios" / f"snoot-route-{r}.yaml")
    try:
        trace = run_scenario(scen, ROOT / "build" / "ctl" / target)
        res = compare_scenario(scen, trace)
        shutil.copy2(trace, traces / f"{r}.trace")
        if target in ("pc", "psp"):
            log = trace.parent / ("stdout.txt" if target == "pc" else "log.txt")
            if log.exists():
                shutil.copy2(log, traces / f"{r}.log")
                if profile == "psp" and "DRAW_MISS" in log.read_text(encoding="utf-8", errors="replace"):
                    raise RuntimeError("faltó dibujar una imagen; revisar el log de la ruta")
        rows.append((r, res.verdict, res.message[:70]))
    except subprocess.TimeoutExpired:
        rows.append((r, "TIMEOUT", f"max_seconds={scen.limits.max_seconds}"))
    except Exception as exc:  # noqa: BLE001 - el barredor tiene que terminar aunque uno falle
        rows.append((r, "ERROR", f"{type(exc).__name__}: {exc}"[:70]))
    print(f"{r:<12} {rows[-1][1]:<8} {rows[-1][2]}", flush=True)

ok = sum(1 for _, v, _ in rows if v == "PASS")
print(f"\n{ok}/{len(rows)} PASS con el perfil {profile or 'ps1'} en {target}", flush=True)
for r, v, m in rows:
    if v != "PASS":
        print(f"  {r}: {v} {m}", flush=True)
sys.exit(0 if ok == len(rows) else 1)
