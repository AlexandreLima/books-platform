"""Aviso de conteúdo educativo em livros de finanças (descrição + revisão final)."""

from __future__ import annotations

import json

from conftest import EXAMPLE_DIR
from test_compliance import ReviewLLM, produced  # noqa: F401  (fixture)
from test_metadata import CFG, DRAFT, FakeLLM

from lem.models import MetadataDraft, Script
from lem.stages import compliance, metadata

SLUG = "a-arte-da-guerra"


def test_finance_books_get_educational_notice():
    script = Script.model_validate_json((EXAMPLE_DIR / "script.json").read_text(encoding="utf-8"))
    draft = MetadataDraft.model_validate(DRAFT)
    kw = dict(affiliate_link="https://amzn.to/abc", chapters=None, music=None)
    finance = metadata.compose(script, draft, category="finanças pessoais", **kw)["main"]["description"]
    assert metadata.FINANCE_NOTICE in finance
    assert finance.index("Associado da Amazon") < finance.index("Conteúdo educativo")
    other = metadata.compose(script, draft, category="estratégia", **kw)["main"]["description"]
    assert "Conteúdo educativo" not in other
    assert metadata.is_finance("Investimentos") and metadata.is_finance("psicologia financeira")
    assert not metadata.is_finance("filosofia")


def test_final_blocks_finance_book_without_notice(produced):  # noqa: F811
    cfg = {**CFG, "video": {"fps": 30, "main": {"min_duration_s": 0, "max_duration_s": 9999}}}
    book_yaml = produced / "book.yaml"
    book_yaml.write_text(book_yaml.read_text(encoding="utf-8").replace("estratégia", "finanças"), encoding="utf-8")
    meta_path = produced / "out" / "metadata.json"
    meta = json.loads(meta_path.read_text())
    meta["main"]["description"] = meta["main"]["description"].replace(metadata.FINANCE_NOTICE, "")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False))
    report = compliance.run(SLUG, "final", cfg=cfg, llm=ReviewLLM())
    assert any("Finanças" in i.policy for i in report.blockers)

    metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT)))
    report = compliance.run(SLUG, "final", cfg=cfg, llm=ReviewLLM())
    assert not any("Finanças" in i.policy for i in report.issues)
