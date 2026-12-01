"""Provider Azure, sem rede (sintetizador do SDK substituído por um falso)."""

from __future__ import annotations

import math
import struct
import xml.etree.ElementTree as ET
from enum import Enum

import pytest

from lem.audio import wav_duration
from lem.providers.tts import get_tts
from lem.providers.tts.azure_tts import SAMPLE_RATE, AzureTTS, build_ssml


class Reason(Enum):
    SynthesizingAudioCompleted = 1
    Canceled = 2


def pcm(seconds: float) -> bytes:
    n = int(seconds * SAMPLE_RATE)
    return b"".join(struct.pack("<h", int(8000 * math.sin(i / 10))) for i in range(n))


class FakeSynth:
    def __init__(self, reason=Reason.SynthesizingAudioCompleted, error="") -> None:
        self.ssml: list[str] = []
        self.reason, self.error = reason, error

    def speak_ssml_async(self, ssml: str):
        self.ssml.append(ssml)
        details = type("D", (), {"error_details": self.error, "reason": "Error"})()
        result = type("R", (), {"reason": self.reason, "audio_data": pcm(0.4), "cancellation_details": details})()
        return type("F", (), {"get": lambda _self: result})()


def test_ssml_is_valid_and_escaped():
    ssml = build_ssml("Lucro & perdas <agora>.", "pt-BR-FranciscaNeural", speed=1.1, sentence_pause_ms=300)
    root = ET.fromstring(ssml)
    ns = {"s": "http://www.w3.org/2001/10/synthesis"}
    assert root.attrib["{http://www.w3.org/XML/1998/namespace}lang"] == "pt-BR"
    assert root.find("s:voice", ns).attrib["name"] == "pt-BR-FranciscaNeural"
    prosody = root.find("s:voice/s:prosody", ns)
    assert prosody.attrib["rate"] == "+10%"
    assert prosody.text == "Lucro & perdas <agora>."
    assert 'value="300ms"' in ssml


def test_sentence_pause_is_added_to_natural_pause():
    # "-exact" SUBSTITUI a pausa natural (frases coladas); o tipo sem sufixo SOMA o silêncio a ela.
    ssml = build_ssml("Uma frase. Outra frase.", "pt-BR-AntonioNeural")
    assert 'type="Sentenceboundary"' in ssml and "exact" not in ssml


def test_low_cost_preset_slows_down_narration(monkeypatch):
    from lem.config import load_config

    monkeypatch.setenv("LEM_MODE", "low_cost")
    load_config.cache_clear()
    try:
        tts = get_tts(load_config())
    finally:
        load_config.cache_clear()
    assert tts.speed < 1.0 and tts.sentence_pause_ms >= 300
    assert 'rate="-6%"' in build_ssml("Oi.", tts.voice, tts.speed, tts.sentence_pause_ms)


def test_ssml_without_pause_and_slower_speed():
    ssml = build_ssml("Oi.", "pt-BR-AntonioNeural", speed=0.9, sentence_pause_ms=0)
    assert "mstts:silence" not in ssml and 'rate="-10%"' in ssml


def test_azure_synthesizes_wav(tmp_path):
    synth = FakeSynth()
    tts = AzureTTS(synthesizer_factory=lambda: synth)
    result = tts.synthesize("Olá, mundo.", tmp_path / "s01.wav")
    assert "pt-BR-AntonioNeural" in synth.ssml[0]
    assert result.duration_s == pytest.approx(0.4, abs=0.01)
    assert wav_duration(result.path) == pytest.approx(0.4, abs=0.01)
    assert result.usd == pytest.approx(len("Olá, mundo.") / 1_000_000 * 16)


def test_azure_canceled_has_actionable_error(tmp_path):
    synth = FakeSynth(reason=Reason.Canceled, error="Authentication error (401)")
    with pytest.raises(RuntimeError, match="Falha no TTS do Azure.*401"):
        AzureTTS(synthesizer_factory=lambda: synth).synthesize("Oi.", tmp_path / "x.wav")


def test_azure_missing_key(monkeypatch, tmp_path):
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)
    with pytest.raises(RuntimeError, match="AZURE_SPEECH_KEY"):
        AzureTTS().synthesize("Oi.", tmp_path / "x.wav")


def test_azure_cache_key_changes_with_voice():
    assert AzureTTS(voice="pt-BR-AntonioNeural").cache_key != AzureTTS(voice="pt-BR-FranciscaNeural").cache_key


def test_get_tts_builds_azure_from_config():
    tts = get_tts({"tts": {"provider": "azure", "voice": "pt-BR-FranciscaNeural"}, "tts_common": {"speed": 1.05}})
    assert isinstance(tts, AzureTTS)
    assert (tts.voice, tts.speed) == ("pt-BR-FranciscaNeural", 1.05)


def test_real_sdk_builds_synthesizer_offline():
    """Com o SDK instalado, a construção do sintetizador não faz chamada de rede."""
    pytest.importorskip("azure.cognitiveservices.speech")
    from lem.providers.tts.azure_tts import _default_synthesizer

    assert hasattr(_default_synthesizer("chave-falsa", "brazilsouth"), "speak_ssml_async")
