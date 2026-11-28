"""TTS local e grátis com Kokoro-82M (Apache 2.0, uso comercial permitido).

- Roda no próprio computador (CPU; no Mac com Apple Silicon dá para tentar `device: mps`). Custo US$ 0.
- Vozes pt-BR: pm_alex (M), pm_santa (M), pf_dora (F). O idioma sai da 1ª letra da voz ('p' = português do Brasil).
- Na primeira execução baixa o modelo (~330 MB) e a voz do Hugging Face (hexgrad/Kokoro-82M); depois funciona offline.
- A fonética do português usa o espeak-ng (embutido via `espeakng-loader`; se faltar no Mac: `brew install espeak-ng`).
- Divide o texto por frases, sintetiza cada uma e junta com uma pausa curta (`sentence_pause_ms`).
- Saída: WAV mono 16-bit a 24 kHz (mesmo formato dos providers OpenAI e Azure).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from ...audio import write_wav
from . import AudioResult

SAMPLE_RATE = 24_000
REPO_ID = "hexgrad/Kokoro-82M"
DEFAULT_VOICE = "pm_alex"
PT_BR_VOICES = ("pm_alex", "pm_santa", "pf_dora")
DEFAULT_SENTENCE_PAUSE_MS = 150
# Divide em fins de frase (. ! ? …) e quebras de linha; o Kokoro ainda subdivide trechos longos sozinho.
SENTENCE_SPLIT = r"(?<=[.!?…])\s+|\n+"

PipelineFactory = Callable[[str], Any]


def _default_pipeline(lang_code: str, device: str | None = None) -> Any:
    try:
        from kokoro import KPipeline
    except ImportError as e:
        raise RuntimeError("Pacote 'kokoro' não instalado. Rode: cd pipeline && uv sync --extra free") from e
    try:
        return KPipeline(lang_code=lang_code, repo_id=REPO_ID, device=device)
    except Exception as e:  # noqa: BLE001 - erros de download/espeak variam muito
        raise RuntimeError(
            f"Não consegui iniciar o Kokoro ({e}). Na 1ª vez ele precisa de internet para baixar o modelo "
            f"de {REPO_ID}. Se o erro citar espeak, instale com `brew install espeak-ng`."
        ) from e


def _to_pcm16(chunks: Iterable[Any], pause_samples: int) -> bytes:
    import numpy as np

    parts: list[Any] = []
    silence = np.zeros(pause_samples, dtype=np.float32)
    for chunk in chunks:
        if hasattr(chunk, "detach"):  # torch.Tensor
            chunk = chunk.detach().cpu().numpy()
        arr = np.asarray(chunk, dtype=np.float32).reshape(-1)
        if arr.size == 0:
            continue
        if parts and pause_samples:
            parts.append(silence)
        parts.append(arr)
    if not parts:
        return b""
    audio = np.clip(np.concatenate(parts), -1.0, 32767 / 32768)
    return (audio * 32768.0).astype("<i2").tobytes()


def _audio_of(result: Any) -> Any:
    """KPipeline devolve objetos `Result` (com .audio) ou tuplas (graphemes, phonemes, audio)."""
    audio = getattr(result, "audio", None)
    if audio is None and isinstance(result, tuple) and len(result) >= 3:
        audio = result[2]
    return audio


class KokoroTTS:
    name = "kokoro"

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        speed: float = 1.0,
        sentence_pause_ms: int = DEFAULT_SENTENCE_PAUSE_MS,
        device: str | None = None,
        pipeline_factory: PipelineFactory | None = None,
    ) -> None:
        voice = voice or DEFAULT_VOICE
        if not voice.startswith(("pf_", "pm_")):
            raise ValueError(
                f"Voz do Kokoro {voice!r} não é de português do Brasil. Use uma destas: {', '.join(PT_BR_VOICES)}"
            )
        if not 0.5 <= speed <= 2.0:
            raise ValueError(f"tts speed {speed} fora do intervalo recomendado para o Kokoro (0.5–2.0)")
        self.voice = voice
        self.lang_code = voice[0]  # 'p' = pt-BR
        self.speed = speed
        self.sentence_pause_ms = sentence_pause_ms
        self.device = device
        self._factory = pipeline_factory
        self._pipeline: Any | None = None

    @classmethod
    def from_config(cls, tts_cfg: dict[str, Any]) -> KokoroTTS:
        return cls(
            voice=tts_cfg.get("voice") or DEFAULT_VOICE,
            speed=float(tts_cfg.get("speed", 1.0)),
            sentence_pause_ms=int(tts_cfg.get("sentence_pause_ms", DEFAULT_SENTENCE_PAUSE_MS)),
            device=tts_cfg.get("device") or None,
        )

    @property
    def cache_key(self) -> str:
        return f"kokoro-82m|{self.voice}|speed={self.speed}|pause={self.sentence_pause_ms}"

    @property
    def pipeline(self) -> Any:
        if self._pipeline is None:
            if self._factory is not None:
                self._pipeline = self._factory(self.lang_code)
            else:
                self._pipeline = _default_pipeline(self.lang_code, self.device)
        return self._pipeline

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        text = text.strip()
        if not text:
            raise ValueError(f"Texto vazio para sintetizar ({out_path.name})")
        pipeline = self.pipeline  # erros de instalação/download já vêm com mensagem acionável
        try:
            results = pipeline(text, voice=self.voice, speed=self.speed, split_pattern=SENTENCE_SPLIT)
            chunks = [a for a in (_audio_of(r) for r in results) if a is not None]
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"Falha no TTS do Kokoro (voz {self.voice}): {e}") from e
        pcm = _to_pcm16(chunks, int(SAMPLE_RATE * self.sentence_pause_ms / 1000))
        if not pcm:
            raise RuntimeError(
                f"O Kokoro não gerou áudio para {out_path.name} (voz {self.voice}). "
                "Confira se o texto tem palavras pronunciáveis."
            )
        duration = write_wav(out_path, pcm, SAMPLE_RATE)
        return AudioResult(out_path, duration, len(text), 0.0)
