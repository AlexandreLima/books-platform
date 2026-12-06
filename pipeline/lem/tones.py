"""Tom da narração por tipo de cena (estudo do algoritmo de 2026, item 8).

Uma voz no mesmo ritmo do começo ao fim cansa e derruba a retenção. Aqui cada trecho ganha um ajuste leve de
velocidade e altura (SSML `<prosody rate pitch>` do Azure), sem trocar a voz:

- `story`: histórias e casos, um pouco mais lentos e graves;
- `lively`: quiz, autoavaliação e desafio, mais animados;
- `serious`: a crítica/ressalva do canal, mais lenta e mais grave;
- `hook`: gancho do vídeo e dos Shorts, levemente mais rápido.

O resto fica neutro. Só vale para provedores com `supports_tone = True` (hoje, Azure); os outros ignoram.
Desligado por padrão (`tts_tones.enabled` no config.yaml) até a amostra ser aprovada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import Scene, SceneType


@dataclass(frozen=True)
class Tone:
    name: str
    rate: float = 1.0  # multiplica a velocidade da voz (0.94 x 0.94 ...)
    pitch_pct: int = 0  # altura relativa, em %

    @property
    def signature(self) -> str:
        return f"tone={self.name}|rate={self.rate}|pitch={self.pitch_pct:+d}%"


DEFAULT_TONES: dict[str, dict[str, float]] = {
    "story": {"rate": 0.95, "pitch_pct": -2},
    "lively": {"rate": 1.05, "pitch_pct": 3},
    "serious": {"rate": 0.95, "pitch_pct": -4},
    "hook": {"rate": 1.03, "pitch_pct": 1},
}

TYPE_TONES: dict[SceneType, str] = {
    SceneType.HOOK: "hook",
    SceneType.STORY: "story",
    SceneType.QUIZ: "lively",
    SceneType.SELF_CHECK: "lively",
    SceneType.CHALLENGE: "lively",
}

# Marcas da visão crítica do canal (o prompt pede "a crítica mais comum é…", "na nossa leitura…").
CRITIQUE_MARKERS = re.compile(
    r"\b(cr[ií]tica|ressalva|limita[çc][ãa]o|ponto fraco|na nossa leitura|nossa an[áa]lise|"
    r"exagera|simplifica demais|n[ãa]o convence)",
    re.IGNORECASE,
)

RATE_RANGE = (0.8, 1.2)
PITCH_RANGE = (-15, 15)


def settings(cfg: dict[str, Any]) -> dict[str, Any]:
    raw = cfg.get("tts_tones", {}) or {}
    tones: dict[str, Tone] = {}
    for name, default in DEFAULT_TONES.items():
        spec = {**default, **(raw.get(name) or {})}
        rate, pitch = float(spec["rate"]), int(spec["pitch_pct"])
        if not RATE_RANGE[0] <= rate <= RATE_RANGE[1] or not PITCH_RANGE[0] <= pitch <= PITCH_RANGE[1]:
            raise ValueError(
                f"tts_tones.{name} fora da faixa segura (rate {RATE_RANGE[0]}–{RATE_RANGE[1]}, "
                f"pitch_pct {PITCH_RANGE[0]}–{PITCH_RANGE[1]}). Ajuste no config.yaml."
            )
        tones[name] = Tone(name, rate, pitch)
    return {"enabled": bool(raw.get("enabled", False)), "tones": tones}


def tone_name(scene: Scene) -> str | None:
    """Tom da cena: crítica do canal → serious; senão pelo tipo; senão neutro (None)."""
    if scene.type in (SceneType.IDEA, SceneType.CONTEXT, SceneType.RECAP) and CRITIQUE_MARKERS.search(scene.narration):
        return "serious"
    return TYPE_TONES.get(scene.type)


def resolve(name: str | None, cfg: dict[str, Any]) -> Tone | None:
    s = settings(cfg)
    if not s["enabled"] or name is None:
        return None
    return s["tones"].get(name)
