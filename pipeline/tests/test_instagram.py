"""Instagram: plano de posts, legendas, mídias, Graph API e publicação, tudo com dublês (sem rede)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image

from lem import config
from lem.instagram_api import GraphClient, InstagramError, ReleaseHost, Response
from lem.io import load_book, save_book
from lem.models import MetadataDraft
from lem.stages import instagram as ig

SLUG = "a-arte-da-guerra"
PUBLISH_AT = "2026-12-01T15:00:00Z"  # 12:00 em Brasília
NOW = datetime(2026, 11, 30, 9, 30, tzinfo=UTC)
CFG = {"youtube": {"channel_handle": "@falandosobrelivros"}, "instagram": {}}


@pytest.fixture
def published() -> Path:
    out = config.PROJECTS_DIR / SLUG / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "published.json").write_text(json.dumps({"main": {"video_id": "x", "publish_at": PUBLISH_AT}}))
    for sid in ("short1", "short2"):
        (out / f"short-{sid}.mp4").write_bytes(b"mp4-" + sid.encode())
    return out


class FakeRunner:
    """Simula o `npx remotion still`: grava um PNG no caminho pedido."""

    def __init__(self) -> None:
        self.compositions: list[str] = []

    def __call__(self, cmd, cwd=None):
        self.compositions.append(cmd[4])
        Image.new("RGB", (10, 10), "red").save(cmd[5])
        return type("R", (), {"returncode": 0})()


class FakeHost:
    def __init__(self) -> None:
        self.uploaded: list[str] = []
        self.deleted: list[str] = []

    def release(self, slug, title):
        return {"id": 1, "assets": []}

    def upload(self, release, path: Path) -> str:
        self.uploaded.append(path.name)
        return f"https://example.test/{path.name}"

    def resolve(self, url: str) -> str:
        return url + "?signed"

    def download(self, url, dest):
        raise AssertionError("não deveria baixar: o vídeo existe localmente")

    def delete(self, slug):
        self.deleted.append(slug)


@pytest.fixture
def renderer(tmp_path) -> Path:
    (tmp_path / "node_modules").mkdir()
    return tmp_path


def _prepare(renderer, host=None, cfg=CFG):
    return ig.prepare(SLUG, cfg=cfg, host=host or FakeHost(), now=NOW, renderer_dir=renderer, runner=FakeRunner())


# --------------------------------------------------------------------------- liga/desliga


def test_disabled_without_token(monkeypatch):
    monkeypatch.delenv("IG_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("IG_USER_ID", raising=False)
    assert "IG_ACCESS_TOKEN" in ig.disabled_reason(CFG)
    monkeypatch.setenv("IG_ACCESS_TOKEN", "t")
    monkeypatch.setenv("IG_USER_ID", "1")
    assert ig.disabled_reason(CFG) is None
    assert "enabled" in ig.disabled_reason({"instagram": {"enabled": False}})


# --------------------------------------------------------------------------- prepare


def test_prepare_plans_posts_from_youtube_release(published, renderer):
    host = FakeHost()
    state = _prepare(renderer, host)
    posts = {p["key"]: p for p in state["posts"]}
    assert [p["key"] for p in state["posts"]] == ["story", "reel-short1", "carousel", "reel-short2"]
    assert posts["story"]["due"] == "2026-12-01T15:30:00Z"  # 30 min depois do vídeo ficar público
    assert posts["reel-short1"]["due"] == "2026-12-01T15:30:00Z"
    assert posts["carousel"]["due"] == "2026-12-02T15:30:00Z"
    assert posts["reel-short2"]["due"] == "2026-12-03T15:30:00Z"
    # capa + 5 ideias do roteiro (sem rascunho do Instagram) + slide final
    assert posts["carousel"]["files"] == [f"slide-{i}.jpg" for i in range(1, 8)]
    assert posts["story"]["files"] == ["story.jpg"]
    assert "short-short1.mp4" in host.uploaded and "story.jpg" in host.uploaded
    with Image.open(published / "instagram" / "slide-1.jpg") as im:
        assert im.format == "JPEG"  # a Graph API só aceita JPEG
    assert ig.state_path(SLUG).exists()
    # idempotente: segunda chamada não renderiza nem sobe de novo
    host2 = FakeHost()
    assert _prepare(renderer, host2) == state and host2.uploaded == []


def test_captions_have_ai_notice_handle_and_hashtags(published, renderer):
    posts = {p["key"]: p for p in _prepare(renderer)["posts"]}
    reel = posts["reel-short1"]["caption"]
    assert "Narração gerada por IA" in reel and "@falandosobrelivros" in reel and "#shorts" in reel
    assert "#publi" not in reel  # sem link de afiliado, sem divulgação
    assert "Narração gerada por IA" not in posts["carousel"]["caption"]
    assert len(reel) <= ig.CAPTION_MAX


def test_affiliate_link_gets_disclosure(published, renderer):
    book = load_book(SLUG)
    save_book(book.model_copy(update={"affiliate_link": "https://amzn.to/abc"}))
    for post in _prepare(renderer)["posts"]:
        if post["kind"] != "story":
            assert "https://amzn.to/abc" in post["caption"]
            assert "#publi" in post["caption"] and "Como Associado da Amazon" in post["caption"]


def test_uses_instagram_draft_when_present(published, renderer):
    draft = {
        "main": {
            "titles": ["A Arte da Guerra: a", "A Arte da Guerra: b", "A Arte da Guerra: c"],
            "intro": "i",
            "summary": "s",
            "tags": [f"t{i}" for i in range(10)],
            "pinned_comment": "p",
            "community_poll": {"question": "q", "options": ["a", "b"]},
        },
        "shorts": [{"id": "short1", "title": "A Arte da Guerra: x #shorts", "description": "Vença sem lutar."}],
        "instagram": {
            "carousel_title": "3 lições de A Arte da Guerra",
            "lessons": [{"title": f"Lição {i}", "text": "Texto."} for i in range(3)],
            "carousel_caption": "Salve este post. Qual lição você usaria?",
            "reel_caption": "O resumo completo está no canal.",
            "story_text": "Vídeo novo!",
            "hashtags": ["livros", "#estrategia", "#sun tzu", "#leitura", "#resumo"],
        },
    }
    MetadataDraft.model_validate(draft)
    (published / "metadata.draft.json").write_text(json.dumps(draft), encoding="utf-8")
    posts = {p["key"]: p for p in _prepare(renderer)["posts"]}
    assert len(posts["carousel"]["files"]) == 5  # capa + 3 lições + final
    assert posts["carousel"]["caption"].startswith("Salve este post.")
    assert posts["reel-short1"]["caption"].startswith("Vença sem lutar.\nO resumo completo está no canal.")
    assert "#suntzu" in posts["reel-short1"]["caption"] and "#livros" in posts["reel-short1"]["caption"]


def test_caption_trims_head_not_disclosures():
    text = ig.compose_caption("x" * 3000, lines=["📚 Livro", "aviso"], hashtags=["#a"], ai_notice=True)
    assert len(text) <= ig.CAPTION_MAX and text.endswith("#a") and "aviso" in text


def test_candidates_skip_books_with_plan(published, renderer):
    assert ig.candidates() == [SLUG]
    _prepare(renderer)
    assert ig.candidates() == []


# --------------------------------------------------------------------------- Graph API


class FakeGraph:
    """Responde como a Graph API: cria contêineres, processa em 2 consultas e publica."""

    def __init__(self, fail_publish: bool = False) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.polls: dict[str, int] = {}
        self.n = 0
        self.fail_publish = fail_publish

    def __call__(self, method, url, *, params=None, data=None, headers=None, follow=True):
        self.calls.append((method, url, data if isinstance(data, dict) else (headers or {})))
        if "rupload" in url:
            return Response(200, b'{"success": true}')
        if url.endswith("/media"):
            self.n += 1
            return Response(200, json.dumps({"id": f"c{self.n}"}).encode())
        if url.endswith("/media_publish"):
            if self.fail_publish:
                body = {"error": {"message": "Invalid OAuth access token", "code": 190}}
                return Response(400, json.dumps(body).encode())
            return Response(200, b'{"id": "m1"}')
        if method == "GET" and params and params.get("fields") == "permalink":
            return Response(200, b'{"permalink": "https://www.instagram.com/p/abc/"}')
        if method == "GET":
            cid = url.rsplit("/", 1)[1]
            self.polls[cid] = self.polls.get(cid, 0) + 1
            code = "FINISHED" if self.polls[cid] >= 2 else "IN_PROGRESS"
            return Response(200, json.dumps({"status_code": code}).encode())
        raise AssertionError(url)


def _client(http) -> GraphClient:
    return GraphClient("tok", "17841", http=http, sleep=lambda s: None)


def test_reel_uses_resumable_upload(tmp_path):
    video = tmp_path / "short.mp4"
    video.write_bytes(b"12345")
    http = FakeGraph()
    assert _client(http).post_reel(video, "legenda") == "m1"
    create = http.calls[0][2]
    assert create["media_type"] == "REELS" and create["upload_type"] == "resumable" and create["caption"] == "legenda"
    method, url, headers = http.calls[1]
    assert url == "https://rupload.facebook.com/ig-api-upload/v24.0/c1"
    assert headers["file_size"] == "5" and headers["Authorization"] == "OAuth tok"
    assert http.calls[-1][1].endswith("/17841/media_publish")


def test_carousel_creates_children_then_parent():
    http = FakeGraph()
    _client(http).post_carousel(["https://a/1.jpg", "https://a/2.jpg"], "cap")
    creates = [c[2] for c in http.calls if c[1].endswith("/media")]
    assert creates[0]["is_carousel_item"] == "true" and creates[0]["image_url"] == "https://a/1.jpg"
    assert creates[2]["media_type"] == "CAROUSEL" and creates[2]["children"] == "c1,c2"


def test_story_and_expired_token_hint():
    http = FakeGraph(fail_publish=True)
    with pytest.raises(InstagramError, match="IG_ACCESS_TOKEN"):
        _client(http).post_story("https://a/s.jpg")
    assert http.calls[0][2]["media_type"] == "STORIES"


def test_wait_ready_gives_up_on_error():
    def http(method, url, **kw):
        return Response(200, b'{"status_code": "ERROR", "status": "formato inv\\u00e1lido"}')

    with pytest.raises(InstagramError, match="recusou"):
        _client(http).wait_ready("c1")


def test_release_host_resolves_redirect_and_reuses_assets(tmp_path):
    def http(method, url, **kw):
        assert method == "HEAD" and kw["follow"] is False
        return Response(302, headers={"Location": "https://objects.example/signed"})

    host = ReleaseHost("dono/repo", "t", http=http)
    assert host.resolve("https://github.com/x") == "https://objects.example/signed"
    f = tmp_path / "slide-1.jpg"
    f.write_bytes(b"x")
    release = {"id": 1, "assets": [{"name": "slide-1.jpg", "browser_download_url": "https://dl/slide-1.jpg"}]}
    assert host.upload(release, f) == "https://dl/slide-1.jpg"  # já estava lá: não sobe de novo


# --------------------------------------------------------------------------- publish_due


def test_publish_due_posts_only_what_is_due(published, renderer):
    _prepare(renderer)
    host, http = FakeHost(), FakeGraph()
    day1 = datetime(2026, 12, 1, 15, 40, tzinfo=UTC)
    result = ig.publish_due(cfg=CFG, client=_client(http), host=host, now=day1, log=lambda m: None)
    assert [r.split(":")[0] for r in result.published] == [f"{SLUG}/story", f"{SLUG}/reel-short1"]
    assert result.waiting == 2 and not result.failed
    state = ig.load_state(SLUG)
    story = next(p for p in state["posts"] if p["key"] == "story")
    assert story["status"] == "published" and story["permalink"] == "https://www.instagram.com/p/abc/"
    image_urls = [c[2]["image_url"] for c in http.calls if c[1].endswith("/media") and "image_url" in c[2]]
    assert image_urls == ["https://example.test/story.jpg?signed"]  # URL resolvida, sem redirecionamento
    assert host.deleted == []  # ainda há posts pendentes

    later = datetime(2026, 12, 4, 15, 40, tzinfo=UTC)
    result = ig.publish_due(cfg=CFG, client=_client(FakeGraph()), host=host, now=later, log=lambda m: None)
    assert len(result.published) == 2 and host.deleted == [SLUG]  # tudo saiu: apaga a release


def test_publish_failure_retries_then_gives_up(published, renderer):
    _prepare(renderer)
    day1 = datetime(2026, 12, 1, 15, 40, tzinfo=UTC)
    cfg = {**CFG, "instagram": {"max_attempts": 2}}
    for _ in (1, 2):
        result = ig.publish_due(
            cfg=cfg, client=_client(FakeGraph(fail_publish=True)), host=FakeHost(), now=day1, log=lambda m: None
        )
        assert len(result.failed) == 2
    story = next(p for p in ig.load_state(SLUG)["posts"] if p["key"] == "story")
    assert story["status"] == "failed" and story["attempts"] == 2 and "IG_ACCESS_TOKEN" in story["error"]
    result = ig.publish_due(cfg=cfg, client=_client(FakeGraph()), host=FakeHost(), now=day1, log=lambda m: None)
    assert result.published == [] and result.failed == []  # desistiu: não tenta mais
