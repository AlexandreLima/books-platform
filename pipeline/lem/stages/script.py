"""Etapa 2: gera o roteiro (script.json) a partir do book.yaml."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .. import formats
from ..catalog import PublishedVideo, published_videos
from ..config import PROMPTS_DIR, THEMES_DIR, load_config, project_dir
from ..io import load_book, save_script
from ..models import Book, Script, word_budget
from ..providers.llm import get_llm


def theme_ids() -> list[str]:
    return sorted(p.stem for p in THEMES_DIR.glob("*.json"))


def render_prompt(book: Book, catalog: list[PublishedVideo] | None = None, video_format: str | None = None) -> str:
    """`catalog`: vídeos já publicados que o cta pode indicar (padrão: os do repositório, menos este livro).
    `video_format`: formato do rodízio (padrão: formats.pick)."""
    if catalog is None:
        catalog = published_videos(exclude=book.slug)
    video_format = video_format or formats.pick(book)
    env = Environment(loader=FileSystemLoader(PROMPTS_DIR), undefined=StrictUndefined, autoescape=False)
    schema = json.dumps(Script.model_json_schema(), ensure_ascii=False, indent=1)
    body = env.get_template("roteiro.md.j2").render(
        book=book,
        themes=theme_ids(),
        minutes=book.minutes,
        words=word_budget(book.minutes),
        catalog=catalog,
        video_format=video_format,
        fmt=formats.FORMATS[video_format],
    )
    return f"{body}\n\n## JSON Schema de `Script`\n```json\n{schema}\n```\n"


def run(slug: str, *, feedback: str = "") -> Path:
    """Gera o roteiro. `feedback`: correções exigidas pela revisão de conformidade (regeneração)."""
    book = load_book(slug)
    missing = book.missing_for_script()
    if missing:
        raise ValueError(
            f"book.yaml incompleto: falta {', '.join(missing)}. "
            f"Rode a pesquisa automática (lem research {slug} ou /novo-livro no Claude Code) ou preencha à mão."
        )
    catalog = published_videos(exclude=slug)
    video_format = formats.pick(book)
    prompt = render_prompt(book, catalog, video_format)
    if feedback:
        prompt += (
            "\n\n## Correções obrigatórias\nA versão anterior deste roteiro foi bloqueada pela revisão de "
            f"conformidade. Escreva um roteiro novo que resolva todos os pontos:\n{feedback}\n"
        )
    prompt_file = project_dir(slug) / "PROMPT_ROTEIRO.md"
    prompt_file.write_text(prompt, encoding="utf-8")

    script = get_llm(load_config()).generate_script(book, prompt)
    if script is None:  # modo manual
        return prompt_file
    script = script.model_copy(update={"video_format": video_format})  # o rodízio manda, não o modelo
    return save_script(slug, check_next_video(script, catalog))


def check_next_video(script: Script, catalog: list[PublishedVideo]) -> Script:
    """Só vale um `next_video` que esteja no catálogo: um slug inventado sairia sem link na descrição."""
    if script.next_video and script.next_video not in {v.slug for v in catalog}:
        return script.model_copy(update={"next_video": ""})
    return script
