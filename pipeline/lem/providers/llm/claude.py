"""Provider Claude (Anthropic API). Implementação no milestone M1.

Diretrizes (ver CLAUDE.md):
- SDK oficial `anthropic`; structured outputs (output_config.format) com o JSON Schema de Script;
- prompt caching no system prompt; até 2 tentativas de correção com o erro de validação;
- registrar tokens e custo via lem.cost.record.
Use a skill `claude-api` do Claude Code para escrever esta integração com a API atual.
"""

from __future__ import annotations

from ...models import Book, BookResearch, Script


class ClaudeLLM:
    def __init__(self, model: str, aux_model: str) -> None:
        self.model = model
        self.aux_model = aux_model

    def generate_script(self, book: Book, prompt: str) -> Script | None:
        raise NotImplementedError("ClaudeLLM.generate_script: implementar no M1 (prompts/00-prompts-de-construcao.md)")

    def research_book(self, book: Book, prompt: str) -> BookResearch | None:
        # M1: messages.create com a ferramenta de busca na web (fontes reais) + structured output BookResearch.
        raise NotImplementedError(
            "ClaudeLLM.research_book: implementar no M1. Por enquanto use mode: free e a skill /novo-livro."
        )

    def complete_text(self, prompt: str, *, aux: bool = True) -> str:
        raise NotImplementedError("ClaudeLLM.complete_text: implementar no M1/M6")
