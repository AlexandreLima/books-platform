"""Utilitários de áudio: WAV PCM 16-bit mono e normalização de loudness (LUFS)."""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

SAMPLE_WIDTH = 2  # 16-bit


def write_wav(path: Path, pcm: bytes, sample_rate: int) -> float:
    """Grava PCM 16-bit mono (little-endian) como WAV e devolve a duração em segundos."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(SAMPLE_WIDTH)
        w.setframerate(sample_rate)
        w.writeframes(pcm)
    return len(pcm) / SAMPLE_WIDTH / sample_rate


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


PEAK_CEILING = 10 ** (-1.0 / 20)  # -1 dBFS: teto dos picos depois da normalização
LIMITER_KNEE = 10 ** (-6.0 / 20)  # -6 dBFS: acima disso o limitador começa a comprimir (suave)


def soft_limit(data: Any, knee: float = LIMITER_KNEE, ceiling: float = PEAK_CEILING) -> Any:
    """Limitador suave: abaixo de `knee` não mexe; acima, comprime com tanh até no máximo `ceiling`.

    Evita o clipping duro (`np.clip`), que distorce as consoantes quando a normalização sobe o volume.
    """
    import numpy as np

    mag = np.abs(data)
    over = mag > knee
    if not over.any():
        return data
    span = ceiling - knee
    out = data.copy()
    out[over] = np.sign(data[over]) * (knee + span * np.tanh((mag[over] - knee) / span))
    return out


def normalize_loudness(path: Path, target_lufs: float = -16.0) -> float:
    """Normaliza um WAV mono 16-bit para `target_lufs` (in-place). Devolve o loudness medido antes.

    O ganho é aplicado direto (sem `pyln.normalize.loudness`, que só avisa "Possible clipped samples") e os
    picos que passariam de -1 dBFS passam por um limitador suave em vez de serem cortados.
    """
    try:
        import numpy as np
        import pyloudnorm as pyln
    except ImportError as e:  # pragma: no cover - depende do ambiente
        raise RuntimeError(
            "Normalização de áudio precisa de 'pyloudnorm'. Rode: cd pipeline && uv sync --extra low_cost"
        ) from e

    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != SAMPLE_WIDTH:
            raise ValueError(f"{path}: esperado WAV mono 16-bit")
        rate = w.getframerate()
        frames = w.readframes(w.getnframes())

    data = np.frombuffer(frames, dtype="<i2").astype(np.float64) / 32768.0
    meter = pyln.Meter(rate, block_size=min(0.4, len(data) / rate))
    measured = float(meter.integrated_loudness(data))
    if not np.isfinite(measured):  # silêncio: nada a normalizar
        return measured
    out = soft_limit(data * 10 ** ((target_lufs - measured) / 20))
    write_wav(path, np.round(out * 32767.0).astype("<i2").tobytes(), rate)
    return measured
