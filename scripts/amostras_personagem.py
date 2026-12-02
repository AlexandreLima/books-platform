"""Gera amostras do personagem do canal (antes/depois) com a API de imagens da OpenAI.

Uso único, para escolher o estilo: roda no GitHub Actions com o secret OPENAI_API_KEY e grava os PNGs em
previews/personagens/. Não faz parte do pipeline diário.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "previews" / "personagens"
BASE = (
    "Wide image, two full-body views of the SAME fictional Brazilian man in his early 30s, short dark hair, "
    "light stubble, plain sky-blue t-shirt and dark jeans, standing side by side on a plain flat dark navy "
    "background (#10141F), nothing else in the scene, no text, no logos. LEFT: tired and frustrated, slumped "
    "shoulders, worried eyebrows, slight frown, a messy pile of unfinished notebooks at his feet. RIGHT: the "
    "same man energetic and confident, big genuine smile, standing tall with one fist raised. Expressive faces "
    "readable at small size, strong rim light, high contrast, YouTube thumbnail character art. Not a real or "
    "famous person."
)
STYLES = {
    "realista": "Photorealistic studio photograph, natural skin texture, 50mm lens, soft key light.",
    "semirrealista": "Semi-realistic digital painting, painterly brush strokes, slightly stylized proportions, "
    "clean shapes, vibrant colors, like a premium editorial illustration.",
}


def generate(prompt: str, key: str) -> bytes:
    body = json.dumps(
        {"model": "gpt-image-1", "prompt": prompt, "size": "1536x1024", "quality": "medium", "n": 1}
    ).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/images/generations",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return base64.b64decode(json.load(resp)["data"][0]["b64_json"])


def main() -> int:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("::error::Falta o secret OPENAI_API_KEY no repositório (Settings > Secrets and variables > Actions).")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    for name, style in STYLES.items():
        path = OUT / f"{name}.png"
        try:
            path.write_bytes(generate(f"{BASE} Style: {style}", key))
        except urllib.error.HTTPError as e:  # mostra o motivo da OpenAI (a chave nunca aparece no log)
            print(f"::error::OpenAI respondeu {e.code} em {name}: {' '.join(e.read().decode(errors='replace').split())[:600]}")
            return 1
        print(f"ok: {path.name} (gpt-image-1, 1536x1024, qualidade medium: ~US$ 0,06)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
