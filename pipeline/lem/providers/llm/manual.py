"""Modo grátis: o prompt é salvo em arquivo e o Claude Code (skill /gerar-roteiro) escreve o script.json."""

from __future__ import annotations

from ...models import Book, Script


class ManualLLM:
    def generate_script(self, book: Book, prompt: str) -> Script | None:
        return None  # a etapa `script` grava PROMPT_ROTEIRO.md e orienta o usuário

    def complete_text(self, prompt: str, *, aux: bool = True) -> str:
        raise RuntimeError("Modo manual: use a skill /metadados-youtube no Claude Code.")
