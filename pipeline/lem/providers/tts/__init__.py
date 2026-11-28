"""Provedores de TTS. Selecionados por config.yaml -> tts.provider."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


@dataclass
class AudioResult:
    path: Path
    duration_s: float
    chars: int
    usd: float = 0.0


class TTSProvider(Protocol):
    name: str

    def synthesize(self, text: str, out_path: Path) -> AudioResult: ...


# Preço aproximado por 1M de caracteres (para cost.json). Confira a página oficial.
PRICE_PER_MCHARS = {"kokoro": 0.0, "azure": 16.0, "openai": 15.0, "elevenlabs": 100.0}


def get_tts(cfg: dict[str, Any]) -> TTSProvider:
    name = cfg["tts"]["provider"]
    voice = cfg["tts"].get("voice", "")
    if name not in PRICE_PER_MCHARS:
        raise ValueError(f"tts.provider desconhecido: {name}")
    from . import impl

    return impl.build(name, voice, speed=cfg.get("tts_common", {}).get("speed", 1.0))
