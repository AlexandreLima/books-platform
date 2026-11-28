"""Provedores de LLM. Selecionados por config.yaml -> llm.provider."""

from __future__ import annotations

from typing import Any, Protocol

from ...models import Book, BookResearch, ComplianceReview, MetadataDraft, Script


class LLMProvider(Protocol):
    def generate_script(self, book: Book, prompt: str) -> Script | None:
        """Retorna o Script, ou None quando a geração é manual (o humano/Claude Code grava o arquivo)."""
        ...

    def research_book(self, book: Book, prompt: str) -> BookResearch | None:
        """Pesquisa o livro a partir do nome. None no modo manual (o Claude Code pesquisa e grava o book.yaml)."""
        ...

    def generate_metadata(self, prompt: str, *, slug: str) -> MetadataDraft | None:
        """Metadados criativos do YouTube. None no modo manual (o Claude Code grava out/metadata.draft.json)."""
        ...

    def review_compliance(self, prompt: str, *, slug: str) -> ComplianceReview | None:
        """Revisão de políticas (YouTube, Amazon, direitos autorais). None no modo manual."""
        ...

    def complete_text(self, prompt: str, *, aux: bool = True) -> str:
        """Tarefas auxiliares (títulos, descrição, tags). aux=True usa o modelo barato."""
        ...


def get_llm(cfg: dict[str, Any]) -> LLMProvider:
    name = cfg["llm"]["provider"]
    if name == "manual":
        from .manual import ManualLLM

        return ManualLLM()
    if name == "claude":
        from .claude import ClaudeLLM

        return ClaudeLLM(model=cfg["llm"]["model"], aux_model=cfg["llm"].get("aux_model", "claude-haiku-5-5"))
    raise ValueError(f"llm.provider desconhecido: {name}")
