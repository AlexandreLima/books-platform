"""TTS neural do Azure AI Speech via SDK oficial `azure-cognitiveservices-speech`.

- Vozes pt-BR nativas: pt-BR-AntonioNeural (M), pt-BR-FranciscaNeural (F), pt-BR-ThalitaMultilingualNeural (F)...
- Envia SSML (xml:lang pt-BR, velocidade via <prosody rate>, pausa entre frases via <mstts:silence>).
- A pausa entre frases é SOMADA à pausa natural da voz (`Sentenceboundary`). A versão anterior usava
  `Sentenceboundary-exact`, que SUBSTITUI a pausa natural: 250 ms "exatos" deixavam as frases coladas.
- Tom por tipo de cena (`lem.tones`, item 8 do estudo do algoritmo): multiplica a velocidade e ajusta a altura
  (`<prosody pitch>`) do trecho, sem trocar a voz.
- Pede PCM 24 kHz 16-bit mono e grava WAV localmente (mesmo formato do provider OpenAI).
- Credenciais: AZURE_SPEECH_KEY e AZURE_SPEECH_REGION no .env.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from ...audio import write_wav
from ...tones import Tone
from . import AudioResult

SAMPLE_RATE = 24_000
DEFAULT_VOICE = "pt-BR-AntonioNeural"
DEFAULT_REGION = "brazilsouth"
DEFAULT_SENTENCE_PAUSE_MS = 300  # extra, além da pausa natural entre frases
# Vozes neurais: ~US$ 16 por 1M de caracteres (há cota grátis mensal no tier F0). Confira a página oficial.
USD_PER_MCHARS = 16.0


def build_ssml(
    text: str,
    voice: str,
    speed: float = 1.0,
    sentence_pause_ms: int = DEFAULT_SENTENCE_PAUSE_MS,
    pitch_pct: int = 0,
) -> str:
    rate = f"{round((speed - 1) * 100):+d}%"
    pitch = f" pitch={quoteattr(f'{pitch_pct:+d}%')}" if pitch_pct else ""
    pause = f'<mstts:silence type="Sentenceboundary" value="{int(sentence_pause_ms)}ms"/>' if sentence_pause_ms else ""
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="pt-BR">'
        f"<voice name={quoteattr(voice)}>{pause}<prosody rate={quoteattr(rate)}{pitch}>{escape(text)}</prosody>"
        "</voice></speak>"
    )


def _default_synthesizer(key: str, region: str) -> Any:
    try:
        import azure.cognitiveservices.speech as speechsdk
    except ImportError as e:
        raise RuntimeError(
            "Pacote 'azure-cognitiveservices-speech' não instalado. Rode: cd pipeline && uv sync --extra low_cost"
        ) from e
    config = speechsdk.SpeechConfig(subscription=key, region=region)
    config.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Raw24Khz16BitMonoPcm)
    return speechsdk.SpeechSynthesizer(speech_config=config, audio_config=None)  # None: não toca no alto-falante


class AzureTTS:
    name = "azure"
    supports_tone = True

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        speed: float = 1.0,
        sentence_pause_ms: int = DEFAULT_SENTENCE_PAUSE_MS,
        synthesizer_factory: Callable[[], Any] | None = None,
    ) -> None:
        if not 0.5 <= speed <= 2.0:
            raise ValueError(f"tts speed {speed} fora do intervalo recomendado para o Azure (0.5–2.0)")
        self.voice = voice or DEFAULT_VOICE
        self.speed = speed
        self.sentence_pause_ms = sentence_pause_ms
        self._factory = synthesizer_factory
        self._synth: Any | None = None

    @classmethod
    def from_config(cls, tts_cfg: dict[str, Any]) -> AzureTTS:
        return cls(
            voice=tts_cfg.get("voice") or DEFAULT_VOICE,
            speed=float(tts_cfg.get("speed", 1.0)),
            sentence_pause_ms=int(tts_cfg.get("sentence_pause_ms", DEFAULT_SENTENCE_PAUSE_MS)),
        )

    @property
    def cache_key(self) -> str:
        return f"{self.voice}|speed={self.speed}|pause=+{self.sentence_pause_ms}"  # "+": pausa somada à natural

    @property
    def synthesizer(self) -> Any:
        if self._synth is None:
            if self._factory is not None:
                self._synth = self._factory()
            else:
                key = os.environ.get("AZURE_SPEECH_KEY")
                if not key:
                    raise RuntimeError(
                        "AZURE_SPEECH_KEY não definida. Crie um recurso 'Speech' no portal do Azure "
                        "(região brazilsouth) e coloque a chave e a região no .env (veja .env.example)."
                    )
                region = os.environ.get("AZURE_SPEECH_REGION") or DEFAULT_REGION
                self._synth = _default_synthesizer(key, region)
        return self._synth

    def synthesize(self, text: str, out_path: Path, tone: Tone | None = None) -> AudioResult:
        text = text.strip()
        if not text:
            raise ValueError(f"Texto vazio para sintetizar ({out_path.name})")
        speed = self.speed * tone.rate if tone else self.speed
        pitch = tone.pitch_pct if tone else 0
        result = self.synthesizer.speak_ssml_async(
            build_ssml(text, self.voice, speed, self.sentence_pause_ms, pitch)
        ).get()
        reason = getattr(result.reason, "name", str(result.reason))
        if reason != "SynthesizingAudioCompleted":
            details = result.cancellation_details
            msg = getattr(details, "error_details", "") or getattr(details, "reason", "") or reason
            raise RuntimeError(
                f"Falha no TTS do Azure (voz {self.voice}): {msg}. "
                "Confira AZURE_SPEECH_KEY, AZURE_SPEECH_REGION e o nome da voz."
            )
        duration = write_wav(out_path, bytes(result.audio_data), SAMPLE_RATE)
        return AudioResult(out_path, duration, len(text), len(text) / 1_000_000 * USD_PER_MCHARS)
