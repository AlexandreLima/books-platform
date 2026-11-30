"""Etapa 8: Shorts verticais (9:16, ≤ 59 s) derivados do vídeo principal.

Para cada ShortSpec do script.json:
1. Gancho próprio (audio/short-<id>-hook.wav, gerado pelo `lem tts`) + cenas de `scene_ids`
   (reaproveitam os WAVs e as palavras do vídeo principal, com frames recalculados) + CTA
   (audio/short-<id>-cta.wav).
2. Grava projects/<slug>/shorts/<id>.json (timeline format="short", 1080x1920) e recusa se passar
   de video.short.max_duration_s (padrão 59 s).
3. Renderiza com a composição Short → out/short-<id>.mp4.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import cover
from ..config import load_config, project_dir
from ..io import require_approved, write_json
from ..models import (
    SHORT_MAX_SECONDS,
    CoverOverlay,
    Scene,
    SceneType,
    Script,
    ShortSpec,
    Timeline,
    TimelineScene,
    Visual,
    count_words,
)
from ..palette import video_theme
from .metadata import short_title
from .render import RENDERER_DIR, render_timeline
from .timeline import SCENE_PADDING_S, load_book_or_none, music_src, place, scene_audio, to_frames

END_PADDING_S = 0.6
CTA_TEXT = "Resumo completo no canal"


@dataclass
class ShortsReport:
    timelines: list[Path] = field(default_factory=list)
    videos: list[Path] = field(default_factory=list)
    durations_s: dict[str, float] = field(default_factory=dict)


def shorts_dir(slug: str) -> Path:
    return project_dir(slug) / "shorts"


def hook_text(spec: ShortSpec, script: Script) -> str:
    """Texto grande do gancho: hook_text, ou a 1ª frase do gancho se couber em 7 palavras, ou o título do livro."""
    if spec.hook_text.strip():
        return spec.hook_text.strip()
    first = re.split(r"(?<=[.?!])\s+", spec.hook_narration.strip())[0]
    return first if count_words(first) <= 7 else script.book.title


def short_scenes(spec: ShortSpec, script: Script) -> list[tuple[Scene, str]]:
    """(cena, nome do áudio) na ordem do Short: gancho, cenas reaproveitadas, CTA."""
    first = script.scene(spec.scene_ids[0])
    hook = Scene(
        id=f"{spec.id}-hook",
        type=SceneType.HOOK,
        narration=spec.hook_narration,
        on_screen_text=hook_text(spec, script),
        visual=first.visual if first.visual.kind == "icon" else Visual(query="question mark"),
    )
    cta = Scene(
        id=f"{spec.id}-cta",
        type=SceneType.CTA,
        narration=spec.cta_narration,
        on_screen_text=CTA_TEXT,
        visual=Visual(query="play button"),
    )
    reused = [(script.scene(sid), sid) for sid in spec.scene_ids]
    return [(hook, f"short-{spec.id}-hook"), *reused, (cta, f"short-{spec.id}-cta")]


def short_cover(slug: str, scenes: list[TimelineScene], fps: int, cfg: dict[str, Any]) -> CoverOverlay | None:
    """No Short, a miniatura da capa só aparece no CTA final (`video.cover_thumb.shorts`)."""
    opts = cover.thumb_settings(cfg)
    if not opts["shorts"] or not scenes:
        return None
    last = scenes[-1]
    window = (last.start_frame, min(last.duration_frames, to_frames(float(opts["cta_s"]), fps)))
    return cover.overlay(slug, load_book_or_none(slug), cfg, [window])


def build(slug: str, script: Script, spec: ShortSpec, cfg: dict[str, Any]) -> Timeline:
    video = cfg.get("video", {})
    fps = int(video.get("fps", 30))
    short = video.get("short", {})
    max_s = float(short.get("max_duration_s", SHORT_MAX_SECONDS))

    parts = short_scenes(spec, script)
    scenes: list[TimelineScene] = []
    cursor = 0
    for i, (scene, audio_name) in enumerate(parts):
        tail = END_PADDING_S if i == len(parts) - 1 else SCENE_PADDING_S
        ts = place(slug, scene, scene_audio(slug, scene, audio_name), cursor, fps, tail)
        # ids únicos dentro do Short (a mesma cena pode aparecer em Shorts diferentes)
        scenes.append(ts.model_copy(update={"id": f"{spec.id}-{scene.id}" if i not in (0, len(parts) - 1) else ts.id}))
        cursor += ts.duration_frames

    duration_s = cursor / fps
    if duration_s > max_s:
        raise ValueError(
            f"Short '{spec.id}' ficou com {duration_s:.1f} s (máximo {max_s:.0f} s). "
            "Tire uma cena de scene_ids ou encurte o gancho/CTA no script.json (e aprove de novo)."
        )
    return Timeline(
        format="short",
        fps=fps,
        width=int(short.get("width", 1080)),
        height=int(short.get("height", 1920)),
        duration_frames=cursor,
        title=short_title(script.book.title),  # faixa do topo: só o nome do livro, sem o subtítulo
        theme=video_theme(slug, script.theme_id),
        music_src=music_src(slug, cfg),
        ducking_db=float(cfg.get("music", {}).get("ducking_db", -20)),
        chapters=[],
        scenes=scenes,
        cover=short_cover(slug, scenes, fps, cfg),
    )


def run(
    slug: str,
    *,
    cfg: dict[str, Any] | None = None,
    only: str | None = None,
    render: bool = True,
    renderer_dir: Path = RENDERER_DIR,
    runner=subprocess.run,
) -> ShortsReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    specs = [s for s in script.shorts if only is None or s.id == only]
    if not specs:
        raise ValueError(
            f"Nenhum Short '{only}' no script.json." if only else "O script.json não tem Shorts (campo 'shorts')."
        )
    report = ShortsReport()
    # monta e valida todos antes de renderizar: um Short longo demais falha cedo, sem render perdido
    built = [(spec, build(slug, script, spec, cfg)) for spec in specs]
    for spec, tl in built:
        path = shorts_dir(slug) / f"{spec.id}.json"
        write_json(path, json.loads(tl.model_dump_json()))
        report.timelines.append(path)
        report.durations_s[spec.id] = tl.duration_frames / tl.fps
    if render:
        for spec, _ in built:
            out = project_dir(slug) / "out" / f"short-{spec.id}.mp4"
            path = shorts_dir(slug) / f"{spec.id}.json"
            report.videos.append(render_timeline(slug, path, out, "Short", renderer_dir=renderer_dir, runner=runner))
    return report
