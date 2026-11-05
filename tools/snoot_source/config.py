"""Fuente Ren'Py y salida aislada del port PSP, independientes de los otros ports."""
from dataclasses import dataclass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = Path(os.environ.get("SNOOT_SOURCE", r"E:/snoot/snootgame/game")).resolve()
DATA = Path(os.environ.get("SNOOT_BUILD", str(ROOT / "build/source-psp"))).resolve()
if DATA == GAME or DATA.is_relative_to(GAME):
    raise ValueError("La salida del port no puede estar dentro del juego original")


@dataclass(frozen=True)
class PspProfile:
    name: str = "psp"
    view: tuple[int, int] = (480, 272)
    text_size: int = 14
    text_width: int = 365
    choice_width: int = 444
    textscroll_scale: float = 1.0


PROFILE = PspProfile()
