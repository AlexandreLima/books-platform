import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from lem.models import Script, count_words, word_budget

EXAMPLE = Path(__file__).resolve().parent / "fixtures" / "projects" / "a-arte-da-guerra" / "script.json"


def load() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_script_is_valid():
    s = Script.model_validate(load())
    assert 450 <= s.total_words <= 750
    assert 180 <= s.estimated_duration_s <= 300
    assert len(s.shorts) == 2


def modern(target_minutes: int = 5, extra_words: int | None = None) -> dict:
    """O exemplo convertido para o formato atual (schema 1.1): faixa de duração, title_hook e narração maior."""
    data = load()
    data.update(schema_version="1.1", target_minutes=target_minutes, title_hook="Vencer sem brigar no trabalho")
    current = Script.model_validate(load()).total_words
    lo, hi = word_budget(target_minutes)
    missing = extra_words if extra_words is not None else (lo + hi) // 2 - current
    filler, n = [], 0
    while sum(count_words(f) for f in filler) < missing:
        n += 1
        filler.append(f"Na prática, o passo {n} pede calma, preparo e atenção ao contexto antes de agir.")
    ideas = [sc for sc in data["scenes"] if sc["type"] == "idea"]
    for i, sentence in enumerate(filler):
        ideas[i % len(ideas)]["narration"] += " " + sentence
    return data


def test_modern_script_uses_word_budget_of_its_tier():
    s = Script.model_validate(modern(5))
    assert 750 <= s.total_words <= 900 and s.word_range == (750, 900)
    assert Script.model_validate(modern(8)).word_range == (1200, 1350)


def test_legacy_scripts_keep_old_rules():
    s = Script.model_validate(load())
    assert s.legacy and s.word_range == (450, 750)


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d.pop("target_minutes"), "target_minutes"),
        (lambda d: d.update(title_hook=""), "title_hook"),
        (lambda d: d.update(title_hook="um dois tres quatro cinco seis sete oito nove"), "8 palavras"),
        (lambda d: d.update(thumbnail_text="um dois tres quatro cinco"), "4 palavras"),
        (lambda d: d.update(target_minutes=8), "1200–1350"),
        (lambda d: d.update(target_minutes=12), "target_minutes"),
        (lambda d: d.update(target_minutes=10), "1500–1650"),
        (
            lambda d: d["scenes"][0].update(
                narration="Um dois três quatro cinco seis sete oito nove dez onze doze treze catorze quinze "
                "dezesseis dezessete dezoito dezenove vinte vinte e um vinte e dois. Fim."
            ),
            "1ª frase",
        ),
    ],
)
def test_modern_rules(mutate, message):
    data = modern(5)
    mutate(data)
    with pytest.raises(ValidationError, match=message):
        Script.model_validate(data)


def test_count_words_handles_accents():
    assert count_words("Você já é estrategista?") == 4


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d.update(personal_take=""), "personal_take"),
        (lambda d: d["scenes"].pop(0), "primeira cena"),
        (lambda d: d.update(scenes=[s for s in d["scenes"] if s["type"] != "quiz"]), "quiz"),
        (lambda d: d["shorts"][0].update(scene_ids=["nao-existe"]), "inexistentes"),
        (lambda d: d["scenes"][1].update(on_screen_text="um dois tres quatro cinco seis sete oito"), "7 palavras"),
    ],
)
def test_editorial_rules(mutate, message):
    data = load()
    mutate(data)
    with pytest.raises(ValidationError, match=message):
        Script.model_validate(data)


def test_json_schema_exports():
    schema = Script.model_json_schema()
    assert "scenes" in schema["properties"]
    assert "shorts" in schema["properties"]


def test_long_tier_is_manual_only():
    """A faixa longa (9 a 11) vale no book.yaml e no roteiro, mas a pesquisa automática continua em 5 a 8."""
    from lem.models import Book, BookResearch

    assert Script.model_validate(modern(10)).word_range == (1500, 1650)
    assert Book(slug="x", title="X", target_minutes=10).minutes == 10
    assert "target_minutes" in BookResearch.model_json_schema()["properties"]
    assert BookResearch.model_json_schema()["properties"]["target_minutes"]["maximum"] == 8


def test_next_video_defaults_to_empty():
    assert Script.model_validate(modern(5)).next_video == ""
