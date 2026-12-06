"""Tom da narração por tipo de cena (item 8): mapeamento, SSML do Azure e cache da etapa tts."""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from lem import config, tones
from lem.audio import write_wav
from lem.models import Scene, SceneType
from lem.providers.tts import AudioResult
from lem.providers.tts.azure_tts import build_ssml
from lem.stages import tts as tts_stage

EXAMPLE_DIR = Path(__file__).resolve().parent / "fixtures" / "projects" / "a-arte-da-guerra"
ON = {"tts_tones": {"enabled": True}}


def scene(kind: SceneType, narration: str = "Uma frase.") -> Scene:
    extra = {"quiz": None}
    if kind == SceneType.QUIZ:
        extra = {"quiz": {"question": "Qual?", "options": ["a", "b", "c"], "correct_index": 0, "reveal_narration": "x"}}
    if kind == SceneType.SELF_CHECK:
        extra = {"checklist": ["um"]}
    return Scene(id="x", type=kind, narration=narration, **extra)


def test_tone_by_scene_type_and_critique():
    assert tones.tone_name(scene(SceneType.STORY)) == "story"
    assert tones.tone_name(scene(SceneType.HOOK)) == "hook"
    assert tones.tone_name(scene(SceneType.CHALLENGE)) == "lively"
    assert tones.tone_name(scene(SceneType.IDEA)) is None
    assert tones.tone_name(scene(SceneType.CTA)) is None
    assert tones.tone_name(scene(SceneType.IDEA, "A crítica mais comum é que o livro exagera.")) == "serious"
    assert tones.tone_name(scene(SceneType.IDEA, "Na nossa leitura, falta prática.")) == "serious"


def test_resolve_is_off_by_default_and_validates_ranges():
    assert tones.resolve("story", {}) is None
    tone = tones.resolve("lively", ON)
    assert tone and tone.rate == 1.05 and tone.pitch_pct == 3
    assert tones.resolve(None, ON) is None
    with pytest.raises(ValueError, match="faixa segura"):
        tones.settings({"tts_tones": {"story": {"rate": 1.6}}})


def test_ssml_carries_pitch_only_when_set():
    plain = build_ssml("Oi.", "pt-BR-AntonioNeural", speed=0.94)
    assert "pitch" not in plain
    ns = {"s": "http://www.w3.org/2001/10/synthesis"}
    prosody = ET.fromstring(build_ssml("Oi.", "pt-BR-AntonioNeural", 0.94 * 0.95, pitch_pct=-4)).find(
        ".//s:prosody", ns
    )
    assert prosody is not None and prosody.get("pitch") == "-4%" and prosody.get("rate") == "-11%"


class ToneTTS:
    name = "fake"
    cache_key = "voz-x"
    supports_tone = True

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    def synthesize(self, text: str, out_path: Path, tone=None) -> AudioResult:
        self.calls.append((out_path.stem, tone.name if tone else None))
        duration = write_wav(out_path, b"\x00\x10" * 2400, 24_000)
        return AudioResult(out_path, duration, len(text))


@pytest.fixture
def approved(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    proj = tmp_path / "a-arte-da-guerra"
    shutil.copytree(EXAMPLE_DIR, proj)
    data = json.loads((proj / "script.json").read_text(encoding="utf-8"))
    data["status"] = "approved"
    (proj / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return proj


CFG = {"tts": {"provider": "fake"}, "tts_common": {"target_lufs": None}}


def test_stage_applies_tones_and_keeps_neutral_cache(approved):
    tts_stage.run("a-arte-da-guerra", cfg=CFG, provider=ToneTTS())  # tons desligados
    fake = ToneTTS()
    report = tts_stage.run("a-arte-da-guerra", cfg={**CFG, **ON}, provider=fake)
    redone = dict(fake.calls)
    assert redone["s01"] == "hook" and redone["s05"] == "lively" and redone["s09"] == "lively"
    assert all(
        name.startswith("short-") and name.endswith("-hook") for name in redone if name not in {"s01", "s05", "s09"}
    )
    assert "s03" in report.cached  # cena neutra: mesmo hash, reaproveita o áudio
    manifest = json.loads((approved / "audio" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["s05"]["tone"] == "lively" and "tone" not in manifest["s03"]


def test_providers_without_tone_ignore_it(approved):
    class Plain(ToneTTS):
        supports_tone = False

    fake = Plain()
    tts_stage.run("a-arte-da-guerra", cfg={**CFG, **ON}, provider=fake)
    assert all(t is None for _, t in fake.calls)


def test_tone_sample_writes_neutral_and_toned_pairs(approved, tmp_path):
    from lem.io import load_script

    fake = ToneTTS()
    files = tts_stage.tone_sample(load_script("a-arte-da-guerra"), tmp_path / "amostra", cfg=CFG, provider=fake)
    names = [f.name for f in files]
    assert "s01-neutro.wav" in names and "s01-hook.wav" in names and "s05-lively.wav" in names
    assert len(names) == 2 * len({t for _, t in fake.calls if t})
