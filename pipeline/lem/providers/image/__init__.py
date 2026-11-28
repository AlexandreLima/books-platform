"""Provedores de imagem: none (ícones/motion graphics), comfy_local, fal. Milestone M8."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from ...models import Theme


class ImageProvider(Protocol):
    def generate(self, prompt: str, theme: Theme, out_path: Path) -> Path | None: ...


class NoImage:
    """Padrão: nenhuma imagem gerada; o renderer usa ícones e tipografia animada."""

    def generate(self, prompt: str, theme: Theme, out_path: Path) -> Path | None:
        return None


def get_image(cfg: dict[str, Any]) -> ImageProvider:
    name = cfg["image"]["provider"]
    if name == "none":
        return NoImage()
    raise NotImplementedError(f"image.provider '{name}': implementar no M8")
