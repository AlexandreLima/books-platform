"""Carrega config.yaml aplicando o preset escolhido em `mode`."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
PROJECTS_DIR = ROOT / "projects"
THEMES_DIR = Path(__file__).parent / "themes"
PROMPTS_DIR = Path(__file__).parent / "prompts"


def _merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


@lru_cache
def load_config(path: Path | None = None) -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    raw = yaml.safe_load((path or ROOT / "config.yaml").read_text(encoding="utf-8"))
    presets = raw.pop("presets", {})
    mode = os.environ.get("LEM_MODE") or raw.get("mode", "free")  # LEM_MODE=free sobrescreve sem editar o yaml
    raw["mode"] = mode
    if mode not in presets:
        raise ValueError(f"mode '{mode}' não existe em presets ({', '.join(presets)})")
    return _merge(presets[mode], raw)


def project_dir(slug: str) -> Path:
    return PROJECTS_DIR / slug
