"""Pacote do teste A/B do YouTube Studio (estudo do algoritmo de 2026, item 5).

O "Testar e comparar" do Studio aceita até 3 títulos e 3 thumbnails e escolhe o vencedor por tempo assistido
por impressão (não por clique). A Data API não liga esse teste, então o pipeline deixa tudo pronto para colar:
`projects/<slug>/out/ab-test.md` com os 3 títulos, as 3 thumbnails e o link do vídeo no Studio. O `lem daily`
gera o arquivo depois do upload; o workflow o mostra no resumo do run e guarda no repositório.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import project_dir


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def ab_test_path(slug: str) -> Path:
    return project_dir(slug) / "out" / "ab-test.md"


def render(slug: str) -> str | None:
    """Markdown do teste A/B; None se ainda não há títulos (metadata.json) para testar."""
    out = project_dir(slug) / "out"
    main = _read_json(out / "metadata.json").get("main", {})
    titles = [str(t) for t in main.get("titles") or []][:3]
    if len(titles) < 2:
        return None
    selected = main.get("selected_title", 0)
    selected = selected if isinstance(selected, int) and 0 <= selected < len(titles) else 0
    thumbs = sorted(p.name for p in out.glob("thumb-[0-9].png"))[:3]
    video = _read_json(out / "published.json").get("main", {})
    video_id = video.get("video_id")

    lines = [f"# Teste A/B: {titles[selected]}", ""]
    if video_id:
        lines += [f"Vídeo no Studio: https://studio.youtube.com/video/{video_id}/edit", ""]
        if video.get("publish_at"):
            lines += [f"Fica público em: {video['publish_at']} (UTC). Ligue o teste antes ou logo depois.", ""]
    lines += ["## Títulos (cole os 3)", ""]
    lines += [f"{i}. {t}" + (" ← enviado" if i - 1 == selected else "") for i, t in enumerate(titles, 1)]
    lines += ["", "## Thumbnails", ""]
    if thumbs:
        lines += [f"- {name}" + (" ← enviada" if name == "thumb-1.png" else "") for name in thumbs]
        lines += [
            "",
            "Baixe no artefato `video-<run>-<slot>` do run do Actions (Vídeo diário → run do dia → Artifacts), "
            "que fica 7 dias.",
        ]
    else:
        lines += ["- (nenhuma thumbnail em out/: rode lem thumbnails)"]
    lines += [
        "",
        "## No YouTube Studio (cerca de 1 minuto)",
        "",
        "1. Abra o link acima → Detalhes.",
        '2. Na miniatura ou no título, escolha a opção de teste A/B ("Testar e comparar").',
        "3. Cole os 3 títulos e envie as 3 thumbnails (ou só uma das duas coisas).",
        "4. O YouTube escolhe o vencedor pelo tempo assistido por impressão; anote qual venceu para ajustar o "
        "roteirista.",
        "",
    ]
    return "\n".join(lines)


def write(slug: str) -> Path | None:
    text = render(slug)
    if text is None:
        return None
    path = ab_test_path(slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
