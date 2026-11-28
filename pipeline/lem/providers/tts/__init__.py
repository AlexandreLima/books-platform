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

    @property
    def cache_key(self) -> str:
        """Tudo o que muda o áudio além do texto (voz, modelo, instruções, velocidade)."""
        ...

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        """Gera um WAV mono 16-bit em `out_path`."""
        ...


PROVIDERS = ("kokoro", "azure", "openai", "elevenlabs")


def get_tts(cfg: dict[str, Any]) -> TTSProvider:
    tts_cfg = dict(cfg["tts"])
    name = tts_cfg.get("provider", "")
    if name not in PROVIDERS:
        raise ValueError(f"tts.provider desconhecido: {name!r}. Opções: {', '.join(PROVIDERS)}")
    tts_cfg.setdefault("speed", cfg.get("tts_common", {}).get("speed", 1.0))
    from . import impl

    return impl.build(name, tts_cfg)
