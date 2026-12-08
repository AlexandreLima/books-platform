"""Etapa metadata: rascunho (manual ou Claude mockado) + montagem determinística da descrição."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from lem.models import MetadataDraft
from lem.providers.llm.claude import ClaudeLLM, estimate_usd
from lem.providers.llm.manual import ManualLLM
from lem.stages import align, metadata, timeline

SLUG = "a-arte-da-guerra"
CFG = {
    "whisper": {"aligner": "proportional"},
    "video": {"fps": 30},
    "music": {"library": "assets/music-que-nao-existe", "ducking_db": -20},
}

DRAFT = {
    "main": {
        "titles": ["Como vencer sem lutar?", "A Arte da Guerra em 4 minutos", "5 lições de Sun Tzu para hoje"],
        "intro": "As lições de A Arte da Guerra, de Sun Tzu, para o trabalho.\nResumo em poucos minutos.",
        "summary": "Sun Tzu defende conhecer a si mesmo e evitar conflitos inúteis.\nPara o canal, vale a releitura.",
        "tags": [f"tag {i}" for i in range(12)],
        "hashtags": ["ArteDaGuerra", "#livros"],
        "pinned_comment": "Qual lição você vai aplicar primeiro?",
        "community_poll": {"question": "Qual livro no próximo vídeo?", "options": ["O Príncipe", "Meditações"]},
    },
    "shorts": [{"id": "short1", "title": "A maior vitória #shorts", "description": "Sun Tzu responde."}],
}


class FakeLLM:
    def __init__(self, draft=None) -> None:
        self.draft = draft
        self.prompts: list[str] = []

    def generate_metadata(self, prompt: str, *, slug: str):
        self.prompts.append(prompt)
        return self.draft


@pytest.fixture
def timed_project(narrated_project):
    align.run(SLUG, cfg=CFG)
    timeline.run(SLUG, cfg=CFG)
    return narrated_project


def test_draft_validation_rules():
    MetadataDraft.model_validate(DRAFT)
    bad = json.loads(json.dumps(DRAFT))
    bad["main"]["titles"][0] = "x" * 71
    with pytest.raises(ValidationError, match="70 caracteres"):
        MetadataDraft.model_validate(bad)
    assert MetadataDraft.model_validate(DRAFT).main.hashtags == ["#ArteDaGuerra", "#livros"]


def test_manual_mode_writes_prompt_and_waits(timed_project):
    report = metadata.run(SLUG, cfg=CFG, llm=ManualLLM())
    assert report.waiting_for_draft
    prompt = (timed_project / metadata.PROMPT_FILE).read_text(encoding="utf-8")
    assert "Sun Tzu" in prompt and "MetadataDraft" in prompt
    assert not (timed_project / "out" / "metadata.json").exists()


def test_manual_mode_composes_from_draft(timed_project):
    (timed_project / "out" / metadata.DRAFT_FILE).write_text(json.dumps(DRAFT), encoding="utf-8")
    report = metadata.run(SLUG, cfg=CFG, llm=ManualLLM())
    data = json.loads(report.path.read_text(encoding="utf-8"))
    desc = data["main"]["description"]
    assert desc.startswith("As lições de A Arte da Guerra")
    assert metadata.AI_NOTICE in desc
    assert desc.rstrip().endswith("#ArteDaGuerra #livros")
    assert desc.index(metadata.AI_NOTICE) > desc.index("Para o canal")
    assert data["main"]["selected_title"] == 0
    assert [s["id"] for s in data["shorts"]] == ["short1", "short2"]
    assert data["shorts"][1]["title"].endswith("#shorts")  # sem rascunho: usa o título do roteiro
    assert all(t.startswith("A Arte da Guerra") for t in data["main"]["titles"])
    assert all(s["title"].startswith("A Arte da Guerra") for s in data["shorts"])


def test_affiliate_link_comes_with_notice(timed_project):
    book = timed_project / "book.yaml"
    book.write_text(book.read_text(encoding="utf-8") + "affiliate_link: https://amzn.to/abc\n", encoding="utf-8")
    data = json.loads(metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT))).path.read_text())
    desc = data["main"]["description"]
    assert f"📚 Livro: https://amzn.to/abc\n{metadata.AFFILIATE_NOTICE}" in desc
    assert data["main"]["affiliate"] is True
    for short in data["shorts"]:  # o Short também leva o link com a divulgação de afiliado
        assert f"📚 Livro: https://amzn.to/abc\n{metadata.AFFILIATE_NOTICE}" in short["description"]
        assert short["affiliate"] is True


def test_invalid_chapters_are_omitted_with_warning(timed_project):
    # o vídeo de teste é curto: capítulos com < 10 s
    report = metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT)))
    data = json.loads(report.path.read_text(encoding="utf-8"))
    assert "00:00" not in data["main"]["description"]
    assert any("capítulos omitidos" in w for w in report.warnings)


def test_chapter_rules():
    tl = SimpleNamespace(fps=30, duration_frames=30 * 200, chapters=[(0, "A"), (30 * 60, "B"), (30 * 120, "C")])
    assert metadata.chapter_problems(tl) == []
    tl.chapters = [(0, "A"), (30 * 5, "B"), (30 * 120, "C")]
    assert "menos de 10 s" in metadata.chapter_problems(tl)[0]
    tl.chapters = [(0, "A")]
    assert "mínimo 3" in metadata.chapter_problems(tl)[0]


def test_music_without_credit_is_refused(tmp_path):
    tl = SimpleNamespace(music_src="projects/x/music/faixa.mp3")
    with pytest.raises(ValueError, match="CREDITS.yaml"):
        metadata.music_credit(tl, tmp_path)
    (tmp_path / "CREDITS.yaml").write_text('faixa.mp3: "Música: Faixa — Autor (CC0)"\n', encoding="utf-8")
    assert metadata.music_credit(tl, tmp_path) == "Música: Faixa — Autor (CC0)"


class FakeMessages:
    def __init__(self, stop_reason="end_turn") -> None:
        self.kwargs = {}
        self.stop_reason = stop_reason

    def parse(self, **kwargs):
        self.kwargs = kwargs
        usage = SimpleNamespace(input_tokens=1000, output_tokens=500, cache_read_input_tokens=0)
        return SimpleNamespace(
            stop_reason=self.stop_reason, usage=usage, parsed_output=MetadataDraft.model_validate(DRAFT)
        )


def test_claude_provider_uses_haiku_structured_output_and_records_cost(timed_project):
    messages = FakeMessages()
    llm = ClaudeLLM("claude-sonnet-5-5", "claude-haiku-5-5", client=SimpleNamespace(messages=messages))
    report = metadata.run(SLUG, cfg=CFG, llm=llm)
    assert report.path.exists() and (timed_project / "out" / metadata.DRAFT_FILE).exists()
    assert messages.kwargs["model"] == "claude-haiku-5-5"
    assert messages.kwargs["output_format"] is MetadataDraft
    assert messages.kwargs["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "## Livro" in messages.kwargs["messages"][0]["content"]
    assert "JSON Schema" not in messages.kwargs["messages"][0]["content"]
    cost = json.loads((timed_project / "cost.json").read_text(encoding="utf-8"))
    assert cost["entries"][-1]["stage"] == "metadata"


def test_claude_provider_refusal_raises(timed_project):
    llm = ClaudeLLM("m", "claude-haiku-5-5", client=SimpleNamespace(messages=FakeMessages("refusal")))
    with pytest.raises(RuntimeError, match="recusou"):
        metadata.run(SLUG, cfg=CFG, llm=llm)


def test_estimate_usd():
    usage = SimpleNamespace(input_tokens=1_000_000, output_tokens=1_000_000, cache_read_input_tokens=0)
    assert estimate_usd("claude-haiku-5-5", usage) == pytest.approx(0.6)


def test_channel_link_in_descriptions():
    from conftest import EXAMPLE_DIR

    from lem.models import Script

    script = Script.model_validate_json((EXAMPLE_DIR / "script.json").read_text(encoding="utf-8"))
    meta = metadata.compose(
        script,
        MetadataDraft.model_validate(DRAFT),
        affiliate_link=None,
        chapters=None,
        music=None,
        channel="@falandosobrelivros",
    )
    assert "https://www.youtube.com/@falandosobrelivros?sub_confirmation=1" in meta["main"]["description"]
    assert all("youtube.com/@falandosobrelivros" in s["description"] for s in meta["shorts"])


def test_titles_always_open_with_the_book_name():
    from lem.stages.metadata import book_first

    assert book_first("Como vencer sem lutar?", "A Arte da Guerra") == "A Arte da Guerra: Como vencer sem lutar?"
    assert book_first("a arte da guerra em 4 minutos", "A Arte da Guerra") == "a arte da guerra em 4 minutos"
    assert book_first("Meditacoes: calma", "Meditações") == "Meditacoes: calma"  # acento não importa
    assert book_first("Seja como a água #shorts", "A Arte da Guerra").startswith("A Arte da Guerra: Seja")


def test_title_hook_becomes_first_title():
    from test_models import modern

    from lem.models import MetadataDraft, Script
    from lem.stages.metadata import compose

    script = Script.model_validate(modern(5))
    meta = compose(script, MetadataDraft.model_validate(DRAFT), affiliate_link=None, chapters=None, music=None)
    titles = meta["main"]["titles"]
    assert titles[0] == "A Arte da Guerra: Vencer sem brigar no trabalho"
    assert len(titles) == 3 and all(t.startswith("A Arte da Guerra") for t in titles)


def test_long_subtitle_is_dropped_from_titles():
    """book.yaml traz o título com subtítulo; o título do vídeo usa só o nome (cabe em 70 caracteres)."""
    from test_models import modern

    from lem.models import TITLE_MAX, MetadataDraft, Script
    from lem.stages.metadata import compose, render_prompt, short_title

    long_title = "Hábitos Atômicos: um método fácil e comprovado de criar bons hábitos e se livrar dos maus"
    assert short_title(long_title) == "Hábitos Atômicos"
    assert short_title("A Arte da Guerra") == "A Arte da Guerra"
    assert short_title("Essencialismo — A disciplinada busca por menos") == "Essencialismo"

    data = modern(5)
    data["book"] = {**data["book"], "title": long_title}
    script = Script.model_validate(data)
    assert '"Hábitos Atômicos"' in render_prompt(script, [])
    meta = compose(script, MetadataDraft.model_validate(DRAFT), affiliate_link=None, chapters=None, music=None)
    titles = meta["main"]["titles"]
    assert all(t.startswith("Hábitos Atômicos: ") and "um método" not in t for t in titles)
    assert len(titles[0]) <= TITLE_MAX
    assert all(s["title"].startswith("Hábitos Atômicos: ") for s in meta["shorts"])


def test_plain_buy_link_has_no_affiliate_notice(timed_project):
    book = timed_project / "book.yaml"
    book.write_text(
        book.read_text(encoding="utf-8") + "buy_link: https://www.amazon.com.br/dp/8539004119\n", encoding="utf-8"
    )
    cfg = {**CFG, "book_link": {"common": True}}
    data = json.loads(metadata.run(SLUG, cfg=cfg, llm=FakeLLM(MetadataDraft.model_validate(DRAFT))).path.read_text())
    assert "📚 Livro: https://www.amazon.com.br/dp/8539004119" in data["main"]["description"]
    assert metadata.AFFILIATE_NOTICE not in data["main"]["description"]
    assert data["main"]["affiliate"] is False
    assert all("amazon.com.br/dp/8539004119" in s["description"] and not s["affiliate"] for s in data["shorts"])


def test_plain_buy_link_is_off_by_default(timed_project):
    """01/12: link comum manda o público à loja sem comissão; só volta com book_link.common: true."""
    book = timed_project / "book.yaml"
    book.write_text(
        book.read_text(encoding="utf-8") + "buy_link: https://www.amazon.com.br/dp/8539004119\n", encoding="utf-8"
    )
    data = json.loads(metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT))).path.read_text())
    assert "amazon.com.br" not in data["main"]["description"]
    assert "📚 Livro" not in data["main"]["description"]
    assert all("amazon.com.br" not in s["description"] for s in data["shorts"])


def test_book_links_flags():
    from lem.config import book_links

    aff, buy = "https://amzn.to/x", "https://www.amazon.com.br/dp/1"
    assert book_links({}, aff, buy) == (aff, None)
    assert book_links({"book_link": {"common": True}}, None, buy) == (None, buy)
    assert book_links({"book_link": {"affiliate": False, "common": True}}, aff, buy) == (None, buy)


def test_debate_question_goes_to_descriptions():
    """A pergunta que divide opiniões fecha o resumo do vídeo e entra na descrição de cada Short."""
    from test_models import modern

    from lem.models import Script
    from lem.stages.metadata import compose

    script = Script.model_validate(modern(5))
    data = json.loads(json.dumps(DRAFT))
    assert MetadataDraft.model_validate(data).main.debate_question == ""  # rascunhos antigos continuam válidos
    plain = compose(script, MetadataDraft.model_validate(data), affiliate_link=None, chapters=None, music=None)
    assert "💬" not in plain["main"]["description"]

    data["main"]["debate_question"] = "Sun Tzu está certo: evitar a briga vale mais? Ou isso é fugir?"
    data["shorts"][0]["question"] = "Você concorda com Sun Tzu?"
    meta = compose(script, MetadataDraft.model_validate(data), affiliate_link=None, chapters=None, music=None)
    desc = meta["main"]["description"]
    assert "💬 Sun Tzu está certo" in desc
    assert desc.index("Para o canal, vale a releitura.") < desc.index("💬 Sun Tzu está certo")
    assert any("💬 Você concorda com Sun Tzu?" in s["description"] for s in meta["shorts"])


def test_prompts_ask_for_counterintuitive_short_titles_and_debate_question():
    from test_models import modern

    from lem.models import Script
    from lem.stages.metadata import render_prompt

    prompt = render_prompt(Script.model_validate(modern(5)), [])
    assert "conselho contraintuitivo com o nome do autor" in prompt
    assert "Sun Tzu" in prompt and "`debate_question`" in prompt


def test_short_title_drops_classic_ou_subtitle_and_titles_are_not_cut_mid_word():
    from lem.stages.metadata import book_first, short_title

    leviata = "Leviatã ou Matéria, Forma e Poder de um Estado Eclesiástico e Civil"
    assert short_title(leviata) == "Leviatã"
    assert short_title("Cândido, ou o Otimismo de um homem muito ingênuo") == "Cândido"
    assert short_title("Pai Rico ou Pai Pobre") == "Pai Rico ou Pai Pobre"  # curto: não mexe
    # 08/12: o título do Leviatã saiu cortado em 100 caracteres no meio da palavra
    long = book_first("Leviatã: 4 erros de quem combina sem consequência", leviata)
    assert len(long) <= 100
    assert long.split()[-1] in "Leviatã: 4 erros de quem combina sem consequência".split()  # palavra inteira
    assert book_first("4 erros de quem combina sem consequência", short_title(leviata)) == (
        "Leviatã: 4 erros de quem combina sem consequência"
    )


def test_cut_never_splits_a_word():
    from lem.stages.metadata import _cut

    text = "palavra " * 20
    cut = _cut(text, 92)
    assert len(cut) <= 92 and cut.endswith("palavra")
