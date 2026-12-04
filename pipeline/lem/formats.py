"""Formatos de vídeo em rodízio (estudo do algoritmo de 2026, item 3).

A política de "conteúdo inautêntico" do YouTube olha o padrão do canal inteiro: vídeos com "só diferenças
superficiais" são o exemplo oficial. Por isso o roteiro alterna 4 formatos. A estrutura validada em
`models.Script` (gancho, 3–5 ideias, quiz, self_check/challenge, recap antes do cta) continua igual; o que
muda é como as ideias nascem, a ordem das cenas do meio e o tom.

Escolha: `video_format` do book.yaml, se preenchido; senão, o formato menos usado nos últimos roteiros
aprovados, nunca o mesmo do vídeo anterior (desempate pela ordem de FORMAT_ORDER).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import get_args

from . import config
from .models import Book, Script, VideoFormat

FORMAT_ORDER: tuple[str, ...] = get_args(VideoFormat)
RECENT_WINDOW = 8  # roteiros recentes considerados no rodízio


@dataclass(frozen=True)
class FormatSpec:
    label: str
    guidance: str


FORMATS: dict[str, FormatSpec] = {
    "missoes": FormatSpec(
        label="Missões",
        guidance=(
            "Cada ideia é uma **missão** curta: abre com um problema ou pergunta concreta de quem assiste, entrega "
            "a resposta dentro da própria cena (recompensa já, não só no fim) e termina com uma frase que cria "
            'vontade de ver a próxima ("isso resolve o começo, mas não explica por que a gente desiste no '
            'terceiro dia"). Quiz depois da 2ª ideia.'
        ),
    ),
    "erros": FormatSpec(
        label="Os erros que o livro corrige",
        guidance=(
            "O vídeo é organizado pelos **erros comuns** que o livro corrige. Cada ideia abre nomeando um erro que "
            "o espectador provavelmente comete (concreto, do cotidiano brasileiro), mostra por que ele dá errado "
            "segundo o autor e termina com a correção prática. O `title_hook` e a thumbnail falam do erro, não do "
            'acerto. Abra o vídeo com o erro mais caro. Quiz logo depois da 1ª ideia ("qual destes é o erro?") e '
            'self_check perto do fim ("quantos destes erros você comete?").'
        ),
    ),
    "caso": FormatSpec(
        label="Um caso do começo ao fim",
        guidance=(
            "Escolha **uma história ou caso real que está no livro** (com fonte; se não houver um caso confiável, "
            "use o exemplo mais concreto do livro) e conduza o vídeo inteiro por ela. O gancho é uma cena no meio "
            "da tensão dessa história. As ideias aparecem como lições que o caso revela, em ordem cronológica, e "
            'pelo menos 2 cenas são do tipo `story`. O open loop do contexto é "como essa história termina", '
            'resolvido no recap. Quiz no meio do caso ("o que você faria aqui?"), challenge antes do recap.'
        ),
    ),
    "vale_a_pena": FormatSpec(
        label="Vale a pena ler?",
        guidance=(
            "Análise crítica do canal: **para quem o livro é e para quem não é**. As ideias alternam o que o livro "
            "acerta (com exemplo e aplicação) e onde ele exagera ou envelhece, sempre com a crítica atribuída a uma "
            "fonte ou explicada como leitura do canal (nunca experiência pessoal inventada). O `personal_take` "
            "ganha peso: uma cena inteira dedicada às limitações. Feche com um veredito claro por perfil de leitor "
            '("se você X, leia; se você Y, pule para o capítulo Z"). Quiz no começo ("qual destas promessas o '
            'livro cumpre?"), self_check antes do veredito.'
        ),
    ),
}


def recent_formats(*, exclude: str = "", limit: int = RECENT_WINDOW) -> list[str]:
    """Formatos dos roteiros aprovados de outros livros, do mais recente para o mais antigo."""
    found: list[tuple[float, str]] = []
    for path in config.PROJECTS_DIR.glob("*/script.json"):
        if path.parent.name == exclude:
            continue
        try:
            script = Script.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if script.status == "approved":
            found.append((path.stat().st_mtime, script.video_format))
    found.sort(reverse=True)
    return [f for _, f in found[:limit]]


def pick(book: Book, recent: list[str] | None = None) -> str:
    """Formato do próximo roteiro: o do book.yaml ou o menos usado recentemente (nunca repete o anterior)."""
    if book.video_format:
        return book.video_format
    recent = recent_formats(exclude=book.slug) if recent is None else recent
    candidates = [f for f in FORMAT_ORDER if not recent or f != recent[0]]
    return min(candidates, key=lambda f: (recent.count(f), FORMAT_ORDER.index(f)))
