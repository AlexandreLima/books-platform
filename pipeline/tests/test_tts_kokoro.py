"""Provider Kokoro, sem rede e sem baixar modelo (KPipeline substituído por um falso)."""

from __future__ import annotations

import sys

import numpy as np
import pytest

from lem.audio import wav_duration
from lem.providers.tts import get_tts
from lem.providers.tts.kokoro_tts import SAMPLE_RATE, SENTENCE_SPLIT, KokoroTTS


class Result:
    def __init__(self, audio) -> None:
        self.graphemes, self.phonemes, self.audio = "", "", audio


class FakePipeline:
    """Imita KPipeline.__call__: um resultado por frase, cada um com `seconds` de áudio float32."""

    def __init__(self, seconds: float = 0.5, as_tuple: bool = False, boom: Exception | None = None) -> None:
        self.seconds, self.as_tuple, self.boom = seconds, as_tuple, boom
        self.calls: list[dict] = []

    def __call__(self, text, voice, speed, split_pattern):
        self.calls.append({"text": text, "voice": voice, "speed": speed, "split_pattern": split_pattern})
        if self.boom:
            raise self.boom
        import re

        for sentence in [s for s in re.split(split_pattern, text) if s.strip()]:
            audio = (0.3 * np.sin(np.arange(int(self.seconds * SAMPLE_RATE)) / 10)).astype(np.float32)
            yield (sentence, "", audio) if self.as_tuple else Result(audio)


def make(fake: FakePipeline, **kw) -> tuple[KokoroTTS, list[str]]:
    langs: list[str] = []

    def factory(lang: str) -> FakePipeline:
        langs.append(lang)
        return fake

    return KokoroTTS(pipeline_factory=factory, **kw), langs


def test_kokoro_synthesizes_wav_with_pauses(tmp_path):
    fake = FakePipeline(seconds=0.5)
    tts, langs = make(fake, sentence_pause_ms=200)
    result = tts.synthesize("Primeira frase. Segunda frase!", tmp_path / "s01.wav")

    assert langs == ["p"]  # pt-BR
    assert fake.calls[0]["voice"] == "pm_alex" and fake.calls[0]["speed"] == 1.0
    assert result.duration_s == pytest.approx(0.5 + 0.2 + 0.5, abs=0.01)
    assert wav_duration(result.path) == pytest.approx(result.duration_s, abs=0.01)
    assert result.usd == 0.0 and result.chars == len("Primeira frase. Segunda frase!")


def test_kokoro_accepts_tuple_results_and_reuses_pipeline(tmp_path):
    fake = FakePipeline(seconds=0.3, as_tuple=True)
    tts, langs = make(fake, voice="pf_dora", sentence_pause_ms=0)
    tts.synthesize("Uma frase.", tmp_path / "a.wav")
    result = tts.synthesize("Outra frase.", tmp_path / "b.wav")
    assert langs == ["p"]  # o modelo carrega uma vez só
    assert fake.calls[1]["voice"] == "pf_dora"
    assert result.duration_s == pytest.approx(0.3, abs=0.01)


def test_sentence_split_pattern():
    import re

    text = "Vença sem lutar. Conheça o inimigo? Sim!\nNova linha… fim"
    assert [s for s in re.split(SENTENCE_SPLIT, text) if s] == [
        "Vença sem lutar.",
        "Conheça o inimigo?",
        "Sim!",
        "Nova linha…",
        "fim",
    ]


def test_kokoro_rejects_non_ptbr_voice():
    with pytest.raises(ValueError, match="português do Brasil.*pm_alex"):
        KokoroTTS(voice="af_heart")


def test_kokoro_empty_text(tmp_path):
    tts, _ = make(FakePipeline())
    with pytest.raises(ValueError, match="Texto vazio"):
        tts.synthesize("   ", tmp_path / "x.wav")


def test_kokoro_no_audio_is_actionable(tmp_path):
    tts, _ = make(FakePipeline(seconds=0))
    with pytest.raises(RuntimeError, match="não gerou áudio"):
        tts.synthesize("...", tmp_path / "x.wav")


def test_kokoro_errors_are_wrapped(tmp_path):
    tts, _ = make(FakePipeline(boom=KeyError("voz")))
    with pytest.raises(RuntimeError, match="Falha no TTS do Kokoro"):
        tts.synthesize("Oi.", tmp_path / "x.wav")


def test_kokoro_not_installed(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "kokoro", None)  # força ImportError sem tocar na rede
    with pytest.raises(RuntimeError, match="uv sync --extra free"):
        KokoroTTS().synthesize("Oi.", tmp_path / "x.wav")


def test_kokoro_cache_key_changes_with_voice_and_speed():
    keys = {KokoroTTS().cache_key, KokoroTTS(voice="pf_dora").cache_key, KokoroTTS(speed=1.1).cache_key}
    assert len(keys) == 3


def test_get_tts_free_preset_builds_kokoro():
    tts = get_tts({"tts": {"provider": "kokoro", "voice": "pm_santa", "device": "cpu"}, "tts_common": {"speed": 0.95}})
    assert isinstance(tts, KokoroTTS)
    assert (tts.voice, tts.speed, tts.device) == ("pm_santa", 0.95, "cpu")
