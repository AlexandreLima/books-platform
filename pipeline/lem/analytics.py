"""Métricas reais do canal (YouTube Analytics API v2), para decidir roteiro, thumbs e Shorts com dados.

`lem analytics` lê os vídeos já enviados (projects/*/out/published.json) e grava:
- projects/<slug>/analytics.json: números de cada vídeo (principal e Shorts), curva de retenção, maiores quedas
  (com a cena do roteiro em que acontecem) e fontes de tráfego. É o arquivo que a skill /analisar-metricas e o
  agente analista-canal leem.
- reports/analytics/<data>.md: relatório da semana com alertas (CTR, retenção aos 30 s, % assistida).

Login separado do upload: token próprio (YT_ANALYTICS_TOKEN_FILE, escopos só de leitura), criado com
`lem youtube-login --analytics`. Assim o token do upload diário nunca é trocado nem perde permissão.

Métricas que a API pode não liberar para o canal (impressões, CTR, views engajadas) são pedidas uma a uma; se
a API recusar, o relatório diz "—" e segue. "Assistiu vs. passou" dos Shorts só existe no YouTube Studio.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from . import config
from .io import write_json

SCOPES = [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube.readonly",
]
BASE_METRICS = [
    "views",
    "estimatedMinutesWatched",
    "averageViewDuration",
    "averageViewPercentage",
    "likes",
    "comments",
    "shares",
    "subscribersGained",
]
# Pedidas uma a uma: nem todo canal/versão da API libera estas.
OPTIONAL_METRICS = ["engagedViews", "videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"]

# Referências aproximadas (skill analisar-metricas).
CTR_LOW = 4.0
RET30_LOW = 60.0
AVG_PCT_LOW = 40.0


@dataclass(frozen=True)
class VideoRef:
    slug: str
    kind: str  # "main" | "short-1" | "short-2" ...
    video_id: str
    publish_at: date | None


@dataclass
class VideoReport:
    ref: VideoRef
    title: str = ""
    duration_s: int = 0
    metrics: dict[str, float] = field(default_factory=dict)
    retention: list[tuple[float, float]] = field(default_factory=list)  # (fração do vídeo, % da audiência)
    drops: list[dict[str, Any]] = field(default_factory=list)
    traffic: dict[str, float] = field(default_factory=dict)

    @property
    def retention_30s(self) -> float | None:
        return retention_at(self.retention, 30 / self.duration_s) if self.duration_s > 30 and self.retention else None

    def alerts(self) -> list[str]:
        out: list[str] = []
        if not self.metrics.get("views"):  # sem views (ou ainda sem dados): nada a interpretar
            return out
        ctr = self.metrics.get("videoThumbnailImpressionsClickRate")
        if self.ref.kind == "main" and ctr is not None and ctr < CTR_LOW:
            out.append(f"CTR {ctr:.1f}% (< {CTR_LOW:.0f}%): título/thumb não estão convencendo")
        r30 = self.retention_30s
        if r30 is not None and r30 < RET30_LOW:
            out.append(f"retenção aos 30 s {r30:.0f}% (< {RET30_LOW:.0f}%): o gancho falhou")
        avg = self.metrics.get("averageViewPercentage")
        if self.ref.kind == "main" and avg is not None and avg < AVG_PCT_LOW:
            out.append(f"assistem em média {avg:.0f}% (< {AVG_PCT_LOW:.0f}%)")
        return out

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": self.ref.kind,
            "video_id": self.ref.video_id,
            "title": self.title,
            "publish_at": self.ref.publish_at.isoformat() if self.ref.publish_at else None,
            "duration_s": self.duration_s,
            "metrics": self.metrics,
            "retention_30s": self.retention_30s,
            "retention": [[round(x, 3), round(y, 1)] for x, y in self.retention],
            "drops": self.drops,
            "traffic": self.traffic,
            "alerts": self.alerts(),
        }


# --- leitura dos vídeos enviados -----------------------------------------------------------------


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()
    except ValueError:
        return None


def video_refs(projects_dir: Path | None = None) -> list[VideoRef]:
    """Vídeos com upload feito (principal e Shorts), na ordem dos slugs."""
    refs: list[VideoRef] = []
    for pub in sorted((projects_dir or config.PROJECTS_DIR).glob("*/out/published.json")):
        try:
            data = json.loads(pub.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        slug = pub.parent.parent.name
        for kind, item in data.items() if isinstance(data, dict) else []:
            if isinstance(item, dict) and item.get("video_id"):
                refs.append(VideoRef(slug, kind, str(item["video_id"]), _parse_date(item.get("publish_at"))))
    return refs


# --- consultas -----------------------------------------------------------------------------------


def _rows(resp: dict[str, Any]) -> tuple[list[str], list[list[Any]]]:
    headers = [h["name"] for h in resp.get("columnHeaders", [])]
    return headers, resp.get("rows", []) or []


def _query(yta: Any, **kwargs: Any) -> dict[str, Any]:
    return yta.reports().query(ids="channel==MINE", **kwargs).execute()


def video_metrics(yta: Any, video_id: str, start: date, end: date) -> tuple[dict[str, float], list[str]]:
    """Métricas do período. Devolve também as métricas opcionais que a API recusou."""
    common = {"startDate": start.isoformat(), "endDate": end.isoformat(), "filters": f"video=={video_id}"}
    headers, rows = _rows(_query(yta, metrics=",".join(BASE_METRICS), **common))
    metrics = {h: float(v) for h, v in zip(headers, rows[0], strict=False)} if rows else {}
    refused: list[str] = []
    for name in OPTIONAL_METRICS:
        try:
            h, r = _rows(_query(yta, metrics=name, **common))
        except Exception:  # noqa: BLE001 - HttpError 400: métrica não liberada para o canal
            refused.append(name)
            continue
        if r:
            metrics[h[0]] = float(r[0][0])
    return metrics, refused


def retention_curve(yta: Any, video_id: str, start: date, end: date) -> list[tuple[float, float]]:
    """Curva de retenção: (fração do vídeo 0–1, % de quem começou que ainda assiste)."""
    resp = _query(
        yta,
        startDate=start.isoformat(),
        endDate=end.isoformat(),
        metrics="audienceWatchRatio",
        dimensions="elapsedVideoTimeRatio",
        filters=f"video=={video_id}",
        sort="elapsedVideoTimeRatio",
    )
    _, rows = _rows(resp)
    return [(float(x), float(y) * 100) for x, y in rows]


def traffic_sources(yta: Any, video_id: str, start: date, end: date) -> dict[str, float]:
    resp = _query(
        yta,
        startDate=start.isoformat(),
        endDate=end.isoformat(),
        metrics="views",
        dimensions="insightTrafficSourceType",
        filters=f"video=={video_id}",
        sort="-views",
    )
    _, rows = _rows(resp)
    return {str(src): float(v) for src, v in rows}


def video_details(yt: Any, ids: list[str]) -> dict[str, tuple[str, int]]:
    """video_id -> (título atual, duração em s). 1 unidade de cota a cada 50 vídeos."""
    out: dict[str, tuple[str, int]] = {}
    for i in range(0, len(ids), 50):
        resp = yt.videos().list(part="snippet,contentDetails", id=",".join(ids[i : i + 50])).execute()
        for item in resp.get("items", []):
            dur = iso_duration(item.get("contentDetails", {}).get("duration", ""))
            out[item["id"]] = (item.get("snippet", {}).get("title", ""), dur)
    return out


# --- análise -------------------------------------------------------------------------------------


def iso_duration(value: str) -> int:
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not m:
        return 0
    h, mi, s = (int(g or 0) for g in m.groups())
    return h * 3600 + mi * 60 + s


def retention_at(curve: list[tuple[float, float]], ratio: float) -> float | None:
    """% da audiência no ponto `ratio` do vídeo (interpolação linear)."""
    if not curve:
        return None
    for (x0, y0), (x1, y1) in zip(curve, curve[1:], strict=False):
        if x0 <= ratio <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (ratio - x0) / (x1 - x0)
    return curve[-1][1] if ratio > curve[-1][0] else curve[0][1]


def scene_at(scenes: list[dict[str, Any]], ratio: float) -> dict[str, Any] | None:
    """Cena do roteiro no ponto `ratio` do vídeo, estimada pela proporção de palavras narradas."""
    words = [len(f"{s.get('narration', '')} {s.get('reveal_narration') or ''}".split()) for s in scenes]
    total = sum(words)
    if not total:
        return None
    acc = 0
    for scene, n in zip(scenes, words, strict=False):
        acc += n
        if ratio <= acc / total:
            return scene
    return scenes[-1]


def biggest_drops(
    curve: list[tuple[float, float]],
    duration_s: int,
    scenes: list[dict[str, Any]] | None = None,
    top: int = 3,
    skip_first: float = 0.02,
) -> list[dict[str, Any]]:
    """Maiores quedas entre pontos vizinhos da curva (ignora o 1º instante, que sempre cai)."""
    steps = [
        (x1, y0 - y1) for (x0, y0), (x1, y1) in zip(curve, curve[1:], strict=False) if x0 >= skip_first and y0 > y1
    ]
    out: list[dict[str, Any]] = []
    for x, drop in sorted(steps, key=lambda t: t[1], reverse=True)[:top]:
        sec = round(x * duration_s)
        item: dict[str, Any] = {"at_s": sec, "at": f"{sec // 60}:{sec % 60:02d}", "drop_pts": round(drop, 1)}
        scene = scene_at(scenes or [], x) if scenes else None
        if scene:
            item["scene"] = f"{scene.get('id', '?')} ({scene.get('type', '?')})"
        out.append(item)
    return out


def _load_scenes(slug: str) -> list[dict[str, Any]]:
    path = config.PROJECTS_DIR / slug / "script.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    scenes = data.get("scenes", []) if isinstance(data, dict) else []
    return [s for s in scenes if isinstance(s, dict)]


def _short_scenes(slug: str, kind: str) -> list[dict[str, Any]] | None:
    """Cenas de um Short (gancho + cenas reaproveitadas), para localizar as quedas."""
    try:
        data = json.loads((config.PROJECTS_DIR / slug / "script.json").read_text(encoding="utf-8"))
        idx = int(kind.split("-")[1]) - 1
        spec = data["shorts"][idx]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None
    by_id = {s.get("id"): s for s in _load_scenes(slug)}
    hook = {"id": "gancho", "type": "hook", "narration": spec.get("hook_narration", "")}
    return [hook] + [by_id[i] for i in spec.get("scene_ids", []) if i in by_id]


# --- coleta e relatório --------------------------------------------------------------------------


def collect(
    yta: Any,
    yt: Any,
    *,
    today: date | None = None,
    days: int = 28,
    refs: list[VideoRef] | None = None,
) -> tuple[list[VideoReport], list[str]]:
    """Consulta a API para cada vídeo já público. Devolve os relatórios e avisos."""
    end = (today or date.today()) - timedelta(days=1)  # o Analytics fecha o dia com atraso
    refs = [r for r in (refs if refs is not None else video_refs()) if r.publish_at is None or r.publish_at <= end]
    warnings: list[str] = []
    details = video_details(yt, [r.video_id for r in refs]) if refs else {}
    refused_all: set[str] = set()
    reports: list[VideoReport] = []
    for ref in refs:
        start = max(ref.publish_at or end - timedelta(days=days), end - timedelta(days=days))
        title, duration = details.get(ref.video_id, ("", 0))
        rep = VideoReport(ref=ref, title=title, duration_s=duration)
        try:
            rep.metrics, refused = video_metrics(yta, ref.video_id, start, end)
            refused_all.update(refused)
            rep.retention = retention_curve(yta, ref.video_id, start, end)
            rep.traffic = traffic_sources(yta, ref.video_id, start, end)
        except Exception as e:  # noqa: BLE001 - um vídeo com erro não derruba o relatório
            warnings.append(f"{ref.slug}/{ref.kind}: não consegui ler as métricas ({e})")
        scenes = _load_scenes(ref.slug) if ref.kind == "main" else _short_scenes(ref.slug, ref.kind)
        rep.drops = biggest_drops(rep.retention, duration, scenes) if duration else []
        reports.append(rep)
    if refused_all:
        warnings.append("a API não liberou: " + ", ".join(sorted(refused_all)) + " (veja no YouTube Studio)")
    return reports, warnings


def save_per_project(reports: list[VideoReport], when: date) -> list[Path]:
    by_slug: dict[str, list[VideoReport]] = {}
    for rep in reports:
        by_slug.setdefault(rep.ref.slug, []).append(rep)
    paths: list[Path] = []
    for slug, reps in by_slug.items():
        path = config.PROJECTS_DIR / slug / "analytics.json"
        write_json(path, {"collected_on": when.isoformat(), "videos": [r.to_json() for r in reps]})
        paths.append(path)
    return paths


def _fmt(value: float | None, suffix: str = "", digits: int = 0) -> str:
    return "—" if value is None else f"{value:,.{digits}f}{suffix}".replace(",", ".")


def _mmss(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    s = round(seconds)
    return f"{s // 60}:{s % 60:02d}"


def render_report(reports: list[VideoReport], warnings: list[str], when: date, days: int) -> str:
    mains = [r for r in reports if r.ref.kind == "main"]
    shorts = [r for r in reports if r.ref.kind != "main"]
    lines = [
        f"# Métricas do canal — {when.isoformat()}",
        "",
        f"Janela: até {days} dias por vídeo, terminando ontem (o Analytics fecha o dia com atraso). "
        "Views engajadas, CTR e impressões são as métricas que o algoritmo usa; a view pública conta desde o "
        "1º frame (TeamYouTube, 24/08/2026).",
        "",
        "## Vídeos longos",
        "",
        "| Vídeo | Publicado | Views | Engajadas | Impressões | CTR | Duração média | % assistida "
        "| Retenção 30 s | Inscritos |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in sorted(mains, key=lambda r: r.ref.publish_at or date.min, reverse=True):
        m = r.metrics
        lines.append(
            f"| {r.title or r.ref.slug} | {r.ref.publish_at or '—'} | {_fmt(m.get('views'))} "
            f"| {_fmt(m.get('engagedViews'))} | {_fmt(m.get('videoThumbnailImpressions'))} "
            f"| {_fmt(m.get('videoThumbnailImpressionsClickRate'), '%', 1)} "
            f"| {_mmss(m.get('averageViewDuration'))} | {_fmt(m.get('averageViewPercentage'), '%')} "
            f"| {_fmt(r.retention_30s, '%')} | {_fmt(m.get('subscribersGained'))} |"
        )
    lines += ["", "### Onde as pessoas saem (maiores quedas da curva de retenção)", ""]
    for r in mains:
        if r.drops:
            drops = "; ".join(
                f"{d['at']} −{d['drop_pts']} pts" + (f" em {d['scene']}" if d.get("scene") else "") for d in r.drops
            )
            lines.append(f"- **{r.title or r.ref.slug}**: {drops}")
    lines += ["", "### De onde vêm as views", ""]
    for r in mains:
        if r.traffic:
            total = sum(r.traffic.values()) or 1
            top = ", ".join(f"{k} {v / total:.0%}" for k, v in list(r.traffic.items())[:4])
            lines.append(f"- **{r.title or r.ref.slug}**: {top}")
    lines += [
        "",
        "## Shorts",
        "",
        "| Short | Livro | Views | Engajadas | % assistida | Inscritos |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for r in sorted(shorts, key=lambda r: (r.ref.publish_at or date.min, r.ref.kind), reverse=True):
        m = r.metrics
        lines.append(
            f"| {r.title or r.ref.kind} | {r.ref.slug} | {_fmt(m.get('views'))} | {_fmt(m.get('engagedViews'))} "
            f"| {_fmt(m.get('averageViewPercentage'), '%')} | {_fmt(m.get('subscribersGained'))} |"
        )
    lines += ["", '"Assistiu vs. passou" dos Shorts não sai pela API: confira no YouTube Studio.', ""]
    alerts = [(r, a) for r in reports for a in r.alerts()]
    no_views = [r for r in mains if not r.metrics.get("views")]
    if mains and len(no_views) == len(mains):
        warnings = [
            *warnings,
            "nenhum vídeo longo com views na janela: confira se o login do Analytics foi feito no canal certo "
            "(canal de marca, não a conta pessoal) e se o Studio mostra views",
        ]
    lines += ["## Alertas", ""]
    lines += [f"- {r.title or r.ref.slug} ({r.ref.kind}): {a}" for r, a in alerts] or ["- Nenhum."]
    if warnings:
        lines += ["", "## Avisos da coleta", ""] + [f"- {w}" for w in warnings]
    lines += [
        "",
        "Próximo passo: rode a skill `/analisar-metricas canal` para transformar isto em ajustes de roteiro, "
        "thumbs e Shorts.",
        "",
    ]
    return "\n".join(lines)


def report_path(when: date) -> Path:
    return config.ROOT / "reports" / "analytics" / f"{when.isoformat()}.md"


# --- credenciais ---------------------------------------------------------------------------------


def _env_path(name: str, default: str) -> Path:
    path = Path(os.environ.get(name, default))
    return path if path.is_absolute() else config.ROOT / path


def services(interactive: bool = False) -> tuple[Any, Any]:  # pragma: no cover - rede e credenciais
    """(YouTube Analytics v2, YouTube Data v3) com o token de leitura (YT_ANALYTICS_TOKEN_FILE)."""
    try:
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as e:
        msg = "O Analytics precisa das libs do Google. Rode: cd pipeline && uv sync --extra youtube"
        raise RuntimeError(msg) from e

    config.load_config()  # carrega o .env
    secret = _env_path("YT_CLIENT_SECRET_FILE", ".secrets/client_secret.json")
    token = _env_path("YT_ANALYTICS_TOKEN_FILE", ".secrets/youtube_analytics_token.json")
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            creds = None  # vencido ou revogado: login novo (interativo) ou a mensagem abaixo
    if not creds or not creds.valid:
        if not interactive:
            raise FileNotFoundError(
                f"Sem token do Analytics em {token}. No Mac, rode `uv run lem youtube-login --analytics` e salve o "
                "conteúdo do arquivo no secret YT_ANALYTICS_TOKEN_JSON do repositório."
            )
        if not secret.exists():
            raise FileNotFoundError(f"{secret} não existe (o mesmo client_secret do upload: YT_CLIENT_SECRET_FILE).")
        creds = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
        token.parent.mkdir(parents=True, exist_ok=True)
        token.write_text(creds.to_json(), encoding="utf-8")
    return build("youtubeAnalytics", "v2", credentials=creds), build("youtube", "v3", credentials=creds)
