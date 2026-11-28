"""Etapa 1b: pesquisa automática a partir só do nome do livro.

Preenche autor, ano, categoria, ideias-chave (`notes`) e uma análise crítica do canal (`personal_take`)
como rascunho (`content_origin: ai_draft`). O portão humano continua em `lem approve`.
"""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..config import PROMPTS_DIR, load_config, project_dir
from ..io import load_book, save_book
from ..models import Book, BookResearch
from ..providers.llm import get_llm

PROMPT_FILE = "PROMPT_PESQUISA.md"


def render_prompt(book: Book) -> str:
    env = Environment(loader=FileSystemLoader(PROMPTS_DIR), undefined=StrictUndefined, autoescape=False)
    schema = json.dumps(BookResearch.model_json_schema(), ensure_ascii=False, indent=1)
    body = env.get_template("pesquisa.md.j2").render(book=book)
    return f"{body}\n\n## JSON Schema de `BookResearch`\n```json\n{schema}\n```\n"


def run(slug: str) -> Path:
    """Retorna o book.yaml preenchido (modo API) ou o PROMPT_PESQUISA.md (modo manual/grátis)."""
    book = load_book(slug)
    prompt = render_prompt(book)
    prompt_file = project_dir(slug) / PROMPT_FILE
    prompt_file.write_text(prompt, encoding="utf-8")

    research = get_llm(load_config()).research_book(book, prompt)
    if research is None:  # modo manual: o Claude Code (skill /novo-livro) pesquisa e grava o book.yaml
        return prompt_file
    return save_book(research.apply_to(book))
