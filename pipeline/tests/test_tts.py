"""Etapa tts + provider OpenAI, sem rede (cliente da OpenAI substituído por um falso)."""

from __future__ import annotations

import json
import math
import shutil
import struct
import wave
from pathlib import Path

import pytest

from lem import config
from lem.audio import normalize_loudness, wav_duration, write_wav
from lem.models import Script
from lem.providers.tts import AudioResult, get_tts
from lem.providers.tts.openai_tts import (
    DEFAULT_INSTRUCTIONS,
    MAX_INPUT_CHARS,
    SAMPLE_RATE,
    OpenAITTS,
    estimate_usd,
    split_text,
)
from lem.stages import tts as tts_stage

EXAMPLE_DIR = Path(__file__).resolve().parent / "fixtures" / "projects" / "a-arte-da-guerra"


def tone(seconds: float, rate: int = SAMPLE_RATE, amp: float = 0.3) -> bytes:
    n = int(seconds * rate)
    return b"".join(struct.pack("<h", int(amp * 32767 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(n))


# --------------------------------------------------------------------------- provider OpenAI


class FakeSpeech:
    def __init__(self, seconds: float = 0.5) -> None:
        self.calls: list[dict] = []
        self.seconds = seconds

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return type("Resp", (), {"content": tone(self.seconds)})()


class FakeClient:
    def __init__(self, seconds: float = 0.5) -> None:
        self.audio = type("Audio", (), {})()
        self.audio.speech = FakeSpeech(seconds)


def test_openai_gpt4o_mini_tts_sends_instructions_and_writes_wav(tmp_path):
    client = FakeClient(seconds=0.5)
    tts = OpenAITTS(voice="onyx", client=client)
    result = tts.synthesize("Olá, mundo.", tmp_path / "s01.wav")

    call = client.audio.speech.calls[0]
    assert call["model"] == "gpt-4o-mini-tts"
    assert call["voice"] == "onyx"
    assert call["input"] == "Olá, mundo."
    assert call["response_format"] == "pcm"
    assert call["instructions"] == DEFAULT_INSTRUCTIONS
    assert "speed" not in call
    assert result.duration_s == pytest.approx(0.5, abs=0.01)
    assert wav_duration(result.path) == pytest.approx(0.5, abs=0.01)
    with wave.open(str(result.path)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, SAMPLE_RATE)


def test_openai_legacy_model_uses_speed_not_instructions(tmp_path):
    client = FakeClient()
    OpenAITTS(model="tts-1", speed=1.1, client=client).synthesize("Teste.", tmp_path / "a.wav")
    call = client.audio.speech.calls[0]
    assert call["speed"] == 1.1
    assert "instructions" not in call


def test_openai_long_text_is_split_and_concatenated(tmp_path):
    client = FakeClient(seconds=0.2)
    sentence = "Esta é uma frase de teste para o limite da API. "
    text = sentence * (MAX_INPUT_CHARS // len(sentence) * 2)
    result = OpenAITTS(client=client).synthesize(text, tmp_path / "long.wav")
    calls = client.audio.speech.calls
    assert len(calls) >= 2
    assert all(len(c["input"]) <= MAX_INPUT_CHARS for c in calls)
    assert result.duration_s == pytest.approx(0.2 * len(calls), abs=0.01)


def test_split_text_keeps_everything():
    text = ("Frase curta. " * 50) + ("palavra " * 30)
    chunks = split_text(text, limit=100)
    assert all(len(c) <= 100 for c in chunks)
    assert " ".join(chunks).split() == text.split()


def test_openai_missing_key_has_actionable_error(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAITTS().synthesize("Oi.", tmp_path / "x.wav")


def test_openai_api_error_is_wrapped(tmp_path):
    class Boom(FakeSpeech):
        def create(self, **kwargs):
            raise ValueError("model_not_found")

    client = FakeClient()
    client.audio.speech = Boom()
    with pytest.raises(RuntimeError, match="Falha no TTS da OpenAI.*model_not_found"):
        OpenAITTS(client=client).synthesize("Oi.", tmp_path / "x.wav")


def test_cost_estimates():
    assert estimate_usd("gpt-4o-mini-tts", 3000, 270) == pytest.approx(0.0675)
    assert estimate_usd("tts-1", 1_000_000, 0) == pytest.approx(15.0)


def test_get_tts_reads_config():
    cfg = {
        "tts": {"provider": "openai", "voice": "marin", "model": "gpt-4o-mini-tts", "instructions": "Fale devagar."},
        "tts_common": {"speed": 1.0},
    }
    tts = get_tts(cfg)
    assert isinstance(tts, OpenAITTS)
    assert (tts.voice, tts.instructions) == ("marin", "Fale devagar.")


def test_get_tts_rejects_unknown_provider():
    with pytest.raises(ValueError, match="desconhecido"):
        get_tts({"tts": {"provider": "edge-tts"}})


# --------------------------------------------------------------------------- áudio


def test_normalize_loudness_reaches_target(tmp_path):
    import numpy as np
    import pyloudnorm as pyln

    path = tmp_path / "t.wav"
    write_wav(path, tone(2.0, amp=0.05), SAMPLE_RATE)
    normalize_loudness(path, -16.0)
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32768.0
    assert pyln.Meter(SAMPLE_RATE).integrated_loudness(data) == pytest.approx(-16.0, abs=0.5)


def test_normalize_loudness_limits_peaks_without_hard_clipping(tmp_path, recwarn):
    import numpy as np

    # Fala baixinha com um pico isolado: chegar a -16 LUFS empurraria o pico muito acima de 0 dBFS.
    pcm = np.frombuffer(tone(2.0, amp=0.02), dtype="<i2").copy()
    pcm[SAMPLE_RATE // 2] = 30000
    path = tmp_path / "pico.wav"
    write_wav(path, pcm.tobytes(), SAMPLE_RATE)
    normalize_loudness(path, -16.0)
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32768.0
    assert np.abs(data).max() <= 10 ** (-1 / 20) + 1e-3  # teto de -1 dBFS
    assert not any("clipped" in str(w.message) for w in recwarn)


# --------------------------------------------------------------------------- etapa


def test_apply_pronunciation_whole_words_only():
    table = {"Sun Tzu": "Sun Tzú", "Covey": "Côvei"}
    assert tts_stage.apply_pronunciation("Sun Tzu e Coveyzinho, Covey.", table) == "Sun Tzú e Coveyzinho, Côvei."


class FakeTTS:
    name = "fake"
    cache_key = "voz-x"

    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(self, text: str, out_path: Path) -> AudioResult:
        self.texts.append(text)
        duration = write_wav(out_path, tone(0.3), SAMPLE_RATE)
        return AudioResult(out_path, duration, len(text), usd=0.001)


@pytest.fixture
def approved_project(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    proj = tmp_path / "a-arte-da-guerra"
    shutil.copytree(EXAMPLE_DIR, proj)
    data = json.loads((proj / "script.json").read_text(encoding="utf-8"))
    data["status"] = "approved"
    (proj / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return proj


CFG = {"tts": {"provider": "fake"}, "tts_common": {"target_lufs": -16}}


def test_stage_synthesizes_every_scene_and_short(approved_project):
    script = Script.model_validate_json((approved_project / "script.json").read_text(encoding="utf-8"))
    fake = FakeTTS()
    report = tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=fake)

    expected = [s.id for s in script.scenes] + [
        f"short-{sh.id}-{part}" for sh in script.shorts for part in ("hook", "cta")
    ]
    assert report.synthesized == expected
    for name in expected:
        assert (approved_project / "audio" / f"{name}.wav").exists()
    assert any("Sun Tzú" in t for t in fake.texts)  # pronunciation.yaml aplicado
    assert not any("Sun Tzu " in t for t in fake.texts)

    manifest = json.loads((approved_project / "audio" / "manifest.json").read_text(encoding="utf-8"))
    assert set(manifest) == set(expected)
    cost = json.loads((approved_project / "cost.json").read_text(encoding="utf-8"))
    assert cost["entries"][0]["stage"] == "tts"
    assert cost["entries"][0]["files"] == len(expected)


def test_stage_is_idempotent_and_only_redoes_changed_scenes(approved_project):
    tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=FakeTTS())

    again = FakeTTS()
    report = tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=again)
    assert again.texts == [] and report.synthesized == []

    data = json.loads((approved_project / "script.json").read_text(encoding="utf-8"))
    data["scenes"][1]["narration"] += " Mais uma frase."
    (approved_project / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    changed = FakeTTS()
    report = tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=changed)
    assert report.synthesized == [data["scenes"][1]["id"]]

    cost = json.loads((approved_project / "cost.json").read_text(encoding="utf-8"))
    assert len(cost["entries"]) == 2  # execução 100% em cache não registra custo


def test_stage_voice_change_invalidates_cache(approved_project):
    tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=FakeTTS())
    other = FakeTTS()
    other.cache_key = "voz-y"
    report = tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=other)
    assert report.cached == []


def test_stage_refuses_unapproved_script(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    shutil.copytree(EXAMPLE_DIR, tmp_path / "a-arte-da-guerra")
    with pytest.raises(PermissionError):
        tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=FakeTTS())


def test_openai_with_real_sdk_and_mocked_http(tmp_path):
    """Confere o formato real da requisição usando o SDK `openai` com transporte HTTP falso."""
    openai = pytest.importorskip("openai")
    httpx = pytest.importorskip("httpx2")
    seen: dict = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, content=tone(0.25), headers={"content-type": "audio/pcm"})

    client = openai.OpenAI(
        api_key="sk-test", http_client=openai.DefaultHttpxClient(transport=httpx.MockTransport(handler))
    )
    result = OpenAITTS(voice="marin", client=client).synthesize("Olá.", tmp_path / "x.wav")
    assert seen["url"].endswith("/v1/audio/speech")
    assert seen["body"]["voice"] == "marin" and seen["body"]["response_format"] == "pcm"
    assert result.duration_s == pytest.approx(0.25, abs=0.01)
