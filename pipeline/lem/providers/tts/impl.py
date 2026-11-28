"""Implementações de TTS: kokoro (grátis), azure, openai, elevenlabs. Milestone M2.

Regras: um WAV por cena, aplicar pronunciation.yaml antes, normalizar para -16 LUFS depois.
Proibido em produção: edge-tts, XTTS v2, F5-TTS (licença/termos não comerciais).
"""

from __future__ import annotations

from pathlib import Path

from . import AudioResult


class _NotYet:
    def __init__(self, name: str, voice: str, speed: float) -> None:
        self.name, self.voice, self.speed = name, voice, speed

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        raise NotImplementedError(f"TTS '{self.name}': implementar no M2 (prompts/00-prompts-de-construcao.md)")


def build(name: str, voice: str, speed: float) -> _NotYet:
    return _NotYet(name, voice, speed)
