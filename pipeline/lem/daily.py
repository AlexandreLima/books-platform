"""`lem daily`: produz o vídeo do dia de ponta a ponta, sem intervenção humana.

1. Pega o próximo livro do backlog (GitHub Project) e marca "Em produção".
2. Pesquisa o livro pelo nome (Claude + busca na web) se ainda não houver book.yaml.
3. Gera o roteiro e roda a revisão de conformidade (fase `script`). Se houver bloqueio, regenera o roteiro
   com as correções (até `automation.max_script_attempts`). Passou: aprova automaticamente
   (`approved_by: auto:compliance`). Não passou: item "Bloqueado" com o motivo.
4. Narração, alinhamento, timeline, render, Shorts, thumbnails e metadados.
5. Revisão de conformidade final (metadados, divulgações, duração).
6. Upload privado com publicação agendada (`automation.release: scheduled`, janela de veto) ou só privado
   (`private`). Item vai para "Agendado" com os links; falhas vão para "Bloqueado".

Idempotente: rodar de novo retoma de onde parou (as etapas usam cache). Um lock impede duas execuções juntas.
"""

from __future__ import annotations

import fcntl
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from rich.console import Console

from . import abtest, config, cover
from .backlog import Backlog, Item, book_key
from .config import ROOT, load_config
from .io import book_path, load_book, load_script, save_book, script_path
from .models import Book
from .stages import align as align_stage
from .stages import approve as approve_stage
from .stages import compliance as compliance_stage
from .stages import metadata as metadata_stage
from .stages import publish as publish_stage
from .stages import render as render_stage
from .stages import research as research_stage
from .stages import script as script_stage
from .stages import shorts as shorts_stage
from .stages import thumbnails as thumbnails_stage
from .stages import timeline as timeline_stage
from .stages import tts as tts_stage

LOCK_FILE = ROOT / ".lem-daily.lock"


class Blocked(Exception):
    """O vídeo não pode seguir (conformidade ou pré-requisito); o motivo vai para o backlog."""


@dataclass
class DailyResult:
    slug: str
    status: str  # scheduled | uploaded | blocked | produced | idle
    message: str = ""
    urls: dict[str, str] = field(default_factory=dict)
    publish_at: str | None = None


def published_books() -> dict[str, str]:
    """book_key -> slug dos livros cujo vídeo principal já subiu (out/published.json com "main")."""
    done: dict[str, str] = {}
    for pub in config.PROJECTS_DIR.glob("*/out/published.json"):
        try:
            if "main" not in json.loads(pub.read_text(encoding="utf-8")):
                continue
        except (OSError, ValueError):
            continue
        slug = pub.parent.parent.name
        try:
            title = load_book(slug).title
        except Exception:  # noqa: BLE001 - book.yaml ausente/antigo: usa o slug
            title = slug
        done[book_key(title)] = slug
        done.setdefault(book_key(slug), slug)
    return done


def parse_publish_time(value: str) -> tuple[int, int]:
    """ "HH:MM" → (h, m). Erro em português se o formato ou o horário forem inválidos."""
    try:
        hh, mm = (int(x) for x in value.strip().split(":"))
    except ValueError as e:
        raise ValueError(f"Horário de publicação inválido: {value!r}. Use HH:MM, ex.: 18:00.") from e
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError(f"Horário de publicação inválido: {value!r}. Use HH:MM entre 00:00 e 23:59.")
    return hh, mm


def publish_at(cfg: dict[str, Any], now: datetime | None = None) -> str:
    """Data/hora UTC (ISO 8601) da publicação agendada: hoje + N dias no horário configurado.

    O YouTube recusa um publishAt no passado. Se o horário já passou (ou falta menos que
    `automation.min_lead_minutes`), agenda para daqui a esse tempo, arredondado para os 5 min seguintes:
    o vídeo sai um pouco mais tarde em vez de o upload falhar.
    """
    auto = cfg.get("automation", {})
    tz = ZoneInfo(auto.get("timezone", "America/Sao_Paulo"))
    hh, mm = parse_publish_time(str(auto.get("publish_time", "12:00")))
    local_now = (now or datetime.now(UTC)).astimezone(tz)
    day = local_now.date() + timedelta(days=int(auto.get("publish_delay_days", 1)))
    when = datetime.combine(day, time(hh, mm), tzinfo=tz)
    earliest = local_now + timedelta(minutes=int(auto.get("min_lead_minutes", 15)))
    if when < earliest:
        when = earliest.replace(second=0, microsecond=0) + timedelta(minutes=(-earliest.minute) % 5)
        if when < earliest:
            when += timedelta(minutes=5)
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def single_run() -> Iterator[None]:
    LOCK_FILE.touch(exist_ok=True)
    with LOCK_FILE.open("w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise RuntimeError("Já existe um `lem daily` rodando (lock em .lem-daily.lock).") from e
        yield


def _issues_md(report: compliance_stage.ComplianceReport) -> str:
    lines = [f"- **{i.severity}** · {i.policy}: {i.evidence} → {i.fix}" for i in report.issues]
    return "\n".join(lines) or "- nenhum ponto"


class Daily:
    def __init__(
        self,
        cfg: dict[str, Any] | None = None,
        *,
        console: Console | None = None,
        stages: dict[str, Callable[..., Any]] | None = None,
        now: datetime | None = None,
        affiliate_link: str | None = None,
        fetch_cover: Callable[[str], bytes] | None = None,
        publish_time: str | None = None,
    ) -> None:
        self.fetch_cover = fetch_cover or cover.fetch_cover
        self.cfg = cfg or load_config()
        self.affiliate_link = (affiliate_link or "").strip() or None
        if publish_time:
            # Um horário por run (ex.: um disparo manual com outro horário) sem mexer no config.yaml.
            self.cfg = {**self.cfg, "automation": {**self.cfg.get("automation", {}), "publish_time": publish_time}}
        self.auto = self.cfg.get("automation", {})
        self.console = console or Console()
        self.now = now
        self.stages = {
            "research": research_stage.run,
            "script": script_stage.run,
            "compliance": compliance_stage.run,
            "tts": tts_stage.run,
            "align": align_stage.run,
            "timeline": timeline_stage.run,
            "render": render_stage.run,
            "shorts": shorts_stage.run,
            "thumbnails": thumbnails_stage.run,
            "metadata": metadata_stage.run,
            "publish": publish_stage.run,
            **(stages or {}),
        }

    def log(self, msg: str) -> None:
        self.console.print(f"[dim]{datetime.now():%H:%M:%S}[/] {msg}")

    # ------------------------------------------------------------------ etapas

    def ensure_book(self, slug: str, title: str, author: str = "") -> None:
        if not book_path(slug).exists():
            save_book(Book(slug=slug, title=title, author=author))
        book = load_book(slug)
        if self.affiliate_link and book.affiliate_link != self.affiliate_link:
            self.log(f"link de afiliado: {self.affiliate_link}")
            book = book.model_copy(update={"affiliate_link": self.affiliate_link})
            save_book(book)
        if book.missing_for_script():
            self.log(f"pesquisa: {title}")
            out = self.stages["research"](slug)
            if out.name == research_stage.PROMPT_FILE:
                raise Blocked("mode=free não pesquisa sozinho: use mode: low_cost no config.yaml")

    def apply_card(self, slug: str, title: str, author: str, body: str) -> None:
        """Link da Amazon, cores e imagem da capa a partir do corpo do card (o que já está no book.yaml vale mais)."""
        url = cover.amazon_link(body)
        if not url:
            return
        if not book_path(slug).exists():
            save_book(Book(slug=slug, title=title, author=author))
        book = load_book(slug)
        update: dict[str, Any] = {}
        if cover.is_affiliate(url):
            if not book.affiliate_link:
                update["affiliate_link"] = url
        elif not book.affiliate_link and not book.buy_link:
            update["buy_link"] = cover.clean_link(url)
        code = cover.asin(url)
        if code and not book.cover_asin:
            update["cover_asin"] = code
        need_image = bool(code) and not cover.image_path(slug).exists()
        if code and (not book.cover_palette or need_image):
            try:  # a mesma imagem dá as cores e a miniatura da capa no vídeo
                data = self.fetch_cover(code)
                if need_image:
                    cover.save_image(slug, data)
                if not book.cover_palette:
                    update["cover_palette"] = cover.palette_from_image(data)
            except Exception as e:  # noqa: BLE001 - sem capa o vídeo usa o tema padrão e sai sem miniatura
                self.log(f"aviso: não consegui a imagem da capa ({e})")
        if update:
            self.log("card: " + ", ".join(f"{k}={v}" for k, v in update.items()))
            save_book(book.model_copy(update=update))

    def ensure_script(self, slug: str) -> None:
        if script_path(slug).exists() and load_script(slug).status == "approved":
            self.log("roteiro já aprovado: pulando geração e revisão")
            return
        attempts = int(self.auto.get("max_script_attempts", 2))
        feedback = ""
        report = None
        for n in range(1, attempts + 1):
            self.log(f"roteiro: tentativa {n}/{attempts}")
            out = self.stages["script"](slug, feedback=feedback)
            if out.name == "PROMPT_ROTEIRO.md":
                raise Blocked("mode=free não escreve roteiro sozinho: use mode: low_cost no config.yaml")
            report = self.stages["compliance"](slug, "script", cfg=self.cfg)
            self.log(f"conformidade (roteiro): {'ok' if report.passed else f'{len(report.blockers)} bloqueio(s)'}")
            if report.passed:
                approve_stage.approve_automatically(slug, report)
                return
            feedback = report.feedback()
        assert report is not None
        raise Blocked(f"Roteiro reprovado na conformidade após {attempts} tentativas:\n{_issues_md(report)}")

    def produce(self, slug: str) -> None:
        for stage in ("tts", "align", "timeline", "render", "shorts", "thumbnails"):
            self.log(f"{stage}…")
            result = self.stages[stage](slug)
            for w in getattr(result, "warnings", None) or []:
                self.log(f"aviso: {w}")
        self.log("metadata…")
        meta = self.stages["metadata"](slug)
        if getattr(meta, "waiting_for_draft", False):
            raise Blocked("mode=free não gera metadados sozinho: use mode: low_cost no config.yaml")
        report = self.stages["compliance"](slug, "final", cfg=self.cfg)
        self.log(f"conformidade (final): {'ok' if report.passed else f'{len(report.blockers)} bloqueio(s)'}")
        if not report.passed:
            raise Blocked(f"Vídeo reprovado na revisão final:\n{_issues_md(report)}")

    def upload(self, slug: str) -> DailyResult:
        release = self.auto.get("release", "scheduled")
        if release == "none":
            return DailyResult(slug, "produced", "Vídeo pronto em out/ (upload desligado).")
        when = publish_at(self.cfg, self.now) if release == "scheduled" else None
        report = self.stages["publish"](
            slug, include_shorts=bool(self.auto.get("shorts", True)), publish_at=when, thumbnail=1
        )
        urls = {key: publish_stage.PublishReport.url(vid) for key, vid in report.uploaded.items()}
        warnings = [f"{key}: {w}" for key, ws in getattr(report, "warnings", {}).items() for w in ws]
        for w in warnings:
            self.log(f"aviso: {w}")
        try:
            ab = abtest.write(slug)
            if ab:
                self.log(f"teste A/B pronto: projects/{slug}/out/{ab.name}")
        except Exception as e:  # noqa: BLE001 - o pacote do A/B nunca derruba o vídeo do dia
            self.log(f"aviso: não gerei o pacote do teste A/B ({e})")
        status = "scheduled" if when else "uploaded"
        return DailyResult(slug, status, "\n".join(warnings), urls=urls, publish_at=when)

    # ------------------------------------------------------------------ fluxo

    def run_slug(self, slug: str, title: str, author: str = "") -> DailyResult:
        self.ensure_book(slug, title, author)
        self.ensure_script(slug)
        self.produce(slug)
        return self.upload(slug)

    def run(self, backlog: Backlog | None = None, *, book: str | None = None) -> DailyResult:
        with single_run():
            if book:
                return self.run_requested(book, backlog)
            backlog = backlog or Backlog(self.cfg)
            done = published_books()
            for item in backlog.candidates():
                key = book_key(item.book_title)
                if key in done or item.slug in done.values():
                    slug = done.get(key, item.slug)
                    self.log(f"pulando [bold]{item.title}[/]: o livro já foi publicado ({slug})")
                    backlog.set_status(item, "scheduled")
                    try:  # comentar numa issue pode exigir uma permissão que o token não tem
                        backlog.note(
                            item,
                            f"### Pulado em {datetime.now():%d/%m/%Y %H:%M}\nEste livro já foi publicado "
                            f"(projects/{slug}/out/published.json). Para refazer, apague esse registro.",
                        )
                    except Exception as e:  # noqa: BLE001
                        self.log(f"aviso: não consegui anotar o card ({e})")
                    continue
                return self.run_item(backlog, item)
            self.log("backlog vazio: nada para produzir hoje")
            return DailyResult("", "idle", "Backlog vazio.")

    def run_requested(self, book: str, backlog: Backlog | None = None) -> DailyResult:
        """Livro pedido à mão (--book), mesmo fora do backlog: usa o card dele ou cria um, para o
        acompanhamento no Project ser igual ao do vídeo diário. Sem acesso ao Project, produz assim mesmo."""
        from slugify import slugify

        title, _, author = (x.strip() for x in book.partition(" — "))
        try:
            backlog = backlog or Backlog(self.cfg)
            key = book_key(title)
            item = next((i for i in backlog.items() if book_key(i.book_title) == key), None)
            if item is None:
                card = f"{title} — {author}" if author else title
                item = backlog.add_item(card, "Pedido à mão (lem daily --book).")
                self.log(f"card criado no Project: {card}")
        except Exception as e:  # noqa: BLE001 - sem token/permissão: o vídeo não depende do card
            self.log(f"aviso: sem card no Project ({e})")
            return self.run_slug(slugify(title), title, author)
        return self.run_item(backlog, item)

    def run_item(self, backlog: Backlog, item: Item) -> DailyResult:
        self.log(f"livro do dia: [bold]{item.title}[/] ({item.slug})")
        backlog.set_status(item, "in_progress")
        try:
            self.apply_card(item.slug, item.book_title, item.author, item.body)
            result = self.run_slug(item.slug, item.book_title, item.author)
        except Exception as e:  # noqa: BLE001 - qualquer falha vira "Bloqueado" com o motivo
            backlog.set_status(item, "blocked")
            kind = "Bloqueado pela revisão" if isinstance(e, Blocked) else "Falha técnica"
            backlog.note(item, f"### {kind} ({datetime.now():%d/%m/%Y %H:%M})\n{e}")
            self.log(f"[red]{kind}:[/] {e}")
            if isinstance(e, Blocked):
                return DailyResult(item.slug, "blocked", str(e))
            raise
        lines = [f"### Produzido em {datetime.now():%d/%m/%Y %H:%M}"]
        if result.publish_at:
            local = datetime.fromisoformat(result.publish_at.replace("Z", "+00:00")).astimezone(
                ZoneInfo(self.auto.get("timezone", "America/Sao_Paulo"))
            )
            lines.append(f"Publicação agendada para {local:%d/%m %H:%M}. Para vetar, cancele no YouTube Studio.")
        lines += [f"- {key}: {url}" for key, url in result.urls.items()]
        backlog.set_status(item, "scheduled")
        backlog.note(item, "\n".join(lines))
        return result
