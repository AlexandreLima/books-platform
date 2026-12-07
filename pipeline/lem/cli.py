"""CLI `lem`: orquestra o pipeline. Use `uv run lem --help`."""

from __future__ import annotations

import typer
from pydantic import ValidationError
from rich.console import Console
from slugify import slugify

from .config import load_config, project_dir
from .io import load_script, require_approved, save_book
from .models import Book
from .stages import align as align_stage
from .stages import approve as approve_stage
from .stages import compliance as compliance_stage
from .stages import metadata as metadata_stage
from .stages import pending
from .stages import publish as publish_stage
from .stages import render as render_stage
from .stages import research as research_stage
from .stages import script as script_stage
from .stages import shorts as shorts_stage
from .stages import thumbnails as thumbnails_stage
from .stages import timeline as timeline_stage
from .stages import tts as tts_stage

app = typer.Typer(help="LivroEmMinutos: vídeos interativos de resumo de livros + Shorts.", no_args_is_help=True)
console = Console()

ORDER = ["tts", "align", "visuals", "timeline", "render", "shorts", "thumbnails", "metadata"]


@app.command()
def new(
    title: str = typer.Argument(..., help="Nome do livro. É o único dado obrigatório."),
    author: str = typer.Option("", "--author", "-a", help="Opcional: a pesquisa descobre o autor."),
    year: int | None = typer.Option(None, "--year"),
    category: str = typer.Option("desenvolvimento pessoal", "--category"),
    interview: bool = typer.Option(
        False, "--entrevista", help="Não pesquisa: você mesmo preenche notas e opinião (fluxo antigo)."
    ),
) -> None:
    """Cria projects/<slug>/book.yaml a partir só do nome e dispara a pesquisa automática."""
    slug = slugify(title)
    if (project_dir(slug) / "book.yaml").exists():
        console.print(f"[yellow]Já existe:[/] projects/{slug}/book.yaml")
        raise typer.Exit(1)
    path = save_book(Book(slug=slug, title=title, author=author, year=year, category=category))
    if interview:
        console.print(
            f"[green]Criado[/] {path}\nPreencha [bold]notes[/] e [bold]personal_take[/] e rode: lem script {slug}"
        )
        return
    console.print(f"[green]Criado[/] {path}")
    _research(slug)


def _research(slug: str) -> None:
    try:
        out = research_stage.run(slug)
    except NotImplementedError as e:
        console.print(f"[yellow]{e}[/]")
        raise typer.Exit(1) from e
    if out.name == research_stage.PROMPT_FILE:
        console.print(
            f"Modo grátis: diretrizes da pesquisa salvas em {out}.\n"
            f"No Claude Code, rode [bold]/novo-livro {slug}[/] para pesquisar o livro e preencher o book.yaml."
        )
    else:
        console.print(
            f"[green]Pesquisa concluída:[/] {out} (rascunho de IA, revise notes e personal_take). "
            f"Próximo: lem script {slug}"
        )


@app.command()
def research(slug: str) -> None:
    """Pesquisa o livro pelo nome: autor, ano, categoria, ideias-chave e análise do canal (rascunho de IA)."""
    _research(slug)


@app.command()
def script(slug: str) -> None:
    """Gera o roteiro (modo manual grava PROMPT_ROTEIRO.md para o Claude Code)."""
    try:
        out = script_stage.run(slug)
    except ValueError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(1) from e
    if out.name == "PROMPT_ROTEIRO.md":
        console.print(
            f"Modo manual: prompt salvo em {out}.\n"
            f"No Claude Code, rode a skill [bold]/gerar-roteiro {slug}[/] para escrever o script.json."
        )
    else:
        console.print(f"[green]Roteiro gerado:[/] {out}. Revise com: lem approve {slug}")


@app.command()
def validate(slug: str) -> None:
    """Valida o script.json contra o schema e as regras editoriais."""
    try:
        s = load_script(slug)
    except ValidationError as e:
        console.print(f"[red]Inválido[/]\n{e}")
        raise typer.Exit(1) from e
    console.print(
        f"[green]Válido[/] · {s.total_words} palavras · ~{s.estimated_duration_s / 60:.1f} min · "
        f"{len(s.scenes)} cenas · {len(s.shorts)} shorts · status={s.status}"
    )


@app.command()
def approve(
    slug: str,
    yes: bool = typer.Option(False, "--yes", help="Pula o checklist interativo."),
    auto: bool = typer.Option(False, "--auto", help="Aprova só se a revisão automática de conformidade passar."),
) -> None:
    """Portão do roteiro: checklist humano, ou revisão automática de conformidade com --auto."""
    if auto:
        report = compliance_stage.run(slug, "script")
        _print_compliance(report)
        if not approve_stage.approve_automatically(slug, report):
            console.print("[red]Não aprovado:[/] corrija os bloqueios acima e rode de novo.")
            raise typer.Exit(1)
        console.print("[green]Roteiro aprovado automaticamente[/] (approved_by=auto:compliance).")
        return
    if not approve_stage.run(slug, assume_yes=yes):
        raise typer.Exit(1)


def _print_compliance(report) -> None:
    for i in report.issues:
        color = "red" if i.severity == "blocker" else "yellow"
        console.print(f"[{color}]{i.severity}[/] · {i.policy}: {i.evidence}\n    → {i.fix}")
    console.print(f"[bold]Parecer:[/] {report.summary or '-'}")
    status = "[green]passou[/]" if report.passed else f"[red]{len(report.blockers)} bloqueio(s)[/]"
    console.print(f"Conformidade ({report.phase}): {status} · relatório em {report.path}")


@app.command()
def compliance(
    slug: str,
    phase: str = typer.Option("script", "--phase", help="script (antes da narração) | final (antes do upload)"),
) -> None:
    """Revisão automática de políticas: YouTube (YPP, inautêntico, sintético), Amazon Associados, direitos autorais."""
    if phase not in ("script", "final"):
        raise typer.BadParameter("use --phase script ou --phase final")
    report = compliance_stage.run(slug, phase)  # type: ignore[arg-type]
    _print_compliance(report)
    if not report.passed:
        raise typer.Exit(1)


@app.command()
def tts(slug: str) -> None:
    """M2 — narração por cena (providers/tts): um WAV por cena em projects/<slug>/audio/."""
    report = tts_stage.run(slug)
    console.print(
        f"[green]Narração pronta[/] em {report.audio_dir} · {len(report.synthesized)} gerados, "
        f"{len(report.cached)} do cache · {report.total_duration_s / 60:.1f} min de áudio · "
        f"{report.chars} caracteres · ~US$ {report.usd:.3f}"
    )


@app.command("tts-tones-sample")
def tts_tones_sample(
    slug: str,
    out: str = typer.Option("", help="Pasta de saída (padrão: projects/<slug>/out/tones-sample)"),
) -> None:
    """Amostra do tom por tipo de cena (tts_tones): cada trecho neutro e com o tom, para comparar."""
    from pathlib import Path

    folder = Path(out) if out else project_dir(slug) / "out" / "tones-sample"
    files = tts_stage.tone_sample(load_script(slug), folder)
    console.print(f"[green]{len(files)} arquivos[/] em {folder}")
    for f in files:
        console.print(f"  {f.name}")


@app.command()
def align(slug: str) -> None:
    """M2 — timestamps palavra a palavra de cada WAV (faster-whisper ou proporcional) em words/."""
    report = align_stage.run(slug)
    console.print(
        f"[green]Legendas alinhadas[/] em {report.words_dir} · alinhador={report.aligner or '-'} · "
        f"{len(report.aligned)} alinhados, {len(report.cached)} do cache"
    )


@app.command()
def visuals(slug: str) -> None:
    """M3/M8 — ícones, ilustrações ou imagens geradas (com image.provider=none, o renderer usa só o tema)."""
    require_approved(slug)
    provider = load_config().get("image", {}).get("provider", "none")
    if provider != "none":
        pending.run("visuals", slug)
    console.print("image.provider=none: sem imagens geradas; as cenas usam o tema e o ícone padrão.")


@app.command()
def timeline(slug: str) -> None:
    """M3 — monta timeline.json (contrato com o renderer) e out/chapters.txt."""
    report = timeline_stage.run(slug)
    console.print(
        f"[green]Timeline pronta[/] em {report.path} · {report.duration_s:.1f} s · "
        f"música={report.music or 'nenhuma (assets/music vazio)'}"
    )
    if report.warning:
        console.print(f"[yellow]Atenção:[/] {report.warning}. Ajuste o roteiro antes de publicar.")


@app.command()
def render(slug: str) -> None:
    """M3 — renderiza o vídeo principal com o Remotion em out/video.mp4."""
    out = render_stage.run(slug)
    console.print(f"[green]Vídeo pronto:[/] {out}")


@app.command()
def shorts(
    slug: str,
    only: str = typer.Option(None, "--only", help="Gera só o Short com este id (ex.: short1)."),
    no_render: bool = typer.Option(False, "--no-render", help="Só monta e valida os timelines verticais."),
) -> None:
    """M6 — Shorts verticais (gancho + cenas reaproveitadas + CTA, ≤ 59 s) em out/short-<id>.mp4."""
    try:
        report = shorts_stage.run(slug, only=only, render=not no_render)
    except ValueError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(1) from e
    for short_id, seconds in report.durations_s.items():
        console.print(f"[green]{short_id}[/] · {seconds:.1f} s")
    for video in report.videos:
        console.print(f"[green]Short pronto:[/] {video}")
    for image in report.covers:
        console.print(f"[green]Capa do Short:[/] {image}")
    for w in report.warnings:
        console.print(f"[yellow]aviso:[/] {w}")


@app.command()
def thumbnails(slug: str) -> None:
    """M6 — 3 variações de thumbnail (1280x720) em out/thumb-1..3.png, com as cores do tema."""
    report = thumbnails_stage.run(slug)
    for w in report.warnings:
        console.print(f"[yellow]aviso:[/] {w}")
    console.print(f"[green]Thumbnails prontas[/] ({report.title!r}):")
    for image in report.images:
        console.print(f"  {image}")


@app.command()
def metadata(slug: str) -> None:
    """M6 — títulos, descrição com capítulos, tags, comentário fixado e enquete em out/metadata.json."""
    try:
        report = metadata_stage.run(slug)
    except ValueError as e:
        console.print(f"[red]{e}[/]")
        raise typer.Exit(1) from e
    for warning in report.warnings:
        console.print(f"[yellow]Atenção:[/] {warning}")
    if report.waiting_for_draft:
        console.print(
            f"Modo manual: prompt salvo em projects/{slug}/{metadata_stage.PROMPT_FILE}.\n"
            f"No Claude Code, rode [bold]/metadados-youtube {slug}[/] para gravar {report.path} "
            f"e depois rode de novo: lem metadata {slug}"
        )
        return
    console.print(f"[green]Metadados prontos:[/] {report.path}")


@app.command()
def publish(
    slug: str,
    thumb: int = typer.Option(1, "--thumb", min=1, max=3, help="Thumbnail escolhida (out/thumb-N.png)."),
    with_shorts: bool = typer.Option(False, "--shorts", help="Envia também os Shorts (out/short-<id>.mp4)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Só mostra o que seria enviado (sem rede)."),
    yes: bool = typer.Option(False, "--yes", help="Não pede confirmação antes do upload."),
) -> None:
    """M7 — upload SEMPRE privado para o YouTube (título, descrição, tags, thumbnail, legenda, IA marcada)."""
    plan_report = publish_stage.run(slug, thumbnail=thumb, include_shorts=with_shorts, dry_run=True)
    for item in plan_report.plan:
        mark = "[dim](já enviado)[/]" if item.key in plan_report.skipped else ""
        extras = ", ".join(x for x in ["thumbnail" if item.thumbnail else "", "legenda" if item.srt else ""] if x)
        console.print(f"• {item.key}: {item.body['snippet']['title']!r} · {item.video.name} · {extras} {mark}")
    pending_items = [i for i in plan_report.plan if i.key not in plan_report.skipped]
    if dry_run or not pending_items:
        console.print("Nada enviado." if dry_run else "Tudo já foi enviado (out/published.json).")
        return
    if not yes and not typer.confirm(f"Enviar {len(pending_items)} vídeo(s) como PRIVADO?"):
        raise typer.Exit(1)
    report = publish_stage.run(slug, thumbnail=thumb, include_shorts=with_shorts)
    for key, video_id in report.uploaded.items():
        console.print(f"[green]{key}[/] enviado (privado): {report.url(video_id)}")
        for warning in report.warnings.get(key, []):
            console.print(f"  [yellow]aviso:[/] {warning}")
    console.print(
        f"Custo total do projeto: US$ {report.total_usd:.3f}. Revise e publique/agende no YouTube Studio "
        "(veja a skill /publicar-youtube)."
    )


STAGES = {
    "tts": tts,
    "align": align,
    "visuals": visuals,
    "timeline": timeline,
    "render": render,
    "shorts": lambda slug: shorts(slug, only=None, no_render=False),
    "thumbnails": thumbnails,
    "metadata": metadata,
    "publish": publish,
}


def _stage_cmd(stage: str):
    def cmd(slug: str) -> None:
        pending.run(stage, slug)

    cmd.__doc__ = pending.MILESTONES[stage]
    return cmd


for _stage in [*ORDER, "publish"]:
    if _stage not in STAGES:
        app.command(name=_stage)(_stage_cmd(_stage))


@app.command()
def run(slug: str) -> None:
    """Roda todas as etapas após a aprovação (até metadata; publish é sempre manual)."""
    for stage in ORDER:
        console.rule(stage)
        if stage in STAGES:
            STAGES[stage](slug)
        else:
            pending.run(stage, slug)


@app.command("youtube-login")
def youtube_login(
    analytics_: bool = typer.Option(
        False, "--analytics", help="Login só de leitura para o lem analytics (token separado do upload)."
    ),
) -> None:
    """Faz o login OAuth do YouTube (abre o navegador) e grava o token em YT_TOKEN_FILE."""
    if analytics_:
        from . import analytics as analytics_mod

        analytics_mod.services(interactive=True)
        console.print(
            "[green]Login do Analytics feito.[/] Cole o conteúdo de .secrets/youtube_analytics_token.json "
            "no secret YT_ANALYTICS_TOKEN_JSON do repositório (GitHub → Settings → Secrets → Actions)."
        )
        return
    publish_stage.youtube_service(interactive=True)
    console.print(
        "[green]Login feito.[/] Grave o token no repositório: gh secret set YT_TOKEN_JSON < .secrets/youtube_token.json"
    )


@app.command()
def analytics(
    days: int = typer.Option(28, help="Janela máxima por vídeo, em dias, terminando ontem."),
) -> None:
    """Lê as métricas reais dos vídeos enviados e grava projects/<slug>/analytics.json + reports/analytics/<data>.md."""
    from datetime import date

    from . import analytics as analytics_mod
    from . import config

    yta, yt = analytics_mod.services()
    today = date.today()
    reports, warnings = analytics_mod.collect(yta, yt, today=today, days=days)
    analytics_mod.save_per_project(reports, today)
    path = analytics_mod.report_path(today)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(analytics_mod.render_report(reports, warnings, today, days), encoding="utf-8")
    for w in warnings:
        _gh_warning(w)
    console.print(f"[green]{len(reports)} vídeo(s) lidos.[/] Relatório: {path.relative_to(config.ROOT)}")


@app.command()
def daily(
    book: str = typer.Option(
        None, "--book", help='Produz este livro em vez do próximo do backlog ("Livro" ou "Livro — Autor").'
    ),
    affiliate_link: str = typer.Option(
        None, "--affiliate-link", help="Link amzn.to do livro (grava em affiliate_link no book.yaml)."
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Só mostra qual livro seria produzido hoje."),
    publish_time: str = typer.Option(
        None,
        "--publish-time",
        help="Horário (HH:MM, Brasília) da publicação agendada deste vídeo; padrão: automation.publish_time.",
    ),
) -> None:
    """Vídeo do dia de ponta a ponta: backlog → pesquisa → roteiro → conformidade → vídeo → upload agendado."""
    from .backlog import Backlog
    from .daily import Daily

    if dry_run:
        item = Backlog(load_config()).next_item()
        console.print(f"Próximo: [bold]{item.title}[/] ({item.status})" if item else "Backlog vazio.")
        return
    if publish_time:
        from .daily import parse_publish_time

        try:
            parse_publish_time(publish_time)
        except ValueError as e:
            raise typer.BadParameter(str(e), param_hint="--publish-time") from e
    result = Daily(console=console, affiliate_link=affiliate_link, publish_time=publish_time).run(book=book)
    if result.status == "blocked":
        raise typer.Exit(2)
    for key, url in result.urls.items():
        console.print(f"[green]{key}[/]: {url}")
    if result.publish_at:
        console.print(f"Publicação agendada (UTC): {result.publish_at}. Para vetar, cancele no YouTube Studio.")


backlog_app = typer.Typer(help="Backlog de livros no GitHub Project (automation.backlog no config.yaml).")
app.add_typer(backlog_app, name="backlog")


@backlog_app.command("list")
def backlog_list() -> None:
    """Lista os itens do Project com o status de cada um."""
    from .backlog import Backlog

    for item in Backlog(load_config()).items():
        console.print(f"• [bold]{item.title}[/] · {item.status or 'sem status'} · {item.slug}")


@backlog_app.command("add")
def backlog_add(
    titles: list[str] = typer.Argument(..., help='Nomes dos livros ("Título" ou "Título — Autor").'),  # noqa: B008
) -> None:
    """Adiciona livros ao backlog (rascunhos no Project, com status Backlog)."""
    from .backlog import Backlog, Item

    bl = Backlog(load_config())
    for title in titles:
        item_id = bl.add(title)
        bl.set_status(Item(item_id, title, None, "DraftIssue", ""), "backlog")
        console.print(f"[green]Adicionado:[/] {title}")


@backlog_app.command("check")
def backlog_check() -> None:
    """Confere token, Project e opções do campo de status."""
    from .backlog import Backlog

    bl = Backlog(load_config())
    console.print(f"Project: [bold]{bl.project['title']}[/] ({bl.owner}/{bl.number})")
    missing = bl.missing_statuses()
    if missing:
        console.print(f"[red]Crie estas opções no campo '{bl.field_name}':[/] {', '.join(missing)}")
        raise typer.Exit(1)
    console.print("[green]Tudo certo.[/]")


instagram_app = typer.Typer(
    help="Instagram (Graph API): Reels dos Shorts, carrossel e Story. Nunca bloqueia o YouTube."
)
app.add_typer(instagram_app, name="instagram")


def _gh_warning(msg: str) -> None:
    """No GitHub Actions o aviso aparece no resumo da execução; localmente, em amarelo."""
    import os

    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning title=Instagram::{msg}".replace("\n", " "))
    console.print(f"[yellow]aviso:[/] {msg}")


@instagram_app.command("prepare")
def instagram_prepare(
    slug: str | None = typer.Argument(None, help="Livro; sem ele, todos os já publicados no YouTube sem plano."),
    strict: bool = typer.Option(False, "--strict", help="Sai com erro se algo falhar (padrão: só avisa)."),
) -> None:
    """Gera slides, Story e legendas, sobe as mídias e grava out/instagram.json com as datas dos posts."""
    from .stages import instagram as ig

    cfg = load_config()
    if reason := ig.disabled_reason(cfg):
        console.print(f"Instagram desligado: {reason}.")
        return
    failed = False
    for s in [slug] if slug else ig.candidates():
        try:
            state = ig.prepare(s, cfg=cfg)
        except Exception as e:  # noqa: BLE001 - o Instagram nunca derruba o vídeo diário
            failed = True
            _gh_warning(f"não preparei os posts de {s}: {e}")
            continue
        for post in state["posts"]:
            console.print(f"• {s}/{post['key']} · {post['kind']} · {post['due']} · {post['status']}")
    if failed and strict:
        raise typer.Exit(1)


@instagram_app.command("publish")
def instagram_publish(
    strict: bool = typer.Option(False, "--strict", help="Sai com erro se algum post falhar (padrão: só avisa)."),
) -> None:
    """Publica os posts cuja data já chegou (todas as pastas de projects/*/out/instagram.json)."""
    from .stages import instagram as ig

    cfg = load_config()
    if reason := ig.disabled_reason(cfg):
        console.print(f"Instagram desligado: {reason}.")
        return
    try:
        result = ig.publish_due(cfg=cfg, log=console.print)
    except Exception as e:  # noqa: BLE001
        _gh_warning(f"publicação interrompida: {e}")
        if strict:
            raise typer.Exit(1) from e
        return
    for f in result.failed:
        _gh_warning(f)
    console.print(
        f"{len(result.published)} publicado(s), {len(result.failed)} falha(s), {result.waiting} aguardando a data."
    )
    if result.failed and strict:
        raise typer.Exit(1)


@instagram_app.command("status")
def instagram_status() -> None:
    """Lista os posts planejados, publicados e com falha."""
    from . import config as cfg_mod
    from .stages import instagram as ig

    for path in sorted(cfg_mod.PROJECTS_DIR.glob(f"*/out/{ig.STATE_FILE}")):
        slug = path.parent.parent.name
        for post in (ig.load_state(slug) or {}).get("posts", []):
            extra = post.get("permalink") or post.get("error") or ""
            console.print(f"• {slug}/{post['key']} · {post['due']} · {post['status']} {extra}")


@instagram_app.command("check")
def instagram_check() -> None:
    """Confere o token (validade e permissões) com META_APP_ID/META_APP_SECRET. Avisa perto de expirar."""
    import os
    from datetime import UTC, datetime

    from .instagram_api import token_info
    from .stages import instagram as ig

    cfg = load_config()
    creds = ig.credentials()
    app_id, secret = os.environ.get("META_APP_ID", ""), os.environ.get("META_APP_SECRET", "")
    if not creds:
        console.print("Sem IG_ACCESS_TOKEN/IG_USER_ID: o Instagram fica desligado.")
        return
    if not app_id or not secret:
        console.print("Sem META_APP_ID/META_APP_SECRET: não dá para conferir a validade do token.")
        return
    try:
        info_ = token_info(creds[0], app_id, secret, host=ig.settings(cfg)["graph_host"])
    except Exception as e:  # noqa: BLE001
        _gh_warning(f"não consegui conferir o token: {e}")
        return
    if not info_.get("is_valid"):
        _gh_warning("o token do Instagram é inválido ou expirou: gere outro (docs/06-instagram.md).")
        return
    scopes = set(info_.get("scopes", []))
    missing = {"instagram_basic", "instagram_content_publish"} - scopes
    if missing:
        _gh_warning(f"faltam permissões no token: {', '.join(sorted(missing))}")
    expires = int(info_.get("expires_at") or 0)
    if not expires:
        console.print("[green]Token válido e sem data de expiração.[/]")
        return
    days = (datetime.fromtimestamp(expires, UTC) - datetime.now(UTC)).days
    if days <= 10:
        _gh_warning(f"o token do Instagram expira em {days} dia(s): renove (lem instagram token).")
    else:
        console.print(f"[green]Token válido por mais {days} dias.[/]")


@instagram_app.command("token")
def instagram_token(
    short_token: str = typer.Argument(..., help="Token curto do Graph API Explorer (ou o atual, para renovar)."),
) -> None:
    """Troca um token curto por um de ~60 dias. Rode no seu computador e cole o resultado no secret IG_ACCESS_TOKEN."""
    import os

    from .instagram_api import exchange_token
    from .stages import instagram as ig

    cfg = load_config()
    app_id, secret = os.environ.get("META_APP_ID", ""), os.environ.get("META_APP_SECRET", "")
    if not app_id or not secret:
        console.print("[red]Defina META_APP_ID e META_APP_SECRET no .env.[/]")
        raise typer.Exit(1)
    s = ig.settings(cfg)
    data = exchange_token(short_token, app_id, secret, host=s["graph_host"], version=s["api_version"])
    days = int(data.get("expires_in", 0)) // 86400
    console.print("Token de longa duração (guarde só no secret IG_ACCESS_TOKEN; não cole em chats):")
    print(data.get("access_token", ""))
    if days:
        console.print(f"Vale por ~{days} dias.")


@app.command()
def info() -> None:
    """Mostra o preset e os provedores ativos."""
    cfg = load_config()
    console.print(f"mode=[bold]{cfg['mode']}[/] · llm={cfg['llm']} · tts={cfg['tts']} · image={cfg['image']}")


if __name__ == "__main__":
    app()
