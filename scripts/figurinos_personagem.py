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
    "Keep EXACTLY the same character from the reference image: same face, same hair, same beard, same skin tone, "
    "same flat 2D cartoon style with thick outlines and the yellow rim outline, same two poses (left: tired and "
    "frustrated; right: confident and happy with fist raised), same plain dark navy background, no text. "
    "Only change the clothes and the props at his feet: "
)
OUTFITS = {
    "figurino-terno": "a navy business suit with white shirt and loose yellow tie (left, messy and tie undone) and "
    "the same suit neat and sharp (right); props: scattered unpaid bills and a broken piggy bank at the left feet.",
    "figurino-treino": "a sky-blue athletic t-shirt, dark track pants and running shoes; props: an untouched "
    "dumbbell and a phone showing many notifications at the left feet.",
    "figurino-estrategista": "an original ancient-inspired strategist outfit: a long dark navy robe with yellow trim "
    "and a simple leather belt (not a real historical uniform); props: a fallen wooden map board at the left feet.",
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
        {"model": model, "prompt": prompt, "size": "1536x1024", "quality": "low", "n": "1"}, "image[]", REF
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
            (DIR / f"{name}-low.png").write_bytes(edit(KEEP + outfit, key, model))
        except urllib.error.HTTPError as e:
            print(f"::error::OpenAI respondeu {e.code} em {name}: {' '.join(e.read().decode(errors='replace').split())[:600]}")
            return 1
        print(f"ok: {name} ({model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
