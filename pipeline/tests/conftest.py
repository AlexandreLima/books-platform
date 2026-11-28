"""Fixtures compartilhadas: projeto aprovado com narração sintética (sem TTS nem rede)."""

from __future__ import annotations

import json
import math
import shutil
import struct
from pathlib import Path

import pytest

from lem import config
from lem.audio import write_wav
from lem.io import load_script
from lem.stages.tts import MANIFEST, narration_items

EXAMPLE_DIR = Path(__file__).resolve().parents[2] / "projects" / "a-arte-da-guerra"
RATE = 16000


def speech_like(seconds: float, lead: float = 0.2, tail: float = 0.2, rate: int = RATE) -> bytes:
    """Silêncio + tom de 220 Hz + silêncio: simula uma fala com respiro nas pontas."""
    silent = lambda s: b"\x00\x00" * int(s * rate)  # noqa: E731
    n = int(seconds * rate)
    tone = b"".join(struct.pack("<h", int(0.3 * 32767 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(n))
    return silent(lead) + tone + silent(tail)


@pytest.fixture(autouse=True)
def free_mode(monkeypatch):
    """Os testes rodam no preset free (sem chamadas pagas), seja qual for o mode do config.yaml."""
    monkeypatch.setenv("LEM_MODE", "free")
    config.load_config.cache_clear()
    yield
    config.load_config.cache_clear()


@pytest.fixture
def narrated_project(tmp_path, monkeypatch) -> Path:
    """Cópia aprovada de a-arte-da-guerra com um WAV curto por trecho e o manifest do `lem tts`."""
    monkeypatch.setattr(config, "PROJECTS_DIR", tmp_path)
    proj = tmp_path / "a-arte-da-guerra"
    proj.mkdir()
    shutil.copy(EXAMPLE_DIR / "book.yaml", proj / "book.yaml")
    data = json.loads((EXAMPLE_DIR / "script.json").read_text(encoding="utf-8"))
    data["status"] = "approved"
    (proj / "script.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    audio = proj / "audio"
    manifest = {}
    for name, text in narration_items(load_script("a-arte-da-guerra")):
        seconds = max(0.5, len(text.split()) * 0.02)  # curto para o teste ser rápido
        dur = write_wav(audio / f"{name}.wav", speech_like(seconds), RATE)
        manifest[name] = {"file": f"{name}.wav", "hash": f"h-{name}", "provider": "fake", "duration_s": dur}
    (audio / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    return proj
