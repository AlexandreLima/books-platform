"""Gera o personagem do canal (referência: previews/personagens/cartoon-plano.png) com figurinos por tema.

Uso único, para aprovar a ideia de "mesmo personagem, roupa do tema do livro". Roda no GitHub Actions com o
secret OPENAI_API_KEY (endpoint images/edits, mantendo rosto e traço da referência).
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from amostras_personagem import image_model

DIR = Path(__file__).resolve().parent.parent / "previews" / "personagens"
REF = DIR / "cartoon-plano.png"
KEEP = (
    "Use the reference image only for the character's identity: same face, same hair, same short beard, same skin "
    "tone, same flat 2D cartoon style with thick black outlines and the yellow rim outline. Draw ONLY ONE figure "
    "(not two), half-body from the waist up, large, filling most of the frame, centered, head near the top with a "
    "little margin. Plain solid dark navy background (#0C111F), nothing else in the background. No text, no letters, "
    "no logos or brand marks anywhere. Plain clothes without stripes. Pose, expression and outfit: "
)
OUTFITS = {
    "pose-orador": "pointing straight at the viewer with his right index finger, big confident grin, eyebrows "
    "raised; wearing a navy blazer over a plain sky-blue shirt.",
    "pose-estrategista": "arms crossed, sly confident smirk, one eyebrow raised, looking at the viewer; wearing an "
    "original long dark navy strategist robe with yellow trim (not a real historical uniform).",
    "pose-cientista": "one hand on his chin, thinking with a curious smile, the other hand holding up a small glowing "
    "yellow lightbulb; wearing a white lab coat over a plain sky-blue shirt.",
}


def multipart(fields: dict[str, str], file_field: str, path: Path) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="{path.name}"\r\n'
        "Content-Type: image/png\r\n\r\n".encode()
        + path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def edit(prompt: str, key: str, model: str) -> bytes:
    body, ctype = multipart(
        {"model": model, "prompt": prompt, "size": "1024x1024", "quality": "low", "n": "1"}, "image[]", REF
    )
    req = urllib.request.Request(
        "https://api.openai.com/v1/images/edits",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": ctype},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return base64.b64decode(json.load(resp)["data"][0]["b64_json"])


def main() -> int:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("::error::Falta o secret OPENAI_API_KEY no repositório.")
        return 1
    model = image_model(key)
    for name, outfit in OUTFITS.items():
        try:
            (DIR / f"{name}.png").write_bytes(edit(KEEP + outfit, key, model))
        except urllib.error.HTTPError as e:
            print(f"::error::OpenAI respondeu {e.code} em {name}: {' '.join(e.read().decode(errors='replace').split())[:600]}")
            return 1
        print(f"ok: {name} ({model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
