"""Catálogo dos vídeos principais já publicados do canal.

Usado para o fim de cada vídeo indicar um próximo vídeo que já existe (o `cta` cita o tema e a descrição traz
o link), o que mantém a pessoa assistindo vídeos do canal em sequência.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import config


@dataclass(frozen=True)
class PublishedVideo:
    slug: str
    title: str
    url: str


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _title(slug: str) -> str:
    """Título escolhido no YouTube (out/metadata.json); sem ele, o título do livro ou o slug."""
    meta = _read_json(config.PROJECTS_DIR / slug / "out" / "metadata.json").get("main", {})
    titles = meta.get("titles") or []
    idx = meta.get("selected_title", 0)
    if titles and isinstance(idx, int) and 0 <= idx < len(titles):
        return str(titles[idx])
    try:
        from .io import load_book

        return load_book(slug).title
    except Exception:  # noqa: BLE001 - book.yaml ausente/antigo
        return slug


def published_videos(*, exclude: str | None = None) -> list[PublishedVideo]:
    """Vídeos principais com upload feito (out/published.json com "main" e URL), em ordem de slug."""
    videos: list[PublishedVideo] = []
    for pub in sorted(config.PROJECTS_DIR.glob("*/out/published.json")):
        slug = pub.parent.parent.name
        if slug == exclude:
            continue
        main = _read_json(pub).get("main")
        if not isinstance(main, dict) or not main.get("url"):
            continue
        videos.append(PublishedVideo(slug=slug, title=_title(slug), url=str(main["url"])))
    return videos


def find(slug: str) -> PublishedVideo | None:
    return next((v for v in published_videos() if v.slug == slug), None) if slug else None
