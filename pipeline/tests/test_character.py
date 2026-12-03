"""Personagem das thumbnails: geração com a OpenAI mockada, cache, desligamentos e props da thumbnail."""

from __future__ import annotations

import base64
import json

import pytest

from lem import character, config
from lem.io import load_book, save_book
from lem.models import BookResearch
from lem.stages import thumbnails
from tests.test_thumbnails import SLUG, FakeRun

PNG = b"\x89PNG\r\n\x1a\nfake"
REF = "ref/personagem.png"


@pytest.fixture
def ref(tmp_path, monkeypatch):
    path = tmp_path / REF
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\nreferencia")
    monkeypatch.setattr(character, "ROOT", tmp_path)
    return path


class FakeOpenAI:
    def __init__(self) -> None:
        self.posts: list[tuple[str, bytes]] = []

    def get(self, url, headers):
        assert url.endswith("/models")
        return {"data": [{"id": "gpt-image-1"}, {"id": "gpt-image-2"}, {"id": "gpt-image-2-mini"}, {"id": "gpt-5"}]}

    def post(self, url, body, headers):
        self.posts.append((url, body))
        return {"data": [{"b64_json": base64.b64encode(PNG).decode()}]}


CFG = {"character": {"enabled": True, "reference": REF}}


def test_generates_with_outfit_and_caches(ref, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    api = FakeOpenAI()
    first = character.generate(SLUG, "terno", CFG, post=api.post, get=api.get)
    assert first.path == character.image_path(SLUG) and first.path.read_bytes() == PNG and not first.warning
    url, body = api.posts[0]
    assert url.endswith("/images/edits")
    assert b"gpt-image-2" in body and b"gpt-image-2-mini" not in body  # o mais novo, sem "mini"
    assert b"navy business suit" in body and b"no logos" in body
    cost = json.loads((config.PROJECTS_DIR / SLUG / "cost.json").read_text(encoding="utf-8"))
    assert cost["entries"][-1]["stage"] == "thumbnails" and cost["entries"][-1]["outfit"] == "terno"

    again = character.generate(SLUG, "terno", CFG, post=api.post, get=api.get)
    assert again.path == first.path and len(api.posts) == 1  # cache: não cobra de novo
    character.generate(SLUG, "treino", CFG, post=api.post, get=api.get)
    assert len(api.posts) == 2  # figurino novo = imagem nova


def test_off_without_key_disabled_or_on_api_error(ref, monkeypatch):
    api = FakeOpenAI()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert "OPENAI_API_KEY" in character.generate(SLUG, "casual", CFG, post=api.post, get=api.get).warning
    off = character.generate(SLUG, "casual", {"character": {"enabled": False}}, post=api.post, get=api.get)
    assert off.path is None and not off.warning

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    def boom(url, body, headers):
        raise TimeoutError("demorou")

    failed = character.generate(SLUG, "casual", CFG, post=boom, get=api.get)
    assert failed.path is None and "demorou" in failed.warning and "tipográfica" in failed.warning
    assert not api.posts


def test_research_picks_outfit_and_manual_choice_wins():
    data = {
        "title": "Pai Rico",
        "author": "R. Kiyosaki",
        "category": "finanças",
        "key_ideas": ["a", "b", "c"],
        "critical_take": "Bom para começar.",
        "sources": ["https://exemplo.com"],
        "target_minutes": 8,
        "angle_hint": "x",
        "outfit": "terno",
    }
    research = BookResearch.model_validate(data)
    book = load_book(SLUG)
    assert research.apply_to(book).outfit == "terno"
    assert research.apply_to(book.model_copy(update={"outfit": "estrategista"})).outfit == "estrategista"
    with pytest.raises(ValueError):
        BookResearch.model_validate({**data, "outfit": "pirata"})


def test_thumbnails_use_character_on_first_two_variants(narrated_project, tmp_path, monkeypatch):
    renderer = tmp_path / "renderer"
    (renderer / "node_modules").mkdir(parents=True)
    img = tmp_path / "char.png"
    img.write_bytes(PNG)
    save_book(load_book(SLUG).model_copy(update={"outfit": "estrategista"}))
    seen = {}

    def fake_generate(slug, outfit, cfg):
        seen["outfit"] = outfit
        return character.CharacterResult(img)

    monkeypatch.setattr(character, "generate", fake_generate)
    report = thumbnails.run(SLUG, cfg={}, renderer_dir=renderer, runner=FakeRun())
    assert seen["outfit"] == "estrategista" and not report.warnings
    props = [
        json.loads((config.PROJECTS_DIR / SLUG / "out" / "thumbnails" / f"props-{i}.json").read_text())
        for i in (1, 2, 3)
    ]
    assert props[0]["character"] == props[1]["character"] == f"projects/{SLUG}/character.png"
    assert props[0]["bookName"] == "A Arte da Guerra"
    assert "character" not in props[2] and "A Arte da Guerra" in props[2]["subtitle"]  # tipográfica, com o livro
    assert (renderer / "public" / "projects" / SLUG / "character.png").read_bytes() == PNG


def test_thumbnails_fall_back_with_warning(narrated_project, tmp_path, monkeypatch):
    renderer = tmp_path / "renderer"
    (renderer / "node_modules").mkdir(parents=True)
    monkeypatch.setattr(character, "generate", lambda *a: character.CharacterResult(None, "sem chave"))
    report = thumbnails.run(SLUG, cfg={}, renderer_dir=renderer, runner=FakeRun())
    assert report.warnings == ["sem chave"] and len(report.images) == 3


def test_pose_changes_from_last_video_and_is_in_prompt(ref, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    api = FakeOpenAI()
    first = character.pick_pose(SLUG)
    other = config.PROJECTS_DIR / "outro-livro"
    other.mkdir(parents=True, exist_ok=True)
    (other / "cost.json").write_text(
        json.dumps({"entries": [{"at": "2099-01-01T00:00:00+00:00", "stage": "thumbnails", "pose": first}]}),
        encoding="utf-8",
    )
    pose = character.pick_pose(SLUG)
    assert pose != first and pose in character.POSES  # não repete a pose do último vídeo
    character.generate(SLUG, "orador", CFG, post=api.post, get=api.get)
    body = api.posts[0][1]
    assert character.POSES[pose].split(",")[0].encode() in body and b"ONLY ONE figure" in body
    assert b"1024x1024" in body
    cost = json.loads((config.PROJECTS_DIR / SLUG / "cost.json").read_text(encoding="utf-8"))
    assert cost["entries"][-1]["pose"] == pose
