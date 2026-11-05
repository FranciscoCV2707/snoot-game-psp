"""Compone la interfaz PSP desde el arte y la traducción del juego original, sin datos de PS1."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SIZE = (480, 272)
HEADER = "<4sBBHHHHHH4BH"
MAIN = ("Start", "Continue", "Bonus Chapters", "Gallery", "Options")


def translations(game: Path) -> dict[str, str]:
    result = {}
    old = None
    for line in (game / "tl/es/screens.rpy").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("old "):
            old = ast.literal_eval(line[4:])
        elif line.startswith("new ") and old is not None:
            result[old] = ast.literal_eval(line[4:])
            old = None
    return result


def encode(image: Image.Image) -> bytes:
    """RGB565 con tramado ordenado; mismo contenedor del runtime, sin paleta de PS1."""
    rgb = np.asarray(image.convert("RGB")).astype(np.int16)
    # Bayer centrado: evita bandas al reducir el fondo del original a 5/6/5 bits.
    matrix = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
    h, w = rgb.shape[:2]
    field = matrix[np.arange(h)[:, None] % 4, np.arange(w)[None, :] % 4] - 8
    rgb = np.clip(rgb + field[:, :, None] // 2, 0, 255).astype(np.uint16)
    # IMG1 guarda RGB565 canónico; img_upload_true convierte a BGR565 solo
    # cuando sube la textura al renderer PSP.
    pixels = ((rgb[:, :, 0] >> 3) << 11) | ((rgb[:, :, 1] >> 2) << 5) | (rgb[:, :, 2] >> 3)
    raw = pixels.astype("<u2").tobytes()
    # Un bloque LZ4 de literales evita añadir una dependencia de build. Una sola
    # página residente; el tamaño adicional está en almacenamiento, no en RAM.
    extra = len(raw) - 15
    packed = b"\xf0" + b"\xff" * (extra // 255) + bytes([extra % 255]) + raw
    header = struct.pack(HEADER, b"IMG1", 0, 1 << 3, w, h, 0, 0, w, h, 0, 0, 0, 0, 0)
    return header + struct.pack("<II", len(raw), len(packed)) + packed


def build(game: Path, output: Path, preview: Path) -> dict:
    game = game.resolve()
    output.mkdir(parents=True, exist_ok=True)
    preview.mkdir(parents=True, exist_ok=True)
    used = [game / p for p in (
        "gui/main_menu.png", "gui/snootgame.png", "gui/button/menubuttons/template_idle.png",
        "gui/button/menubuttons/template_idle_epilogue.png", "images/cgs/big ending.webp",
        "gui/fonts/FallingSky.otf", "tl/es/screens.rpy", "gui.rpy",
    )]
    for path in used:
        if not path.is_file():
            raise FileNotFoundError(path)
    tr = translations(game)
    colors = {}
    for line in (game / "gui.rpy").read_text(encoding="utf-8").splitlines():
        for key in ("hover_color", "accent_color"):
            if line.startswith(f"define gui.{key} = "):
                colors[key] = ast.literal_eval(line.split("=", 1)[1].strip())
    font_path = game / "gui/fonts/FallingSky.otf"
    font = ImageFont.truetype(str(font_path), 15)
    base = Image.open(game / "gui/main_menu.png").convert("RGBA").resize(SIZE, Image.Resampling.LANCZOS)
    logo = Image.open(game / "gui/snootgame.png").convert("RGBA")
    logo.thumbnail((137, 62), Image.Resampling.LANCZOS)
    base.alpha_composite(logo, (331 + (143 - logo.width) // 2, 8))
    button = Image.open(game / "gui/button/menubuttons/template_idle.png").convert("RGBA")
    button = button.resize((125, 32), Image.Resampling.LANCZOS)
    epilogue_button = Image.open(game / "gui/button/menubuttons/template_idle_epilogue.png").convert("RGBA")
    epilogue_button = epilogue_button.resize((125, 32), Image.Resampling.LANCZOS)
    epilogue_base = Image.open(game / "images/cgs/big ending.webp").convert("RGBA").resize(
        SIZE, Image.Resampling.LANCZOS
    )
    epilogue_base.alpha_composite(logo, (331 + (143 - logo.width) // 2, 8))
    files = []

    def emit(name: str, image: Image.Image) -> None:
        blob = encode(image)
        (output / f"{name}.IMG").write_bytes(blob)
        image.convert("RGB").save(preview / f"{name}.png")
        files.append({"name": f"{name}.IMG", "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest()})

    def buttons(labels: tuple[str, ...], cursor: int, background: Image.Image = base,
                template: Image.Image = button) -> Image.Image:
        frame = background.copy()
        draw = ImageDraw.Draw(frame)
        top = 82
        for row, key in enumerate(labels):
            y = top + row * 33
            frame.alpha_composite(template, (340, y))
            label = "Continuar" if key == "Continue" else tr[key]
            if key == "Bonus Chapters":
                label = "Capítulos extra"
            draw.text((402, y + 15), label, font=font, anchor="mm",
                      fill=colors["hover_color"] if row == cursor else "#ffffff", stroke_width=1, stroke_fill="#000000")
        return frame

    for row in range(len(MAIN)):
        emit(f"MENU{row}", buttons(MAIN, row))
        emit(f"MENU{row}E", buttons(MAIN, row, epilogue_base, epilogue_button))
    # Opciones usa controles vivos del motor sobre el mismo arte del original.
    frame = base.copy()
    draw = ImageDraw.Draw(frame)
    draw.rounded_rectangle((28, 32, 310, 244), radius=8, fill=(0, 0, 0, 220))
    emit("OPTIONS", frame)
    manifest = {
        "source": str(game), "language": "es", "lewd": True, "size": SIZE,
        "format": "RGB565", "resident_pages": 1,
        "texture_storage_psp_upper_bytes": 512 * 512 * 4,
        "sources": {str(p.relative_to(game)): hashlib.sha256(p.read_bytes()).hexdigest() for p in used},
        "files": files,
    }
    (output / "PSP_MENU.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for old in ("MENU5", "EXTRA0", "EXTRA1", "EXTRA2", "EXTRA3", "HELP", "ABOUT"):
        (output / f"{old}.IMG").unlink(missing_ok=True)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=Path(r"E:/snoot/snootgame/game"))
    parser.add_argument("--output", type=Path, default=ROOT / "build/psp-data/DATA")
    parser.add_argument("--preview", type=Path, default=ROOT / "build/psp-menu-preview")
    args = parser.parse_args()
    result = build(args.game, args.output, args.preview)
    print(f"Menú PSP: {len(result['files'])} páginas, español, arte original; {args.preview}")


if __name__ == "__main__":
    main()
