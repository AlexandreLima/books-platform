"""Personagem do canal nas thumbnails: sempre o mesmo (imagem de referência fixa), com o figurino do tema.

A imagem de referência (`character.reference`, padrão assets/characters/personagem-referencia.png) fixa a
identidade do personagem (rosto, cabelo, barba, traço). Para cada livro, a API de imagens da OpenAI (endpoint
images/edits) desenha uma figura só, de meio corpo, com a roupa do tema e uma pose da lista POSES. A pose muda a
cada vídeo: nunca repete a do último livro produzido (lida dos cost.json, que são versionados).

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

from . import config, cost
from .config import ROOT, project_dir

OUTFITS: dict[str, str] = {
    "casual": "a plain sky-blue t-shirt under an open dark denim overshirt",
    "treino": "a plain sky-blue athletic t-shirt and a dark zip-up track jacket",
    "terno": "a navy business suit with white shirt and yellow tie",
    "estrategista": "an original long dark navy strategist robe with yellow trim and a high collar (not a real "
    "historical uniform)",
    "filosofo": "an original simple off-white draped tunic with a navy sash (classical philosopher inspired)",
    "cientista": "a white lab coat over a plain sky-blue shirt",
    "orador": "a navy blazer over a plain sky-blue shirt",
}
POSES: dict[str, str] = {
    "apontando": "pointing straight at the viewer with his index finger, big confident grin, eyebrows raised",
    "bracos-cruzados": "arms crossed, sly confident smirk, one eyebrow raised, looking at the viewer",
    "lampada": "one hand on his chin, thinking with a curious smile, the other hand holding up a small glowing "
    "yellow lightbulb",
    "punho": "fist raised in victory, eyes closed, huge happy smile",
    "surpreso": "both hands on his cheeks, mouth wide open in surprise, eyes wide, looking at the viewer",
    "livro": "holding an open plain book (no title, no letters) in one hand and giving a thumbs up with the other, "
    "smiling at the viewer",
    "segredo": "leaning slightly forward, one hand next to his mouth as if telling a secret, mischievous smile",
    "dedo-alto": "index finger raised as if he just had a great idea, excited open smile",
}
KEEP = (
    "Use the reference image only for the character's identity: same face, same hair, same short beard, same skin "
    "tone, same flat 2D cartoon style with thick black outlines and the yellow rim outline. Draw ONLY ONE figure "
    "(not two), half-body from the waist up, large, filling most of the frame, centered, head near the top with a "
    "little margin. Plain solid dark navy background (#0C111F), nothing else in the background. No text, no letters, "
    "no logos or brand marks anywhere. Plain clothes without stripes. "
)
USD_PER_IMAGE = {"low": 0.02, "medium": 0.07, "high": 0.25}  # gpt-image 1024x1024, estimativa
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


def prompt_for(outfit: str, pose: str) -> str:
    return f"{KEEP}Pose and expression: {POSES[pose]}. Wearing {OUTFITS.get(outfit, OUTFITS['casual'])}."


def last_pose(slug: str) -> str | None:
    """Pose do último personagem gerado em outro livro (pelos cost.json versionados)."""
    latest: tuple[str, str] | None = None
    for path in config.PROJECTS_DIR.glob("*/cost.json"):
        if path.parent.name == slug:
            continue
        try:
            entries = json.loads(path.read_text(encoding="utf-8")).get("entries", [])
        except (OSError, ValueError):
            continue
        for e in entries:
            if e.get("stage") != "thumbnails" or e.get("pose") not in POSES:
                continue
            if latest is None or e.get("at", "") > latest[0]:
                latest = (e.get("at", ""), e["pose"])
    return latest[1] if latest else None


def pick_pose(slug: str) -> str:
    """Pose fixa por livro (hash do slug), pulando a do último vídeo para não repetir."""
    names = list(POSES)
    start = int(hashlib.sha256(slug.encode()).hexdigest(), 16) % len(names)
    avoid = last_pose(slug)
    for i in range(len(names)):
        pose = names[(start + i) % len(names)]
        if pose != avoid:
            return pose
    return names[start]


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
    pose_file = out.with_suffix(".pose")
    pose = pose_file.read_text(encoding="utf-8").strip() if pose_file.exists() else ""
    if pose not in POSES:
        pose = pick_pose(slug)
    prompt = prompt_for(outfit, pose)
    try:
        model = pick_model(key, str(conf.get("model", "auto")), get)
        quality = str(conf.get("quality", "medium"))
        digest = hashlib.sha256(
            json.dumps([model, quality, prompt, hashlib.sha256(ref.read_bytes()).hexdigest()]).encode()
        ).hexdigest()[:16]
        stamp = out.with_suffix(".hash")
        if out.exists() and stamp.exists() and stamp.read_text(encoding="utf-8").strip() == digest:
            return CharacterResult(out)
        fields = {"model": model, "prompt": prompt, "size": "1024x1024", "quality": quality, "n": "1"}
        body, ctype = multipart(fields, "image[]", ref)
        data = post(f"{API}/images/edits", body, {"Authorization": f"Bearer {key}", "Content-Type": ctype})
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(data["data"][0]["b64_json"]))
        stamp.write_text(digest, encoding="utf-8")
        pose_file.write_text(pose, encoding="utf-8")
        cost.record(slug, "thumbnails", f"openai:{model}", USD_PER_IMAGE.get(quality, 0.07), outfit=outfit, pose=pose)
        return CharacterResult(out)
    except urllib.error.HTTPError as e:
        detail = " ".join(e.read().decode(errors="replace").split())[:300]
        return CharacterResult(None, f"personagem não gerado (OpenAI {e.code}: {detail}); thumbnail tipográfica")
    except Exception as e:  # noqa: BLE001 - a thumbnail nunca depende do personagem
        return CharacterResult(None, f"personagem não gerado ({e}); thumbnail tipográfica")
