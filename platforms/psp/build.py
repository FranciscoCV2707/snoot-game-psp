"""Compila Snoot para PSP con el toolchain de pspdev (Docker) y empaqueta EBOOT.PBP."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from platforms.sdl import build as sdlbuild  # noqa: E402  (view_flags/presentation_flags: una sola tabla)

IMAGE = "pspdev/pspdev@sha256:54895e6f5afb71b8f4f6915ee6d5023e1e087ca7afdf2dcb1d7a694a5233e45f"


def build(trace: bool = False, profile: str | None = "psp", defines=(), trace_file: bool = False) -> Path:
    if trace_file and not trace:
        raise ValueError("--trace-file requires --trace")
    game = Path(os.environ.get("SNOOT_SOURCE", "E:/snoot/snootgame/game"))
    if profile == "psp":
        from tools.profile.psp_menu import build as build_menu

        build_menu(game, ROOT / "build/psp-data/DATA", ROOT / "build/psp-menu-preview")
    out = ROOT / "build" / "psp"
    out.mkdir(parents=True, exist_ok=True)
    from PIL import Image

    with Image.open(game / "gui/window_icon.png") as source:
        icon = source.convert("RGBA")
        icon.thumbnail((144, 80), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (144, 80))
        canvas.alpha_composite(icon, ((144 - icon.width) // 2, (80 - icon.height) // 2))
        canvas.save(out / "ICON0.PNG")
    with Image.open(game / "gui/main_menu.png") as source:
        source.convert("RGB").resize((480, 272), Image.Resampling.LANCZOS).save(out / "PIC1.PNG")
    generated = out / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "game_config.h").write_text(
        '#pragma once\n#define VN_SEEN_BYTES 2048\n#define VN_SAVE_TITLE "SNOOT GAME"\n'
        '#define VN_SAVE_PREFIX "BASLUS-99999SNOOT"\n#define VN_SAVE_MAGIC "SNS1"\n',
        encoding="utf-8",
        newline="\n",
    )
    command = ["docker", "run", "--rm", "-v", f"{ROOT.as_posix()}:/src", "-w", "/src/build/psp",
               IMAGE, "make", "-f", "/src/platforms/psp/Makefile"]
    if trace:
        command.append("VN_TRACE=1")
    if trace_file:
        flags_trace_file = "VN_TRACE_FILE"
    else:
        flags_trace_file = None
    flags = sdlbuild.view_flags(profile) + sdlbuild.presentation_flags(profile) + [f"-D{d}" for d in defines]
    if flags_trace_file:
        flags.append(f"-D{flags_trace_file}")
    if profile == "psp":
        flags.append("-DVN_PSP_NATIVE_MENU")
        # The psp profile ships OGG/PCM audio only; without the native mixer the build is silent (as Vita and PS2).
        if "-DVN_NATIVE_AUDIO" not in flags:
            flags.append("-DVN_NATIVE_AUDIO")
    if flags:
        command.append(f"EXTRA_CFLAGS={' '.join(flags)}")
    # make no mira las flags para decidir que recompilar: si cambio el perfil o el --trace, hay que tirar los objetos
    if sdlbuild.flags_changed(out, [*(["-DVN_TRACE"] if trace else []), *flags]):
        shutil.rmtree(out / "obj", ignore_errors=True)
    subprocess.run(command, check=True)
    return out / "EBOOT.PBP"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--trace-file", action="store_true", help="write TRACE events to DATA/TRACE.TXT instead of PPSSPP stdout")
    parser.add_argument("--profile", default="psp", choices=["psp"], help="perfil PSP nativo (predeterminado)")
    parser.add_argument("--define", action="append", default=[], metavar="K=V",
                        help="-D extra (p.ej. SDL_TARGET_RES_CACHE=4) para medir presupuestos sin tocar el header")
    args = parser.parse_args()
    print(build(args.trace, args.profile, args.define, args.trace_file))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
