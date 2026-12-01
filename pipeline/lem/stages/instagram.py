"""Etapa 12: Instagram (Graph API) — Reels com os Shorts, carrossel de lições e Story do vídeo novo.

Duas fases, sempre DEPOIS do upload do YouTube e isoladas dele (falha aqui só avisa):

1. `lem instagram prepare` (no fim do vídeo diário, onde os Shorts .mp4 existem):
   - legendas e hashtags (`MetadataDraft.instagram`, gerado junto com os metadados do YouTube; sem ele,
     derivadas do roteiro e dos metadados), com o link do livro e a divulgação de afiliado (#publi);
   - slides do carrossel (composição Carousel, 4:5, cores da capa) e o Story (composição Story, 9:16);
   - sobe as mídias para a release pública `ig-<slug>` e grava o plano em out/instagram.json, com a data
     de cada post contada da publicação agendada no YouTube (Story e 1º Reel no dia; carrossel +1 dia;
     2º Reel +2 dias — `instagram.*_offset(s)_days` no config.yaml).
2. `lem instagram publish` (workflow próprio, depois do horário em que o vídeo fica público): publica
   o que venceu, com até `max_attempts` tentativas por post; quando tudo saiu, apaga a release.

Sem IG_ACCESS_TOKEN/IG_USER_ID (ou com `instagram.enabled: false`) a etapa se desliga sozinha.
A API não põe figurinha de link no Story nem link clicável na legenda: o caminho é o link na bio (manual).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from PIL import Image

from .. import config
from ..config import load_config, project_dir
from ..instagram_api import GraphClient, InstagramError, ReleaseHost
from ..io import load_book, load_script, write_json
from ..models import InstagramDraft, MetadataDraft, SceneType, Script
from ..palette import video_theme
from . import thumbnails as thumbnails_stage
from .metadata import AFFILIATE_NOTICE, AI_NOTICE, DRAFT_FILE, short_title
from .render import RENDERER_DIR, check_renderer, remotion_command

STATE_FILE = "instagram.json"
CAPTION_MAX, HASHTAGS_MAX = 2200, 30
BASE_HASHTAGS = ["#livros", "#resumodelivro", "#dicasdeleitura", "#leitura", "#desenvolvimentopessoal"]
DEFAULTS: dict[str, Any] = {
    "enabled": True,
    "reels": True,
    "carousel": True,
    "story": True,
    "reel_offsets_days": [0, 2],  # 1º Short no dia do vídeo, 2º dois dias depois
    "carousel_offset_days": 1,
    "story_offset_days": 0,
    "delay_minutes": 30,  # depois do horário em que o vídeo do YouTube fica público
    "max_attempts": 3,
    "cleanup_media": True,
    "graph_host": "graph.facebook.com",
    "api_version": "v24.0",
}


def settings(cfg: dict[str, Any]) -> dict[str, Any]:
    return {**DEFAULTS, **(cfg.get("instagram") or {})}


def credentials() -> tuple[str, str] | None:
    token, user = os.environ.get("IG_ACCESS_TOKEN", "").strip(), os.environ.get("IG_USER_ID", "").strip()
    return (token, user) if token and user else None


def disabled_reason(cfg: dict[str, Any]) -> str | None:
    if not settings(cfg)["enabled"]:
        return "instagram.enabled: false no config.yaml"
    if credentials() is None:
        return "sem IG_ACCESS_TOKEN/IG_USER_ID (secrets do repositório ou .env)"
    return None


def state_path(slug: str) -> Path:
    return project_dir(slug) / "out" / STATE_FILE


def media_dir(slug: str) -> Path:
    return project_dir(slug) / "out" / "instagram"


# --------------------------------------------------------------------------- plano


@dataclass
class Post:
    key: str  # story | carousel | reel-<id do Short>
    kind: str  # story | carousel | reel
    due: str  # ISO 8601 UTC
    caption: str = ""
    files: list[str] = field(default_factory=list)  # nomes dos arquivos na release
    urls: list[str] = field(default_factory=list)  # URLs públicas (mesma ordem)
    status: str = "pending"  # pending | published | failed
    attempts: int = 0
    media_id: str | None = None
    permalink: str | None = None
    error: str | None = None


def load_state(slug: str) -> dict[str, Any] | None:
    path = state_path(slug)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def save_state(slug: str, state: dict[str, Any]) -> None:
    write_json(state_path(slug), state)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def release_time(slug: str, now: datetime) -> datetime:
    """Quando o vídeo do YouTube fica público (publish_at do published.json); sem agendamento, agora."""
    pub = project_dir(slug) / "out" / "published.json"
    if pub.exists():
        main = json.loads(pub.read_text(encoding="utf-8")).get("main", {})
        if main.get("publish_at"):
            return _parse(main["publish_at"])
    return now


# --------------------------------------------------------------------------- textos


def load_draft(slug: str) -> MetadataDraft | None:
    path = project_dir(slug) / "out" / DRAFT_FILE
    if not path.exists():
        return None
    try:
        return MetadataDraft.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError:
        return None


def _first_sentence(text: str, limit: int) -> str:
    text = " ".join(text.split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    sentence = m.group(1) if m else text
    if len(sentence) <= limit:
        return sentence
    return sentence[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def fallback_draft(script: Script, draft: MetadataDraft | None) -> InstagramDraft:
    """Sem `instagram` no rascunho (roteiros antigos ou modo grátis): tira tudo do roteiro e dos metadados."""
    ideas = [s for s in script.scenes if s.type == SceneType.IDEA][:5]
    lessons = [
        {
            "title": _first_sentence(s.on_screen_text or s.chapter or s.narration, 60).rstrip(".…"),
            "text": _first_sentence(s.narration, 220),
        }
        for s in ideas
    ]
    while len(lessons) < 3:  # o modelo exige 3; roteiros válidos têm 3–5 ideias, isto é só uma rede
        lessons.append({"title": script.angle[:60], "text": _first_sentence(script.personal_take, 220)})
    name = short_title(script.book.title)
    main = draft.main if draft else None
    tags = (main.hashtags if main else []) + BASE_HASHTAGS
    return InstagramDraft(
        carousel_title=f"{len(lessons)} lições de {name}"[:60],
        lessons=lessons,
        carousel_caption=(main.intro if main else f"As ideias principais de {name} em poucos slides.")
        + "\n\nSalve para reler depois. Qual lição você aplicaria primeiro?",
        reel_caption=f"{name} em menos de um minuto.",
        story_text="Vídeo novo no canal!",
        hashtags=list(dict.fromkeys(tags))[:12],
    )


def book_lines(affiliate: str | None, buy_link: str | None) -> list[str]:
    """Link do livro. Afiliado (amzn.to/tag=) leva #publi e o aviso do Amazon Associados."""
    if affiliate:
        return [f"📚 Livro (link de afiliado · #publi): {affiliate} — também no link da bio", AFFILIATE_NOTICE]
    if buy_link:
        return [f"📚 Livro: {buy_link} — também no link da bio"]
    return []


def compose_caption(head: str, *, lines: list[str], hashtags: list[str], ai_notice: bool) -> str:
    tags = " ".join(list(dict.fromkeys(hashtags))[:HASHTAGS_MAX])
    blocks = [head.strip(), "\n".join(lines)]
    if ai_notice:
        blocks.append(AI_NOTICE)
    blocks.append(tags)
    text = "\n\n".join(b for b in blocks if b.strip())
    if len(text) <= CAPTION_MAX:
        return text
    # corta a abertura, nunca os avisos
    tail = "\n\n".join(b for b in blocks[1:] if b.strip())
    room = CAPTION_MAX - len(tail) - 3
    return f"{head.strip()[: max(0, room - 1)]}…\n\n{tail}"


def youtube_line(handle: str | None) -> str:
    return f"▶ Resumo completo no YouTube: {handle} (link na bio)" if handle else "▶ Resumo completo no YouTube."


# --------------------------------------------------------------------------- mídias


def slide_props(script: Script, ig: InstagramDraft, theme: dict[str, Any], handle: str) -> list[dict[str, Any]]:
    name = short_title(script.book.title)
    base = {"book": name, "author": script.book.author, "handle": handle, "theme": theme}
    total = len(ig.lessons) + 2
    slides = [{**base, "kind": "cover", "index": 1, "total": total, "title": ig.carousel_title, "text": ""}]
    for i, lesson in enumerate(ig.lessons, start=2):
        slides.append(
            {**base, "kind": "lesson", "index": i, "total": total, "title": lesson.title, "text": lesson.text}
        )
    slides.append(
        {
            **base,
            "kind": "cta",
            "index": total,
            "total": total,
            "title": "Salve para lembrar depois",
            "text": "O resumo completo, com quiz e exemplos, está no YouTube.",
        }
    )
    return slides


def render_still(props: dict[str, Any], composition: str, out: Path, *, renderer_dir: Path, runner) -> Path:
    """Renderiza o PNG pelo Remotion e converte para JPEG (a Graph API só aceita JPEG)."""
    props_file = out.with_suffix(".props.json")
    write_json(props_file, props)
    png = out.with_suffix(".png")
    result = runner(
        remotion_command(props_file.resolve(), png.resolve(), composition, action="still"), cwd=renderer_dir
    )
    if result.returncode != 0:
        raise RuntimeError(f"O Remotion falhou em {composition} ({out.name}, código {result.returncode}).")
    with Image.open(png) as im:
        im.convert("RGB").save(out, "JPEG", quality=92)
    png.unlink(missing_ok=True)
    return out


# --------------------------------------------------------------------------- prepare


def build_posts(slug: str, cfg: dict[str, Any], *, now: datetime) -> tuple[list[Post], dict[str, Any]]:
    """Plano (sem arquivos): textos, datas e o que cada post precisa renderizar/subir."""
    ig_cfg = settings(cfg)
    script = load_script(slug)
    book = load_book(slug)
    draft = load_draft(slug)
    ig = draft.instagram if draft and draft.instagram else fallback_draft(script, draft)
    handle = cfg.get("youtube", {}).get("channel_handle") or ""
    lines = book_lines(*config.book_links(cfg, script.affiliate_link or book.affiliate_link, book.buy_link))
    base = release_time(slug, now) + timedelta(minutes=int(ig_cfg["delay_minutes"]))
    hashtags = ig.hashtags + BASE_HASHTAGS[:2]

    posts: list[Post] = []
    if ig_cfg["story"]:
        posts.append(Post("story", "story", _iso(base + timedelta(days=int(ig_cfg["story_offset_days"])))))
    if ig_cfg["reels"]:
        short_text = {s.id: s.description for s in (draft.shorts if draft else [])}
        offsets = list(ig_cfg["reel_offsets_days"])
        for spec, offset in zip(script.shorts, offsets, strict=False):
            head = "\n".join(x for x in [short_text.get(spec.id, spec.hook_narration), ig.reel_caption] if x)
            caption = compose_caption(
                head, lines=lines + [youtube_line(handle)], hashtags=hashtags + ["#shorts"], ai_notice=True
            )
            due = base + timedelta(days=int(offset))  # no mesmo dia, o Story (planejado antes) sai primeiro
            posts.append(Post(f"reel-{spec.id}", "reel", _iso(due), caption, files=[f"short-{spec.id}.mp4"]))
    if ig_cfg["carousel"]:
        caption = compose_caption(
            ig.carousel_caption, lines=lines + [youtube_line(handle)], hashtags=hashtags, ai_notice=False
        )
        posts.append(
            Post("carousel", "carousel", _iso(base + timedelta(days=int(ig_cfg["carousel_offset_days"]))), caption)
        )
    posts.sort(key=lambda p: p.due)
    return posts, {"script": script, "ig": ig, "handle": handle}


def prepare(
    slug: str,
    *,
    cfg: dict[str, Any] | None = None,
    host: ReleaseHost | None = None,
    now: datetime | None = None,
    renderer_dir: Path = RENDERER_DIR,
    runner=subprocess.run,
) -> dict[str, Any]:
    """Renderiza as mídias, sobe para a release e grava out/instagram.json (idempotente)."""
    cfg = cfg or load_config()
    now = now or datetime.now(UTC)
    existing = load_state(slug)
    if existing and existing.get("posts"):
        return existing
    posts, ctx = build_posts(slug, cfg, now=now)
    script: Script = ctx["script"]
    out = media_dir(slug)
    out.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}

    needs_render = any(p.kind in ("carousel", "story") for p in posts)
    if needs_render:
        check_renderer(renderer_dir)
    theme = json.loads(video_theme(slug, script.theme_id).model_dump_json())
    for post in posts:
        if post.kind == "carousel":
            for props in slide_props(script, ctx["ig"], theme, ctx["handle"]):
                name = f"slide-{props['index']}.jpg"
                files[name] = render_still(props, "Carousel", out / name, renderer_dir=renderer_dir, runner=runner)
                post.files.append(name)
        elif post.kind == "story":
            props = {
                "headline": ctx["ig"].story_text,
                "footer": "Link na bio",
                "handle": ctx["handle"],
                "thumbnail": thumbnails_stage.props_for(slug, script, 0),
            }
            files["story.jpg"] = render_still(
                props, "Story", out / "story.jpg", renderer_dir=renderer_dir, runner=runner
            )
            post.files.append("story.jpg")
        else:
            video = project_dir(slug) / "out" / post.files[0]
            if not video.exists():
                raise FileNotFoundError(f"Falta {video.name} para o Reel. Rode: lem shorts {slug}")
            files[post.files[0]] = video

    host = host or default_host()
    release = host.release(slug, short_title(script.book.title))
    for post in posts:
        post.urls = [host.upload(release, files[name]) for name in post.files]
    state = {"slug": slug, "prepared_at": _iso(now), "posts": [asdict(p) for p in posts]}
    save_state(slug, state)
    return state


def default_host() -> ReleaseHost:
    repo = os.environ.get("GITHUB_REPOSITORY") or os.environ.get("IG_MEDIA_REPO")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not repo or not token:
        raise RuntimeError(
            "Para hospedar as mídias do Instagram defina GITHUB_REPOSITORY (dono/repo) e GITHUB_TOKEN "
            "(no Actions já existem; localmente use IG_MEDIA_REPO e GH_TOKEN)."
        )
    return ReleaseHost(repo, token)


def candidates() -> list[str]:
    """Livros com o vídeo principal no YouTube e sem plano do Instagram."""
    slugs = []
    for pub in sorted(config.PROJECTS_DIR.glob("*/out/published.json")):
        slug = pub.parent.parent.name
        try:
            if "main" in json.loads(pub.read_text(encoding="utf-8")) and not load_state(slug):
                slugs.append(slug)
        except (OSError, ValueError):
            continue
    return slugs


# --------------------------------------------------------------------------- publish


@dataclass
class PublishResult:
    published: list[str] = field(default_factory=list)  # "<slug>/<key>: <link>"
    failed: list[str] = field(default_factory=list)
    waiting: int = 0


def _publish_one(post: dict[str, Any], client: GraphClient, host: ReleaseHost, slug: str) -> str:
    if post["kind"] == "story":
        return client.post_story(host.resolve(post["urls"][0]))
    if post["kind"] == "carousel":
        return client.post_carousel([host.resolve(u) for u in post["urls"]], post["caption"])
    local = project_dir(slug) / "out" / post["files"][0]
    if not local.exists():  # outro runner: baixa da release
        local = host.download(post["urls"][0], media_dir(slug) / post["files"][0])
    return client.post_reel(local, post["caption"])


def publish_due(
    *,
    cfg: dict[str, Any] | None = None,
    client: GraphClient | None = None,
    host: ReleaseHost | None = None,
    now: datetime | None = None,
    slugs: list[str] | None = None,
    log=print,
) -> PublishResult:
    cfg = cfg or load_config()
    ig_cfg = settings(cfg)
    now = now or datetime.now(UTC)
    result = PublishResult()
    if slugs is None:
        slugs = sorted(p.parent.parent.name for p in config.PROJECTS_DIR.glob(f"*/out/{STATE_FILE}"))
    for slug in slugs:
        state = load_state(slug)
        if not state:
            continue
        for post in state["posts"]:
            if post["status"] != "pending":
                continue
            if _parse(post["due"]) > now:
                result.waiting += 1
                continue
            if client is None:
                creds = credentials()
                assert creds is not None, "publish_due sem credenciais"
                client = GraphClient(*creds, host=ig_cfg["graph_host"], version=ig_cfg["api_version"])
            host = host or default_host()
            post["attempts"] += 1
            try:
                media_id = _publish_one(post, client, host, slug)
            except (InstagramError, OSError, RuntimeError, KeyError) as e:
                post["error"] = str(e)
                if post["attempts"] >= int(ig_cfg["max_attempts"]):
                    post["status"] = "failed"
                result.failed.append(f"{slug}/{post['key']} (tentativa {post['attempts']}): {e}")
                log(f"aviso: Instagram {slug}/{post['key']}: {e}")
            else:
                post.update(status="published", media_id=media_id, error=None, permalink=client.permalink(media_id))
                post["published_at"] = _iso(now)
                result.published.append(f"{slug}/{post['key']}: {post['permalink'] or media_id}")
                log(f"Instagram {slug}/{post['key']} publicado: {post['permalink'] or media_id}")
            save_state(slug, state)  # grava a cada post: nada que falhe depois repete um post
        if ig_cfg["cleanup_media"] and all(p["status"] != "pending" for p in state["posts"]) and host is not None:
            if not state.get("media_deleted"):
                try:
                    host.delete(slug)
                    state["media_deleted"] = True
                    save_state(slug, state)
                except Exception as e:  # noqa: BLE001 - limpeza nunca falha o publish
                    log(f"aviso: não consegui apagar a release ig-{slug} ({e})")
    return result
