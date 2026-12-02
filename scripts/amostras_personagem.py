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
    "plain sky-blue t-shirt and dark jeans, standing side by side on a plain flat dark navy "
    "background (#10141F), nothing else in the scene, no text, no logos. LEFT: tired and frustrated, slumped "
    "shoulders, worried eyebrows, slight frown, a messy pile of unfinished notebooks at his feet. RIGHT: the "
    "same man energetic and confident, big genuine smile, standing tall with one fist raised. Expressive faces "
    "readable at small size, strong rim light, high contrast, YouTube thumbnail character art, original character design. Not a real or "
    "famous person."
)
STYLES = {
    "cartoon-plano": "Flat 2D vector cartoon illustration, bold clean shapes, no gradients, thick friendly outlines, "
    "big expressive eyes, simplified proportions (slightly larger head), limited palette of sky blue (#5BC8FA), "
    "warm yellow (#F5C451) and navy, like a modern explainer-video character.",
    "cartoon-rabisco": "Hand-drawn doodle cartoon, black ink marker lines with loose sketchy feel, white skin fill "
    "and flat spot colors only on the t-shirt (sky blue) and accents (yellow), whiteboard-animation look, very "
    "expressive simple face.",
}


def image_model(key: str) -> str:
    """Modelo de imagem mais novo que a conta enxerga (gpt-image-*; senão dall-e-3)."""
    req = urllib.request.Request("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        ids = [m["id"] for m in json.load(resp)["data"]]
    gpt = sorted((i for i in ids if i.startswith("gpt-image") and "mini" not in i), reverse=True)
    model = gpt[0] if gpt else ("dall-e-3" if "dall-e-3" in ids else "")
    print(f"modelos de imagem disponíveis: {[i for i in ids if 'image' in i or 'dall' in i]} -> {model or 'nenhum'}")
    return model


def generate(prompt: str, key: str, model: str) -> bytes:
    if model.startswith("dall-e"):
        params = {"size": "1792x1024", "quality": "hd", "response_format": "b64_json"}
    else:
        params = {"size": "1536x1024", "quality": "medium"}
    body = json.dumps({"model": model, "prompt": prompt, "n": 1, **params}).encode()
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
    model = image_model(key)
    if not model:
        print("::error::A conta da OpenAI não tem acesso a nenhum modelo de imagem.")
        return 1
    for name, style in STYLES.items():
        path = OUT / f"{name}.png"
        try:
            path.write_bytes(generate(f"{BASE} Style: {style}", key, model))
        except urllib.error.HTTPError as e:  # mostra o motivo da OpenAI (a chave nunca aparece no log)
            print(f"::error::OpenAI respondeu {e.code} em {name}: {' '.join(e.read().decode(errors='replace').split())[:600]}")
            return 1
        print(f"ok: {path.name} ({model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
