"""CLI `lem`: orquestra o pipeline. Use `uv run lem --help`."""

from __future__ import annotations

import typer
from pydantic import ValidationError
from rich.console import Console
from slugify import slugify

from .config import load_config, project_dir
from .io import load_script, save_book
from .models import Book
from .stages import approve as approve_stage
from .stages import pending
from .stages import script as script_stage
from .stages import tts as tts_stage

app = typer.Typer(help="LivroEmMinutos: vídeos interativos de resumo de livros + Shorts.", no_args_is_help=True)
console = Console()

ORDER = ["tts", "align", "visuals", "timeline", "render", "shorts", "thumbnails", "metadata"]


@app.command()
def new(
    title: str,
    author: str = typer.Option(..., "--author", "-a"),
    year: int | None = typer.Option(None, "--year"),
    category: str = typer.Option("desenvolvimento pessoal", "--category"),
) -> None:
    """Cria projects/<slug>/book.yaml para você preencher notas e opinião."""
    slug = slugify(title)
    if (project_dir(slug) / "book.yaml").exists():
        console.print(f"[yellow]Já existe:[/] projects/{slug}/book.yaml")
        raise typer.Exit(1)
    path = save_book(Book(slug=slug, title=title, author=author, year=year, category=category))
    console.print(
        f"[green]Criado[/] {path}\nPreencha [bold]notes[/] e [bold]personal_take[/] e rode: lem script {slug}"
    )


@app.command()
def script(slug: str) -> None:
    """Gera o roteiro (modo manual grava PROMPT_ROTEIRO.md para o Claude Code)."""
    out = script_stage.run(slug)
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
def approve(slug: str, yes: bool = typer.Option(False, "--yes", help="Pula o checklist interativo.")) -> None:
    """Portão humano: mostra o roteiro, roda o checklist e marca como aprovado."""
    if not approve_stage.run(slug, assume_yes=yes):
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


STAGES = {"tts": tts}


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


@app.command()
def info() -> None:
    """Mostra o preset e os provedores ativos."""
    cfg = load_config()
    console.print(f"mode=[bold]{cfg['mode']}[/] · llm={cfg['llm']} · tts={cfg['tts']} · image={cfg['image']}")


if __name__ == "__main__":
    app()
