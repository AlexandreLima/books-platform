"""Etapa 5: alinhamento. Timestamps palavra a palavra de cada WAV, para a legenda karaokê.

Grava projects/<slug>/words/<nome>.json com as palavras **do roteiro** (grafia e pontuação
originais, não a transcrição) e o início/fim de cada uma em segundos.

Alinhadores (config `whisper.aligner`):
- `whisper` (padrão quando o faster-whisper está instalado): transcreve com word_timestamps=True e
  casa a transcrição com o texto do roteiro; palavras não reconhecidas são interpoladas.
- `proportional`: sem modelo. Detecta onde a fala começa/termina e distribui o tempo pelo tamanho
  de cada palavra, com respiro extra após pontuação. Serve de reserva e para testes.

Cache por hash(áudio do manifest + texto + alinhador): reexecutar só realinha o que mudou.
"""

from __future__ import annotations

import json
import re
import unicodedata
import wave
from array import array
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Protocol

from ..config import load_config, project_dir
from ..io import content_hash, require_approved, write_json
from .tts import MANIFEST, narration_items

PUNCT_PAUSE = {".": 2.5, "?": 2.5, "!": 2.5, ":": 1.5, ";": 1.5, ",": 1.0}


@dataclass
class Word:
    text: str
    start: float
    end: float

    def as_dict(self) -> dict[str, Any]:
        return {"text": self.text, "start": round(self.start, 3), "end": round(self.end, 3)}


def tokenize(text: str) -> list[str]:
    """Palavras como aparecem na legenda (pontuação colada à palavra)."""
    return text.split()


def normalize(token: str) -> str:
    """Forma comparável: minúsculas, sem acento e sem pontuação."""
    t = unicodedata.normalize("NFKD", token.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^\w]", "", t)


# --------------------------------------------------------------------------- áudio


def _read_mono(path: Path) -> tuple[array, int]:
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise ValueError(f"{path}: esperado WAV mono 16-bit (gerado por `lem tts`)")
        rate = w.getframerate()
        samples = array("h", w.readframes(w.getnframes()))
    return samples, rate


def speech_bounds(path: Path, *, window_s: float = 0.02, threshold: float = 0.02) -> tuple[float, float, float]:
    """(início da fala, fim da fala, duração total) em segundos, por limiar de energia (RMS)."""
    samples, rate = _read_mono(path)
    total = len(samples) / rate if rate else 0.0
    win = max(1, int(rate * window_s))
    limit = threshold * 32768
    active = []
    for i in range(0, len(samples), win):
        chunk = samples[i : i + win]
        rms = (sum(s * s for s in chunk) / len(chunk)) ** 0.5
        active.append(rms >= limit)
    if not any(active):
        return 0.0, total, total
    first = active.index(True)
    last = len(active) - 1 - active[::-1].index(True)
    return first * win / rate, min(total, (last + 1) * win / rate), total


# --------------------------------------------------------------------------- alinhadores


class Aligner(Protocol):
    name: str

    def align(self, wav: Path, text: str) -> list[Word]: ...


def _weight(token: str) -> float:
    return max(1, len(normalize(token))) + PUNCT_PAUSE.get(token[-1:], 0.0)


def spread(tokens: list[str], start: float, end: float) -> list[Word]:
    """Distribui [start, end] entre os tokens proporcionalmente ao tamanho (pausa após pontuação)."""
    if not tokens:
        return []
    weights = [_weight(t) for t in tokens]
    speech = [max(1, len(normalize(t))) for t in tokens]
    weights[-1] = speech[-1]  # a pausa após a última palavra fica fora da fala
    unit = (end - start) / sum(weights)
    words, t = [], start
    for tok, w, s in zip(tokens, weights, speech, strict=True):
        words.append(Word(tok, t, t + s * unit))
        t += w * unit
    return words


class ProportionalAligner:
    name = "proportional"

    def align(self, wav: Path, text: str) -> list[Word]:
        start, end, _ = speech_bounds(wav)
        return spread(tokenize(text), start, end)


class WhisperAligner:
    name = "whisper"

    def __init__(self, model: str = "small", language: str = "pt", device: str = "auto") -> None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:  # pragma: no cover - depende do ambiente
            raise RuntimeError(
                "Alinhamento com Whisper precisa de 'faster-whisper'. Rode: cd pipeline && uv sync --extra free "
                "(ou use whisper.aligner: proportional no config.yaml)"
            ) from e
        self.language = language
        self.model_name = model
        self._model = WhisperModel(model, device=device, compute_type="int8")

    def recognize(self, wav: Path, text: str) -> list[Word]:
        segments, _ = self._model.transcribe(
            str(wav), language=self.language, word_timestamps=True, initial_prompt=text[:800]
        )
        return [Word(w.word.strip(), float(w.start), float(w.end)) for seg in segments for w in (seg.words or [])]

    def align(self, wav: Path, text: str) -> list[Word]:
        recognized = self.recognize(wav, text)
        start, end, _ = speech_bounds(wav)
        return match_to_script(tokenize(text), recognized, start, end)


def match_to_script(tokens: list[str], recognized: list[Word], start: float, end: float) -> list[Word]:
    """Usa os tempos do reconhecimento nas palavras do roteiro que casam; interpola as demais."""
    if not recognized:
        return spread(tokens, start, end)
    a = [normalize(t) for t in tokens]
    b = [normalize(w.text) for w in recognized]
    times: list[tuple[float, float] | None] = [None] * len(tokens)
    for block in SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        for k in range(block.size):
            r = recognized[block.b + k]
            times[block.a + k] = (r.start, r.end)

    out: list[Word] = []
    i = 0
    while i < len(tokens):
        if times[i] is not None:
            s, e = times[i]
            out.append(Word(tokens[i], s, e))
            i += 1
            continue
        j = i
        while j < len(tokens) and times[j] is None:
            j += 1
        gap_start = out[-1].end if out else start
        gap_end = times[j][0] if j < len(tokens) else end
        out.extend(spread(tokens[i:j], gap_start, max(gap_start, gap_end)))
        i = j
    # garante ordem monotônica (o reconhecimento às vezes sobrepõe palavras)
    for prev, cur in zip(out, out[1:], strict=False):
        cur.start = max(cur.start, prev.start)
        cur.end = max(cur.end, cur.start)
    return out


def get_aligner(cfg: dict[str, Any]) -> Aligner:
    wcfg = cfg.get("whisper", {})
    choice = wcfg.get("aligner", "auto")
    if choice == "proportional":
        return ProportionalAligner()
    if choice == "auto":
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return ProportionalAligner()
    return WhisperAligner(wcfg.get("model", "small"), wcfg.get("language", "pt"), wcfg.get("device", "auto"))


# --------------------------------------------------------------------------- etapa


@dataclass
class AlignReport:
    words_dir: Path
    aligner: str
    aligned: list[str] = field(default_factory=list)
    cached: list[str] = field(default_factory=list)


def words_dir(slug: str) -> Path:
    return project_dir(slug) / "words"


def load_words(slug: str, name: str) -> list[Word]:
    path = words_dir(slug) / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} não existe. Rode: lem align {slug}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Word(w["text"], w["start"], w["end"]) for w in data["words"]]


def run(slug: str, *, cfg: dict[str, Any] | None = None, aligner: Aligner | None = None) -> AlignReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    audio_dir = project_dir(slug) / "audio"
    manifest_path = audio_dir / MANIFEST
    if not manifest_path.exists():
        raise FileNotFoundError(f"Sem narração em {audio_dir}. Rode antes: lem tts {slug}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    lazy = aligner
    report = AlignReport(words_dir(slug), aligner="")
    for name, spoken, _tone in narration_items(script):
        entry = manifest.get(name)
        wav = audio_dir / f"{name}.wav"
        if not entry or not wav.exists():
            raise FileNotFoundError(f"Falta o áudio '{name}.wav'. Rode: lem tts {slug}")
        if lazy is None:
            lazy = get_aligner(cfg)  # só carrega o modelo se houver algo a alinhar
        report.aligner = lazy.name
        key = content_hash(entry["hash"], spoken, lazy.name)
        out = report.words_dir / f"{name}.json"
        if out.exists() and json.loads(out.read_text(encoding="utf-8")).get("hash") == key:
            report.cached.append(name)
            continue
        words = lazy.align(wav, spoken)
        write_json(out, {"hash": key, "aligner": lazy.name, "words": [w.as_dict() for w in words]})
        report.aligned.append(name)
    return report
