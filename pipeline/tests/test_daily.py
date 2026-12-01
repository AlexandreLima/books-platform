"""lem daily e backlog do GitHub Project (sem rede: estágios e GraphQL falsos)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from lem import config, cover, daily
from lem.backlog import Backlog
from lem.io import load_script
from lem.models import ComplianceIssue

FIELD = {
    "id": "F1",
    "name": "Status",
    "options": [{"id": f"o{i}", "name": n} for i, n in enumerate(["Backlog", "Em produção", "Agendado", "Bloqueado"])],
}
CFG = {
    "automation": {
        "release": "scheduled",
        "publish_time": "12:00",
        "timezone": "America/Sao_Paulo",
        "max_script_attempts": 2,
        "backlog": {"owner": "AlexandreLima", "project_number": 3},
    }
}


class FakeGitHub:
    def __init__(self, items):
        self.items = items
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, query: str, variables: dict):
        self.calls.append((query, variables))
        if "repositoryOwner" in query:
            return {
                "repositoryOwner": {
                    "projectV2": {"id": "P1", "title": "books platform project", "fields": {"nodes": [FIELD, {}]}}
                }
            }
        if "items(first" in query:
            nodes = [
                {
                    "id": f"I{i}",
                    "status": {"name": status} if status else None,
                    "content": {"__typename": "DraftIssue", "id": f"D{i}", "title": title, "body": ""},
                }
                for i, (title, status) in enumerate(self.items)
            ]
            return {"node": {"items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": nodes}}}
        if "updateProjectV2DraftIssue" in query and not variables.get("id"):
            raise RuntimeError("GitHub GraphQL: Could not resolve to a node with the global id of ''")
        return {"addProjectV2DraftIssue": {"projectItem": {"id": "NEW", "content": {"id": "DNEW"}}}}

    def statuses(self) -> list[str]:
        names = {o["id"]: o["name"] for o in FIELD["options"]}
        return [names[v["option"]] for q, v in self.calls if "updateProjectV2ItemFieldValue" in q]

    def notes(self) -> list[str]:
        return [v["body"] for q, v in self.calls if "updateProjectV2DraftIssue" in q]


def test_backlog_resumes_in_progress_before_backlog():
    gh = FakeGitHub([("Hábitos Atômicos", "Backlog"), ("A Arte da Guerra — Sun Tzu", "Em produção")])
    item = Backlog(CFG, transport=gh).next_item()
    assert item.book_title == "A Arte da Guerra" and item.author == "Sun Tzu" and item.slug == "a-arte-da-guerra"


def test_backlog_reports_missing_status_options():
    gh = FakeGitHub([])
    bl = Backlog({"automation": {"backlog": {**CFG["automation"]["backlog"], "statuses": {"blocked": "Travado"}}}}, gh)
    assert bl.missing_statuses() == ["Travado"]


def test_backlog_requires_project_number():
    with pytest.raises(ValueError, match="project_number"):
        Backlog({"automation": {"backlog": {"owner": "x", "project_number": 0}}}, transport=lambda q, v: {})


def test_publish_at_is_next_day_noon_in_brasilia():
    now = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)  # 15h em Brasília
    assert daily.publish_at(CFG, now) == "2026-11-29T15:00:00Z"


SAME_DAY = {**CFG, "automation": {**CFG["automation"], "publish_time": "07:00", "publish_delay_days": 0}}


def test_publish_at_same_day_before_deadline():
    now = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)  # 06:30 em Brasília
    assert daily.publish_at(SAME_DAY, now) == "2026-12-02T10:00:00Z"  # 07:00 em Brasília


def test_publish_at_never_in_the_past():
    now = datetime(2026, 12, 2, 10, 7, 20, tzinfo=UTC)  # 07:07 em Brasília: passou do horário
    assert daily.publish_at(SAME_DAY, now) == "2026-12-02T10:25:00Z"  # +15 min, arredondado → 07:25


def test_publish_at_too_close_gets_minimum_lead():
    now = datetime(2026, 12, 2, 9, 50, tzinfo=UTC)  # 06:50: faltam só 10 min
    assert daily.publish_at(SAME_DAY, now) == "2026-12-02T10:05:00Z"  # 07:05


def test_publish_time_override_per_run():
    now = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)
    d = daily.Daily(CFG, stages={}, now=now, publish_time="18:00")
    assert daily.publish_at(d.cfg, now) == "2026-11-29T21:00:00Z"  # 18h em Brasília
    assert CFG.get("automation", {}).get("publish_time", "12:00") != "18:00"  # config original intacta


def test_parse_publish_time_rejects_invalid():
    assert daily.parse_publish_time("06:30") == (6, 30)
    for bad in ("18h", "25:00", "12:60", ""):
        with pytest.raises(ValueError, match="Horário de publicação inválido"):
            daily.parse_publish_time(bad)


# --------------------------------------------------------------------------- fluxo completo


class FakeStages:
    def __init__(self, script_blockers: list[int]):
        self.script_blockers = list(script_blockers)  # nº de bloqueios por tentativa de roteiro
        self.calls: list[str] = []
        self.feedbacks: list[str] = []
        self.publish_kw: dict = {}

    def stages(self):
        def research(slug):
            self.calls.append("research")
            from lem.io import load_book, save_book

            book = load_book(slug)
            save_book(
                book.model_copy(
                    update={"author": "Sun Tzu", "notes": "- x", "personal_take": "y", "sources": ["https://a"]}
                )
            )
            return Path("book.yaml")

        def script(slug, feedback=""):
            self.calls.append("script")
            self.feedbacks.append(feedback)
            import shutil

            from conftest import EXAMPLE_DIR

            shutil.copy(EXAMPLE_DIR / "script.json", config.PROJECTS_DIR / slug / "script.json")
            return Path("script.json")

        def compliance(slug, phase, cfg=None):
            self.calls.append(f"compliance-{phase}")
            n = self.script_blockers.pop(0) if phase == "script" else 0
            issues = [ComplianceIssue(policy="p", severity="blocker", evidence="e", fix="f")] * n
            return SimpleNamespace(
                phase=phase, passed=not issues, blockers=issues, issues=issues, feedback=lambda: "- corrija"
            )

        def simple(name):
            return lambda slug, **kw: self.calls.append(name) or SimpleNamespace(waiting_for_draft=False)

        def publish(slug, **kw):
            self.calls.append("publish")
            self.publish_kw = kw
            return SimpleNamespace(uploaded={"main": "abc123"})

        out = {
            name: simple(name) for name in ("tts", "align", "timeline", "render", "shorts", "thumbnails", "metadata")
        }
        out.update(research=research, script=script, compliance=compliance, publish=publish)
        return out


@pytest.fixture(autouse=True)
def tmp_root(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    monkeypatch.setattr(daily, "LOCK_FILE", tmp_path / ".lock")
    return tmp_path


def run_daily(stages: FakeStages, gh: FakeGitHub):
    d = daily.Daily(CFG, stages=stages.stages(), now=datetime(2026, 11, 28, 18, 0, tzinfo=UTC))
    return d.run(Backlog(CFG, transport=gh))


def test_happy_path_schedules_and_updates_backlog():
    stages, gh = FakeStages([0]), FakeGitHub([("A Arte da Guerra", "Backlog")])
    result = run_daily(stages, gh)
    assert result.status == "scheduled" and result.publish_at == "2026-11-29T15:00:00Z"
    assert stages.calls[:3] == ["research", "script", "compliance-script"]
    assert stages.calls[-2:] == ["compliance-final", "publish"]
    assert stages.publish_kw["publish_at"] == "2026-11-29T15:00:00Z" and stages.publish_kw["include_shorts"]
    assert gh.statuses() == ["Em produção", "Agendado"]
    assert "https://youtu.be/abc123" in gh.notes()[-1]
    s = load_script("a-arte-da-guerra")
    assert s.status == "approved" and s.approved_by == "auto:compliance"


def test_script_is_regenerated_with_feedback_then_passes():
    stages, gh = FakeStages([1, 0]), FakeGitHub([("A Arte da Guerra", "Backlog")])
    assert run_daily(stages, gh).status == "scheduled"
    assert stages.feedbacks == ["", "- corrija"]


def test_blocked_after_max_attempts_never_renders_or_uploads():
    stages, gh = FakeStages([1, 1]), FakeGitHub([("A Arte da Guerra", "Backlog")])
    result = run_daily(stages, gh)
    assert result.status == "blocked"
    assert "render" not in stages.calls and "publish" not in stages.calls
    assert gh.statuses() == ["Em produção", "Bloqueado"]
    assert "Bloqueado pela revisão" in gh.notes()[-1]
    assert load_script("a-arte-da-guerra").status == "draft"


def test_technical_failure_marks_blocked_and_raises():
    stages, gh = FakeStages([0]), FakeGitHub([("A Arte da Guerra", "Backlog")])
    fake = stages.stages()
    fake["render"] = lambda slug, **kw: (_ for _ in ()).throw(RuntimeError("chromium caiu"))
    d = daily.Daily(CFG, stages=fake)
    with pytest.raises(RuntimeError, match="chromium"):
        d.run(Backlog(CFG, transport=gh))
    assert gh.statuses()[-1] == "Bloqueado" and "Falha técnica" in gh.notes()[-1]


def test_empty_backlog_is_idle():
    assert run_daily(FakeStages([]), FakeGitHub([("Feito", "Agendado")])).status == "idle"


def test_already_published_book_is_skipped_even_with_another_title(tmp_root):
    """Card antigo "[Criar vídeo] A Arte de Guerra" não pode gerar outro vídeo de A Arte da Guerra."""
    out = tmp_root / "a-arte-da-guerra" / "out"
    out.mkdir(parents=True)
    (out / "published.json").write_text('{"main": {"video_id": "C4ybXbSEJz8"}}', encoding="utf-8")
    stages = FakeStages([0])
    gh = FakeGitHub(
        [
            ("[Criar vídeo] A Arte de Guerra", "Backlog"),
            ("A Arte da Guerra — Sun Tzu", "Backlog"),
            ("Hábitos Atômicos — James Clear", "Backlog"),
        ]
    )
    result = run_daily(stages, gh)
    assert result.slug == "habitos-atomicos"
    assert gh.statuses() == ["Agendado", "Agendado", "Em produção", "Agendado"]
    assert "já foi publicado" in gh.notes()[0]


def test_book_key_ignores_prefix_accents_and_prepositions():
    from lem.backlog import book_key

    assert book_key("[Criar vídeo] A Arte de Guerra") == book_key("A Arte da Guerra") == "arte-guerra"
    assert book_key("Meditações") == book_key("meditacoes")


def test_requested_book_outside_backlog_gets_a_card_and_affiliate_link():
    """--book fora do backlog: cria o card, segue o fluxo do Project e grava o link de afiliado."""
    stages, gh = FakeStages([0]), FakeGitHub([("Hábitos Atômicos — James Clear", "Backlog")])
    d = daily.Daily(
        CFG,
        stages=stages.stages(),
        now=datetime(2026, 11, 28, 18, 0, tzinfo=UTC),
        affiliate_link="https://amzn.to/abc",
    )
    result = d.run(Backlog(CFG, transport=gh), book="A Arte da Guerra — Sun Tzu")
    assert result.slug == "a-arte-da-guerra" and result.status == "scheduled"
    added = [v for q, v in gh.calls if "addProjectV2DraftIssue" in q]
    assert added[0]["title"] == "A Arte da Guerra — Sun Tzu"
    assert gh.statuses() == ["Em produção", "Agendado"]
    assert "https://youtu.be/abc123" in gh.notes()[-1]  # nota gravada no rascunho recém-criado
    from lem.io import load_book

    assert load_book("a-arte-da-guerra").affiliate_link == "https://amzn.to/abc"


def test_requested_book_reuses_existing_card():
    stages, gh = FakeStages([0]), FakeGitHub([("A Arte da Guerra — Sun Tzu", "Agendado")])
    d = daily.Daily(CFG, stages=stages.stages(), now=datetime(2026, 11, 28, 18, 0, tzinfo=UTC))
    d.run(Backlog(CFG, transport=gh), book="A Arte da Guerra")
    assert not [q for q, _ in gh.calls if "addProjectV2DraftIssue" in q]
    assert gh.statuses() == ["Em produção", "Agendado"]


def test_requested_book_runs_even_without_project_access():
    stages = FakeStages([0])

    def broken(query, variables):
        raise RuntimeError("token sem escopo project")

    d = daily.Daily(CFG, stages=stages.stages(), now=datetime(2026, 11, 28, 18, 0, tzinfo=UTC))
    assert d.run(Backlog(CFG, transport=broken), book="A Arte da Guerra").status == "scheduled"


def test_card_link_and_cover_colors_go_to_book_yaml():
    """Card com link comum da Amazon + print: buy_link limpo, cores da capa e nada de aviso de afiliado."""
    from test_cover import CARD, fake_cover

    from lem.io import load_book

    stages = FakeStages([0])

    class CardGitHub(FakeGitHub):
        def __call__(self, query, variables):
            data = super().__call__(query, variables)
            if "items(first" in query:
                data["node"]["items"]["nodes"][0]["content"]["body"] = CARD
            return data

    gh = CardGitHub([("O Poder do Hábito — Charles Duhigg", "Backlog")])
    asked: list[str] = []
    d = daily.Daily(
        CFG,
        stages=stages.stages(),
        now=datetime(2026, 11, 28, 18, 0, tzinfo=UTC),
        fetch_cover=lambda code: asked.append(code) or fake_cover((254, 221, 63), (230, 30, 50), (20, 20, 20)),
    )
    assert d.run(Backlog(CFG, transport=gh)).status == "scheduled"
    book = load_book("o-poder-do-habito")
    assert asked == ["8539004119"]
    assert book.buy_link == "https://www.amazon.com.br/dp/8539004119" and book.affiliate_link is None
    assert book.cover_palette is not None and book.cover_palette.background.startswith("#F")
    # a mesma imagem vira a miniatura da capa no vídeo, e o ASIN fica para baixá-la de novo
    assert book.cover_asin == "8539004119"
    assert cover.image_path("o-poder-do-habito").exists()
