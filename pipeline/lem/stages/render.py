"""Etapa 7: render do vídeo principal com o Remotion (renderer/).

1. Copia os áudios (e a música) do projeto para renderer/public/projects/<slug>/ (ignorado no git),
   que é de onde o `staticFile()` do Remotion lê.
2. Roda `npx remotion render src/index.ts MainVideo <saída> --props=<timeline.json>`.
3. Grava projects/<slug>/out/video.mp4.

Variáveis opcionais: LEM_BROWSER_EXECUTABLE (Chrome/Chromium já instalado, evita o download do
Remotion) e LEM_RENDER_CONCURRENCY.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from ..config import ROOT, project_dir
from ..io import require_approved
from ..models import Timeline
from .timeline import timeline_path

RENDERER_DIR = ROOT / "renderer"


def stage_assets(slug: str, timeline: Timeline, renderer_dir: Path = RENDERER_DIR) -> list[Path]:
    """Copia para renderer/public os arquivos referenciados no timeline. Devolve os destinos."""
    public = renderer_dir / "public"
    copied: list[Path] = []
    srcs = [s.audio_src for s in timeline.scenes if s.audio_src] + [s.asset_src for s in timeline.scenes if s.asset_src]
    if timeline.cover:
        srcs.append(timeline.cover.src)
    prefix = f"projects/{slug}/"
    for rel in srcs:
        if not rel.startswith(prefix):
            raise ValueError(f"Caminho inesperado no timeline: {rel} (esperado {prefix}...)")
        src = project_dir(slug) / rel.removeprefix(prefix)
        if not src.exists():
            raise FileNotFoundError(f"{src} não existe. Rode de novo: lem timeline {slug}")
        copied.append(_copy(src, public / rel))
    if timeline.music_src:
        music = ROOT / "assets" / "music" / Path(timeline.music_src).name
        if not music.exists():
            raise FileNotFoundError(f"Música {music} não encontrada. Rode de novo: lem timeline {slug}")
        copied.append(_copy(music, public / timeline.music_src))
    return copied


def _copy(src: Path, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime or dst.stat().st_size != src.stat().st_size:
        shutil.copy2(src, dst)
    return dst


def remotion_command(
    props_file: Path, output: Path, composition: str = "MainVideo", *, action: str = "render"
) -> list[str]:
    """`npx remotion render|still` com as props de um arquivo JSON."""
    cmd = ["npx", "remotion", action, "src/index.ts", composition, str(output), f"--props={props_file}"]
    if browser := os.environ.get("LEM_BROWSER_EXECUTABLE"):
        cmd.append(f"--browser-executable={browser}")
    if action == "render" and (concurrency := os.environ.get("LEM_RENDER_CONCURRENCY")):
        cmd.append(f"--concurrency={concurrency}")
    return cmd


def check_renderer(renderer_dir: Path = RENDERER_DIR) -> None:
    if not (renderer_dir / "node_modules").exists():
        raise RuntimeError(f"Dependências do renderer não instaladas. Rode: cd {renderer_dir} && npm install")
    if shutil.which("npx") is None:
        raise RuntimeError("npx não encontrado. Instale o Node.js 20+ (https://nodejs.org).")


def render_timeline(
    slug: str,
    tl_file: Path,
    out: Path,
    composition: str,
    *,
    renderer_dir: Path = RENDERER_DIR,
    runner=subprocess.run,
) -> Path:
    """Renderiza um timeline.json (vídeo principal ou Short) com a composição indicada."""
    timeline = Timeline.model_validate_json(tl_file.read_text(encoding="utf-8"))
    check_renderer(renderer_dir)
    stage_assets(slug, timeline, renderer_dir)
    out.parent.mkdir(parents=True, exist_ok=True)
    result = runner(remotion_command(tl_file.resolve(), out.resolve(), composition), cwd=renderer_dir)
    if result.returncode != 0:
        raise RuntimeError(f"O Remotion falhou (código {result.returncode}). Veja a saída acima.")
    return out


def run(slug: str, *, renderer_dir: Path = RENDERER_DIR, runner=subprocess.run) -> Path:
    require_approved(slug)
    tl_file = timeline_path(slug)
    if not tl_file.exists():
        raise FileNotFoundError(f"{tl_file} não existe. Rode antes: lem timeline {slug}")
    out = project_dir(slug) / "out" / "video.mp4"
    return render_timeline(slug, tl_file, out, "MainVideo", renderer_dir=renderer_dir, runner=runner)
