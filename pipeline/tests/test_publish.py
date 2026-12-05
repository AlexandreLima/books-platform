"""Etapa publish: plano, legenda .srt, cota, retry e upload com um serviço do YouTube falso (sem rede)."""

from __future__ import annotations

import json

import pytest

from lem.models import TimelineWord
from lem.stages import align, publish, shorts, timeline
from lem.stages.publish import QuotaLedger, caption_cues, srt_time, with_retry

SLUG = "a-arte-da-guerra"
CFG = {
    "whisper": {"aligner": "proportional"},
    "video": {"fps": 30},
    "music": {"library": "assets/music-que-nao-existe"},
    "youtube": {"privacy_status": "public", "category_id": "27", "default_language": "pt-BR", "synthetic_media": True},
}


class HttpError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"HTTP {status}")
        self.resp = type("Resp", (), {"status": status})()


class Call:
    def __init__(self, result, log, name) -> None:
        self.result, self.log, self.name = result, log, name

    def execute(self):
        self.log.append(self.name)
        return self.result


class InsertRequest:
    """Simula o upload resumable: 1 erro 503, um bloco parcial e a resposta final."""

    def __init__(self, video_id: str, log) -> None:
        self.steps = [HttpError(503), (0.5, None), (1.0, {"id": video_id})]
        self.log = log

    def next_chunk(self):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


class FakeYouTube:
    def __init__(self) -> None:
        self.log: list[str] = []
        self.bodies: list[dict] = []
        self.n = 0

    def videos(self):
        yt = self

        class V:
            def insert(self, part, body, media_body):
                yt.n += 1
                yt.bodies.append(body)
                yt.log.append("videos.insert")
                return InsertRequest(f"vid{yt.n}", yt.log)

        return V()

    def thumbnails(self):
        log = self.log

        class T:
            def set(self, videoId, media_body):
                return Call({}, log, f"thumbnails.set:{videoId}")

        return T()

    def captions(self):
        log = self.log

        class C:
            def insert(self, part, body, media_body):
                return Call({}, log, f"captions.insert:{body['snippet']['videoId']}")

        return C()


def fake_media(path, mimetype, resumable=False):
    return (str(path), mimetype, resumable)


@pytest.fixture
def ready_project(narrated_project):
    align.run(SLUG, cfg=CFG)
    timeline.run(SLUG, cfg=CFG)
    shorts.run(SLUG, cfg=CFG, render=False)
    out = narrated_project / "out"
    (out / "video.mp4").write_bytes(b"mp4")
    for n in (1, 2, 3):
        (out / f"thumb-{n}.png").write_bytes(b"png")
    for sid in ("short1", "short2"):
        (out / f"short-{sid}.mp4").write_bytes(b"mp4")
    meta = {
        "main": {
            "titles": ["Título A", "Título B", "Título C"],
            "selected_title": 1,
            "description": "Descrição\n\n🎙️ Narração gerada por IA.",
            "tags": ["livros", "sun tzu"],
            "pinned_comment": "?",
            "community_poll": {"question": "?", "options": ["a", "b"]},
        },
        "shorts": [
            {"id": "short1", "title": "S1 #shorts", "description": "d1", "tags": ["livros"]},
            {"id": "short2", "title": "S2 #shorts", "description": "d2", "tags": ["livros"]},
        ],
    }
    (out / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return narrated_project


@pytest.fixture
def ledger(tmp_path):
    return QuotaLedger(tmp_path / "quota.json", day="2026-11-28")


def test_srt_helpers():
    assert srt_time(3725.5) == "01:02:05,500"
    words = [
        TimelineWord(text=t, start_frame=i * 10, end_frame=i * 10 + 8)
        for i, t in enumerate("Olá mundo. Tudo bem com você hoje meu caro amigo?".split())
    ]
    cues = caption_cues(words, 30)
    assert cues[0][2] == "Olá mundo."
    assert all(len(c[2].split()) <= 7 for c in cues)


def test_plan_forces_private_and_uses_selected_title(ready_project):
    plan = publish.build_plan(SLUG, CFG, thumbnail=2)
    main = plan[0]
    assert main.body["status"] == {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
    }
    assert main.body["snippet"]["title"] == "Título B"
    assert main.body["snippet"]["categoryId"] == "27"
    assert main.thumbnail.name == "thumb-2.png"
    srt = (ready_project / "out" / "captions.srt").read_text(encoding="utf-8")
    assert srt.startswith("1\n00:00:00,")
    assert len(plan) == 1


def test_plan_explains_missing_files(ready_project):
    (ready_project / "out" / "metadata.json").unlink()
    with pytest.raises(FileNotFoundError, match="metadata.json"):
        publish.build_plan(SLUG, CFG)


def test_dry_run_touches_nothing(ready_project, ledger):
    report = publish.run(SLUG, cfg=CFG, dry_run=True, include_shorts=True, ledger=ledger, youtube=object())
    assert [i.key for i in report.plan] == ["main", "short1", "short2"]
    assert not report.uploaded and not publish.published_path(SLUG).exists()


def test_upload_main_and_shorts_with_retry(ready_project, ledger):
    yt = FakeYouTube()
    sleeps: list[float] = []
    report = publish.run(
        SLUG, cfg=CFG, include_shorts=True, youtube=yt, media=fake_media, ledger=ledger, sleep=sleeps.append
    )
    assert report.uploaded == {"main": "vid1", "short1": "vid2", "short2": "vid3"}
    assert "thumbnails.set:vid1" in yt.log and "thumbnails.set:vid2" not in yt.log
    assert {"captions.insert:vid1", "captions.insert:vid2", "captions.insert:vid3"} <= set(yt.log)
    assert all(b["status"]["privacyStatus"] == "private" for b in yt.bodies)
    assert len(sleeps) == 3  # um 503 por upload, cada um com espera exponencial
    assert (ledger.inserts, ledger.units) == (3, 50 + 3 * 400)
    published = json.loads(publish.published_path(SLUG).read_text(encoding="utf-8"))
    assert published["main"]["url"] == "https://youtu.be/vid1"

    again = publish.run(SLUG, cfg=CFG, include_shorts=True, youtube=FakeYouTube(), media=fake_media, ledger=ledger)
    assert not again.uploaded and set(again.skipped) == {"main", "short1", "short2"}


def test_quota_guard(ready_project, tmp_path):
    full = QuotaLedger(tmp_path / "q.json", day="2026-11-28")
    full.add(units=9_800)
    with pytest.raises(RuntimeError, match="Cota diária"):
        publish.run(SLUG, cfg=CFG, youtube=FakeYouTube(), media=fake_media, ledger=full)


def test_retry_gives_up_on_client_errors():
    calls = []

    def fail():
        calls.append(1)
        raise HttpError(400)

    with pytest.raises(HttpError):
        with_retry(fail, sleep=lambda s: None)
    assert len(calls) == 1


def test_publish_refuses_unapproved(ready_project):
    path = ready_project / "script.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["status"] = "draft"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(PermissionError):
        publish.build_plan(SLUG, CFG)


def test_thumbnail_refused_is_a_warning_and_video_is_recorded(ready_project, ledger):
    """403 em thumbnails.set (canal não verificado) não pode perder o vídeo nem barrar os Shorts."""

    class NoThumbs(FakeYouTube):
        def thumbnails(self):
            outer = self

            class T:
                def set(self, videoId, media_body):  # noqa: N803
                    outer.log.append(f"thumbnails.set:{videoId}")

                    class R:
                        def execute(self):
                            raise HttpError(403)

                    return R()

            return T()

    report = publish.run(
        SLUG, cfg=CFG, include_shorts=True, youtube=NoThumbs(), media=fake_media, ledger=ledger, sleep=lambda s: None
    )
    assert set(report.uploaded) == {"main", "short1", "short2"}
    assert "youtube.com/verify" in report.warnings["main"][0]
    published = json.loads(publish.published_path(SLUG).read_text(encoding="utf-8"))
    assert published["main"]["video_id"] == report.uploaded["main"]
    assert published["main"]["warnings"] == report.warnings["main"]
    assert ledger.units == 3 * 400  # thumbnail recusada não conta na cota


def test_affiliate_marks_paid_promotion_on_main_and_shorts(ready_project):
    meta_path = ready_project / "out" / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["main"]["affiliate"] = True
    for short in meta["shorts"]:
        short["affiliate"] = True
    meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    plan = publish.build_plan(SLUG, CFG, include_shorts=True)
    assert all(u.body["paidProductPlacementDetails"] == {"hasPaidProductPlacement": True} for u in plan)
    off = {**CFG, "youtube": {**CFG.get("youtube", {}), "paid_promotion_with_affiliate": False}}
    assert all("paidProductPlacementDetails" not in u.body for u in publish.build_plan(SLUG, off, include_shorts=True))


def test_no_affiliate_no_paid_promotion(ready_project):
    assert all("paidProductPlacementDetails" not in u.body for u in publish.build_plan(SLUG, CFG, include_shorts=True))


def test_short_cover_goes_as_short_thumbnail(ready_project, ledger):
    (ready_project / "out" / "short-short1-cover.jpg").write_bytes(b"jpg")
    plan = publish.build_plan(SLUG, CFG, include_shorts=True)
    short1, short2 = plan[1], plan[2]
    assert short1.thumbnail is not None and short1.thumbnail.name == "short-short1-cover.jpg"
    assert short2.thumbnail is None  # sem capa: o YouTube escolhe o quadro
    assert publish._image_type(short1.thumbnail) == "image/jpeg"
    assert publish._image_type(plan[0].thumbnail) == "image/png"


# --------------------------------------------------------------------------- séries e links (item 4)

PL_CFG = {**CFG, "youtube": {**CFG["youtube"], "playlists": {"enabled": True}}}


class PlaylistYouTube(FakeYouTube):
    def __init__(self) -> None:
        super().__init__()
        self.playlist_bodies: list[dict] = []
        self.items: list[dict] = []

    def playlists(self):
        yt = self

        class P:
            def insert(self, part, body):
                yt.playlist_bodies.append(body)
                return type("R", (), {"execute": lambda self: {"id": "PL1"}})()

        return P()

    def playlistItems(self):  # noqa: N802 - nome da API do Google
        yt = self

        class Items:
            def insert(self, part, body):
                yt.items.append(body)
                return type("R", (), {"execute": lambda self: {}})()

        return Items()


def test_series_matching():
    from lem import playlists

    assert playlists.series_for("O Poder do Hábito", "produtividade", PL_CFG) == "Hábitos"
    assert playlists.series_for("Essencialismo", "produtividade", PL_CFG) == "Produtividade e foco"
    assert playlists.series_for("A Arte da Guerra", "estratégia", PL_CFG) == "Estratégia e poder"
    assert playlists.series_for("Livro X", "culinária", PL_CFG) == "Desenvolvimento pessoal"


def test_main_goes_to_series_playlist_and_shorts_link_main(ready_project, ledger):
    from lem import playlists

    yt = PlaylistYouTube()
    report = publish.run(
        SLUG, cfg=PL_CFG, include_shorts=True, youtube=yt, media=fake_media, ledger=ledger, sleep=lambda s: None
    )
    assert not report.warnings
    assert yt.playlist_bodies[0]["snippet"]["title"] == "Resumos de livros: Estratégia e poder"
    assert yt.items[0]["snippet"] == {"playlistId": "PL1", "resourceId": {"kind": "youtube#video", "videoId": "vid1"}}
    assert playlists.load_state() == {"Estratégia e poder": "PL1"}
    published = json.loads(publish.published_path(SLUG).read_text(encoding="utf-8"))
    assert published["main"]["playlist_id"] == "PL1"
    # Shorts sobem depois do longo, com o link dele no topo da descrição
    assert yt.bodies[1]["snippet"]["description"].startswith("▶ Vídeo completo: https://youtu.be/vid1")
    assert ledger.units == 50 + 3 * 400 + 2 * 50

    # na próxima vez a série já tem playlist: o link entra na descrição do vídeo principal
    plan = publish.build_plan(SLUG, PL_CFG)
    assert (
        "📚 Mais livros da série Estratégia e poder: https://www.youtube.com/playlist?list=PL1"
        in (plan[0].body["snippet"]["description"])
    )


def test_playlist_failure_is_only_a_warning(ready_project, ledger):
    class Broken(PlaylistYouTube):
        def playlists(self):
            raise HttpError(403)

    report = publish.run(SLUG, cfg=PL_CFG, youtube=Broken(), media=fake_media, ledger=ledger, sleep=lambda s: None)
    assert report.uploaded == {"main": "vid1"}
    assert any("playlist" in w for w in report.warnings["main"])


def test_playlists_off_by_default(ready_project, ledger):
    yt = PlaylistYouTube()
    publish.run(SLUG, cfg=CFG, youtube=yt, media=fake_media, ledger=ledger, sleep=lambda s: None)
    assert not yt.items and not yt.playlist_bodies
