"""Provider Claude (Anthropic API).

Já implementado: `generate_metadata` (M6), com o modelo auxiliar (padrão claude-haiku-5-5),
structured outputs (`messages.parse` com o modelo Pydantic), prompt caching nas instruções e
registro de tokens/custo via lem.cost.record.

Pendente (M1): `generate_script` e `research_book`. Até lá, use mode: free e as skills do Claude Code.
"""

from __future__ import annotations

from typing import Any

from ... import cost
from ...models import Book, BookResearch, MetadataDraft, Script

# US$ por 1M de tokens (entrada, saída). Atualize junto com a tabela de preços da Anthropic.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
CACHE_READ_FACTOR, CACHE_WRITE_FACTOR = 0.1, 1.25


def estimate_usd(model: str, usage: Any) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    cached = getattr(usage, "cache_read_input_tokens", 0) or 0
    written = getattr(usage, "cache_creation_input_tokens", 0) or 0
    fresh = getattr(usage, "input_tokens", 0) or 0
    tokens_in = fresh + cached * CACHE_READ_FACTOR + written * CACHE_WRITE_FACTOR
    return (tokens_in * price_in + (getattr(usage, "output_tokens", 0) or 0) * price_out) / 1_000_000


class ClaudeLLM:
    def __init__(self, model: str, aux_model: str, client: Any | None = None) -> None:
        self.model = model
        self.aux_model = aux_model
        self._client = client

    @property
    def client(self) -> Any:
        if self._client is None:
            try:
                import anthropic
            except ImportError as e:  # pragma: no cover - depende do ambiente
                raise RuntimeError(
                    "llm.provider=claude precisa do SDK. Rode: cd pipeline && uv sync --extra low_cost"
                ) from e
            self._client = anthropic.Anthropic()
        return self._client

    def generate_script(self, book: Book, prompt: str) -> Script | None:
        raise NotImplementedError("ClaudeLLM.generate_script: implementar no M1 (prompts/00-prompts-de-construcao.md)")

    def research_book(self, book: Book, prompt: str) -> BookResearch | None:
        # M1: messages.create com a ferramenta de busca na web (fontes reais) + structured output BookResearch.
        raise NotImplementedError(
            "ClaudeLLM.research_book: implementar no M1. Por enquanto use mode: free e a skill /novo-livro."
        )

    def generate_metadata(self, prompt: str, *, slug: str) -> MetadataDraft | None:
        # instruções fixas no system (cacheáveis); dados do livro na mensagem; o schema vai via output_format
        instructions, _, data = prompt.partition("## Livro")
        data = data.split("## JSON Schema", 1)[0]
        response = self.client.messages.parse(
            model=self.aux_model,
            max_tokens=4000,
            system=[{"type": "text", "text": instructions.strip(), "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"## Livro{data}" if data else prompt}],
            output_format=MetadataDraft,
        )
        if response.stop_reason == "refusal":
            raise RuntimeError(
                "O Claude recusou gerar os metadados. Revise o roteiro ou use a skill /metadados-youtube."
            )
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise RuntimeError(f"Resposta incompleta do Claude (stop_reason={response.stop_reason}). Rode de novo.")
        usage = response.usage
        cost.record(
            slug,
            "metadata",
            f"claude:{self.aux_model}",
            estimate_usd(self.aux_model, usage),
            input_tokens=getattr(usage, "input_tokens", 0),
            output_tokens=getattr(usage, "output_tokens", 0),
            cache_read_input_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
        )
        return response.parsed_output

    def complete_text(self, prompt: str, *, aux: bool = True) -> str:
        raise NotImplementedError("ClaudeLLM.complete_text: implementar no M1")
