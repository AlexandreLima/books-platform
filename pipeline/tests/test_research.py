import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from lem import config
from lem.cli import app
from lem.io import load_book, save_book
from lem.models import Book, BookResearch
from lem.stages import script as script_stage

runner = CliRunner()


@pytest.fixture(autouse=True)
def tmp_projects(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    return tmp_path


def research(**over) -> BookResearch:
    data = dict(
        title="O Poder do Hábito",
        author="Charles Duhigg",
        year=2012,
        category="hábitos",
        key_ideas=[
            "Hábitos seguem um ciclo de deixa, rotina e recompensa.",
            "Mude a rotina, mantenha a deixa.",
            "Hábitos-chave puxam outros.",
        ],
        critical_take=(
            "Ótima porta de entrada para o tema. A crítica mais comum é o excesso de histórias. "
            "Vale para quem quer começar."
        ),
        sources=["https://pt.wikipedia.org/wiki/O_Poder_do_H%C3%A1bito"],
        uncertainties=["Não confirmei o número de capítulos."],
        target_minutes=7,
        angle_hint="Abordagem investigativa pelos estudos de caso; diferenciar de Hábitos Atômicos.",
        outfit="treino",
    )
    data.update(over)
    return BookResearch(**data)


def test_new_with_only_the_name_starts_research(tmp_projects):
    result = runner.invoke(app, ["new", "O Poder do Hábito"])
    assert result.exit_code == 0, result.output
    assert "/novo-livro o-poder-do-habito" in result.output
    assert (tmp_projects / "o-poder-do-habito" / "PROMPT_PESQUISA.md").exists()
    book = load_book("o-poder-do-habito")
    assert book.author == "" and book.content_origin == "human"


def test_new_interview_mode_skips_research(tmp_projects):
    result = runner.invoke(app, ["new", "Essencialismo", "--author", "Greg McKeown", "--entrevista"])
    assert result.exit_code == 0, result.output
    assert not (tmp_projects / "essencialismo" / "PROMPT_PESQUISA.md").exists()


def test_script_blocked_until_research_is_done():
    runner.invoke(app, ["new", "O Poder do Hábito"])
    result = runner.invoke(app, ["script", "o-poder-do-habito"])
    assert result.exit_code == 1
    assert "author" in result.output and "personal_take" in result.output


def test_research_fills_book_as_ai_draft():
    book = research().apply_to(Book(slug="o-poder-do-habito", title="o poder do habito"))
    assert book.content_origin == "ai_draft"
    assert book.title == "O Poder do Hábito"
    assert book.notes.startswith("- Hábitos seguem")
    assert book.missing_for_script() == []
    assert book.target_minutes == 7 and book.minutes == 7
    assert "investigativa" in book.angle_hint


def test_manual_target_minutes_wins_over_research():
    book = research().apply_to(Book(slug="x", title="x", target_minutes=8))
    assert book.target_minutes == 8


def test_book_without_target_uses_agile_tier():
    assert Book(slug="x", title="x").minutes == 5


def test_ai_draft_requires_sources():
    book = research().apply_to(Book(slug="x", title="x")).model_copy(update={"sources": []})
    assert any("sources" in m for m in book.missing_for_script())
    with pytest.raises(ValidationError):
        research(sources=[])


def test_key_ideas_must_be_paraphrased_short():
    with pytest.raises(ValidationError, match="40 palavras"):
        research(key_ideas=["palavra " * 41, "b", "c"])


def test_script_prompt_frames_ai_draft_as_channel_analysis(tmp_projects):
    save_book(research().apply_to(Book(slug="o-poder-do-habito", title="O Poder do Hábito")))
    out = script_stage.run("o-poder-do-habito")
    prompt = out.read_text(encoding="utf-8")
    assert "análise do canal" in prompt
    assert "Nunca** invente experiência pessoal" in prompt
    assert "Não confirmei o número de capítulos." in prompt


def test_human_book_prompt_unchanged(tmp_projects):
    save_book(Book(slug="h", title="H", author="A", notes="- minha nota", personal_take="Gostei."))
    prompt = script_stage.run("h").read_text(encoding="utf-8")
    assert "Opinião pessoal do apresentador" in prompt
    assert "análise do canal" not in prompt.split("## Estrutura")[0]
