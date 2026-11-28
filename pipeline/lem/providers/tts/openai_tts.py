"""TTS da OpenAI (POST /v1/audio/speech) via SDK oficial `openai`.

- Pede `pcm` (24 kHz, 16-bit, mono) e grava WAV localmente: sem ffmpeg e fácil de concatenar.
- Textos acima de 4096 caracteres (limite da API) são divididos por frase e concatenados.
- `gpt-4o-mini-tts` aceita `instructions` (tom de voz) e ignora `speed`;
  `tts-1`/`tts-1-hd` aceitam `speed` e não aceitam `instructions`.

ATENÇÃO: a OpenAI anunciou o desligamento de tts-1, tts-1-hd e gpt-4o-mini-tts em 2027-01-06
(aviso no próprio SDK). Depois disso, troque `tts.provider` no config.yaml.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from ...audio import write_wav
from . import AudioResult

SAMPLE_RATE = 24_000  # formato `pcm` da API
MAX_INPUT_CHARS = 4096
DEFAULT_MODEL = "gpt-4o-mini-tts"
DEFAULT_VOICE = "onyx"
DEFAULT_INSTRUCTIONS = (
    "Fale em português do Brasil, com sotaque brasileiro neutro. Tom de narrador de vídeo educativo: "
    "caloroso, confiante e claro, ritmo moderado, pausas naturais entre as frases e ênfase leve em perguntas."
)
LEGACY_MODELS = ("tts-1", "tts-1-hd")

# Estimativas de preço (confira https://openai.com/api/pricing): os modelos legados cobram por caractere,
# o gpt-4o-mini-tts cobra por token e sai em torno de US$ 0,015 por minuto de áudio.
USD_PER_MCHARS = {"tts-1": 15.0, "tts-1-hd": 30.0}
USD_PER_MINUTE_GPT4O_MINI_TTS = 0.015


def split_text(text: str, limit: int = MAX_INPUT_CHARS) -> list[str]:
    """Divide o texto em pedaços ≤ limit, preferindo quebrar entre frases (e, em último caso, entre palavras)."""
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    chunks: list[str] = []
    current = ""
    for piece in re.split(r"(?<=[.!?…])\s+", text):
        while len(piece) > limit:  # frase gigante: corta no último espaço antes do limite
            cut = piece.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if current:
                chunks.append(current)
                current = ""
            chunks.append(piece[:cut].strip())
            piece = piece[cut:].strip()
        candidate = f"{current} {piece}".strip()
        if len(candidate) <= limit:
            current = candidate
        else:
            chunks.append(current)
            current = piece
    if current:
        chunks.append(current)
    return chunks


def estimate_usd(model: str, chars: int, duration_s: float) -> float:
    if model in USD_PER_MCHARS:
        return chars / 1_000_000 * USD_PER_MCHARS[model]
    return duration_s / 60 * USD_PER_MINUTE_GPT4O_MINI_TTS


class OpenAITTS:
    name = "openai"

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        model: str = DEFAULT_MODEL,
        instructions: str = DEFAULT_INSTRUCTIONS,
        speed: float = 1.0,
        client: Any | None = None,
    ) -> None:
        if not 0.25 <= speed <= 4.0:
            raise ValueError(f"tts speed {speed} fora do intervalo aceito pela OpenAI (0.25–4.0)")
        self.voice = voice or DEFAULT_VOICE
        self.model = model or DEFAULT_MODEL
        self.instructions = instructions
        self.speed = speed
        self._client = client

    @classmethod
    def from_config(cls, tts_cfg: dict[str, Any]) -> OpenAITTS:
        return cls(
            voice=tts_cfg.get("voice") or DEFAULT_VOICE,
            model=tts_cfg.get("model") or DEFAULT_MODEL,
            instructions=tts_cfg.get("instructions") or DEFAULT_INSTRUCTIONS,
            speed=float(tts_cfg.get("speed", 1.0)),
        )

    @property
    def is_legacy(self) -> bool:
        return self.model in LEGACY_MODELS

    @property
    def cache_key(self) -> str:
        style = f"speed={self.speed}" if self.is_legacy else f"instr={self.instructions}"
        return f"{self.model}|{self.voice}|{style}"

    @property
    def client(self) -> Any:
        if self._client is None:
            if not os.environ.get("OPENAI_API_KEY"):
                raise RuntimeError(
                    "OPENAI_API_KEY não definida. Crie a chave em https://platform.openai.com/api-keys "
                    "e coloque no .env da raiz do projeto (veja .env.example)."
                )
            try:
                from openai import OpenAI
            except ImportError as e:
                raise RuntimeError(
                    "Pacote 'openai' não instalado. Rode: cd pipeline && uv sync --extra low_cost"
                ) from e
            self._client = OpenAI()
        return self._client

    def _request(self, text: str) -> bytes:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "voice": self.voice,
            "input": text,
            "response_format": "pcm",
        }
        if self.is_legacy:
            if self.speed != 1.0:
                kwargs["speed"] = self.speed
        elif self.instructions:
            kwargs["instructions"] = self.instructions
        try:
            response = self.client.audio.speech.create(**kwargs)
        except Exception as e:  # erros do SDK (auth, rate limit, modelo desligado...) viram mensagem acionável
            raise RuntimeError(
                f"Falha no TTS da OpenAI (modelo {self.model}, voz {self.voice}): {e}. "
                "Confira a OPENAI_API_KEY, o saldo da conta e se o modelo ainda está disponível."
            ) from e
        return response.content

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        chunks = split_text(text)
        if not chunks:
            raise ValueError(f"Texto vazio para sintetizar ({out_path.name})")
        pcm = b"".join(self._request(c) for c in chunks)
        duration = write_wav(out_path, pcm, SAMPLE_RATE)
        chars = sum(len(c) for c in chunks)
        return AudioResult(out_path, duration, chars, estimate_usd(self.model, chars, duration))
