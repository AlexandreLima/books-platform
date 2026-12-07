"""Etapa shorts: timelines verticais reaproveitando o áudio do vídeo principal."""

from __future__ import annotations

import json

import pytest

from lem.io import load_script
from lem.models import Timeline
from lem.stages import align, shorts
from lem.stages.shorts import hook_text

SLUG = "a-arte-da-guerra"
CFG = {
    "whisper": {"aligner": "proportional"},
    "video": {"fps": 30, "short": {"width": 1080, "height": 1920, "max_duration_s": 59}},
    "music": {"library": "assets/music-que-nao-existe", "ducking_db": -20},
}


class FakeRun:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append(cmd)
        return type("R", (), {"returncode": 0})()


@pytest.fixture
def aligned_project(narrated_project):
    align.run(SLUG, cfg=CFG)
    return narrated_project


@pytest.fixture
def renderer_dir(tmp_path):
    d = tmp_path / "renderer"
    (d / "node_modules").mkdir(parents=True)
    return d


def test_short_timeline_is_vertical_hook_scenes_cta(aligned_project):
    script = load_script(SLUG)
    spec = script.shorts[0]
    tl = shorts.build(SLUG, script, spec, CFG)
    assert (tl.format, tl.width, tl.height) == ("short", 1080, 1920)
    assert [s.type for s in tl.scenes][0] == "hook" and tl.scenes[-1].type == "cta"
    assert tl.scenes[0].audio_src.endswith(f"short-{spec.id}-hook.wav")
    assert tl.scenes[-1].audio_src.endswith(f"short-{spec.id}-cta.wav")
    assert len(tl.scenes) == len(spec.scene_ids) + 2
    assert len({s.id for s in tl.scenes}) == len(tl.scenes)
    # frames recalculados: contíguos a partir de 0 e palavras dentro de cada cena
    assert tl.scenes[0].start_frame == 0
    for a, b in zip(tl.scenes, tl.scenes[1:], strict=False):
        assert b.start_frame == a.start_frame + a.duration_frames
    for s in tl.scenes:
        assert all(s.start_frame <= w.start_frame < w.end_frame <= s.start_frame + s.duration_frames for w in s.words)
    assert tl.duration_frames == sum(s.duration_frames for s in tl.scenes)


def test_quiz_short_keeps_interaction_pause(aligned_project):
    script = load_script(SLUG)
    spec = next(s for s in script.shorts if script.scene(s.scene_ids[0]).type == "quiz")
    tl = shorts.build(SLUG, script, spec, CFG)
    quiz = next(s for s in tl.scenes if s.type == "quiz")
    assert quiz.audio_src.endswith(".quiz.wav")


def test_short_over_limit_is_refused(aligned_project):
    script = load_script(SLUG)
    with pytest.raises(ValueError, match="máximo 2 s"):
        shorts.build(SLUG, script, script.shorts[0], {**CFG, "video": {"fps": 30, "short": {"max_duration_s": 2}}})


def test_hook_text_fallbacks():
    script = load_script(SLUG)
    spec = script.shorts[1]
    assert hook_text(spec.model_copy(update={"hook_text": "Faça isso antes"}), script) == "Faça isso antes"
    long = spec.model_copy(update={"hook_narration": "Você sabe qual é a maior vitória possível de todas? Diga."})
    assert hook_text(long, script) == script.book.title
    short = spec.model_copy(update={"hook_narration": "Pare de brigar. Vou explicar."})
    assert hook_text(short, script) == "Pare de brigar."


def test_run_writes_timelines_and_renders_each_short(aligned_project, renderer_dir):
    runner = FakeRun()
    report = shorts.run(SLUG, cfg=CFG, renderer_dir=renderer_dir, runner=runner)
    script = load_script(SLUG)
    assert [p.name for p in report.timelines] == [f"{s.id}.json" for s in script.shorts]
    for path in report.timelines:
        Timeline.model_validate(json.loads(path.read_text(encoding="utf-8")))
    assert [c[4] for c in runner.calls if c[2] == "render"] == ["Short"] * len(script.shorts)
    assert report.videos[0] == aligned_project / "out" / f"short-{script.shorts[0].id}.mp4"
    assert (renderer_dir / "public" / "projects" / SLUG / "audio" / f"short-{script.shorts[0].id}-hook.wav").exists()


def test_run_only_and_unknown_id(aligned_project):
    report = shorts.run(SLUG, cfg=CFG, only="short2", render=False)
    assert list(report.durations_s) == ["short2"] and not report.videos
    with pytest.raises(ValueError, match="Nenhum Short"):
        shorts.run(SLUG, cfg=CFG, only="nao-existe", render=False)


def test_shorts_refuse_unapproved(aligned_project):
    path = aligned_project / "script.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["status"] = "draft"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(PermissionError):
        shorts.run(SLUG, cfg=CFG, render=False)


def test_short_title_band_drops_subtitle():
    from lem.stages.metadata import short_title

    assert short_title("Hábitos Atômicos: um método fácil e comprovado") == "Hábitos Atômicos"


def test_cover_text_fallbacks():
    from lem.stages.shorts import cover_text

    script = load_script(SLUG)
    spec = script.shorts[0]
    assert cover_text(spec.model_copy(update={"cover_text": "Pare de confiar nele"}), script) == "Pare de confiar nele"
    short_hook = spec.model_copy(update={"cover_text": "", "hook_text": "Vença sem lutar"})
    assert cover_text(short_hook, script) == "Vença sem lutar"
    long_hook = spec.model_copy(update={"cover_text": "", "hook_text": "A maior vitória é não lutar nunca"})
    assert cover_text(long_hook, script) == "A Arte da Guerra"


def test_cover_text_over_five_words_is_refused():
    from lem.models import ShortSpec

    script = load_script(SLUG)
    with pytest.raises(ValueError, match="cover_text"):
        ShortSpec.model_validate({**script.shorts[0].model_dump(), "cover_text": "um dois três quatro cinco seis"})


def test_short_cover_spans_the_hook_and_can_be_turned_off(aligned_project):
    script = load_script(SLUG)
    tl = shorts.build(SLUG, script, script.shorts[0], CFG, character_src="projects/x/character.png")
    assert tl.short_cover is not None
    assert tl.short_cover.duration_frames == tl.scenes[0].duration_frames
    assert tl.short_cover.character_src == "projects/x/character.png"
    assert "Sun Tzu" in tl.short_cover.book
    off = {**CFG, "video": {**CFG["video"], "short": {**CFG["video"]["short"], "cover": False}}}
    assert shorts.build(SLUG, script, script.shorts[0], off).short_cover is None


def test_run_renders_cover_still_for_each_short(aligned_project, renderer_dir):
    runner = FakeRun()
    report = shorts.run(SLUG, cfg=CFG, renderer_dir=renderer_dir, runner=runner)
    script = load_script(SLUG)
    stills = [c for c in runner.calls if c[2] == "still"]
    assert len(stills) == len(script.shorts)
    assert all("--frame=0" in c and "--image-format=jpeg" in c for c in stills)
    assert report.covers[0] == aligned_project / "out" / f"short-{script.shorts[0].id}-cover.jpg"


def test_cover_accent_skips_white_and_dark_colors():
    from lem.stages.shorts import cover_accent

    assert cover_accent({"primary": "#BCA329", "accent": "#FFFFFF"}) == "#BCA329"
    assert cover_accent({"primary": "#000000", "accent": "#FFFFFF"}) == "#FFC83D"


def test_duration_outside_target_warns_but_inside_does_not():
    assert shorts.duration_warning("s1", 38, CFG) is None
    long = shorts.duration_warning("s1", 55, CFG)
    assert long and "30–45 s" in long and "tire uma cena" in long
    short = shorts.duration_warning("s1", 20, {"video": {"short": {"target_s": [25, 40]}}})
    assert short and "25–40 s" in short and "inclua mais uma cena" in short
