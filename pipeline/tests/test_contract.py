"""Teste de contrato: um timeline.json gerado pelo pipeline precisa passar no zod de renderer/src/schema.ts.

Precisa do Node (≥ 22) e de `npm install` em renderer/. Sem eles, o teste é pulado, exceto quando
LEM_REQUIRE_CONTRACT=1 (o CI define isso para nunca pular).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lem import cover
from lem.stages import align, timeline

RENDERER = Path(__file__).resolve().parents[2] / "renderer"
SLUG = "a-arte-da-guerra"
CFG = {"whisper": {"aligner": "proportional"}, "music": {"library": "assets/music-que-nao-existe"}}


def _node_ready() -> str | None:
    if shutil.which("node") is None:
        return "Node.js não encontrado"
    if not (RENDERER / "node_modules" / "zod").exists():
        return "rode `npm install` em renderer/"
    return None


def test_python_timeline_matches_zod_schema(narrated_project):
    reason = _node_ready()
    if reason:
        if os.environ.get("LEM_REQUIRE_CONTRACT") == "1":
            pytest.fail(f"teste de contrato obrigatório: {reason}")
        pytest.skip(reason)

    align.run(SLUG, cfg=CFG)
    cover.save_image(SLUG, b"jpeg")  # inclui a miniatura da capa no contrato
    path = timeline.run(SLUG, cfg=CFG).path
    result = subprocess.run(
        ["node", "--experimental-strip-types", "--no-warnings", "scripts/validate-timeline.mjs", str(path)],
        cwd=RENDERER,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout
    assert result.stdout.startswith("ok:")


def test_python_short_timeline_matches_zod_schema(narrated_project):
    from lem.stages import shorts

    reason = _node_ready()
    if reason:
        if os.environ.get("LEM_REQUIRE_CONTRACT") == "1":
            pytest.fail(f"teste de contrato obrigatório: {reason}")
        pytest.skip(reason)

    align.run(SLUG, cfg=CFG)
    cover.save_image(SLUG, b"jpeg")
    for path in shorts.run(SLUG, cfg=CFG, render=False).timelines:
        result = subprocess.run(
            ["node", "--experimental-strip-types", "--no-warnings", "scripts/validate-timeline.mjs", str(path)],
            cwd=RENDERER,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr or result.stdout
