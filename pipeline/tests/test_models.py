import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from lem.models import Script, count_words

EXAMPLE = Path(__file__).resolve().parent / "fixtures" / "projects" / "a-arte-da-guerra" / "script.json"


def load() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_script_is_valid():
    s = Script.model_validate(load())
    assert 450 <= s.total_words <= 750
    assert 180 <= s.estimated_duration_s <= 300
    assert len(s.shorts) == 2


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
