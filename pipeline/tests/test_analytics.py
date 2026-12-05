"""lem analytics: leitura dos vídeos enviados, consultas (API falsa), quedas por cena e relatório."""

from __future__ import annotations

import json
from datetime import date

from lem import analytics, config

SLUG = "a-arte-da-guerra"


class _Req:
    def __init__(self, resp):
        self._resp = resp

    def execute(self):
        if isinstance(self._resp, Exception):
            raise self._resp
        return self._resp


class FakeAnalytics:
    """Responde como a YouTube Analytics API v2; recusa as métricas em `refuse`."""

    def __init__(self, refuse: set[str] | None = None):
        self.refuse = refuse or set()
        self.calls: list[dict] = []

    def reports(self):
        return self

    def query(self, **kw):
        self.calls.append(kw)
        dims, metrics = kw.get("dimensions"), kw["metrics"]
        if metrics in self.refuse:
            return _Req(RuntimeError("400 métrica não liberada"))
        if dims == "elapsedVideoTimeRatio":
            curve = [(0.01, 1.0), (0.05, 0.8), (0.1, 0.75), (0.5, 0.6), (0.55, 0.4), (1.0, 0.25)]
            return _Req(
                {
                    "columnHeaders": [{"name": "elapsedVideoTimeRatio"}, {"name": "audienceWatchRatio"}],
                    "rows": [list(p) for p in curve],
                }
            )
        if dims == "insightTrafficSourceType":
            return _Req(
                {
                    "columnHeaders": [{"name": "insightTrafficSourceType"}, {"name": "views"}],
                    "rows": [["RELATED_VIDEO", 60], ["BROWSE", 30], ["SUBSCRIBER", 10]],
                }
            )
        names = metrics.split(",")
        values = {
            "views": 100,
            "averageViewPercentage": 35.0,
            "averageViewDuration": 140,
            "videoThumbnailImpressionsClickRate": 3.2,
            "engagedViews": 80,
        }
        return _Req({"columnHeaders": [{"name": n} for n in names], "rows": [[values.get(n, 1) for n in names]]})


class FakeData:
    def videos(self):
        return self

    def list(self, **kw):
        items = [
            {"id": i, "snippet": {"title": f"Título {i}"}, "contentDetails": {"duration": "PT6M40S"}}
            for i in kw["id"].split(",")
        ]
        return _Req({"items": items})


def _publish(slug: str, data: dict) -> None:
    out = config.PROJECTS_DIR / slug / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "published.json").write_text(json.dumps(data), encoding="utf-8")


def test_video_refs_reads_main_and_shorts():
    _publish(
        SLUG,
        {
            "main": {"video_id": "M1", "publish_at": "2026-12-01T10:00:00Z"},
            "short-1": {"video_id": "S1", "publish_at": "2026-12-01T10:00:00Z"},
            "sem-id": {"url": "x"},
        },
    )
    refs = analytics.video_refs()
    assert [(r.kind, r.video_id, r.publish_at) for r in refs if r.slug == SLUG] == [
        ("main", "M1", date(2026, 12, 1)),
        ("short-1", "S1", date(2026, 12, 1)),
    ]


def test_helpers():
    assert analytics.iso_duration("PT6M40S") == 400
    assert analytics.iso_duration("PT1H2S") == 3602
    assert analytics.iso_duration("") == 0
    curve = [(0.0, 100.0), (0.5, 50.0), (1.0, 20.0)]
    assert analytics.retention_at(curve, 0.25) == 75.0
    scenes = [{"id": "a", "narration": "um dois"}, {"id": "b", "narration": "tres quatro cinco seis"}]
    assert analytics.scene_at(scenes, 0.2)["id"] == "a"
    assert analytics.scene_at(scenes, 0.9)["id"] == "b"


def test_collect_skips_future_videos_and_survives_refused_metrics():
    refs = [
        analytics.VideoRef(SLUG, "main", "M1", date(2026, 11, 20)),
        analytics.VideoRef(SLUG, "short-1", "S1", date(2026, 11, 20)),
        analytics.VideoRef(SLUG, "main", "FUT", date(2026, 12, 10)),  # agendado, ainda privado
    ]
    yta = FakeAnalytics(refuse={"videoThumbnailImpressions"})
    reports, warnings = analytics.collect(yta, FakeData(), today=date(2026, 12, 3), refs=refs)

    assert [r.ref.video_id for r in reports] == ["M1", "S1"]
    main = reports[0]
    assert main.title == "Título M1" and main.duration_s == 400
    assert main.metrics["views"] == 100 and "videoThumbnailImpressions" not in main.metrics
    assert main.traffic["RELATED_VIDEO"] == 60
    assert any("videoThumbnailImpressions" in w for w in warnings)
    # janela: do dia da publicação até ontem
    assert yta.calls[0]["startDate"] == "2026-11-20" and yta.calls[0]["endDate"] == "2026-12-02"
    # maior queda: 55% do vídeo (−20 pts), localizada numa cena do roteiro
    top = main.drops[0]
    assert top["drop_pts"] == 20.0 and top["at"] == "3:40" and "scene" in top
    assert any("CTR" in a for a in main.alerts()) and any("assistem em média" in a for a in main.alerts())


def test_report_and_per_project_files():
    refs = [
        analytics.VideoRef(SLUG, "main", "M1", date(2026, 11, 20)),
        analytics.VideoRef(SLUG, "short-1", "S1", date(2026, 11, 20)),
    ]
    when = date(2026, 12, 3)
    reports, warnings = analytics.collect(FakeAnalytics(), FakeData(), today=when, refs=refs)

    paths = analytics.save_per_project(reports, when)
    data = json.loads(paths[0].read_text(encoding="utf-8"))
    assert data["collected_on"] == "2026-12-03" and len(data["videos"]) == 2

    md = analytics.render_report(reports, warnings, when, 28)
    assert "| Título M1 | 2026-11-20 | 100 | 80 |" in md
    assert "## Shorts" in md and "RELATED_VIDEO 60%" in md
    assert "CTR 3.2%" in md


def test_no_views_means_no_alerts_and_a_login_hint():
    refs = [analytics.VideoRef(SLUG, "main", "M1", date(2026, 11, 20))]
    reports, warnings = analytics.collect(FakeAnalytics(), FakeData(), today=date(2026, 12, 3), refs=refs)
    reports[0].metrics["views"] = 0
    assert reports[0].alerts() == []
    md = analytics.render_report(reports, warnings, date(2026, 12, 3), 28)
    assert "- Nenhum." in md and "canal certo" in md
