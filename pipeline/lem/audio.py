"""Utilitários de áudio: WAV PCM 16-bit mono e normalização de loudness (LUFS)."""

from __future__ import annotations

import wave
from pathlib import Path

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


def normalize_loudness(path: Path, target_lufs: float = -16.0) -> float:
    """Normaliza um WAV mono 16-bit para `target_lufs` (in-place). Devolve o loudness medido antes."""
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
    out = pyln.normalize.loudness(data, measured, target_lufs)
    out = np.clip(out, -1.0, 32767 / 32768)  # evita estouro (clipping duro em picos raros)
    write_wav(path, (out * 32768.0).astype("<i2").tobytes(), rate)
    return measured
