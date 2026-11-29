"""Link da Amazon e cores da capa a partir do card do Project (sem rede: imagens sintéticas)."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw

from lem import cover
from lem.palette import contrast

CARD = """https://www.amazon.com.br/poder-do-h%C3%A1bito-Charles-Duhigg/dp/8539004119/ref=sr_1_2?crid=X&th=1

<img width="291" height="425" alt="image" src="https://github.com/user-attachments/assets/efbfe2df" />"""


def fake_cover(bg, title, text) -> bytes:
    img = Image.new("RGB", (300, 440), bg)
    d = ImageDraw.Draw(img)
    d.rectangle((30, 60, 270, 140), fill=title)  # "título" na cor viva
    d.rectangle((30, 300, 270, 330), fill=text)  # "autor" no texto escuro
    d.rectangle((40, 360, 260, 380), fill=text)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def test_card_link_is_cleaned_and_not_affiliate():
    url = cover.amazon_link(CARD)
    assert url.startswith("https://www.amazon.com.br/poder-do-h")
    assert not cover.is_affiliate(url)
    assert cover.asin(url) == "8539004119"
    assert cover.clean_link(url) == "https://www.amazon.com.br/dp/8539004119"


def test_affiliate_links_are_recognized():
    assert cover.is_affiliate("https://amzn.to/4zTHZYf")
    assert cover.is_affiliate("https://www.amazon.com.br/dp/8539004119?tag=canal-20")
    assert cover.clean_link("https://amzn.to/4zTHZYf") == "https://amzn.to/4zTHZYf"
    assert cover.amazon_link("sem link aqui") is None


def test_palette_from_yellow_cover_with_red_title():
    p = cover.palette_from_image(fake_cover((254, 221, 63), (230, 30, 50), (20, 20, 20)))
    r, g, b = (int(p.background[i : i + 2], 16) for i in (1, 3, 5))
    assert r > 230 and g > 200 and b < 100  # amarelo
    pr, pg, pb = (int(p.primary[i : i + 2], 16) for i in (1, 3, 5))
    assert pr > 180 and pg < 80  # vermelho do título
    assert contrast(p.accent, p.background) > 7  # texto escuro


def test_palette_from_white_cover():
    p = cover.palette_from_image(fake_cover((255, 255, 255), (200, 40, 70), (30, 30, 30)))
    assert p.background in ("#FFFFFF", "#FEFEFE", "#FDFDFD")
    assert int(p.primary[1:3], 16) > 150 and int(p.primary[3:5], 16) < 90
