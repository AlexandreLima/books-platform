"""Etapa 3: portão de revisão humana."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from ..io import book_path, load_book, load_script, save_script
from ..models import Book, Script

CHECKLIST = [
    "Os fatos, nomes e números estão corretos (sem invenções)?",
    "Há opinião própria/crítica real (personal_take) e não só paráfrase?",
    "Citações literais: no máximo 2, curtas e com crédito?",
    "O hook prende nos primeiros 15 s sem 'Olá, pessoal'?",
    "O quiz tem 3 opções plausíveis e a resposta certa está correta?",
    "Os Shorts fazem sentido sozinhos (sem depender do vídeo longo)?",
    "Nada de promessa de resultado em saúde, finanças ou jurídico?",
]

AI_DRAFT_CHECKLIST = [
    "As notas e a análise do canal foram rascunhadas por IA: você leu e concorda com elas (ou as editou)?",
    "O roteiro não finge leitura ou experiência pessoal ('quando li', 'mudou minha vida')?",
    "Você conferiu as fontes e resolveu (ou removeu do roteiro) os pontos em 'uncertainties'?",
]


def _load_book(slug: str) -> Book | None:
    return load_book(slug) if book_path(slug).exists() else None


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
    book = _load_book(slug)
    checklist = list(CHECKLIST)
    if book and book.content_origin == "ai_draft":
        console.print("[yellow]Atenção:[/] notas e opinião deste livro foram geradas por IA a partir do nome.")
        for src in book.sources:
            console.print(f"  fonte: {src}")
        for item in book.uncertainties:
            console.print(f"  [red]não confirmado:[/] {item}")
        checklist += AI_DRAFT_CHECKLIST
    if not assume_yes:
        for item in checklist:
            if console.input(f"[yellow]?[/] {item} [s/N] ").strip().lower() not in {"s", "sim", "y"}:
                console.print("[red]Reprovado.[/] Edite o script.json e rode de novo.")
                return False
    script.status = "approved"
    script.approved_by = "human"
    save_script(slug, script)
    console.print("[green]Roteiro aprovado.[/]")
    return True


def approve_automatically(slug: str, report) -> bool:
    """Portão automático: aprova só se a revisão de conformidade da fase `script` passou sem bloqueios."""
    if report.phase != "script" or not report.passed:
        return False
    script = load_script(slug)
    script.status = "approved"
    script.approved_by = "auto:compliance"
    save_script(slug, script)
    return True
