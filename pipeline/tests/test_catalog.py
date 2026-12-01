"""Próximo vídeo: catálogo dos vídeos publicados, prompt do roteiro e link na descrição."""

from __future__ import annotations

import json

from lem import catalog, config
from lem.catalog import PublishedVideo
from lem.io import load_book, load_script
from lem.models import MetadataDraft
from lem.stages import script as script_stage
from lem.stages.metadata import compose
from tests.test_metadata import DRAFT

SLUG = "a-arte-da-guerra"


def publish(slug: str, url: str, titles: list[str] | None = None) -> None:
    out = config.PROJECTS_DIR / slug / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "published.json").write_text(json.dumps({"main": {"video_id": "x", "url": url}}), encoding="utf-8")
    if titles:
        meta = {"main": {"titles": titles, "selected_title": 1}}
        (out / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")


def test_catalog_lists_only_published_main_videos():
    publish(SLUG, "https://youtu.be/abc", ["Título A", "A Arte da Guerra: vencer sem lutar"])
    other = config.PROJECTS_DIR / "so-shorts" / "out"
    other.mkdir(parents=True)
    (other / "published.json").write_text(json.dumps({"short1": {"url": "https://youtu.be/s"}}), encoding="utf-8")

    videos = catalog.published_videos()
    assert videos == [PublishedVideo(SLUG, "A Arte da Guerra: vencer sem lutar", "https://youtu.be/abc")]
    assert catalog.published_videos(exclude=SLUG) == []
    assert catalog.find(SLUG) == videos[0]
    assert catalog.find("") is None


def test_script_prompt_offers_published_videos():
    book = load_book(SLUG)
    with_catalog = script_stage.render_prompt(book, [PublishedVideo("micro-habitos", "Micro-hábitos: x", "u")])
    assert "`micro-habitos`: Micro-hábitos: x" in with_catalog
    assert "Preencha `next_video`" in with_catalog
    assert "deixe `next_video` vazio" in script_stage.render_prompt(book, [])


def test_invented_next_video_is_dropped():
    script = load_script(SLUG).model_copy(update={"next_video": "livro-inventado"})
    known = [PublishedVideo("micro-habitos", "t", "u")]
    assert script_stage.check_next_video(script, known).next_video == ""
    ok = script.model_copy(update={"next_video": "micro-habitos"})
    assert script_stage.check_next_video(ok, known).next_video == "micro-habitos"


def test_description_links_next_video():
    script = load_script(SLUG)
    draft = MetadataDraft.model_validate(DRAFT)
    nxt = PublishedVideo("micro-habitos", "Micro-hábitos: comece ridiculamente pequeno", "https://youtu.be/m")
    desc = compose(script, draft, affiliate_link=None, chapters=None, music=None, next_video=nxt)["main"]["description"]
    assert "▶ Assista em seguida: Micro-hábitos: comece ridiculamente pequeno\nhttps://youtu.be/m" in desc
    assert desc.index("Assista em seguida") < desc.index("Narração gerada por IA")
    plain = compose(script, draft, affiliate_link=None, chapters=None, music=None)["main"]["description"]
    assert "Assista em seguida" not in plain
