"""Recorre el menú PSP en el motor real de PC y deja capturas de las pantallas alcanzadas."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ctl.pc import run_scenario  # noqa: E402
from tools.ctl.scenario import Scenario  # noqa: E402


def main() -> None:
    import os

    from PIL import Image, ImageChops, ImageStat

    os.environ["VN_PROFILE"] = "psp"
    out = ROOT / "build/psp-native-menu-check"
    scenario = Scenario.from_dict({
        "id": "psp-native-menu", "reference": "unused", "expect": [], "compare": {"events": []},
        "limits": {"max_seconds": 90},
        "inputs": [{"steps": (
            "60 shot title; 90 press DOWN; 100 shot continue; 120 press DOWN; 130 shot bonus; "
            "150 press DOWN; 160 shot gallery-row; 180 press CROSS; 210 shot gallery; "
            "240 press RIGHT; 270 press DOWN; 300 shot gallery-selection; 330 press R1; 360 shot animations; "
            "390 press R1; 420 shot additional; 450 press CIRCLE; 480 press DOWN; 510 press CROSS; "
            "512 press RIGHT; 514 press RIGHT; 516 press RIGHT; 518 press RIGHT; 520 press RIGHT; "
            "522 press RIGHT; 524 press RIGHT; 526 press RIGHT; 528 press RIGHT; 530 press RIGHT; "
            "540 shot options; 570 press LEFT; 600 shot volume; 630 press RIGHT; 660 press CIRCLE; "
            "690 shot returned; 720 quit"
        )}],
    })
    run_scenario(scenario, out)
    stdout = (out / "stdout.txt").read_text(encoding="utf-8")
    for page in ("MENU0", "MENU1", "MENU2", "MENU3", "MENU4", "OPTIONS", "G0000", "G0100", "G0200"):
        if f"page={page} " not in stdout:
            raise RuntimeError(f"No se alcanzó {page}; revisar {out / 'stdout.txt'}")
    samples = {"title": "MENU0", "continue": "MENU1", "bonus": "MENU2", "gallery-row": "MENU3",
               "returned": "MENU0"}
    results = {}
    for shot, page in samples.items():
        with Image.open(out / f"{shot}.bmp") as actual, Image.open(ROOT / f"build/psp-menu-preview/{page}.png") as ref:
            if actual.size != (480, 272):
                raise RuntimeError(f"Resolución incorrecta: {shot} {actual.size}")
            diff = ImageStat.Stat(ImageChops.difference(actual.convert("RGB"), ref.convert("RGB")))
            error = sum(diff.mean) / 3
            if error > 5:
                raise RuntimeError(f"{shot}: error medio {error:.2f}, no corresponde a {page}")
            actual.convert("RGB").save(out / f"{shot}.png")
            results[shot] = {"page": page, "mean_rgb_error": round(error, 3)}
    with Image.open(out / "options.bmp") as before, Image.open(out / "volume.bmp") as after:
        if ImageChops.difference(before.convert("RGB"), after.convert("RGB")).getbbox() is None:
            raise RuntimeError("El control de volumen no cambió la pantalla")
        before.convert("RGB").save(out / "options.png")
    for name in ("gallery", "gallery-selection", "animations", "additional"):
        with Image.open(out / f"{name}.bmp") as shot:
            shot.convert("RGB").save(out / f"{name}.png")
    (out / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: menú de cinco opciones, volumen, categorías de galería y {len(results)} capturas; {out}")


if __name__ == "__main__":
    main()
