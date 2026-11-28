"""Etapa 3: portão de revisão humana."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from ..io import load_script, save_script
from ..models import Script

CHECKLIST = [
    "Os fatos, nomes e números estão corretos (sem invenções)?",
    "Há opinião própria/crítica real (personal_take) e não só paráfrase?",
    "Citações literais: no máximo 2, curtas e com crédito?",
    "O hook prende nos primeiros 15 s sem 'Olá, pessoal'?",
    "O quiz tem 3 opções plausíveis e a resposta certa está correta?",
    "Os Shorts fazem sentido sozinhos (sem depender do vídeo longo)?",
    "Nada de promessa de resultado em saúde, finanças ou jurídico?",
]


def show(script: Script, console: Console) -> None:
    console.rule(f"[bold]{script.book.title}[/] — {script.angle}")
    t = Table("id", "tipo", "narração", "tela", show_lines=True)
    for s in script.scenes:
        flag = " [red](confiança baixa)[/]" if s.confidence == "low" else ""
        t.add_row(s.id, s.type.value, s.spoken_text + flag, s.on_screen_text)
    console.print(t)
    console.print(
        f"Palavras: {script.total_words} · duração estimada: {script.estimated_duration_s / 60:.1f} min · "
        f"tema: {script.theme_id} · shorts: {len(script.shorts)}"
    )
    console.print(f"[bold]Opinião:[/] {script.personal_take}")


def run(slug: str, *, assume_yes: bool = False) -> bool:
    console = Console()
    script = load_script(slug)  # já valida as regras estruturais
    show(script, console)
    if not assume_yes:
        for item in CHECKLIST:
            if console.input(f"[yellow]?[/] {item} [s/N] ").strip().lower() not in {"s", "sim", "y"}:
                console.print("[red]Reprovado.[/] Edite o script.json e rode de novo.")
                return False
    script.status = "approved"
    save_script(slug, script)
    console.print("[green]Roteiro aprovado.[/]")
    return True
