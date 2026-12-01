"""Revisão automática de conformidade (sem rede: LLM falso)."""

from __future__ import annotations

import json
import shutil

import pytest
from conftest import EXAMPLE_DIR
from test_metadata import CFG, DRAFT, FakeLLM

from lem import config
from lem.io import load_script, save_script
from lem.models import ComplianceIssue, ComplianceReview, MetadataDraft
from lem.stages import align, approve, compliance, metadata, timeline

SLUG = "a-arte-da-guerra"


class ReviewLLM(FakeLLM):
    def __init__(self, issues=(), draft=None) -> None:
        super().__init__(draft)
        self.issues = list(issues)
        self.reviews: list[str] = []

    def review_compliance(self, prompt: str, *, slug: str):
        self.reviews.append(prompt)
        return ComplianceReview(summary="ok", issues=self.issues)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    proj = tmp_path / SLUG
    proj.mkdir()
    shutil.copy(EXAMPLE_DIR / "book.yaml", proj / "book.yaml")
    shutil.copy(EXAMPLE_DIR / "script.json", proj / "script.json")
    return proj


def blocker(policy="YouTube: conteúdo inautêntico"):
    return ComplianceIssue(policy=policy, severity="blocker", evidence="x", fix="y")


def test_clean_script_passes_and_writes_report(project):
    llm = ReviewLLM()
    report = compliance.run(SLUG, "script", cfg={}, llm=llm)
    assert report.passed and report.llm_reviewed
    data = json.loads((project / "out" / "compliance-script.json").read_text())
    assert data["passed"] is True
    assert "## Material para revisar" in llm.reviews[0]


def test_llm_blocker_fails_and_feeds_back(project):
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM([blocker()]))
    assert not report.passed
    assert "conteúdo inautêntico" in report.feedback()


def test_fake_personal_experience_blocks_ai_draft(project):
    book = (project / "book.yaml").read_text(encoding="utf-8")
    if "content_origin" in book:
        book = book.replace("content_origin: human", "content_origin: ai_draft")
    else:
        book += "\ncontent_origin: ai_draft\n"
    (project / "book.yaml").write_text(book, encoding="utf-8")
    script = load_script(SLUG)
    script.personal_take = "Quando li esse livro, mudou minha vida."
    save_script(SLUG, script)
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert any("experiência pessoal" in i.policy for i in report.blockers)


def test_risky_promise_blocks(project):
    script = load_script(SLUG)
    script.scenes[1].narration += " Resultado garantido."
    save_script(SLUG, script)
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert any("promessa" in i.policy for i in report.blockers)


def test_copy_of_previous_video_blocks(project, tmp_path):
    other = tmp_path / "outro-livro"
    other.mkdir()
    data = json.loads((EXAMPLE_DIR / "script.json").read_text(encoding="utf-8"))
    data["status"] = "approved"
    (other / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert any("repetitivo" in i.policy and i.severity == "blocker" for i in report.issues)


def test_free_mode_runs_only_deterministic_checks(project):
    from lem.providers.llm.manual import ManualLLM

    report = compliance.run(SLUG, "script", cfg={}, llm=ManualLLM())
    assert not report.llm_reviewed and "modo free" in report.summary


def test_auto_approval_only_when_passed(project):
    failed = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM([blocker()]))
    assert not approve.approve_automatically(SLUG, failed)
    assert load_script(SLUG).status == "draft"
    ok = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert approve.approve_automatically(SLUG, ok)
    s = load_script(SLUG)
    assert s.status == "approved" and s.approved_by == "auto:compliance"


# --------------------------------------------------------------------------- fase final


@pytest.fixture
def produced(narrated_project):
    align.run(SLUG, cfg=CFG)
    timeline.run(SLUG, cfg=CFG)
    metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT)))
    for n in (1, 2, 3):
        (narrated_project / "out" / f"thumb-{n}.png").write_bytes(b"png")
    return narrated_project


def test_final_requires_amazon_disclosure(produced):
    cfg = {**CFG, "video": {"fps": 30, "main": {"min_duration_s": 0, "max_duration_s": 9999}}}
    meta_path = produced / "out" / "metadata.json"
    meta = json.loads(meta_path.read_text())
    script = load_script(SLUG)
    script.affiliate_link = "https://amzn.to/abc"
    save_script(SLUG, script)
    meta["main"]["description"] = "📚 Livro: https://amzn.to/abc\nLink de afiliado. 🎙️ Narração gerada por IA."
    meta_path.write_text(json.dumps(meta, ensure_ascii=False))
    report = compliance.run(SLUG, "final", cfg=cfg, llm=ReviewLLM())
    assert any("divulgação" in i.policy for i in report.blockers)


def test_final_blocks_duration_out_of_range(produced):
    cfg = {**CFG, "video": {"fps": 30, "main": {"min_duration_s": 9000, "max_duration_s": 9999}}}
    report = compliance.run(SLUG, "final", cfg=cfg, llm=ReviewLLM())
    assert any("duração" in i.policy for i in report.blockers)


def test_final_passes_with_disclosures(produced):
    cfg = {**CFG, "video": {"fps": 30, "main": {"min_duration_s": 0, "max_duration_s": 9999}}}
    script = load_script(SLUG)
    script.affiliate_link = "https://amzn.to/abc"
    save_script(SLUG, script)
    metadata.run(SLUG, cfg=CFG, llm=FakeLLM(MetadataDraft.model_validate(DRAFT)))
    report = compliance.run(SLUG, "final", cfg=cfg, llm=ReviewLLM())
    assert report.passed, report.issues


def _modern_project(project, **update):
    from test_models import modern

    data = modern(5)
    data.update(update)
    (project / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return load_script(SLUG)


def test_generic_opening_blocks(project):
    script = _modern_project(project)
    script.scenes[0].narration = "No mundo moderno, todo mundo briga. Hoje você aprende a vencer sem lutar."
    save_script(SLUG, script)
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert any("abertura genérica" in i.policy for i in report.blockers)
    assert "abertura genérica" in report.feedback()


def test_vague_statistics_block(project):
    script = load_script(SLUG)
    script.scenes[3].narration += " Estudos mostram que isso funciona."
    save_script(SLUG, script)
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert any("fonte vaga" in i.policy for i in report.blockers)


def test_style_slop_only_warns(project):
    script = load_script(SLUG)
    script.scenes[2].narration += " Sem pressa. Sem medo. Sem desculpas. Um método poderoso e revolucionário."
    script.scenes[3].narration += " Aqui está o que ninguém te conta sobre estratégia."
    save_script(SLUG, script)
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    slop = [i for i in report.issues if i.policy == "Qualidade: anti-slop"]
    assert report.passed
    assert {"warning"} == {i.severity for i in slop}
    text = " ".join(i.evidence for i in slop)
    assert "Sem pressa" in text and "poderoso" in text and "Aqui está o que" in text


def test_clean_example_has_no_slop_blockers(project):
    report = compliance.run(SLUG, "script", cfg={}, llm=ReviewLLM())
    assert not [i for i in report.blockers if "abertura" in i.policy or "vaga" in i.policy]


def test_review_prompt_shows_title_hook_and_tier(project):
    _modern_project(project)
    llm = ReviewLLM()
    compliance.run(SLUG, "script", cfg={}, llm=llm)
    assert "Vencer sem brigar no trabalho" in llm.reviews[0]
    assert "5 a 6 min" in llm.reviews[0]
    assert "anti-slop" in llm.reviews[0]


def test_review_prompt_tells_plain_amazon_link_is_not_affiliate(project):
    # 30/11: o LLM bloqueou "O Poder do Hábito" pedindo a declaração de Associado para um link comum
    # (amazon.com.br/dp/...). O prompt precisa dizer que esse link não é de afiliado.
    book = (project / "book.yaml").read_text(encoding="utf-8")
    book = "\n".join(line for line in book.splitlines() if not line.startswith(("affiliate_link", "buy_link")))
    (project / "book.yaml").write_text(book + "\nbuy_link: https://www.amazon.com.br/dp/8539004119\n", "utf-8")
    script = load_script(SLUG)
    script.affiliate_link = None
    save_script(SLUG, script)
    llm = ReviewLLM()
    compliance.run(SLUG, "final", cfg={"book_link": {"common": True}}, llm=llm)
    assert "link comum, sem afiliado" in llm.reviews[0]
    assert "https://www.amazon.com.br/dp/8539004119" in llm.reviews[0]
    # com o link comum desligado (padrão desde 01/12) ele não vai à descrição: o revisor vê "nenhum"
    llm = ReviewLLM()
    compliance.run(SLUG, "final", cfg={}, llm=llm)
    assert "Link de compra: nenhum" in llm.reviews[0]
    assert "amazon.com.br/dp/8539004119" not in llm.reviews[0]


def test_review_prompt_requires_disclosure_for_affiliate_link(project):
    script = load_script(SLUG)
    script.affiliate_link = "https://amzn.to/abc"
    save_script(SLUG, script)
    llm = ReviewLLM()
    compliance.run(SLUG, "final", cfg={}, llm=llm)
    assert "link de afiliado** do Amazon Associados (https://amzn.to/abc)" in llm.reviews[0]
