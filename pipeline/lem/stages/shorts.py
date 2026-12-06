"""Etapa 8: Shorts verticais (9:16, ≤ 59 s) derivados do vídeo principal.

Para cada ShortSpec do script.json:
1. Gancho próprio (audio/short-<id>-hook.wav, gerado pelo `lem tts`) + cenas de `scene_ids`
   (reaproveitam os WAVs e as palavras do vídeo principal, com frames recalculados) + CTA
   (audio/short-<id>-cta.wav).
2. Grava projects/<slug>/shorts/<id>.json (timeline format="short", 1080x1920) e recusa se passar
   de video.short.max_duration_s (padrão 59 s).
3. Renderiza com a composição Short → out/short-<id>.mp4.
4. Capa (`video.short.cover`, ligada por padrão): durante o gancho, a tela inteira vira uma capa com o personagem
   do canal (se houver) e 2–4 palavras enormes (`cover_text`). O quadro 0 sai também como
   out/short-<id>-cover.jpg, que o `lem publish` envia como thumbnail do Short. Assim o feed nunca mostra um
   quadro qualquer do meio do vídeo com a legenda cortada.
5. Loop (item 7 do estudo do algoritmo): a faixa ideal é `video.short.target_s` (30–45 s); fora dela vira aviso.
   O CTA aponta para o vídeo completo e termina numa frase que emenda no gancho, e o fim tem pouca sobra de
   silêncio, para o replay automático soar contínuo.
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
    ShortCover,
    ShortSpec,
    Timeline,
    TimelineScene,
    Visual,
    count_words,
)
from ..palette import video_theme
from .metadata import short_title
from .render import RENDERER_DIR, remotion_command, render_timeline
from .thumbnails import CHARACTER_BACKGROUNDS, CHARACTER_FALLBACK_ACCENT, MIN_ACCENT_CONTRAST, stage_character
from .timeline import SCENE_PADDING_S, load_book_or_none, music_src, place, scene_audio, to_frames

END_PADDING_S = 0.2  # pouca sobra no fim: o replay automático emenda no gancho (loop)
CTA_TEXT = "Vídeo completo no canal"
DEFAULT_TARGET_S = (30.0, 45.0)
COVER_MAX_WORDS = 4


@dataclass
class ShortsReport:
    timelines: list[Path] = field(default_factory=list)
    videos: list[Path] = field(default_factory=list)
    durations_s: dict[str, float] = field(default_factory=dict)
    covers: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def shorts_dir(slug: str) -> Path:
    return project_dir(slug) / "shorts"


def hook_text(spec: ShortSpec, script: Script) -> str:
    """Texto grande do gancho: hook_text, ou a 1ª frase do gancho se couber em 7 palavras, ou o título do livro."""
    if spec.hook_text.strip():
        return spec.hook_text.strip()
    first = re.split(r"(?<=[.?!])\s+", spec.hook_narration.strip())[0]
    return first if count_words(first) <= 7 else script.book.title


def cover_text(spec: ShortSpec, script: Script) -> str:
    """Texto da capa: cover_text; senão o texto do gancho se couber em 4 palavras; senão o nome do livro."""
    if spec.cover_text.strip():
        return spec.cover_text.strip()
    text = hook_text(spec, script)
    return text if count_words(text) <= COVER_MAX_WORDS else short_title(script.book.title)


def cover_cfg(cfg: dict[str, Any]) -> bool:
    return bool(cfg.get("video", {}).get("short", {}).get("cover", True))


def cover_path(slug: str, short_id: str) -> Path:
    return project_dir(slug) / "out" / f"short-{short_id}-cover.jpg"


def cover_accent(theme: dict[str, Any]) -> str:
    """Cor da última palavra da capa: a cor viva do livro (primary/accent) legível no navy; senão amarelo.

    Branco, cinza e tons apagados não servem: a palavra de destaque precisa saltar no feed.
    """
    import colorsys

    from ..palette import contrast

    for color in (theme.get("primary"), theme.get("accent")):
        if not color:
            continue
        r, g, b = (int(color.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4))
        _, light, sat = colorsys.rgb_to_hls(r, g, b)
        vivid = sat >= 0.45 and 0.35 <= light <= 0.8
        if vivid and all(contrast(color, bg) >= MIN_ACCENT_CONTRAST for bg in CHARACTER_BACKGROUNDS):
            return color
    return CHARACTER_FALLBACK_ACCENT


def short_cover_overlay(
    spec: ShortSpec, script: Script, scenes: list[TimelineScene], theme: dict[str, Any], character_src: str | None
) -> ShortCover:
    book = short_title(script.book.title)
    text = cover_text(spec, script)
    label = f"{book} · {script.book.author}" if script.book.author else book
    if text.casefold() == book.casefold() and script.book.author:  # capa já é o nome do livro: a faixa leva o autor
        label = script.book.author
    return ShortCover(
        text=text,
        book=label,
        accent=cover_accent(theme),
        character_src=character_src,
        duration_frames=scenes[0].duration_frames,  # o gancho inteiro
    )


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


def target_range(cfg: dict[str, Any]) -> tuple[float, float]:
    raw = cfg.get("video", {}).get("short", {}).get("target_s") or DEFAULT_TARGET_S
    return float(raw[0]), float(raw[1])


def duration_warning(short_id: str, duration_s: float, cfg: dict[str, Any]) -> str | None:
    low, high = target_range(cfg)
    if low <= duration_s <= high:
        return None
    hint = "tire uma cena de scene_ids" if duration_s > high else "inclua mais uma cena em scene_ids"
    return (
        f"Short '{short_id}' com {duration_s:.0f} s, fora da faixa ideal de {low:.0f}–{high:.0f} s "
        f"(Shorts curtos retêm e repetem mais). Nos próximos roteiros, {hint}."
    )


def short_cover(slug: str, scenes: list[TimelineScene], fps: int, cfg: dict[str, Any]) -> CoverOverlay | None:
    """No Short, a miniatura da capa só aparece no CTA final (`video.cover_thumb.shorts`)."""
    opts = cover.thumb_settings(cfg)
    if not opts["shorts"] or not scenes:
        return None
    last = scenes[-1]
    window = (last.start_frame, min(last.duration_frames, to_frames(float(opts["cta_s"]), fps)))
    return cover.overlay(slug, load_book_or_none(slug), cfg, [window])


def build(
    slug: str, script: Script, spec: ShortSpec, cfg: dict[str, Any], character_src: str | None = None
) -> Timeline:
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
    theme = video_theme(slug, script.theme_id)
    return Timeline(
        format="short",
        fps=fps,
        width=int(short.get("width", 1080)),
        height=int(short.get("height", 1920)),
        duration_frames=cursor,
        title=short_title(script.book.title),  # faixa do topo: só o nome do livro, sem o subtítulo
        theme=theme,
        music_src=music_src(slug, cfg),
        ducking_db=float(cfg.get("music", {}).get("ducking_db", -20)),
        chapters=[],
        scenes=scenes,
        cover=short_cover(slug, scenes, fps, cfg),
        short_cover=short_cover_overlay(spec, script, scenes, json.loads(theme.model_dump_json()), character_src)
        if cover_cfg(cfg)
        else None,
    )


def render_cover(slug: str, tl_file: Path, out: Path, *, renderer_dir: Path, runner) -> Path | None:
    """Quadro 0 do Short (a capa) em JPEG, para a thumbnail. Falha vira None: o Short segue sem ela."""
    cmd = remotion_command(tl_file.resolve(), out.resolve(), "Short", action="still")
    cmd += ["--frame=0", "--image-format=jpeg", "--jpeg-quality=88"]
    result = runner(cmd, cwd=renderer_dir)
    return out if result.returncode == 0 else None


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
    character_src = None
    if cover_cfg(cfg):  # mesmo personagem da thumbnail (cache por hash: não gera nem cobra duas vezes)
        character_src, warning = stage_character(slug, script, cfg, renderer_dir)
        if warning:
            report.warnings.append(warning)
    # monta e valida todos antes de renderizar: um Short longo demais falha cedo, sem render perdido
    built = [(spec, build(slug, script, spec, cfg, character_src)) for spec in specs]
    for spec, tl in built:
        path = shorts_dir(slug) / f"{spec.id}.json"
        write_json(path, json.loads(tl.model_dump_json()))
        report.timelines.append(path)
        report.durations_s[spec.id] = tl.duration_frames / tl.fps
        warning = duration_warning(spec.id, report.durations_s[spec.id], cfg)
        if warning:
            report.warnings.append(warning)
    if render:
        for spec, _ in built:
            out = project_dir(slug) / "out" / f"short-{spec.id}.mp4"
            path = shorts_dir(slug) / f"{spec.id}.json"
            report.videos.append(render_timeline(slug, path, out, "Short", renderer_dir=renderer_dir, runner=runner))
            if cover_cfg(cfg):
                image = render_cover(slug, path, cover_path(slug, spec.id), renderer_dir=renderer_dir, runner=runner)
                if image:
                    report.covers.append(image)
                else:
                    report.warnings.append(f"capa do Short '{spec.id}' não renderizada; o YouTube escolhe o quadro")
    return report
