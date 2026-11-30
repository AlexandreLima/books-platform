"""Miniatura da capa no vídeo e nos Shorts: liga/desliga no config, override no book.yaml (sem rede)."""

from __future__ import annotations

import pytest

from lem import cover
from lem.io import load_book, load_script, save_book
from lem.stages import align, render, shorts, timeline

SLUG = "a-arte-da-guerra"
CFG = {
    "whisper": {"aligner": "proportional"},
    "video": {"fps": 30, "short": {"width": 1080, "height": 1920, "max_duration_s": 59}},
    "music": {"library": "assets/music-que-nao-existe", "ducking_db": -20},
}


def with_thumb(**opts) -> dict:
    return {**CFG, "video": {**CFG["video"], "cover_thumb": opts}}


@pytest.fixture
def aligned_project(narrated_project):
    align.run(SLUG, cfg=CFG)
    return narrated_project


def test_book_override_wins_over_config():
    book = load_book(SLUG)
    assert cover.thumb_enabled(book, CFG)  # ligado por padrão
    assert not cover.thumb_enabled(book, with_thumb(enabled=False))
    assert cover.thumb_enabled(book.model_copy(update={"show_cover": True}), with_thumb(enabled=False))
    assert not cover.thumb_enabled(book.model_copy(update={"show_cover": False}), CFG)


def test_ensure_image_downloads_by_asin_and_tolerates_failure():
    book = load_book(SLUG)
    assert cover.ensure_image(SLUG, book, fetch=lambda c: pytest.fail("sem asin não baixa")) is None
    with_asin = book.model_copy(update={"cover_asin": "8539004119"})

    def broken(code: str) -> bytes:
        raise OSError("sem rede")

    assert cover.ensure_image(SLUG, with_asin, fetch=broken) is None
    path = cover.ensure_image(SLUG, with_asin, fetch=lambda c: b"jpeg-" + c.encode())
    assert path == cover.image_path(SLUG) and path.read_bytes() == b"jpeg-8539004119"


def test_main_timeline_shows_cover_at_intro_and_cta(aligned_project):
    cover.save_image(SLUG, b"jpeg")
    tl = timeline.build(SLUG, load_script(SLUG), with_thumb(intro_s=5, cta_s=6))
    assert tl.cover is not None and tl.cover.src == f"projects/{SLUG}/images/cover.jpg"
    cta = next(s for s in tl.scenes if s.type == "cta")
    assert tl.cover.windows == [(0, 150), (cta.start_frame, min(180, cta.duration_frames))]


def test_main_timeline_without_cover_when_disabled_or_missing(aligned_project):
    assert timeline.build(SLUG, load_script(SLUG), CFG).cover is None  # sem imagem: vídeo sai sem miniatura
    cover.save_image(SLUG, b"jpeg")
    assert timeline.build(SLUG, load_script(SLUG), with_thumb(enabled=False)).cover is None
    save_book(load_book(SLUG).model_copy(update={"show_cover": False}))
    assert timeline.build(SLUG, load_script(SLUG), CFG).cover is None


def test_intro_only_when_cta_disabled(aligned_project):
    cover.save_image(SLUG, b"jpeg")
    tl = timeline.build(SLUG, load_script(SLUG), with_thumb(intro_s=4, cta_s=0))
    assert tl.cover is not None and tl.cover.windows == [(0, 120)]


def test_short_shows_cover_only_on_final_cta(aligned_project):
    cover.save_image(SLUG, b"jpeg")
    script = load_script(SLUG)
    tl = shorts.build(SLUG, script, script.shorts[0], CFG)
    last = tl.scenes[-1]
    assert tl.cover is not None and tl.cover.windows == [(last.start_frame, min(180, last.duration_frames))]
    assert shorts.build(SLUG, script, script.shorts[0], with_thumb(shorts=False)).cover is None


def test_render_stages_cover_image(aligned_project, tmp_path):
    cover.save_image(SLUG, b"jpeg")
    tl = timeline.build(SLUG, load_script(SLUG), CFG)
    copied = render.stage_assets(SLUG, tl, tmp_path)
    assert tmp_path / "public" / f"projects/{SLUG}/images/cover.jpg" in copied
