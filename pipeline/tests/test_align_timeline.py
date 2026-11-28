"""Etapas align, timeline e render (o Remotion é substituído por um runner falso)."""

from __future__ import annotations

import json
import wave

import pytest

from lem.audio import wav_duration
from lem.models import Timeline
from lem.stages import align, render, timeline
from lem.stages.align import ProportionalAligner, Word, match_to_script, normalize, spread, tokenize

SLUG = "a-arte-da-guerra"
CFG = {
    "whisper": {"aligner": "proportional"},
    "video": {"fps": 30, "main": {"width": 1920, "height": 1080, "min_duration_s": 180, "max_duration_s": 300}},
    "music": {"library": "assets/music-que-nao-existe", "ducking_db": -20},
}


# --------------------------------------------------------------------------- align


def test_normalize_ignores_case_accents_and_punctuation():
    assert normalize("Ação,") == "acao"
    assert normalize("BRIGA?") == "briga"


def test_spread_is_monotonic_and_respects_bounds():
    words = spread(tokenize("Olá, mundo. Tudo bem?"), 1.0, 3.0)
    assert [w.text for w in words] == ["Olá,", "mundo.", "Tudo", "bem?"]
    assert words[0].start == pytest.approx(1.0)
    assert all(a.end <= b.start + 1e-9 for a, b in zip(words, words[1:], strict=False))
    assert words[-1].end <= 3.0 + 1e-9


def test_match_to_script_keeps_script_spelling_and_interpolates_misses():
    tokens = tokenize("Sun Tzu dizia: conheça a si mesmo.")
    recognized = [
        Word("sun", 0.0, 0.3),
        Word("tsu", 0.3, 0.6),
        Word("dizia", 0.7, 1.0),
        Word("conheça", 1.1, 1.5),
        Word("a", 1.5, 1.6),
        Word("si", 1.6, 1.8),
        Word("mesmo", 1.8, 2.2),
    ]
    words = match_to_script(tokens, recognized, 0.0, 2.3)
    assert [w.text for w in words] == tokens  # grafia do roteiro, não da transcrição
    assert words[2].start == pytest.approx(0.7)
    assert 0.3 <= words[1].start <= 0.7  # "Tzu" não casou com "tsu": interpolado entre os vizinhos


def test_proportional_aligner_finds_speech_bounds(narrated_project):
    wav = narrated_project / "audio" / "s01.wav"
    words = ProportionalAligner().align(wav, "Uma frase de teste.")
    assert words[0].start == pytest.approx(0.2, abs=0.03)
    assert words[-1].end == pytest.approx(wav_duration(wav) - 0.2, abs=0.03)


def test_align_stage_writes_words_and_caches(narrated_project):
    report = align.run(SLUG, cfg=CFG)
    assert report.aligner == "proportional"
    assert "s01" in report.aligned and not report.cached
    data = json.loads((narrated_project / "words" / "s01.json").read_text(encoding="utf-8"))
    assert data["words"][0]["text"] == "E"

    again = align.run(SLUG, cfg=CFG)
    assert not again.aligned and set(again.cached) == set(report.aligned)


def test_align_requires_tts(narrated_project):
    (narrated_project / "audio" / "manifest.json").unlink()
    with pytest.raises(FileNotFoundError, match="lem tts"):
        align.run(SLUG, cfg=CFG)


def test_align_refuses_unapproved(narrated_project):
    path = narrated_project / "script.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["status"] = "draft"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(PermissionError):
        align.run(SLUG, cfg=CFG)


# --------------------------------------------------------------------------- timeline


@pytest.fixture
def aligned_project(narrated_project):
    align.run(SLUG, cfg=CFG)
    return narrated_project


def test_timeline_frames_are_contiguous_and_words_inside_scenes(aligned_project):
    report = timeline.run(SLUG, cfg=CFG)
    tl = Timeline.model_validate_json(report.path.read_text(encoding="utf-8"))
    assert tl.scenes[0].start_frame == 0
    for a, b in zip(tl.scenes, tl.scenes[1:], strict=False):
        assert b.start_frame == a.start_frame + a.duration_frames
    assert tl.duration_frames == sum(s.duration_frames for s in tl.scenes)
    for s in tl.scenes:
        assert s.words, s.id
        assert all(s.start_frame <= w.start_frame < w.end_frame <= s.start_frame + s.duration_frames for w in s.words)
    assert tl.theme.id == "midnight-focus"
    assert tl.music_src is None


def test_timeline_scene_duration_is_audio_plus_padding(aligned_project):
    tl = timeline.build(SLUG, json_script(aligned_project), CFG)
    s02 = next(s for s in tl.scenes if s.id == "s02")
    audio = wav_duration(aligned_project / "audio" / "s02.wav")
    assert s02.duration_frames == pytest.approx((audio + timeline.SCENE_PADDING_S) * 30, abs=1)
    assert s02.audio_src == f"projects/{SLUG}/audio/s02.wav"


def test_quiz_gets_five_second_pause_before_reveal(aligned_project):
    tl = timeline.build(SLUG, json_script(aligned_project), CFG)
    quiz = next(s for s in tl.scenes if s.type == "quiz")
    assert quiz.audio_src.endswith(".quiz.wav")
    gaps = [b.start_frame - a.end_frame for a, b in zip(quiz.words, quiz.words[1:], strict=False)]
    assert max(gaps) >= 5 * 30
    padded = aligned_project / "audio" / f"{quiz.id}.quiz.wav"
    original = aligned_project / "audio" / f"{quiz.id}.wav"
    assert wav_duration(padded) == pytest.approx(wav_duration(original) + 5, abs=0.01)
    with wave.open(str(padded)) as w:
        assert w.getframerate() == 16000


def test_chapters_start_at_zero_and_txt_is_written(aligned_project):
    report = timeline.run(SLUG, cfg=CFG)
    tl = Timeline.model_validate_json(report.path.read_text(encoding="utf-8"))
    assert tl.chapters[0] == (0, "Introdução")
    txt = (aligned_project / "out" / "chapters.txt").read_text(encoding="utf-8")
    assert txt.startswith("00:00 Introdução\n")


def test_short_video_triggers_duration_warning(aligned_project):
    report = timeline.run(SLUG, cfg=CFG)
    assert report.duration_s < 180
    assert "abaixo do mínimo" in report.warning


def test_layout_variant_is_deterministic(aligned_project):
    a = timeline.build(SLUG, json_script(aligned_project), CFG)
    b = timeline.build(SLUG, json_script(aligned_project), CFG)
    assert [s.layout_variant for s in a.scenes] == [s.layout_variant for s in b.scenes]


def test_music_is_picked_from_library(aligned_project, tmp_path, monkeypatch):
    lib = tmp_path / "musicas"
    lib.mkdir()
    (lib / "faixa.mp3").write_bytes(b"fake")
    monkeypatch.setattr(timeline, "ROOT", tmp_path)
    tl = timeline.build(SLUG, json_script(aligned_project), {**CFG, "music": {"library": "musicas"}})
    assert tl.music_src == f"projects/{SLUG}/music/faixa.mp3"


def json_script(project):
    from lem.models import Script

    return Script.model_validate_json((project / "script.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- render


class FakeRun:
    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.calls: list[tuple[list[str], object]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append((cmd, cwd))
        return type("R", (), {"returncode": self.code})()


@pytest.fixture
def renderer_dir(tmp_path, monkeypatch):
    d = tmp_path / "renderer"
    (d / "node_modules").mkdir(parents=True)
    return d


def test_render_copies_audio_and_calls_remotion(aligned_project, renderer_dir, monkeypatch):
    proj = aligned_project
    timeline.run(SLUG, cfg=CFG)
    monkeypatch.setenv("LEM_BROWSER_EXECUTABLE", "/opt/chromium")
    runner = FakeRun()

    out = render.run(SLUG, renderer_dir=renderer_dir, runner=runner)

    assert out == proj / "out" / "video.mp4"
    cmd, cwd = runner.calls[0]
    assert cmd[:6] == ["npx", "remotion", "render", "src/index.ts", "MainVideo", str(out.resolve())]
    assert f"--props={(proj / 'timeline.json').resolve()}" in cmd
    assert "--browser-executable=/opt/chromium" in cmd
    assert cwd == renderer_dir
    assert (renderer_dir / "public" / "projects" / SLUG / "audio" / "s01.wav").exists()


def test_render_explains_missing_timeline(narrated_project, renderer_dir):
    with pytest.raises(FileNotFoundError, match="lem timeline"):
        render.run(SLUG, renderer_dir=renderer_dir, runner=FakeRun())


def test_render_reports_remotion_failure(aligned_project, renderer_dir):
    timeline.run(SLUG, cfg=CFG)
    with pytest.raises(RuntimeError, match="Remotion falhou"):
        render.run(SLUG, renderer_dir=renderer_dir, runner=FakeRun(code=1))
