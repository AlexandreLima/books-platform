"""Etapa 4: narração. Um WAV por cena (e por gancho/CTA de cada Short) em projects/<slug>/audio/.

- Só roda com o roteiro aprovado (`require_approved`).
- Aplica pronunciation.yaml antes da síntese (afeta só o áudio, não a legenda).
- Cache por hash(texto falado + provedor + voz/modelo/instruções): reexecutar só sintetiza o que mudou.
- Normaliza cada WAV para tts_common.target_lufs (padrão -16 LUFS).
- Registra caracteres e custo estimado em cost.json.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .. import cost
from ..audio import normalize_loudness
from ..config import load_config, project_dir
from ..io import content_hash, require_approved, write_json
from ..models import Script
from ..providers.tts import TTSProvider, get_tts

PRONUNCIATION_FILE = Path(__file__).resolve().parents[1] / "pronunciation.yaml"
MANIFEST = "manifest.json"


@lru_cache
def load_pronunciation(path: Path = PRONUNCIATION_FILE) -> dict[str, str]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in data.items()}


def apply_pronunciation(text: str, table: dict[str, str]) -> str:
    """Troca palavras inteiras (sensível a maiúsculas); termos mais longos primeiro."""
    for written in sorted(table, key=len, reverse=True):
        text = re.sub(rf"(?<![\wÀ-ÿ]){re.escape(written)}(?![\wÀ-ÿ])", table[written], text)
    return text


def narration_items(script: Script) -> list[tuple[str, str]]:
    """(nome do arquivo sem extensão, texto falado) para cada trecho a sintetizar."""
    items = [(s.id, s.spoken_text) for s in script.scenes]
    for short in script.shorts:
        items.append((f"short-{short.id}-hook", short.hook_narration))
        items.append((f"short-{short.id}-cta", short.cta_narration))
    return items


@dataclass
class TTSReport:
    audio_dir: Path
    synthesized: list[str] = field(default_factory=list)
    cached: list[str] = field(default_factory=list)
    chars: int = 0
    usd: float = 0.0
    total_duration_s: float = 0.0


def _load_manifest(audio_dir: Path) -> dict[str, Any]:
    path = audio_dir / MANIFEST
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def run(slug: str, *, cfg: dict[str, Any] | None = None, provider: TTSProvider | None = None) -> TTSReport:
    script = require_approved(slug)
    cfg = cfg or load_config()
    provider = provider or get_tts(cfg)
    target_lufs = cfg.get("tts_common", {}).get("target_lufs", -16)
    table = load_pronunciation()

    audio_dir = project_dir(slug) / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest = _load_manifest(audio_dir)
    report = TTSReport(audio_dir)

    for name, spoken in narration_items(script):
        text = apply_pronunciation(spoken, table)
        key = content_hash(provider.name, provider.cache_key, str(target_lufs), text)
        wav = audio_dir / f"{name}.wav"
        entry = manifest.get(name)
        if entry and entry.get("hash") == key and wav.exists():
            report.cached.append(name)
            report.total_duration_s += entry["duration_s"]
            continue

        result = provider.synthesize(text, wav)
        if target_lufs is not None:
            normalize_loudness(wav, float(target_lufs))
        manifest[name] = {
            "file": wav.name,
            "hash": key,
            "provider": provider.name,
            "duration_s": round(result.duration_s, 3),
            "chars": result.chars,
        }
        write_json(audio_dir / MANIFEST, manifest)  # grava a cada arquivo: uma falha no meio não perde o cache
        report.synthesized.append(name)
        report.chars += result.chars
        report.usd += result.usd
        report.total_duration_s += result.duration_s

    if report.synthesized:
        cost.record(
            slug,
            "tts",
            provider.name,
            report.usd,
            chars=report.chars,
            files=len(report.synthesized),
            cache_key=provider.cache_key[:80],
        )
    return report
