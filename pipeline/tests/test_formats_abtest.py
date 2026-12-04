"""Rodízio de formatos (item 3), molde repetido na conformidade e pacote do teste A/B (item 5)."""

from __future__ import annotations

import json

from lem import abtest, config, formats
from lem.io import load_book, load_script
from lem.stages import compliance
from lem.stages import script as script_stage

SLUG = "a-arte-da-guerra"


def test_pick_rotates_and_never_repeats_last():
    book = load_book(SLUG)
    assert formats.pick(book, []) == "missoes"
    # todo o histórico é "missoes" (roteiros antigos): o próximo é o 1º formato ainda não usado
    assert formats.pick(book, ["missoes"] * 5) == "erros"
    assert formats.pick(book, ["erros", "missoes"]) == "caso"
    # o menos usado ganha, mas nunca o mesmo do vídeo anterior
    assert formats.pick(book, ["vale_a_pena", "erros", "caso", "missoes", "missoes"]) == "erros"


def test_book_override_wins():
    book = load_book(SLUG).model_copy(update={"video_format": "caso"})
    assert formats.pick(book, ["caso"]) == "caso"


def test_old_scripts_default_to_missoes():
    assert load_script(SLUG).video_format == "missoes"


def test_prompt_carries_format_guidance():
    book = load_book(SLUG)
    prompt = script_stage.render_prompt(book, [], "vale_a_pena")
    assert "## Formato deste vídeo: Vale a pena ler?" in prompt
    assert 'video_format: "vale_a_pena"' in prompt
    assert "para quem o livro é e para quem não é" in prompt


def test_recent_formats_reads_approved_scripts(tmp_path, monkeypatch):
    script = load_script(SLUG)
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    for slug, fmt, status in [("x", "caso", "approved"), ("y", "erros", "draft")]:
        (tmp_path / slug).mkdir()
        data = script.model_copy(update={"video_format": fmt, "status": status}).model_dump_json()
        (tmp_path / slug / "script.json").write_text(data, encoding="utf-8")
    assert formats.recent_formats() == ["caso"]
    assert formats.recent_formats(exclude="x") == []


def test_structure_warning_for_same_scene_sequence():
    script = load_script(SLUG)
    previous = [("a", script), ("b", script), ("c", script.model_copy(update={"scenes": script.scenes[:1]}))]
    issues = compliance.structure_issues(script, previous)
    assert any("mesma sequência de cenas de 2" in i.evidence for i in issues)
    assert any("pelo 3º vídeo seguido" in i.evidence for i in issues)
    assert all(i.severity == "warning" for i in issues)

    other = script.model_copy(update={"video_format": "erros"})
    assert not any("3º vídeo" in i.evidence for i in compliance.structure_issues(other, previous))


def test_ab_test_package():
    out = config.PROJECTS_DIR / SLUG / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "metadata.json").write_text(
        json.dumps({"main": {"titles": ["A: um", "A: dois", "A: três"], "selected_title": 1}}), encoding="utf-8"
    )
    (out / "published.json").write_text(
        json.dumps({"main": {"video_id": "VID", "publish_at": "2026-12-05T10:00:00Z"}}), encoding="utf-8"
    )
    for i in (1, 2, 3):
        (out / f"thumb-{i}.png").write_bytes(b"png")

    path = abtest.write(SLUG)
    text = path.read_text(encoding="utf-8")
    assert path.name == "ab-test.md"
    assert "# Teste A/B: A: dois" in text
    assert "2. A: dois ← enviado" in text and "3. A: três" in text
    assert "- thumb-1.png ← enviada" in text and "- thumb-3.png" in text
    assert "https://studio.youtube.com/video/VID/edit" in text


def test_ab_test_needs_two_titles():
    out = config.PROJECTS_DIR / SLUG / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "metadata.json").write_text(json.dumps({"main": {"titles": ["só um"]}}), encoding="utf-8")
    assert abtest.write(SLUG) is None
