"""Leitura/escrita dos artefatos de um projeto (projects/<slug>/)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from .config import project_dir
from .models import Book, Script


def book_path(slug: str) -> Path:
    return project_dir(slug) / "book.yaml"


def script_path(slug: str) -> Path:
    return project_dir(slug) / "script.json"


def load_book(slug: str) -> Book:
    p = book_path(slug)
    if not p.exists():
        raise FileNotFoundError(f'{p} não existe. Rode: lem new "<título>" --author "<autor>"')
    return Book(**yaml.safe_load(p.read_text(encoding="utf-8")))


def save_book(book: Book) -> Path:
    p = book_path(book.slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(book.model_dump(), allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def load_script(slug: str) -> Script:
    p = script_path(slug)
    if not p.exists():
        raise FileNotFoundError(f"{p} não existe. Gere o roteiro com: lem script {slug}")
    return Script.model_validate_json(p.read_text(encoding="utf-8"))


def save_script(slug: str, script: Script) -> Path:
    p = script_path(slug)
    p.write_text(script.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")
    return p


def require_approved(slug: str) -> Script:
    script = load_script(slug)
    if script.status != "approved":
        raise PermissionError(f"Roteiro de '{slug}' não está aprovado. Revise e rode: lem approve {slug}")
    return script


def content_hash(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:16]


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
