"""Modo grátis: o prompt é salvo em arquivo e o Claude Code (skill /gerar-roteiro) escreve o script.json."""

from __future__ import annotations

from ...models import Book, BookResearch, ComplianceReview, MetadataDraft, Script


class ManualLLM:
    def generate_script(self, book: Book, prompt: str) -> Script | None:
        return None  # a etapa `script` grava PROMPT_ROTEIRO.md e orienta o usuário

    def research_book(self, book: Book, prompt: str) -> BookResearch | None:
        return None  # a etapa `research` grava PROMPT_PESQUISA.md; a skill /novo-livro faz a pesquisa

    def generate_metadata(self, prompt: str, *, slug: str) -> MetadataDraft | None:
        return None  # a etapa `metadata` grava PROMPT_METADADOS.md; a skill /metadados-youtube escreve o rascunho

    def review_compliance(self, prompt: str, *, slug: str) -> ComplianceReview | None:
        return None  # modo grátis: só as checagens determinísticas; a skill /revisar-conformidade faz o resto

    def complete_text(self, prompt: str, *, aux: bool = True) -> str:
        raise RuntimeError("Modo manual: use a skill /metadados-youtube no Claude Code.")
