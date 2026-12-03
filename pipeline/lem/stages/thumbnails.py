"""Etapa 9: 3 variações de thumbnail (1280x720) com a composição Thumbnail (renderStill).

- Título curto (thumbnail_text do script.json, ou o on_screen_text do hook), palavra de ênfase,
  selo "Resumo em N min" e o nome do livro + autor. Nunca usa a capa original.
- Cores e fontes do tema do roteiro. Saída: out/thumb-1.png, thumb-2.png, thumb-3.png
  (+ out/thumbnails/props-<n>.json, para reproduzir).
- Com o personagem ligado (`character.enabled` + OPENAI_API_KEY, lem/character.py): a 1ª é "antes e depois"
  com o personagem no figurino do livro, a 2ª o personagem confiante ao lado do título e a 3ª a tipográfica
  (para teste A/B). O nome do livro aparece em todas. Sem personagem, as 3 são tipográficas.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import character
from ..config import load_config, project_dir
from ..io import load_book, require_approved, write_json
from ..models import SceneType, Script, Timeline
from ..palette import contrast, video_theme
from .align import normalize
from .render import RENDERER_DIR, check_renderer, remotion_command
from .timeline import timeline_path

MAX_TITLE = 40

# Fundos fixos das thumbs com personagem (Thumbnail.tsx): navy do personagem (CHAR_BG) e o tom mais claro do
# painel em degradê. O destaque precisa ser legível nos dois; se nenhuma cor da capa servir (capa preta, por
# exemplo), usa o amarelo do contorno do personagem.
CHARACTER_BACKGROUNDS = ("#0C111F", "#2A3A86")
CHARACTER_FALLBACK_ACCENT = "#FFC83D"
MIN_ACCENT_CONTRAST = 3.0


def character_accent(theme: dict[str, Any]) -> str:
    """Cor de destaque das thumbs com personagem: a 1ª entre accent/primary do tema legível nos fundos escuros."""
    for color in (theme.get("accent"), theme.get("primary")):
        if color and all(contrast(color, bg) >= MIN_ACCENT_CONTRAST for bg in CHARACTER_BACKGROUNDS):
            return color
    return CHARACTER_FALLBACK_ACCENT


@dataclass
class ThumbnailsReport:
    images: list[Path] = field(default_factory=list)
    title: str = ""
    warnings: list[str] = field(default_factory=list)


def thumb_title(script: Script) -> str:
    if script.thumbnail_text.strip():
        return script.thumbnail_text.strip()
    hook = next((s for s in script.scenes if s.type == SceneType.HOOK), None)
    text = hook.on_screen_text.strip() if hook and hook.on_screen_text.strip() else script.book.title
    return text[:MAX_TITLE].rsplit(" ", 1)[0] if len(text) > MAX_TITLE else text


def emphasis_for(title: str, script: Script) -> str | None:
    """Palavra de ênfase: a 1ª emphasis_word do hook presente no título; senão a última palavra (≥ 4 letras)."""
    words = {normalize(w): w for w in title.split()}
    hook = next((s for s in script.scenes if s.type == SceneType.HOOK), None)
    for e in hook.emphasis_words if hook else []:
        if normalize(e) in words:
            return normalize(e)
    last = normalize(title.split()[-1]) if title.split() else ""
    return last if len(last) >= 4 else None


def duration_minutes(slug: str, script: Script) -> int:
    path = timeline_path(slug)
    if path.exists():
        tl = Timeline.model_validate_json(path.read_text(encoding="utf-8"))
        seconds = tl.duration_frames / tl.fps
    else:
        seconds = script.estimated_duration_s
    return max(1, round(seconds / 60))


def props_for(slug: str, script: Script, variant: int, character_src: str | None = None) -> dict[str, Any]:
    from .metadata import short_title

    title = thumb_title(script)
    subtitle = f"{script.book.title} · {script.book.author}" if script.book.author else script.book.title
    props: dict[str, Any] = {
        "title": title,
        "subtitle": subtitle,
        "variant": variant,
        "theme": json.loads(video_theme(slug, script.theme_id).model_dump_json()),
        "badge": f"Resumo em {duration_minutes(slug, script)} min",
    }
    if emphasis := emphasis_for(title, script):
        props["emphasis"] = emphasis
    if character_src and variant < 2:  # a 3ª fica tipográfica, para comparar
        props["character"] = character_src
        props["theme"] = {**props["theme"], "accent": character_accent(props["theme"])}
        props["bookName"] = short_title(script.book.title)
    return props


def stage_character(slug: str, script: Script, cfg: dict[str, Any], renderer_dir: Path) -> tuple[str | None, str]:
    """Gera o personagem e copia para renderer/public (de onde o staticFile lê). Devolve (src, aviso)."""
    try:
        outfit = load_book(slug).outfit or "casual"
    except FileNotFoundError:
        outfit = "casual"
    result = character.generate(slug, outfit, cfg)
    if result.path is None:
        return None, result.warning
    src = f"projects/{slug}/character.png"
    dst = renderer_dir / "public" / src
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(result.path, dst)
    return src, ""


def run(
    slug: str,
    *,
    cfg: dict[str, Any] | None = None,
    renderer_dir: Path = RENDERER_DIR,
    runner=subprocess.run,
) -> ThumbnailsReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    variants = int(cfg.get("video", {}).get("thumbnail", {}).get("variants", 3))
    check_renderer(renderer_dir)
    out_dir = project_dir(slug) / "out"
    report = ThumbnailsReport(title=thumb_title(script))
    character_src, warning = stage_character(slug, script, cfg, renderer_dir)
    if warning:
        report.warnings.append(warning)
    for variant in range(min(variants, 3)):
        props_file = out_dir / "thumbnails" / f"props-{variant + 1}.json"
        write_json(props_file, props_for(slug, script, variant, character_src))
        image = out_dir / f"thumb-{variant + 1}.png"
        cmd = remotion_command(props_file.resolve(), image.resolve(), "Thumbnail", action="still")
        result = runner(cmd, cwd=renderer_dir)
        if result.returncode != 0:
            raise RuntimeError(f"O Remotion falhou na thumbnail {variant + 1} (código {result.returncode}).")
        report.images.append(image)
    return report
