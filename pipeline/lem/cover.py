"""Dados que o card do livro no GitHub Project traz: link da Amazon e cores da capa.

O Alexandre cola no corpo do card o link do livro na Amazon (e um print da capa). Daqui sai:
- o link de compra, limpo (https://www.amazon.com.br/dp/<ASIN>). Só é tratado como **afiliado** se for
  amzn.to ou tiver `tag=` (link do Associados); link comum vai para `buy_link`, sem aviso de afiliado.
- as cores da capa: a imagem do produto vem do ASIN (images-na.ssl-images-amazon.com). O print colado no
  card não serve: anexos de rascunhos do Project não baixam com token de API (404).
"""

from __future__ import annotations

import colorsys
import io
import re
import urllib.request
from collections import Counter

from .models import CoverPalette
from .palette import contrast

AMAZON_URL = re.compile(r"https?://(?:www\.)?(?:amazon\.com\.br|amzn\.to|a\.co)/[^\s<>\")\]]+", re.IGNORECASE)
ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})", re.IGNORECASE)
COVER_URL = "https://images-na.ssl-images-amazon.com/images/P/{asin}.01.LZZZZZZZ.jpg"


def amazon_link(text: str) -> str | None:
    m = AMAZON_URL.search(text or "")
    return m.group(0).rstrip(".,;") if m else None


def is_affiliate(url: str) -> bool:
    """Link do Amazon Associados: encurtado (amzn.to) ou com o parâmetro tag= da conta."""
    return bool(re.match(r"https?://amzn\.to/", url, re.IGNORECASE) or re.search(r"[?&]tag=", url))


def asin(url: str) -> str | None:
    m = ASIN.search(url)
    return m.group(1).upper() if m else None


def clean_link(url: str) -> str:
    """Link comum sem rastreamento de busca: https://www.amazon.com.br/dp/<ASIN>."""
    code = asin(url)
    return f"https://www.amazon.com.br/dp/{code}" if code and not is_affiliate(url) else url


def fetch_cover(code: str, timeout: int = 30) -> bytes:  # pragma: no cover - rede
    req = urllib.request.Request(COVER_URL.format(asin=code), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) < 2000:  # a Amazon devolve um GIF de 1 px quando não acha a imagem
        raise ValueError(f"sem imagem de capa para o ASIN {code}")
    return data


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _saturation(rgb: tuple[int, int, int]) -> float:
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[1]


def _median(pixels: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    return tuple(sorted(p[i] for p in pixels)[len(pixels) // 2] for i in range(3))  # type: ignore[return-value]


def palette_from_image(data: bytes) -> CoverPalette:
    """Fundo = cor de maior área; primária = a cor viva (saturada) mais presente, como o título ou um selo;
    destaque = a outra cor que contrasta com o fundo (o texto escuro ou uma segunda cor viva)."""
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((200, 200))
    pixels = list(getattr(img, "get_flattened_data", img.getdata)())
    buckets = Counter((r // 24, g // 24, b // 24) for r, g, b in pixels)
    top = buckets.most_common(1)[0][0]
    background = _median([p for p in pixels if (p[0] // 24, p[1] // 24, p[2] // 24) == top])
    bg = _hex(background)
    min_share = max(8, len(pixels) // 400)

    def hsv(p: tuple[int, int, int]) -> tuple[float, float, float]:
        return colorsys.rgb_to_hsv(*(c / 255 for c in p))

    contrasting = [p for p in pixels if contrast(_hex(p), bg) >= 1.8]
    bg_h, bg_s, _ = hsv(background)

    def near_bg_hue(p: tuple[int, int, int]) -> bool:  # borda serrilhada entre o fundo e o texto
        d = abs(hsv(p)[0] - bg_h)
        return bg_s >= 0.3 and min(d, 1 - d) < 0.06

    vivid = [p for p in contrasting if hsv(p)[1] >= 0.55 and hsv(p)[2] >= 0.45 and not near_bg_hue(p)]
    by_hue = Counter(int(hsv(p)[0] * 12) % 12 for p in vivid)
    ranked = by_hue.most_common()
    lead = ranked[0][1] if ranked else 0
    hues = [h for i, (h, n) in enumerate(ranked) if n >= min_share and (i == 0 or n >= lead / 4)]
    groups = [_median([p for p in vivid if int(hsv(p)[0] * 12) % 12 == h]) for h in hues]
    neutral = [p for p in contrasting if hsv(p)[1] < 0.45 or hsv(p)[2] < 0.3]
    # texto da capa: a metade mais afastada do fundo (descarta a borda serrilhada)
    neutral.sort(key=lambda p: -contrast(_hex(p), bg))
    neutral = neutral[: max(1, len(neutral) // 3)] if len(neutral) >= min_share else neutral

    if groups:
        primary = groups[0]
        accent = groups[1] if len(groups) > 1 else (_median(neutral) if len(neutral) >= min_share else primary)
    elif len(neutral) >= min_share:
        primary = accent = _median(neutral)
    else:  # capa quase lisa: usa o oposto do fundo
        primary = accent = (0, 0, 0) if contrast(bg, "#000000") > contrast(bg, "#FFFFFF") else (255, 255, 255)
    return CoverPalette(background=bg, primary=_hex(primary), accent=_hex(accent))
