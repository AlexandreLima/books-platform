"""Etapa 11 (M7): upload SEMPRE privado para o YouTube via Data API v3.

- OAuth 2.0 (installed app flow): YT_CLIENT_SECRET_FILE (do Google Cloud) e YT_TOKEN_FILE (gravado aqui,
  fora do git, em .secrets/). Escopos: youtube.upload + youtube.force-ssl (legendas).
- Vídeo principal: título escolhido (metadata.json → main.selected_title), descrição, tags, categoria,
  idioma, `status.privacyStatus = "private"` (fixo; o config não muda isso),
  `status.containsSyntheticMedia` (youtube.synthetic_media) e `selfDeclaredMadeForKids = false`.
  Depois: thumbnail escolhida (thumbnails.set) e legenda .srt gerada do timeline (captions.insert).
- Shorts (opcional, --shorts): out/short-<id>.mp4 com o título/descrição de metadata.json e a legenda
  do timeline vertical. Se `lem shorts` gerou out/short-<id>-cover.jpg (a capa), ela vai como thumbnail do
  Short; se o YouTube recusar, vira só aviso (o 1º quadro do Short já é a capa).
- Upload resumable em blocos com retry exponencial (5xx, 429 e falhas de rede).
- Cota (padrão do Google): 100 videos.insert/dia num balde próprio + 10.000 unidades/dia para o resto
  (thumbnails.set = 50, captions.insert = 400). O uso do dia (horário do Pacífico) fica em
  .secrets/youtube-quota.json; o comando avisa e para antes de estourar.
- Agendamento (`publish_at`, usado pelo `lem daily`): o vídeo sobe privado com `status.publishAt`; o YouTube
  o torna público sozinho na data, a menos que alguém cancele no YouTube Studio (janela de veto).
- Idempotente: o que já subiu fica em out/published.json e não é enviado de novo.
"""

from __future__ import annotations

import json
import os
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from .. import cost, playlists
from ..config import ROOT, load_config, project_dir
from ..io import require_approved, write_json
from ..models import Timeline, TimelineWord
from .shorts import shorts_dir
from .timeline import timeline_path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
PRIVACY = "private"  # nunca muda: a publicação é manual, no YouTube Studio
INSERTS_PER_DAY, UNITS_PER_DAY = 100, 10_000
UNITS = {"thumbnails.set": 50, "captions.insert": 400}
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRIES = 8
CHUNK = 8 * 1024 * 1024
CAPTION_MAX_WORDS, CAPTION_MAX_S = 7, 3.5


# --------------------------------------------------------------------------- legendas


def srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def caption_cues(words: list[TimelineWord], fps: int) -> list[tuple[float, float, str]]:
    """Agrupa as palavras em blocos de até 7 palavras / 3,5 s, quebrando no fim de frase."""
    cues: list[tuple[float, float, str]] = []
    group: list[TimelineWord] = []
    for w in words:
        if group and (
            len(group) >= CAPTION_MAX_WORDS
            or (w.end_frame - group[0].start_frame) / fps > CAPTION_MAX_S
            or group[-1].text[-1:] in ".?!"
        ):
            cues.append((group[0].start_frame / fps, group[-1].end_frame / fps, " ".join(x.text for x in group)))
            group = []
        group.append(w)
    if group:
        cues.append((group[0].start_frame / fps, group[-1].end_frame / fps, " ".join(x.text for x in group)))
    return cues


def timeline_srt(tl: Timeline) -> str:
    words = [w for s in tl.scenes for w in s.words]
    blocks = [
        f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n"
        for i, (a, b, text) in enumerate(caption_cues(words, tl.fps), 1)
    ]
    return "\n".join(blocks)


# --------------------------------------------------------------------------- cota


def pacific_day(now: datetime | None = None) -> str:
    return (now or datetime.now(ZoneInfo("America/Los_Angeles"))).strftime("%Y-%m-%d")


class QuotaLedger:
    """Uso diário da cota do projeto no Google Cloud (zera à meia-noite do Pacífico)."""

    def __init__(self, path: Path, day: str | None = None) -> None:
        self.path = path
        self.day = day or pacific_day()
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        today = data.get(self.day, {})
        self.inserts = int(today.get("inserts", 0))
        self.units = int(today.get("units", 0))

    def check(self, inserts: int, units: int) -> str | None:
        if self.inserts + inserts > INSERTS_PER_DAY:
            return f"videos.insert: {self.inserts} usados hoje + {inserts} > {INSERTS_PER_DAY}/dia"
        if self.units + units > UNITS_PER_DAY:
            return f"unidades: {self.units} usadas hoje + {units} > {UNITS_PER_DAY}/dia"
        return None

    def add(self, *, inserts: int = 0, units: int = 0) -> None:
        self.inserts += inserts
        self.units += units
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.path, {self.day: {"inserts": self.inserts, "units": self.units}})


# --------------------------------------------------------------------------- plano


@dataclass
class Upload:
    key: str  # "main" ou o id do Short
    video: Path
    body: dict[str, Any]
    srt: Path | None
    thumbnail: Path | None = None

    @property
    def units(self) -> int:
        return (UNITS["thumbnails.set"] if self.thumbnail else 0) + (UNITS["captions.insert"] if self.srt else 0)


@dataclass
class PublishReport:
    plan: list[Upload]
    uploaded: dict[str, str] = field(default_factory=dict)  # key -> video id
    skipped: list[str] = field(default_factory=list)
    warnings: dict[str, list[str]] = field(default_factory=dict)  # key -> avisos (thumbnail/legenda)
    total_usd: float = 0.0

    @staticmethod
    def url(video_id: str) -> str:
        return f"https://youtu.be/{video_id}"


def published_path(slug: str) -> Path:
    return project_dir(slug) / "out" / "published.json"


def _status(yt: dict[str, Any], publish_at: str | None = None) -> dict[str, Any]:
    status: dict[str, Any] = {
        "privacyStatus": PRIVACY,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": bool(yt.get("synthetic_media", True)),
    }
    if publish_at:  # só vale com privacyStatus=private: o YouTube publica na data marcada
        status["publishAt"] = publish_at
    return status


def _paid_placement(yt: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any] | None:
    """Marca "inclui promoção paga" (paidProductPlacementDetails) quando há link de afiliado na descrição.

    A comissão do Amazon Associados é uma forma de endosso remunerado; o YouTube pede essa marcação além do
    aviso na descrição. Desligue com youtube.paid_promotion_with_affiliate: false.
    """
    if entry.get("affiliate") and yt.get("paid_promotion_with_affiliate", True):
        return {"hasPaidProductPlacement": True}
    return None


def _body(snippet: dict[str, Any], status: dict[str, Any], paid: dict[str, Any] | None) -> dict[str, Any]:
    body = {"snippet": snippet, "status": status}
    if paid:
        body["paidProductPlacementDetails"] = paid
    return body


def _snippet(title: str, description: str, tags: list[str], yt: dict[str, Any]) -> dict[str, Any]:
    lang = yt.get("default_language", "pt-BR")
    return {
        "title": title[:100],
        "description": description[:5000],
        "tags": tags,
        "categoryId": str(yt.get("category_id", "27")),
        "defaultLanguage": lang,
        "defaultAudioLanguage": lang,
    }


def _series(slug: str, cfg: dict[str, Any]) -> tuple[str, str | None]:
    """(série do livro, id da playlist dela se já existe)."""
    from ..io import load_book

    book = load_book(slug)
    serie = playlists.series_for(book.title, book.category, cfg)
    return serie, playlists.load_state().get(serie)


def full_video_line(url: str) -> str:
    return f"▶ Vídeo completo: {url}"


def link_short_to_main(item: Upload, main_url: str) -> None:
    """Põe o link do vídeo completo no topo da descrição do Short (o vídeo longo sobe antes)."""
    snippet = item.body["snippet"]
    line = full_video_line(main_url)
    if line not in snippet["description"]:
        snippet["description"] = f"{line}\n\n{snippet['description']}"[:5000]


def add_to_series_playlist(
    youtube: Any, slug: str, video_id: str, cfg: dict[str, Any], ledger: QuotaLedger
) -> tuple[str | None, list[str]]:
    """Coloca o vídeo principal na playlist da série. Devolve (id da playlist, avisos)."""
    if not playlists.settings(cfg)["enabled"]:
        return None, []
    try:
        serie, _ = _series(slug, cfg)
        playlist_id, created = playlists.ensure_playlist(youtube, serie, cfg)
        if created:
            ledger.add(units=playlists.INSERT_UNITS)
        with_retry(lambda: playlists.add_video(youtube, playlist_id, video_id))
        ledger.add(units=playlists.INSERT_UNITS)
        return playlist_id, []
    except Exception as e:  # noqa: BLE001 - o tipo vem da lib do Google
        return None, [f"vídeo fora da playlist da série ({_reason(e)}). Adicione no YouTube Studio."]


def build_plan(
    slug: str,
    cfg: dict[str, Any],
    *,
    thumbnail: int = 1,
    include_shorts: bool = False,
    publish_at: str | None = None,
) -> list[Upload]:
    require_approved(slug)
    out = project_dir(slug) / "out"
    yt = cfg.get("youtube", {})
    meta_path = out / "metadata.json"
    missing = [p for p in (out / "video.mp4", meta_path, timeline_path(slug)) if not p.exists()]
    thumb = out / f"thumb-{thumbnail}.png"
    if not thumb.exists():
        missing.append(thumb)
    if missing:
        names = ", ".join(str(p.relative_to(project_dir(slug))) for p in missing)
        raise FileNotFoundError(
            f"Falta {names}. Rode antes: lem render / lem timeline / lem thumbnails / lem metadata {slug}"
        )
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    main = meta["main"]
    title = main["titles"][int(main.get("selected_title", 0))]
    description = main["description"]
    if playlists.settings(cfg)["enabled"]:  # série que já tem playlist: link dela na descrição
        line = playlists.description_line(*_series(slug, cfg))
        if line and line not in description:
            description = f"{description}\n\n{line}"

    tl = Timeline.model_validate_json(timeline_path(slug).read_text(encoding="utf-8"))
    srt = out / "captions.srt"
    srt.write_text(timeline_srt(tl), encoding="utf-8")
    plan = [
        Upload(
            "main",
            out / "video.mp4",
            _body(
                _snippet(title, description, main["tags"], yt),
                _status(yt, publish_at),
                _paid_placement(yt, main),
            ),
            srt,
            thumb,
        )
    ]
    if include_shorts:
        for short in meta.get("shorts", []):
            video = out / f"short-{short['id']}.mp4"
            tl_file = shorts_dir(slug) / f"{short['id']}.json"
            if not video.exists() or not tl_file.exists():
                raise FileNotFoundError(f"Falta {video.name} ou o timeline do Short. Rode: lem shorts {slug}")
            short_srt = out / f"captions-{short['id']}.srt"
            short_srt.write_text(timeline_srt(Timeline.model_validate_json(tl_file.read_text("utf-8"))), "utf-8")
            snippet = _snippet(short["title"], short["description"], short["tags"], yt)
            body = _body(snippet, _status(yt, publish_at), _paid_placement(yt, short))
            # capa do Short (lem shorts); sem ela, o YouTube escolhe o quadro
            short_cover = out / f"short-{short['id']}-cover.jpg"
            plan.append(Upload(short["id"], video, body, short_srt, short_cover if short_cover.exists() else None))
    return plan


# --------------------------------------------------------------------------- API


def _image_type(path: Path) -> str:
    return "image/jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "image/png"


def _env_path(name: str, default: str) -> Path:
    value = os.environ.get(name, default)
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def youtube_service(interactive: bool = False) -> Any:  # pragma: no cover - depende de rede e de credenciais
    """Serviço do YouTube com o token de upload. `interactive` (lem youtube-login): token vencido ou revogado
    abre o login no navegador; sem ele (Actions), o erro diz como renovar o token."""
    try:
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as e:
        raise RuntimeError("O upload precisa das libs do Google. Rode: cd pipeline && uv sync --extra youtube") from e

    load_config()  # carrega o .env
    secret = _env_path("YT_CLIENT_SECRET_FILE", ".secrets/client_secret.json")
    token = _env_path("YT_TOKEN_FILE", ".secrets/youtube_token.json")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError as e:
            if not interactive:
                raise RuntimeError(
                    "O token do YouTube venceu ou foi revogado (invalid_grant). No Mac: cd pipeline && "
                    "uv run lem youtube-login; depois gh secret set YT_TOKEN_JSON < .secrets/youtube_token.json. "
                    "Para não vencer a cada 7 dias, publique o app OAuth no Google Cloud (sair do modo Teste)."
                ) from e
            creds = None  # login novo no navegador
    if not creds or not creds.valid:
        if not interactive and token.exists():
            raise RuntimeError("Token do YouTube inválido. No Mac: cd pipeline && uv run lem youtube-login")
        if not secret.exists():
            raise FileNotFoundError(
                f"{secret} não existe. Baixe o JSON do cliente OAuth (app para computador) no Google Cloud "
                "e aponte YT_CLIENT_SECRET_FILE para ele (docs/04-guia-passo-a-passo.md, fase 4)."
            )
        creds = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def media_file(path: Path, mimetype: str, resumable: bool = False) -> Any:  # pragma: no cover - lib externa
    from googleapiclient.http import MediaFileUpload

    if resumable:
        return MediaFileUpload(str(path), mimetype=mimetype, chunksize=CHUNK, resumable=True)
    return MediaFileUpload(str(path), mimetype=mimetype)


def _status_code(error: Exception) -> int | None:
    resp = getattr(error, "resp", None)
    status = getattr(resp, "status", None)
    return int(status) if status is not None else None


def _retryable(error: Exception) -> bool:
    if isinstance(error, (ConnectionError, TimeoutError)):
        return True
    return _status_code(error) in RETRY_STATUS


def with_retry(fn: Callable[[], Any], *, sleep: Callable[[float], None] = time.sleep) -> Any:
    for attempt in range(MAX_RETRIES + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - o tipo vem da lib do Google
            if attempt == MAX_RETRIES or not _retryable(e):
                raise
            sleep(min(64.0, 2**attempt) + random.random())
    raise AssertionError("inalcançável")


def resumable_upload(request: Any, *, sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Envia em blocos; cada bloco com retry exponencial. Devolve a resposta final da API."""
    response = None
    while response is None:
        _, response = with_retry(request.next_chunk, sleep=sleep)
    return response


def upload_video(youtube: Any, item: Upload, ledger: QuotaLedger, *, media=media_file, sleep=time.sleep) -> str:
    request = youtube.videos().insert(
        part=",".join(item.body),  # snippet,status[,paidProductPlacementDetails]
        body=item.body,
        media_body=media(item.video, "video/mp4", resumable=True),
    )
    response = resumable_upload(request, sleep=sleep)
    ledger.add(inserts=1)
    return response["id"]


def _reason(error: Exception) -> str:
    code = _status_code(error)
    return f"HTTP {code}: {error}" if code else str(error)


def attach_extras(
    youtube: Any, video_id: str, item: Upload, ledger: QuotaLedger, *, media=media_file, sleep=time.sleep
) -> list[str]:
    """Thumbnail e legenda. Uma falha aqui vira aviso: o vídeo já subiu e não pode ser reenviado.

    Ex.: canal sem verificação por telefone recebe 403 em thumbnails.set.
    """
    warnings: list[str] = []
    if item.thumbnail:
        try:
            with_retry(
                youtube.thumbnails()
                .set(videoId=video_id, media_body=media(item.thumbnail, _image_type(item.thumbnail)))
                .execute,
                sleep=sleep,
            )
            ledger.add(units=UNITS["thumbnails.set"])
        except Exception as e:  # noqa: BLE001 - o tipo vem da lib do Google
            hint = " Verifique o canal em https://www.youtube.com/verify." if _status_code(e) == 403 else ""
            warnings.append(f"thumbnail não enviada ({_reason(e)}).{hint} Coloque-a no YouTube Studio.")
    if item.srt:
        body = {"snippet": {"videoId": video_id, "language": "pt-BR", "name": "Português", "isDraft": False}}
        try:
            with_retry(
                youtube.captions()
                .insert(part="snippet", body=body, media_body=media(item.srt, "application/octet-stream"))
                .execute,
                sleep=sleep,
            )
            ledger.add(units=UNITS["captions.insert"])
        except Exception as e:  # noqa: BLE001
            warnings.append(f"legenda não enviada ({_reason(e)}). Suba {item.srt.name} no YouTube Studio.")
    return warnings


def run(
    slug: str,
    *,
    cfg: dict[str, Any] | None = None,
    thumbnail: int = 1,
    include_shorts: bool = False,
    dry_run: bool = False,
    publish_at: str | None = None,
    youtube: Any = None,
    media=media_file,
    ledger: QuotaLedger | None = None,
    sleep=time.sleep,
) -> PublishReport:
    cfg = cfg or load_config()
    plan = build_plan(slug, cfg, thumbnail=thumbnail, include_shorts=include_shorts, publish_at=publish_at)
    pub_path = published_path(slug)
    published = json.loads(pub_path.read_text(encoding="utf-8")) if pub_path.exists() else {}
    report = PublishReport(plan)
    todo = []
    for item in plan:
        if item.key in published:
            report.skipped.append(item.key)
        else:
            todo.append(item)

    ledger = ledger or QuotaLedger(ROOT / ".secrets" / "youtube-quota.json")
    if problem := ledger.check(len(todo), sum(i.units for i in todo)):
        raise RuntimeError(f"Cota diária do YouTube estouraria ({problem}). Tente depois da meia-noite do Pacífico.")
    cost_path = project_dir(slug) / "cost.json"
    if dry_run or not todo:
        report.total_usd = _total_usd(cost_path)
        return report

    youtube = youtube or youtube_service()
    for item in todo:
        main_url = published.get("main", {}).get("url")
        if item.key != "main" and main_url:
            link_short_to_main(item, main_url)
        video_id = upload_video(youtube, item, ledger, media=media, sleep=sleep)
        published[item.key] = {"video_id": video_id, "url": report.url(video_id), "privacy": PRIVACY}
        if publish_at:
            published[item.key]["publish_at"] = publish_at
        write_json(pub_path, published)  # grava logo após o upload: nada que falhe depois reenvia o vídeo
        report.uploaded[item.key] = video_id
        warnings = attach_extras(youtube, video_id, item, ledger, media=media, sleep=sleep)
        if item.key == "main":
            playlist_id, pl_warnings = add_to_series_playlist(youtube, slug, video_id, cfg, ledger)
            warnings += pl_warnings
            if playlist_id:
                published["main"]["playlist_id"] = playlist_id
                write_json(pub_path, published)
        if warnings:
            published[item.key]["warnings"] = warnings
            write_json(pub_path, published)
            report.warnings[item.key] = warnings
    cost.record(slug, "publish", "youtube", 0.0, videos=len(report.uploaded))
    report.total_usd = _total_usd(cost_path)
    return report


def _total_usd(cost_path: Path) -> float:
    if not cost_path.exists():
        return 0.0
    return float(json.loads(cost_path.read_text(encoding="utf-8")).get("total_usd", 0.0))
