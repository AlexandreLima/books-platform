"""Etapa 10: metadados do YouTube em out/metadata.json.

1. Parte criativa (`MetadataDraft`: 3 títulos, abertura, resumo, tags, hashtags, comentário fixado,
   enquete e textos dos Shorts):
   - llm.provider=claude: modelo auxiliar (claude-haiku-5-5) com structured outputs;
   - modo manual: grava PROMPT_METADADOS.md e espera out/metadata.draft.json (skill /metadados-youtube).
2. Montagem determinística da descrição (ordem da skill metadados-youtube): abertura, link de afiliado
   com aviso, aviso de conteúdo educativo (livros de finanças), capítulos (só se válidos para o YouTube),
   resumo, próximo vídeo indicado no fim do roteiro (`next_video`), "Narração gerada por IA", créditos da
   música (assets/music/CREDITS.yaml) e hashtags.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..catalog import PublishedVideo, find
from ..config import PROMPTS_DIR, ROOT, book_links, load_config, project_dir
from ..io import load_book, require_approved, write_json
from ..models import TITLE_MAX, MetadataDraft, Script, Timeline
from ..providers.llm import get_llm
from .timeline import chapters_txt, timeline_path

SHORT_TITLE_MAX = 40  # acima disso, "X ou Y" é tratado como título + subtítulo

PROMPT_FILE = "PROMPT_METADADOS.md"
DRAFT_FILE = "metadata.draft.json"
AI_NOTICE = "🎙️ Narração gerada por IA."
AFFILIATE_NOTICE = (
    "Link de afiliado: posso receber comissão por compras feitas por ele, sem custo extra para você. "
    "Como Associado da Amazon, ganho com compras qualificadas."
)
FINANCE_NOTICE = (
    "⚠️ Conteúdo educativo: não é recomendação de investimento nem consultoria financeira. "
    "Avalie a sua situação e, se precisar, procure um profissional certificado."
)
FINANCE_TOPICS = re.compile(
    r"finan|invest|dinheiro|econom|riqueza|enriquec|bolsa de valores|a[cç][oõ]es|aposentadoria|renda", re.IGNORECASE
)
MIN_CHAPTERS, MIN_CHAPTER_S = 3, 10
CREDITS_FILE = "CREDITS.yaml"


@dataclass
class MetadataReport:
    path: Path
    waiting_for_draft: bool = False
    warnings: tuple[str, ...] = ()


def out_dir(slug: str) -> Path:
    return project_dir(slug) / "out"


def load_timeline(slug: str) -> Timeline | None:
    path = timeline_path(slug)
    return Timeline.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None


def chapter_problems(tl: Timeline) -> list[str]:
    """Regras do YouTube: 1º capítulo em 00:00, ≥ 3 capítulos, cada um com ≥ 10 s."""
    problems = []
    if len(tl.chapters) < MIN_CHAPTERS:
        problems.append(f"só {len(tl.chapters)} capítulos (mínimo {MIN_CHAPTERS})")
    if tl.chapters and tl.chapters[0][0] != 0:
        problems.append("o primeiro capítulo não começa em 00:00")
    bounds = [f for f, _ in tl.chapters] + [tl.duration_frames]
    short = [t for (f, t), nxt in zip(tl.chapters, bounds[1:], strict=False) if (nxt - f) / tl.fps < MIN_CHAPTER_S]
    if short:
        problems.append(f"capítulos com menos de {MIN_CHAPTER_S} s: {short}")
    return problems


def music_credit(tl: Timeline | None, library: Path) -> str | None:
    """Crédito da faixa usada (assets/music/CREDITS.yaml). Erro se a faixa não tiver crédito registrado."""
    if tl is None or not tl.music_src:
        return None
    name = Path(tl.music_src).name
    credits_path = library / CREDITS_FILE
    credits = yaml.safe_load(credits_path.read_text(encoding="utf-8")) or {} if credits_path.exists() else {}
    credit = credits.get(name)
    if not credit:
        raise ValueError(
            f"A música '{name}' não tem crédito em {credits_path}. Adicione uma linha "
            f"'{name}: \"Música: <título> — <autor> (<licença/origem>)\"' e registre em assets/LICENSES.md."
        )
    return str(credit).strip()


def is_finance(category: str | None) -> bool:
    """Livro de finanças/investimentos: a descrição leva o aviso de conteúdo educativo."""
    return bool(category and FINANCE_TOPICS.search(category))


def render_prompt(script: Script, chapters: list[str]) -> str:
    env = Environment(loader=FileSystemLoader(PROMPTS_DIR), undefined=StrictUndefined, autoescape=False)
    schema = json.dumps(MetadataDraft.model_json_schema(), ensure_ascii=False, indent=1)
    body = env.get_template("metadados.md.j2").render(
        script=script, chapters=chapters, book_name=short_title(script.book.title)
    )
    return f"{body}\n## JSON Schema de `MetadataDraft`\n```json\n{schema}\n```\n"


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()


def short_title(title: str) -> str:
    """Nome do livro sem o subtítulo: "Hábitos Atômicos: um método fácil..." vira "Hábitos Atômicos".

    É o termo que as pessoas buscam e cabe no título de 70 caracteres junto com o gancho.
    """
    title = title.strip()
    for sep in (":", " — ", " – ", " - ", " | "):
        head = title.split(sep, 1)[0].strip()
        if head and head != title:
            title = head
    # Subtítulo clássico "Leviatã ou Matéria, Forma e Poder..." / "Cândido, ou o Otimismo": só em título longo,
    # para não cortar nomes curtos que têm "ou" no meio.
    if len(title) > SHORT_TITLE_MAX:
        head = re.split(r",?\s+ou\s+", title, maxsplit=1, flags=re.IGNORECASE)[0].strip()
        if head and head != title:
            title = head
    return title


def _cut(text: str, limit: int) -> str:
    """Corta em `limit` caracteres sem partir palavra ao meio (e sem pontuação solta no fim)."""
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[: limit + 1].rsplit(" ", 1)[0] if " " in text[:limit] else text[:limit]
    return cut.rstrip(" ,;:—–-")


def book_first(title: str, book_title: str, *, limit: int = 100) -> str:
    """Garante que o título abre com o nome do livro (o termo que as pessoas buscam).

    Se o gerador esqueceu, vira "<Livro>: <título>"; se já começa pelo livro (sem diferenciar acento ou
    caixa), fica como está.
    """
    title, book_title = title.strip(), book_title.strip()
    if not book_title or _fold(title).startswith(_fold(book_title)):
        return _cut(title, limit)
    return _cut(f"{book_title}: {title}", limit)


def main_titles(script: Script, titles: list[str]) -> list[str]:
    """Títulos do vídeo com o nome do livro na frente. Se o roteiro trouxe `title_hook` (escrito antes do
    roteiro, e que o hook espelha), a 1ª opção é "<Livro>: <title_hook>", desde que caiba em 70 caracteres."""
    name = short_title(script.book.title)
    out = [book_first(t, name) for t in titles]
    hook = script.title_hook.strip().rstrip(".")
    if hook:
        packaged = book_first(f"{name}: {hook}", name)
        if len(packaged) <= TITLE_MAX:
            out = [packaged] + [t for t in out if _fold(t) != _fold(packaged)][: len(titles) - 1]
    return out


def channel_url(handle: str) -> str:
    return f"https://www.youtube.com/{handle if handle.startswith('@') else '@' + handle}"


def compose(
    script: Script,
    draft: MetadataDraft,
    *,
    affiliate_link: str | None,
    chapters: str | None,
    music: str | None,
    channel: str | None = None,
    category: str | None = None,
    buy_link: str | None = None,
    next_video: PublishedVideo | None = None,
) -> dict[str, Any]:
    main = draft.main
    blocks = [main.intro.strip()]
    if affiliate_link:
        blocks.append(f"📚 Livro: {affiliate_link}\n{AFFILIATE_NOTICE}")
    elif buy_link:  # link comum: sem comissão, sem aviso de afiliado nem marcação de promoção paga
        blocks.append(f"📚 Livro: {buy_link}")
    if is_finance(category):
        blocks.append(FINANCE_NOTICE)
    if chapters:
        blocks.append(f"⏱️ Capítulos\n{chapters.strip()}")
    blocks.append(main.summary.strip())
    if main.debate_question.strip():
        blocks.append(f"💬 {main.debate_question.strip()}")
    if next_video:
        blocks.append(f"▶ Assista em seguida: {next_video.title}\n{next_video.url}")
    blocks.append("\n".join(x for x in [AI_NOTICE, f"🎵 {music}" if music else ""] if x))
    if channel:
        blocks.append(f"🔔 Um livro por dia em poucos minutos: {channel_url(channel)}?sub_confirmation=1")
    if main.hashtags:
        blocks.append(" ".join(main.hashtags))

    by_id = {s.id: s for s in draft.shorts}
    shorts = []
    for spec in script.shorts:
        d = by_id.get(spec.id)
        title = book_first(d.title if d else spec.title, short_title(script.book.title))
        if "#shorts" not in title.lower():
            title = f"{_cut(title, 100 - len(' #shorts'))} #shorts"
        full = f"▶ Resumo completo no canal: {channel_url(channel)}" if channel else "▶ Resumo completo no canal."
        lines = [d.description.strip() if d else ""]
        if d and d.question.strip():
            lines.append(f"💬 {d.question.strip()}")
        if affiliate_link:  # divulgação junto do link, também no Short
            lines.append(f"📚 Livro: {affiliate_link}\n{AFFILIATE_NOTICE}")
        elif buy_link:
            lines.append(f"📚 Livro: {buy_link}")
        lines += [full, AI_NOTICE]
        if music:
            lines.append(f"🎵 {music}")
        shorts.append(
            {
                "id": spec.id,
                "title": title,
                "description": "\n".join(x for x in lines if x),
                "tags": main.tags,
                "affiliate": bool(affiliate_link),
            }
        )

    return {
        "main": {
            "titles": main_titles(script, main.titles),
            "selected_title": 0,
            "description": "\n\n".join(blocks) + "\n",
            "tags": main.tags,
            "pinned_comment": main.pinned_comment,
            "community_poll": main.community_poll.model_dump(),
            "affiliate": bool(affiliate_link),
        },
        "shorts": shorts,
    }


def _book_field(slug: str, name: str) -> str | None:
    try:
        return getattr(load_book(slug), name)
    except FileNotFoundError:
        return None


def run(slug: str, *, cfg: dict[str, Any] | None = None, llm=None) -> MetadataReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    out = out_dir(slug)
    out.mkdir(parents=True, exist_ok=True)

    tl = load_timeline(slug)
    warnings: list[str] = []
    chapters: str | None = None
    if tl is None:
        warnings.append(f"sem timeline.json: descrição sem capítulos (rode lem timeline {slug})")
    elif problems := chapter_problems(tl):
        warnings.append("capítulos omitidos da descrição: " + "; ".join(problems))
    else:
        chapters = chapters_txt(tl)

    prompt = render_prompt(script, chapters.splitlines() if chapters else [])
    (project_dir(slug) / PROMPT_FILE).write_text(prompt, encoding="utf-8")

    draft_path = out / DRAFT_FILE
    llm = llm or get_llm(cfg)
    draft = llm.generate_metadata(prompt, slug=slug)
    if draft is None:  # modo manual: o Claude Code grava o rascunho e roda de novo
        if not draft_path.exists():
            return MetadataReport(draft_path, waiting_for_draft=True, warnings=tuple(warnings))
        draft = MetadataDraft.model_validate_json(draft_path.read_text(encoding="utf-8"))
    else:
        write_json(draft_path, json.loads(draft.model_dump_json()))

    affiliate, buy_link = book_links(
        cfg, script.affiliate_link or _book_field(slug, "affiliate_link"), _book_field(slug, "buy_link")
    )
    library = ROOT / cfg.get("music", {}).get("library", "assets/music")
    channel = cfg.get("youtube", {}).get("channel_handle")
    metadata = compose(
        script,
        draft,
        affiliate_link=affiliate,
        chapters=chapters,
        music=music_credit(tl, library),
        channel=channel,
        category=_book_field(slug, "category"),
        buy_link=buy_link,
        next_video=find(script.next_video) if script.next_video != slug else None,
    )
    path = out / "metadata.json"
    write_json(path, metadata)
    return MetadataReport(path, warnings=tuple(warnings))
