"""Etapas ainda não implementadas. Cada uma aponta para o milestone do SDD (docs/02-SDD.md §9)."""

from __future__ import annotations

from ..io import require_approved

MILESTONES = {
    "tts": "M2 — narração por cena (providers/tts)",
    "align": "M2 — timestamps palavra a palavra (faster-whisper)",
    "visuals": "M3/M8 — ícones, ilustrações ou imagens geradas",
    "timeline": "M3 — timeline.json (contrato com o renderer)",
    "render": "M3 — render do vídeo principal com Remotion",
    "shorts": "M6 — timelines verticais + render dos Shorts",
    "thumbnails": "M6 — 3 variações de thumbnail (renderStill)",
    "metadata": "M6 — títulos, descrição com capítulos, tags, comentário fixado",
    "publish": "M7 — upload privado via YouTube Data API",
}


def run(stage: str, slug: str) -> None:
    require_approved(slug)
    raise NotImplementedError(
        f"Etapa '{stage}' ainda não implementada: {MILESTONES[stage]}. "
        "Peça ao Claude Code o prompt correspondente em prompts/00-prompts-de-construcao.md."
    )
