"""Etapa thumbnails: props da composição Thumbnail e chamada ao `remotion still` (runner falso)."""

from __future__ import annotations

import json

import pytest

from lem.io import load_script
from lem.stages import thumbnails
from lem.stages.thumbnails import CHARACTER_FALLBACK_ACCENT, character_accent, emphasis_for, props_for, thumb_title

SLUG = "a-arte-da-guerra"


class FakeRun:
    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append(cmd)
        return type("R", (), {"returncode": self.code})()


@pytest.fixture
def renderer_dir(tmp_path):
    d = tmp_path / "renderer"
    (d / "node_modules").mkdir(parents=True)
    return d


def test_title_defaults_to_hook_text_and_respects_override():
    script = load_script(SLUG)
    assert thumb_title(script) == "Vencer sem lutar"
    assert thumb_title(script.model_copy(update={"thumbnail_text": "Pare de brigar"})) == "Pare de brigar"


def test_long_title_is_cut_at_word_boundary():
    script = load_script(SLUG)
    hook = script.scenes[0].model_copy(update={"on_screen_text": ""})
    long_book = script.book.model_copy(update={"title": "Um título de livro realmente muito comprido demais"})
    s = script.model_copy(update={"scenes": [hook, *script.scenes[1:]], "book": long_book})
    title = thumb_title(s)
    assert len(title) <= 40 and long_book.title.startswith(title) and not title.endswith(" ")


def test_emphasis_uses_hook_word_or_last_word():
    script = load_script(SLUG)
    assert emphasis_for("Vencer sem lutar", script) == "lutar"
    assert emphasis_for("Conheça o inimigo", script) == "inimigo"


def test_run_renders_three_variants_with_theme(narrated_project, renderer_dir):
    runner = FakeRun()
    report = thumbnails.run(SLUG, cfg={}, renderer_dir=renderer_dir, runner=runner)
    out = narrated_project / "out"
    assert report.images == [out / f"thumb-{n}.png" for n in (1, 2, 3)]
    assert [c[2:5] for c in runner.calls] == [["still", "src/index.ts", "Thumbnail"]] * 3
    props = [json.loads((out / "thumbnails" / f"props-{n}.json").read_text(encoding="utf-8")) for n in (1, 2, 3)]
    assert [p["variant"] for p in props] == [0, 1, 2]
    assert props[0]["theme"]["id"] == "midnight-focus"
    assert props[0]["subtitle"] == "A Arte da Guerra · Sun Tzu"
    assert props[0]["badge"].startswith("Resumo em ")


def test_run_reports_failure(narrated_project, renderer_dir):
    with pytest.raises(RuntimeError, match="thumbnail 1"):
        thumbnails.run(SLUG, cfg={}, renderer_dir=renderer_dir, runner=FakeRun(code=1))


def test_character_accent_is_readable_on_dark_backgrounds():
    # Capa clara com destaque preto (Quatro Mil Semanas, 03/12): preto some no navy das thumbs com personagem.
    assert character_accent({"accent": "#000000", "primary": "#000000"}) == CHARACTER_FALLBACK_ACCENT
    assert character_accent({"accent": "#000000", "primary": "#F2B33D"}) == "#F2B33D"
    assert character_accent({"accent": "#FFD24A", "primary": "#000000"}) == "#FFD24A"


def test_character_variants_get_readable_accent_and_typographic_keeps_theme(narrated_project):
    script = load_script(SLUG)
    with_char = props_for(SLUG, script, 0, "projects/x/character.png")
    typographic = props_for(SLUG, script, 2, "projects/x/character.png")
    assert with_char["theme"]["accent"] == character_accent(typographic["theme"])
    assert "character" not in typographic
