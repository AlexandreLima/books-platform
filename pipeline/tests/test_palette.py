"""Cores da capa como tema do vídeo (chamariz) sem perder a leitura."""

from __future__ import annotations

from lem.models import Book, BookResearch, CoverPalette
from lem.palette import contrast, theme_for
from lem.stages.timeline import load_theme

YELLOW = CoverPalette(background="#FEDD3F", primary="#D6003C", accent="#FC0043")


def test_cover_colors_replace_theme_and_keep_contrast():
    base = load_theme("midnight-focus")
    theme = theme_for(base, Book(slug="x", title="X", cover_palette=YELLOW))
    assert theme.background == "#FEDD3F" and theme.id == "midnight-focus+capa"
    assert theme.font_heading == base.font_heading  # fontes do tema continuam
    assert contrast(theme.text, theme.background) >= 7  # fundo claro -> texto escuro
    assert contrast(theme.primary, theme.background) >= 3
    assert contrast(theme.accent, theme.background) >= 3


def test_low_contrast_color_is_adjusted_on_dark_cover():
    palette = CoverPalette(background="#101820", primary="#1A2530", accent="#FFD000")
    theme = theme_for(load_theme("warm-editorial"), Book(slug="x", title="X", cover_palette=palette))
    assert theme.primary != "#1A2530" and contrast(theme.primary, theme.background) >= 3
    assert contrast(theme.text, theme.background) >= 7


def test_without_cover_palette_theme_is_unchanged():
    base = load_theme("warm-editorial")
    assert theme_for(base, Book(slug="x", title="X")) == base
    assert theme_for(base, None) == base


def test_research_keeps_hand_picked_palette():
    research = BookResearch(
        title="X",
        author="A",
        category="c",
        key_ideas=["a", "b", "c"],
        critical_take="t",
        sources=["https://a"],
        target_minutes=5,
        angle_hint="h",
        outfit="casual",
        cover_palette=CoverPalette(background="#000000", primary="#FFFFFF", accent="#FF0000"),
    )
    assert research.apply_to(Book(slug="x", title="X", cover_palette=YELLOW)).cover_palette == YELLOW
    assert research.apply_to(Book(slug="x", title="X")).cover_palette.background == "#000000"
