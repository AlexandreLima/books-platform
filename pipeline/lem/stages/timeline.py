"""Etapa 6: timeline.json, o contrato com o renderer (renderer/src/schema.ts).

- Frames por cena = duração do áudio + respiro (0,3 s), a 30 fps.
- Quiz: insere uma pausa de interação (5 s) entre a pergunta e a revelação, gravando um WAV
  próprio da cena com o silêncio no meio (audio/<id>.quiz.wav); a legenda acompanha o deslocamento.
- Palavras em frames absolutos (o renderer converte para o frame local da cena).
- Capítulos a partir de `scene.chapter` (o primeiro sempre em 0, regra do YouTube).
- Música: uma faixa de assets/music escolhida pelo slug (nenhuma se a pasta estiver vazia).
- Tema de lem/themes/<theme_id>.json; variante de layout determinística por slug + cena.
- Miniatura da capa (`video.cover_thumb`): nos primeiros segundos e no começo da cena de CTA (link da Amazon).
"""

from __future__ import annotations

import json
import math
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import cover
from ..audio import wav_duration
from ..config import ROOT, THEMES_DIR, load_config, project_dir
from ..io import content_hash, require_approved, write_json
from ..models import Book, Scene, SceneType, Script, Theme, Timeline, TimelineScene, TimelineWord
from ..palette import video_theme
from .align import Word, load_words, tokenize

SCENE_PADDING_S = 0.3
END_PADDING_S = 1.0
QUIZ_PAUSE_S = 5.0
MUSIC_EXTS = {".mp3", ".wav", ".m4a", ".ogg"}


@dataclass
class TimelineReport:
    path: Path
    duration_s: float
    min_s: float
    max_s: float
    music: str | None

    @property
    def warning(self) -> str | None:
        if self.duration_s < self.min_s:
            return f"duração {self.duration_s:.1f} s abaixo do mínimo de {self.min_s:.0f} s (config video.main)"
        if self.duration_s > self.max_s:
            return f"duração {self.duration_s:.1f} s acima do máximo de {self.max_s:.0f} s (config video.main)"
        return None


def timeline_path(slug: str) -> Path:
    return project_dir(slug) / "timeline.json"


def load_theme(theme_id: str) -> Theme:
    path = THEMES_DIR / f"{theme_id}.json"
    if not path.exists():
        options = ", ".join(sorted(p.stem for p in THEMES_DIR.glob("*.json")))
        raise FileNotFoundError(f"Tema '{theme_id}' não existe em lem/themes/. Opções: {options}")
    return Theme.model_validate_json(path.read_text(encoding="utf-8"))


def seed(*parts: str) -> int:
    return int(content_hash(*parts), 16)


def pick_music(slug: str, library: Path) -> Path | None:
    tracks = sorted(p for p in library.glob("*") if p.suffix.lower() in MUSIC_EXTS) if library.is_dir() else []
    return tracks[seed(slug, "music") % len(tracks)] if tracks else None


def chapters_for(scenes: list[tuple[Scene, int]]) -> list[tuple[int, str]]:
    chapters = [(start, s.chapter) for s, start in scenes if s.chapter]
    if not chapters or chapters[0][0] != 0:
        chapters.insert(0, (0, "Introdução"))
    return chapters


def insert_pause(src: Path, dst: Path, at_s: float, pause_s: float) -> None:
    """Copia o WAV inserindo `pause_s` de silêncio no instante `at_s`."""
    with wave.open(str(src), "rb") as w:
        params = w.getparams()
        frames = w.readframes(w.getnframes())
    bytes_per_frame = params.sampwidth * params.nchannels
    cut = int(at_s * params.framerate) * bytes_per_frame
    silence = b"\x00" * int(pause_s * params.framerate) * bytes_per_frame
    with wave.open(str(dst), "wb") as out:
        out.setparams(params)
        out.writeframes(frames[:cut] + silence + frames[cut:])


def quiz_split(scene: Scene, words: list[Word]) -> float | None:
    """Instante (s) entre o fim da pergunta e o início da revelação, pelo número de palavras da narração."""
    n = len(tokenize(scene.narration))
    if not scene.quiz or n == 0 or n >= len(words):
        return None
    return (words[n - 1].end + words[n].start) / 2


def to_frames(seconds: float, fps: int) -> int:
    return int(round(seconds * fps))


@dataclass
class SceneAudio:
    """Áudio pronto de uma cena: arquivo (em audio/), duração em segundos e palavras alinhadas."""

    name: str
    duration_s: float
    words: list[Word]


def scene_audio(slug: str, scene: Scene, audio_name: str | None = None) -> SceneAudio:
    """Carrega WAV + palavras de uma cena. No quiz, grava <id>.quiz.wav com a pausa de interação."""
    audio_dir = project_dir(slug) / "audio"
    name = audio_name or scene.id
    wav = audio_dir / f"{name}.wav"
    if not wav.exists():
        raise FileNotFoundError(f"Falta {wav}. Rode: lem tts {slug}")
    words = load_words(slug, name)
    duration = wav_duration(wav)
    split = quiz_split(scene, words) if scene.type == SceneType.QUIZ else None
    if split is None:
        return SceneAudio(wav.name, duration, words)
    padded = f"{name}.quiz.wav"
    insert_pause(wav, audio_dir / padded, split, QUIZ_PAUSE_S)
    shifted = [Word(w.text, w.start + QUIZ_PAUSE_S, w.end + QUIZ_PAUSE_S) if w.start >= split else w for w in words]
    return SceneAudio(padded, duration + QUIZ_PAUSE_S, shifted)


def place(
    slug: str, scene: Scene, audio: SceneAudio, cursor: int, fps: int, tail_s: float, *, variants: int = 2
) -> TimelineScene:
    """Posiciona a cena a partir do frame `cursor` (duração = áudio + respiro `tail_s`)."""
    n_frames = max(1, math.ceil((audio.duration_s + tail_s) * fps))
    return TimelineScene(
        id=scene.id,
        type=scene.type,
        start_frame=cursor,
        duration_frames=n_frames,
        audio_src=f"projects/{slug}/audio/{audio.name}",  # dentro de renderer/public (o render copia)
        on_screen_text=scene.on_screen_text,
        emphasis_words=scene.emphasis_words,
        visual=scene.visual,
        layout_variant=seed(slug, scene.id) % variants,
        quiz=scene.quiz,
        checklist=scene.checklist,
        words=[
            TimelineWord(
                text=w.text,
                start_frame=cursor + to_frames(w.start, fps),
                end_frame=cursor + max(to_frames(w.end, fps), to_frames(w.start, fps) + 1),
            )
            for w in audio.words
        ],
    )


def load_book_or_none(slug: str) -> Book | None:
    from ..io import load_book

    try:
        return load_book(slug)
    except FileNotFoundError:
        return None


def cover_windows(scenes: list[TimelineScene], fps: int, cfg: dict[str, Any]) -> list[tuple[int, int]]:
    """Abertura (`intro_s`) e início da cena de CTA (`cta_s`), cada janela limitada à duração disponível."""
    opts = cover.thumb_settings(cfg)
    total = sum(s.duration_frames for s in scenes)
    windows = [(0, min(total, to_frames(float(opts["intro_s"]), fps)))]
    for s in scenes:
        if s.type == SceneType.CTA:
            windows.append((s.start_frame, min(s.duration_frames, to_frames(float(opts["cta_s"]), fps))))
    return windows


def music_src(slug: str, cfg: dict[str, Any]) -> str | None:
    music = pick_music(slug, ROOT / cfg.get("music", {}).get("library", "assets/music"))
    return f"projects/{slug}/music/{music.name}" if music else None


def build(slug: str, script: Script, cfg: dict[str, Any]) -> Timeline:
    fps = int(cfg.get("video", {}).get("fps", 30))
    main = cfg.get("video", {}).get("main", {})

    scenes: list[TimelineScene] = []
    placed: list[tuple[Scene, int]] = []
    cursor = 0
    for i, scene in enumerate(script.scenes):
        tail = END_PADDING_S if i == len(script.scenes) - 1 else SCENE_PADDING_S
        ts = place(slug, scene, scene_audio(slug, scene), cursor, fps, tail)
        scenes.append(ts)
        placed.append((scene, cursor))
        cursor += ts.duration_frames

    return Timeline(
        format="main",
        fps=fps,
        width=int(main.get("width", 1920)),
        height=int(main.get("height", 1080)),
        duration_frames=cursor,
        title=script.book.title,
        theme=video_theme(slug, script.theme_id),
        music_src=music_src(slug, cfg),
        ducking_db=float(cfg.get("music", {}).get("ducking_db", -20)),
        chapters=chapters_for(placed),
        scenes=scenes,
        cover=cover.overlay(slug, load_book_or_none(slug), cfg, cover_windows(scenes, fps, cfg)),
    )


def chapters_txt(timeline: Timeline) -> str:
    """Lista de capítulos no formato da descrição do YouTube (mm:ss Título)."""
    lines = []
    for frame, title in timeline.chapters:
        s = frame // timeline.fps
        lines.append(f"{s // 60:02d}:{s % 60:02d} {title}")
    return "\n".join(lines) + "\n"


def run(slug: str, *, cfg: dict[str, Any] | None = None) -> TimelineReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    timeline = build(slug, script, cfg)
    path = timeline_path(slug)
    write_json(path, json.loads(timeline.model_dump_json()))
    out = project_dir(slug) / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "chapters.txt").write_text(chapters_txt(timeline), encoding="utf-8")
    main = cfg.get("video", {}).get("main", {})
    music_cfg = cfg.get("music", {})
    music = pick_music(slug, ROOT / music_cfg.get("library", "assets/music"))
    return TimelineReport(
        path=path,
        duration_s=timeline.duration_frames / timeline.fps,
        min_s=float(main.get("min_duration_s", 270)),
        max_s=float(main.get("max_duration_s", 570)),
        music=str(music) if music else None,
    )
