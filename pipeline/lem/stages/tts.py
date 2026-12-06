"""Etapa 4: narração. Um WAV por cena (e por gancho/CTA de cada Short) em projects/<slug>/audio/.

- Só roda com o roteiro aprovado (`require_approved`).
- Aplica pronunciation.yaml antes da síntese (afeta só o áudio, não a legenda).
- Cache por hash(texto falado + provedor + voz/modelo/instruções): reexecutar só sintetiza o que mudou.
- Tom por tipo de cena (`lem.tones`, `tts_tones.enabled`): só em provedores com `supports_tone`; o tom entra no
  hash só quando aplicado, então trechos neutros reaproveitam o cache.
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

from .. import cost, tones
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


def narration_items(script: Script) -> list[tuple[str, str, str | None]]:
    """(nome do arquivo sem extensão, texto falado, tom) para cada trecho a sintetizar."""
    items: list[tuple[str, str, str | None]] = [(s.id, s.spoken_text, tones.tone_name(s)) for s in script.scenes]
    for short in script.shorts:
        items.append((f"short-{short.id}-hook", short.hook_narration, "hook"))
        items.append((f"short-{short.id}-cta", short.cta_narration, None))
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

    use_tone = bool(getattr(provider, "supports_tone", False))
    for name, spoken, tone_name in narration_items(script):
        text = apply_pronunciation(spoken, table)
        tone = tones.resolve(tone_name, cfg) if use_tone else None
        parts = [provider.name, provider.cache_key, str(target_lufs), text] + ([tone.signature] if tone else [])
        key = content_hash(*parts)
        wav = audio_dir / f"{name}.wav"
        entry = manifest.get(name)
        if entry and entry.get("hash") == key and wav.exists():
            report.cached.append(name)
            report.total_duration_s += entry["duration_s"]
            continue

        result = provider.synthesize(text, wav, tone=tone) if tone else provider.synthesize(text, wav)
        if target_lufs is not None:
            normalize_loudness(wav, float(target_lufs))
        manifest[name] = {
            "file": wav.name,
            "hash": key,
            "provider": provider.name,
            "duration_s": round(result.duration_s, 3),
            "chars": result.chars,
            **({"tone": tone.name} if tone else {}),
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


def tone_sample(
    script: Script, out_dir: Path, *, cfg: dict[str, Any] | None = None, provider: TTSProvider | None = None
) -> list[Path]:
    """Amostra para aprovar `tts_tones`: a 1ª cena de cada tom, neutra e com o tom (`<cena>-<tom>.wav`).

    Liga os tons só para a amostra (não muda o config). Não grava manifest nem cache: é só para ouvir.
    """
    cfg = cfg or load_config()
    provider = provider or get_tts(cfg)
    if not getattr(provider, "supports_tone", False):
        raise ValueError(f"O TTS '{provider.name}' não aplica tom por cena (só o Azure). Use o preset low_cost.")
    forced = {**cfg, "tts_tones": {**(cfg.get("tts_tones") or {}), "enabled": True}}
    table = load_pronunciation()
    target_lufs = cfg.get("tts_common", {}).get("target_lufs", -16)
    out_dir.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    files: list[Path] = []
    for name, spoken, tone_name in narration_items(script):
        if tone_name is None or tone_name in seen:
            continue
        seen.add(tone_name)
        text = apply_pronunciation(spoken, table)
        for label, tone in (("neutro", None), (tone_name, tones.resolve(tone_name, forced))):
            wav = out_dir / f"{name}-{label}.wav"
            if tone:
                provider.synthesize(text, wav, tone=tone)
            else:
                provider.synthesize(text, wav)
            if target_lufs is not None:
                normalize_loudness(wav, float(target_lufs))
            files.append(wav)
    return files
