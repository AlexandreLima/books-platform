"""Gera os efeitos sonoros do renderer (renderer/public/sfx/*.wav) só com síntese própria.

Sem samples de terceiros: os sons são ruído e senoides calculados aqui, então pertencem ao projeto
e podem ser usados comercialmente sem atribuição. Rode de novo para recriar: `python3 scripts/gerar_sfx.py`.
"""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

RATE = 44100
OUT = Path(__file__).resolve().parent.parent / "public" / "sfx"


def write(name: str, samples: list[float]) -> None:
    peak = max(abs(s) for s in samples) or 1.0
    data = b"".join(struct.pack("<h", int(s / peak * 0.8 * 32767)) for s in samples)
    with wave.open(str(OUT / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)


def whoosh(seconds: float = 0.45) -> list[float]:
    """Ruído filtrado com passa-baixa variável: sobe e desce como um objeto passando."""
    rnd = random.Random(7)
    n = int(seconds * RATE)
    out, low = [], 0.0
    for i in range(n):
        t = i / n
        env = math.sin(math.pi * t) ** 2  # entra e sai suave
        cutoff = 0.02 + 0.25 * math.sin(math.pi * t)  # o "brilho" acompanha a passagem
        low += cutoff * (rnd.uniform(-1, 1) - low)
        out.append(low * env)
    return out


def pop(seconds: float = 0.12) -> list[float]:
    """Toque curto e grave (senoide com queda rápida de tom), para a entrada de texto."""
    n = int(seconds * RATE)
    out, phase = [], 0.0
    for i in range(n):
        t = i / RATE
        freq = 520 * math.exp(-t * 18) + 160
        phase += 2 * math.pi * freq / RATE
        out.append(math.sin(phase) * math.exp(-t * 32))
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    write("whoosh.wav", whoosh())
    write("pop.wav", pop())
    print(f"SFX gravados em {OUT}")
