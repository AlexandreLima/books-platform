"""Tema visual com as cores da capa do livro (chamariz: o espectador reconhece o livro de relance).

O `book.yaml` traz `cover_palette` (cores dominantes da capa, preenchidas pela pesquisa ou à mão). Elas
substituem fundo, cor primária e destaque do tema base (`theme_id`); superfície e texto são derivados para
manter a leitura: o texto é claro ou escuro conforme o fundo, e primária/destaque são clareadas ou
escurecidas até ter contraste mínimo com o fundo (WCAG 3:1 para elementos grandes).

Só as cores: a capa em si nunca vira arte principal (direitos da editora).
"""

from __future__ import annotations

from .models import Book, CoverPalette, Theme

DARK_TEXT, LIGHT_TEXT = "#16130F", "#FAF7F2"
MIN_CONTRAST = 3.0


def _rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02X}" for c in rgb)


def luminance(hex_color: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in _rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(a: str, b: str, t: float) -> str:
    """Mistura `a` com `b` (t = 0 → a, t = 1 → b)."""
    return _hex(tuple(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b), strict=True)))  # type: ignore[arg-type]


def is_dark(hex_color: str) -> bool:
    return contrast(hex_color, LIGHT_TEXT) >= contrast(hex_color, DARK_TEXT)


def readable_on(color: str, background: str, minimum: float = MIN_CONTRAST) -> str:
    """Clareia ou escurece `color` (rumo ao oposto do fundo) até ter `minimum` de contraste com ele."""
    target = "#FFFFFF" if is_dark(background) else "#000000"
    for step in range(11):
        candidate = mix(color, target, step / 10)
        if contrast(candidate, background) >= minimum:
            return candidate
    return target


def cover_theme(base: Theme, palette: CoverPalette) -> Theme:
    bg = palette.background.upper()
    dark = is_dark(bg)
    text = LIGHT_TEXT if dark else DARK_TEXT
    return base.model_copy(
        update={
            "id": f"{base.id}+capa",
            "name": f"{base.name} (cores da capa)",
            "background": bg,
            "surface": mix(bg, "#FFFFFF" if dark else "#000000", 0.10 if dark else 0.05),
            "primary": readable_on(palette.primary, bg),
            "accent": readable_on(palette.accent, bg),
            "text": text,
        }
    )


def theme_for(base: Theme, book: Book | None) -> Theme:
    """Tema do vídeo: o base com as cores da capa, se o livro tiver `cover_palette`."""
    return cover_theme(base, book.cover_palette) if book and book.cover_palette else base


def video_theme(slug: str, theme_id: str) -> Theme:
    """Tema de `theme_id` com as cores da capa do `book.yaml` de `slug` (se houver)."""
    from .io import load_book
    from .stages.timeline import load_theme

    try:
        book = load_book(slug)
    except FileNotFoundError:
        book = None
    return theme_for(load_theme(theme_id), book)
