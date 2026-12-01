"""Provider Claude (Anthropic API): pesquisa, roteiro e metadados sem o Claude Code.

- `research_book`: 1) o modelo principal pesquisa na web (ferramenta `web_search`, fontes reais) e escreve um
  relatório; 2) o mesmo modelo converte o relatório em `BookResearch` (structured outputs). Só ficam em
  `sources` as URLs que a busca de fato visitou.
- `generate_script`: modelo principal com structured outputs (`Script`). As regras editoriais de
  `models.py` rodam no parse; se falharem, o erro volta para o modelo e ele tenta de novo (até 3 vezes).
- `generate_metadata`: modelo auxiliar (padrão claude-haiku-5-5), instruções com prompt caching; se o
  rascunho quebrar as regras de `models.py` (ex.: título > 70 caracteres), o erro volta e ele tenta de novo.
- Recusa de política (`stop_reason == "refusal"`): o modelo principal usa o fallback do servidor
  (`fallbacks="default"`); se ainda assim recusar, a etapa falha com mensagem clara.

Tokens e custo de cada chamada vão para `cost.json` via `lem.cost.record`.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from ... import cost
from ...models import Book, BookResearch, ComplianceReview, MetadataDraft, Script, ScriptDraft

# US$ por 1M de tokens (entrada, saída). Atualize junto com a tabela de preços da Anthropic.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
CACHE_READ_FACTOR, CACHE_WRITE_FACTOR = 0.1, 1.25
WEB_SEARCH_USD = 0.01  # US$ 10 por 1.000 buscas
FALLBACK_BETA = "server-side-fallback-2026-07-01"
WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search", "max_uses": 8}
MAX_SCRIPT_ATTEMPTS = 3
MAX_METADATA_ATTEMPTS = 3
MAX_PAUSES = 5

SCRIPT_SYSTEM = (
    "Você é o roteirista do canal LivroEmMinutos. Siga à risca as diretrizes e o schema recebidos. "
    "Escreva em português do Brasil, para ser narrado por voz sintética. A visão própria do vídeo é sempre "
    "uma análise do canal; nunca invente leitura, experiência pessoal ou resultados."
)
RESEARCH_SYSTEM = (
    "Você é o pesquisador do canal LivroEmMinutos. Pesquise na web antes de afirmar qualquer coisa, "
    "use fontes confiáveis e diga com franqueza o que não conseguiu confirmar."
)


def estimate_usd(model: str, usage: Any) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    cached = getattr(usage, "cache_read_input_tokens", 0) or 0
    written = getattr(usage, "cache_creation_input_tokens", 0) or 0
    fresh = getattr(usage, "input_tokens", 0) or 0
    tokens_in = fresh + cached * CACHE_READ_FACTOR + written * CACHE_WRITE_FACTOR
    usd = (tokens_in * price_in + (getattr(usage, "output_tokens", 0) or 0) * price_out) / 1_000_000
    server = getattr(usage, "server_tool_use", None)
    searches = getattr(server, "web_search_requests", 0) or 0 if server is not None else 0
    return usd + searches * WEB_SEARCH_USD


def _check_stop(response: Any, what: str) -> None:
    if response.stop_reason == "refusal":
        raise RuntimeError(
            f"O Claude recusou {what} (política de uso). Troque o livro no backlog ou revise o book.yaml."
        )
    if response.stop_reason == "max_tokens":
        raise RuntimeError(f"Resposta cortada ao {what} (max_tokens). Rode de novo.")


# O Sonnet/Opus 5.5 pensam por padrão (thinking adaptativo) e o raciocínio conta em max_tokens.
# Com 16k o roteiro de 5–9 min era cortado; 64k exige streaming para não estourar o timeout HTTP.
MAX_OUTPUT_TOKENS = 64000


def _text(response: Any) -> str:
    return "\n".join(b.text for b in response.content if getattr(b, "type", "") == "text").strip()


def _visited_urls(content: list[Any]) -> list[str]:
    urls: list[str] = []
    for block in content:
        if getattr(block, "type", "") != "web_search_tool_result":
            continue
        results = getattr(block, "content", None)
        if not isinstance(results, list):  # erro da ferramenta vem como objeto, não lista
            continue
        for r in results:
            url = getattr(r, "url", None)
            if url and url not in urls:
                urls.append(url)
    return urls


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

    def _record(self, slug: str, stage: str, model: str, usage: Any) -> None:
        cost.record(
            slug,
            stage,
            f"claude:{model}",
            estimate_usd(model, usage),
            input_tokens=getattr(usage, "input_tokens", 0),
            output_tokens=getattr(usage, "output_tokens", 0),
            cache_read_input_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
        )

    def _parse_streamed(self, **kwargs: Any) -> Any:
        """messages.parse com streaming: permite max_tokens alto sem timeout HTTP."""
        with self.client.beta.messages.stream(max_tokens=MAX_OUTPUT_TOKENS, **kwargs) as stream:
            return stream.get_final_message()

    # ------------------------------------------------------------------ roteiro

    def generate_script(self, book: Book, prompt: str) -> Script | None:
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        last_error = ""
        for _attempt in range(MAX_SCRIPT_ATTEMPTS):
            try:
                response = self._parse_streamed(
                    model=self.model,
                    system=SCRIPT_SYSTEM,
                    messages=messages,
                    output_format=ScriptDraft,  # Script tem opcionais demais para a API
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                )
            except ValidationError as e:  # o JSON veio, mas quebrou as regras editoriais de models.py
                last_error = str(e)
                messages = [
                    {"role": "user", "content": prompt},
                    {
                        "role": "user",
                        "content": "A tentativa anterior foi rejeitada pela validação do roteiro:\n"
                        f"{last_error}\n\nGere o roteiro completo de novo, corrigindo todos esses pontos.",
                    },
                ]
                continue
            _check_stop(response, "gerar o roteiro")
            self._record(book.slug, "script", self.model, response.usage)
            draft = response.parsed_output
            if draft is None:
                raise RuntimeError("O Claude não devolveu um roteiro. Rode de novo: lem script " + book.slug)
            script = Script.model_validate(draft.model_dump())
            script.status = "draft"  # nunca nasce aprovado: quem aprova é o portão (lem approve)
            return script
        raise RuntimeError(f"O roteiro falhou na validação {MAX_SCRIPT_ATTEMPTS} vezes. Último erro:\n{last_error}")

    # ------------------------------------------------------------------ pesquisa

    def research_book(self, book: Book, prompt: str) -> BookResearch | None:
        instructions = prompt.split("## Formato de saída", 1)[0]
        messages: list[dict[str, Any]] = [
            {
                "role": "user",
                "content": f"{instructions}\n## Formato desta etapa\nPesquise na web e escreva um relatório "
                "em texto corrido com: título, autor, ano, categoria, domínio público, 5 a 8 ideias-chave "
                "parafraseadas, a análise do canal, as URLs que sustentam cada ponto e o que não foi "
                "confirmado.",
            }
        ]
        content: list[Any] = []
        response = None
        for _ in range(MAX_PAUSES):
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=RESEARCH_SYSTEM,
                messages=messages,
                tools=[WEB_SEARCH_TOOL],
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
            content.extend(response.content)
            self._record(book.slug, "research", self.model, response.usage)
            if response.stop_reason != "pause_turn":
                break
            messages = [*messages, {"role": "assistant", "content": response.content}]
        assert response is not None
        _check_stop(response, "pesquisar o livro")
        visited = _visited_urls(content)
        report = "\n".join(b.text for b in content if getattr(b, "type", "") == "text").strip()
        if not visited or not report:
            raise RuntimeError(f"A pesquisa de '{book.title}' não encontrou fontes na web. Confira o nome do livro.")

        parsed = self._parse_streamed(
            model=self.model,
            system=RESEARCH_SYSTEM,
            messages=[
                {
                    "role": "user",
                    "content": f"{prompt}\n\n## Relatório da pesquisa\n{report}\n\n## URLs visitadas\n"
                    + "\n".join(visited)
                    + "\n\nConverta o relatório no schema BookResearch. Em `sources`, use só URLs da lista acima.",
                }
            ],
            output_format=BookResearch,
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
        _check_stop(parsed, "estruturar a pesquisa")
        self._record(book.slug, "research", self.model, parsed.usage)
        research = parsed.parsed_output
        if research is None:
            raise RuntimeError("O Claude não devolveu a pesquisa estruturada. Rode de novo: lem research " + book.slug)
        sources = [s for s in research.sources if s in visited] or visited[:3]
        return research.model_copy(update={"sources": sources})

    # ------------------------------------------------------------------ metadados

    def generate_metadata(self, prompt: str, *, slug: str) -> MetadataDraft | None:
        # instruções fixas no system (cacheáveis); dados do livro na mensagem; o schema vai via output_format
        instructions, _, data = prompt.partition("## Livro")
        data = data.split("## JSON Schema", 1)[0]
        user = f"## Livro{data}" if data else prompt
        messages: list[dict[str, Any]] = [{"role": "user", "content": user}]
        last_error = ""
        for _attempt in range(MAX_METADATA_ATTEMPTS):
            try:
                response = self.client.messages.parse(
                    model=self.aux_model,
                    max_tokens=16000,  # o Haiku 5.5 também pensa por padrão
                    system=[{"type": "text", "text": instructions.strip(), "cache_control": {"type": "ephemeral"}}],
                    messages=messages,
                    output_format=MetadataDraft,
                )
            except ValidationError as e:  # o JSON veio, mas quebrou as regras de models.py (ex.: título > 70)
                last_error = str(e)
                messages = [
                    {"role": "user", "content": user},
                    {
                        "role": "user",
                        "content": "A tentativa anterior foi rejeitada pela validação dos metadados:\n"
                        f"{last_error}\n\nGere os metadados completos de novo, corrigindo todos esses pontos "
                        "(conte os caracteres de cada título).",
                    },
                ]
                continue
            if response.stop_reason == "refusal":
                raise RuntimeError(
                    "O Claude recusou gerar os metadados. Revise o roteiro ou use a skill /metadados-youtube."
                )
            if response.stop_reason == "max_tokens" or response.parsed_output is None:
                raise RuntimeError(f"Resposta incompleta do Claude (stop_reason={response.stop_reason}). Rode de novo.")
            self._record(slug, "metadata", self.aux_model, response.usage)
            return response.parsed_output
        raise RuntimeError(
            f"Os metadados falharam na validação {MAX_METADATA_ATTEMPTS} vezes. Último erro:\n{last_error}"
        )

    # ------------------------------------------------------------------ conformidade

    def review_compliance(self, prompt: str, *, slug: str) -> ComplianceReview | None:
        # modelo principal: é um julgamento de risco; instruções fixas no system (cacheáveis)
        instructions, _, data = prompt.partition("## Material para revisar")
        response = self._parse_streamed(
            model=self.model,
            system=[{"type": "text", "text": instructions.strip(), "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"## Material para revisar{data}" if data else prompt}],
            output_format=ComplianceReview,
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
        _check_stop(response, "revisar a conformidade")
        self._record(slug, "compliance", self.model, response.usage)
        if response.parsed_output is None:
            raise RuntimeError("A revisão de conformidade veio vazia. Rode de novo: lem compliance " + slug)
        return response.parsed_output

    def complete_text(self, prompt: str, *, aux: bool = True, slug: str | None = None) -> str:
        model = self.aux_model if aux else self.model
        response = self.client.messages.create(
            model=model, max_tokens=4000, messages=[{"role": "user", "content": prompt}]
        )
        _check_stop(response, "responder")
        if slug:
            self._record(slug, "aux", model, response.usage)
        return _text(response)
