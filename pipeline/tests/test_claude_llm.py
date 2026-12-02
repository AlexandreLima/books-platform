"""ClaudeLLM: pesquisa e roteiro pela API (sem rede: cliente falso)."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from lem import config
from lem.models import Book, BookResearch, MetadataDraft, Script, ScriptDraft
from lem.providers.llm.claude import ClaudeLLM, estimate_usd

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = Path(__file__).resolve().parent / "fixtures" / "projects" / "a-arte-da-guerra" / "script.json"
SCRIPT = json.loads(EXAMPLE.read_text(encoding="utf-8"))
USAGE = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0)


@pytest.fixture(autouse=True)
def tmp_projects(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    (tmp_path / "a-arte-da-guerra").mkdir()
    return tmp_path


BOOK = Book(slug="a-arte-da-guerra", title="A Arte da Guerra", author="Sun Tzu")


class FakeBeta:
    def __init__(self, parse_results, create_results=()):
        self.parse_results = list(parse_results)
        self.create_results = list(create_results)
        self.parse_calls: list[dict] = []
        self.create_calls: list[dict] = []

    def parse(self, **kw):
        self.parse_calls.append(kw)
        result = self.parse_results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def stream(self, **kw):
        beta = self

        class _Stream:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def get_final_message(self):
                return beta.parse(**kw)

        return _Stream()

    def create(self, **kw):
        self.create_calls.append(kw)
        return self.create_results.pop(0)


def llm_with(beta: FakeBeta) -> ClaudeLLM:
    client = SimpleNamespace(beta=SimpleNamespace(messages=beta))
    return ClaudeLLM("claude-sonnet-5-5", "claude-haiku-5-5", client=client)


def parsed(output, stop="end_turn"):
    return SimpleNamespace(stop_reason=stop, usage=USAGE, parsed_output=output, content=[])


def validation_error() -> ValidationError:
    try:
        Script.model_validate({**SCRIPT, "scenes": SCRIPT["scenes"][:2]})
    except ValidationError as e:
        return e
    raise AssertionError


def test_script_comes_back_as_draft_with_fallback_enabled():
    script = Script.model_validate({**SCRIPT, "status": "approved"})
    beta = FakeBeta([parsed(script)])
    out = llm_with(beta).generate_script(BOOK, "prompt")
    assert out.status == "draft"
    call = beta.parse_calls[0]
    assert call["output_format"] is ScriptDraft and call["fallbacks"] == "default"
    assert type(out) is Script
    assert call["model"] == "claude-sonnet-5-5"
    assert call["max_tokens"] == 64000  # o thinking adaptativo conta em max_tokens


def test_script_retries_with_the_validation_errors():
    beta = FakeBeta([validation_error(), parsed(Script.model_validate(SCRIPT))])
    llm_with(beta).generate_script(BOOK, "prompt")
    assert len(beta.parse_calls) == 2
    assert "rejeitada pela validação" in beta.parse_calls[1]["messages"][-1]["content"]


def test_script_gives_up_after_three_invalid_attempts():
    beta = FakeBeta([validation_error()] * 3)
    with pytest.raises(RuntimeError, match="3 vezes"):
        llm_with(beta).generate_script(BOOK, "prompt")


def test_refusal_is_a_clear_error():
    beta = FakeBeta([parsed(None, stop="refusal")])
    with pytest.raises(RuntimeError, match="recusou"):
        llm_with(beta).generate_script(BOOK, "prompt")


def search_response(stop="end_turn"):
    results = [
        SimpleNamespace(url="https://pt.wikipedia.org/wiki/A_Arte_da_Guerra"),
        SimpleNamespace(url="https://x.com/a"),
    ]
    content = [
        SimpleNamespace(type="web_search_tool_result", content=results),
        SimpleNamespace(type="text", text="Relatório: Sun Tzu, século V a.C."),
    ]
    usage = SimpleNamespace(input_tokens=10, output_tokens=10, server_tool_use=SimpleNamespace(web_search_requests=2))
    return SimpleNamespace(stop_reason=stop, usage=usage, content=content)


def research(sources):
    return BookResearch(
        title="A Arte da Guerra",
        author="Sun Tzu",
        category="estratégia",
        public_domain=True,
        key_ideas=["Conheça a si e ao inimigo.", "Vença sem lutar.", "Planeje antes de agir."],
        critical_take="Clássico conciso. A crítica comum é a linguagem militar. Vale para quem gosta de estratégia.",
        sources=sources,
        target_minutes=5,
        angle_hint="Aplicar os princípios a conflitos de trabalho.",
        outfit="casual",
    )


def test_research_searches_then_structures_and_keeps_only_visited_sources():
    beta = FakeBeta(
        [parsed(research(["https://pt.wikipedia.org/wiki/A_Arte_da_Guerra", "https://inventada.com"]))],
        [search_response("pause_turn"), search_response()],
    )
    out = llm_with(beta).research_book(BOOK, "Pesquise\n## Formato de saída\nJSON")
    assert out.sources == ["https://pt.wikipedia.org/wiki/A_Arte_da_Guerra"]
    assert beta.create_calls[0]["tools"][0]["type"] == "web_search_20260209"
    assert len(beta.create_calls) == 2  # pause_turn foi retomado
    assert "URLs visitadas" in beta.parse_calls[0]["messages"][0]["content"]


def test_research_without_web_results_fails():
    empty = SimpleNamespace(stop_reason="end_turn", usage=USAGE, content=[SimpleNamespace(type="text", text="nada")])
    beta = FakeBeta([], [empty])
    with pytest.raises(RuntimeError, match="não encontrou fontes"):
        llm_with(beta).research_book(BOOK, "Pesquise")


def test_estimate_includes_web_searches():
    usage = SimpleNamespace(input_tokens=0, output_tokens=0, server_tool_use=SimpleNamespace(web_search_requests=3))
    assert estimate_usd("claude-sonnet-5-5", usage) == pytest.approx(0.03)


def _schema_counts(model) -> tuple[int, int]:
    """(campos opcionais, uniões) do schema que o SDK envia em output_format."""
    from anthropic.lib._parse._transform import transform_schema

    optional = unions = 0

    def walk(node):
        nonlocal optional, unions
        if isinstance(node, dict):
            unions += "anyOf" in node
            if "properties" in node:
                optional += len(set(node["properties"]) - set(node.get("required", [])))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(transform_schema(model))
    return optional, unions


def test_structured_output_schemas_fit_api_limits():
    """A API recusa com 'Schema is too complex' acima de 24 opcionais ou 16 uniões (quebrou o daily de 29/11)."""
    pytest.importorskip("anthropic")
    from lem.models import ComplianceReview, MetadataDraft, ScriptDraft

    for model in (ScriptDraft, BookResearch, MetadataDraft, ComplianceReview):
        optional, unions = _schema_counts(model)
        assert optional <= 24 and unions <= 16, f"{model.__name__}: {optional} opcionais, {unions} uniões"


# --------------------------------------------------------------------------- metadados

METADATA = {
    "main": {
        "titles": [
            "A Arte da Guerra: vença sem lutar",
            "A Arte da Guerra (Sun Tzu): estratégia para o trabalho",
            "A Arte da Guerra em 5 lições",
        ],
        "intro": "Estratégia sem briga.\nA Arte da Guerra, de Sun Tzu.",
        "summary": "Resumo parafraseado com a opinião do canal.",
        "tags": [f"tag {i}" for i in range(10)],
        "hashtags": ["#livros"],
        "pinned_comment": "Qual conflito você evitaria?",
        "community_poll": {"question": "Já leu?", "options": ["Sim", "Não"]},
    }
}


def metadata_validation_error() -> ValidationError:
    long_title = "A Arte de Fazer Acontecer (David Allen): organize tarefas e pare de esquecer"
    main = {**METADATA["main"], "titles": [long_title, *METADATA["main"]["titles"][1:]]}
    try:
        MetadataDraft.model_validate({"main": main})
    except ValidationError as e:
        return e
    raise AssertionError


def metadata_llm(results) -> tuple[ClaudeLLM, FakeBeta]:
    messages = FakeBeta(results)
    client = SimpleNamespace(messages=messages, beta=SimpleNamespace(messages=messages))
    return ClaudeLLM("claude-sonnet-5-5", "claude-haiku-5-5", client=client), messages


def test_metadata_retries_when_a_title_is_too_long():
    draft = MetadataDraft.model_validate(METADATA)
    llm, fake = metadata_llm([metadata_validation_error(), parsed(draft)])
    out = llm.generate_metadata("instruções\n## Livro\ndados", slug="a-arte-da-guerra")
    assert out == draft
    assert len(fake.parse_calls) == 2
    retry = fake.parse_calls[1]["messages"][-1]["content"]
    assert "rejeitada pela validação" in retry and "70 caracteres" in retry
    assert fake.parse_calls[1]["model"] == "claude-haiku-5-5"


def test_metadata_gives_up_after_three_invalid_attempts():
    llm, _ = metadata_llm([metadata_validation_error()] * 3)
    with pytest.raises(RuntimeError, match="3 vezes"):
        llm.generate_metadata("instruções\n## Livro\ndados", slug="a-arte-da-guerra")
