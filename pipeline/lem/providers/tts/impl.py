"""Implementações de TTS: kokoro (grátis), azure, openai, elevenlabs. Milestone M2.

Prontos: kokoro (kokoro_tts.py), openai (openai_tts.py) e azure (azure_tts.py). Pendente: elevenlabs.

Regras: um WAV por cena, aplicar pronunciation.yaml antes, normalizar para -16 LUFS depois
(as duas últimas ficam na etapa `lem.stages.tts`, comuns a todos os provedores).
Proibido em produção: edge-tts, XTTS v2, F5-TTS (licença/termos não comerciais).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import AudioResult, TTSProvider


class _NotYet:
    def __init__(self, name: str, voice: str, speed: float) -> None:
        self.name, self.voice, self.speed = name, voice, speed

    @property
    def cache_key(self) -> str:
        return f"{self.voice}|{self.speed}"

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        raise NotImplementedError(f"TTS '{self.name}': implementar no M2 (prompts/00-prompts-de-construcao.md)")


def build(name: str, tts_cfg: dict[str, Any]) -> TTSProvider:
    if name == "kokoro":
        from .kokoro_tts import KokoroTTS

        return KokoroTTS.from_config(tts_cfg)
    if name == "openai":
        from .openai_tts import OpenAITTS

        return OpenAITTS.from_config(tts_cfg)
    if name == "azure":
        from .azure_tts import AzureTTS

        return AzureTTS.from_config(tts_cfg)
    return _NotYet(name, tts_cfg.get("voice", ""), float(tts_cfg.get("speed", 1.0)))
