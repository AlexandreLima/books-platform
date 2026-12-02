"""Personagem do canal nas thumbnails: sempre o mesmo (imagem de referência fixa), com o figurino do tema.

A imagem de referência (`character.reference`, padrão assets/characters/personagem-referencia.png) traz o
personagem em duas poses lado a lado: à esquerda cansado/frustrado ("antes"), à direita confiante ("depois").
Para cada livro, a API de imagens da OpenAI (endpoint images/edits) troca só a roupa e os objetos, mantendo
rosto, cabelo, traço e as duas poses. A thumbnail recorta cada metade.

- Opcional e isolado: sem `OPENAI_API_KEY`, desligado no config ou com erro da API, a thumbnail sai no
  formato tipográfico de antes e o vídeo segue (só um aviso).
- Cache por hash (modelo + prompt + referência): rodar de novo não gera nem cobra outra vez.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import cost
from .config import ROOT, project_dir

OUTFITS: dict[str, str] = {
    "casual": "a plain sky-blue t-shirt, dark jeans and white sneakers; props: a messy pile of unfinished "
    "notebooks at the left feet.",
    "treino": "a plain sky-blue athletic t-shirt, dark track pants and plain running shoes; props: an untouched "
    "dumbbell and a phone full of notifications at the left feet.",
    "terno": "a navy business suit with white shirt and yellow tie (left: messy, tie undone; right: neat and "
    "sharp); props: scattered unpaid bills and a broken piggy bank at the left feet.",
    "estrategista": "an original ancient-inspired strategist outfit: long dark navy robe with yellow trim and a "
    "simple leather belt (not a real historical uniform); props: a fallen wooden map board at the left feet.",
    "filosofo": "an original classical philosopher outfit: simple off-white draped tunic with a navy sash and "
    "sandals; props: a dropped scroll and an extinguished oil lamp at the left feet.",
    "cientista": "a white lab coat over a sky-blue shirt and dark trousers; props: a spilled stack of research "
    "papers and a tipped-over brain model at the left feet.",
    "orador": "smart casual: navy blazer over a sky-blue shirt and dark trousers; props: a dropped microphone and "
    "crumpled speech notes at the left feet.",
}
KEEP = (
    "Keep EXACTLY the same character from the reference image: same face, same hair, same beard, same skin tone, "
    "same flat 2D cartoon style with thick outlines and the yellow rim outline, same two poses side by side (left: "
    "tired and frustrated; right: confident and happy with fist raised), each figure centered in its half with the "
    "head near the top, same plain dark navy background. No text, no letters, no logos or brand marks anywhere. "
    "Only change the clothes and the props at his feet: "
)
USD_PER_IMAGE = {"low": 0.02, "medium": 0.07, "high": 0.25}  # gpt-image, 1536x1024 (estimativa para o cost.json)
API = "https://api.openai.com/v1"

Post = Callable[[str, bytes, dict[str, str]], dict[str, Any]]
Get = Callable[[str, dict[str, str]], dict[str, Any]]


@dataclass
class CharacterResult:
    path: Path | None
    warning: str = ""


def settings(cfg: dict[str, Any]) -> dict[str, Any]:
    return {"enabled": False, "reference": "assets/characters/personagem-referencia.png", **cfg.get("character", {})}


def image_path(slug: str) -> Path:
    return project_dir(slug) / "images" / "character.png"


def prompt_for(outfit: str) -> str:
    return KEEP + OUTFITS.get(outfit, OUTFITS["casual"])


def _http_post(url: str, body: bytes, headers: dict[str, str]) -> dict[str, Any]:
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=600) as resp:
        return json.load(resp)


def _http_get(url: str, headers: dict[str, str]) -> dict[str, Any]:
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:
        return json.load(resp)


def pick_model(key: str, configured: str = "auto", get: Get = _http_get) -> str:
    """`auto`: o gpt-image mais novo (sem "mini") que a conta enxerga."""
    if configured and configured != "auto":
        return configured
    ids = [m["id"] for m in get(f"{API}/models", {"Authorization": f"Bearer {key}"})["data"]]
    models = sorted((i for i in ids if i.startswith("gpt-image") and "mini" not in i), reverse=True)
    if not models:
        raise RuntimeError("a conta da OpenAI não tem acesso a um modelo gpt-image")
    return models[0]


def multipart(fields: dict[str, str], file_field: str, path: Path) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items()
    ]
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{path.name}"\r\n'
        "Content-Type: image/png\r\n\r\n".encode()
        + path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def generate(
    slug: str,
    outfit: str,
    cfg: dict[str, Any],
    *,
    post: Post = _http_post,
    get: Get = _http_get,
) -> CharacterResult:
    """Gera (ou reaproveita do cache) o personagem com o figurino do livro. Nunca levanta exceção."""
    conf = settings(cfg)
    if not conf["enabled"]:
        return CharacterResult(None)
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return CharacterResult(None, "personagem desligado: falta OPENAI_API_KEY (thumbnail tipográfica)")
    ref = ROOT / conf["reference"]
    if not ref.exists():
        return CharacterResult(None, f"personagem desligado: referência {conf['reference']} não existe")
    out = image_path(slug)
    prompt = prompt_for(outfit)
    try:
        model = pick_model(key, str(conf.get("model", "auto")), get)
        quality = str(conf.get("quality", "medium"))
        digest = hashlib.sha256(
            json.dumps([model, quality, prompt, hashlib.sha256(ref.read_bytes()).hexdigest()]).encode()
        ).hexdigest()[:16]
        stamp = out.with_suffix(".hash")
        if out.exists() and stamp.exists() and stamp.read_text(encoding="utf-8").strip() == digest:
            return CharacterResult(out)
        fields = {"model": model, "prompt": prompt, "size": "1536x1024", "quality": quality, "n": "1"}
        body, ctype = multipart(fields, "image[]", ref)
        data = post(f"{API}/images/edits", body, {"Authorization": f"Bearer {key}", "Content-Type": ctype})
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(data["data"][0]["b64_json"]))
        stamp.write_text(digest, encoding="utf-8")
        cost.record(slug, "thumbnails", f"openai:{model}", USD_PER_IMAGE.get(quality, 0.07), outfit=outfit)
        return CharacterResult(out)
    except urllib.error.HTTPError as e:
        detail = " ".join(e.read().decode(errors="replace").split())[:300]
        return CharacterResult(None, f"personagem não gerado (OpenAI {e.code}: {detail}); thumbnail tipográfica")
    except Exception as e:  # noqa: BLE001 - a thumbnail nunca depende do personagem
        return CharacterResult(None, f"personagem não gerado ({e}); thumbnail tipográfica")
