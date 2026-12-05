"""Playlists por série temática (estudo do algoritmo de 2026, item 4).

A maior parte das views de quem já é inscrito vem dos vídeos sugeridos, não do feed de inscrições
(Todd Beaupré, Creator Insider, 01/09/2026). Ligar um vídeo ao próximo da mesma série prolonga a sessão.

- A série vem de `youtube.playlists.series` no config.yaml: a 1ª cujas palavras aparecem no título ou na
  categoria do livro; sem nenhuma, `fallback`.
- O id de cada playlist fica em `projects/playlists.json` (versionado pelo workflow). A playlist é criada na
  1ª vez que a série aparece e o vídeo entra nela logo depois do upload.
- Uma falha aqui vira aviso: o vídeo já subiu e nunca é reenviado.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any

from . import config
from .io import write_json

INSERT_UNITS = 50  # playlists.insert e playlistItems.insert

DEFAULT_SERIES: list[dict[str, Any]] = [
    {"name": "Hábitos", "keywords": ["habito"]},
    {"name": "Produtividade e foco", "keywords": ["produtividade", "foco", "tempo", "essencial"]},
    {"name": "Comunicação e persuasão", "keywords": ["comunicacao", "oratoria", "persuas", "negocia", "amigos"]},
    {"name": "Estratégia e poder", "keywords": ["estrategia", "politica", "poder", "guerra", "principe"]},
    {"name": "Mente e filosofia", "keywords": ["psicolog", "mente", "filosofia", "estoic", "mindset"]},
    {"name": "Dinheiro e finanças", "keywords": ["financ", "dinheiro", "invest", "rico"]},
    {"name": "Liderança", "keywords": ["lideranca", "lider"]},
]


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def settings(cfg: dict[str, Any]) -> dict[str, Any]:
    raw = cfg.get("youtube", {}).get("playlists", {}) or {}
    return {
        "enabled": bool(raw.get("enabled", False)),
        "series": raw.get("series") or DEFAULT_SERIES,
        "fallback": raw.get("fallback", "Desenvolvimento pessoal"),
        "privacy": raw.get("privacy", "public"),
        "title_prefix": raw.get("title_prefix", "Resumos de livros: "),
    }


def series_for(title: str, category: str, cfg: dict[str, Any]) -> str:
    s = settings(cfg)
    haystack = _fold(f"{title} {category}")
    for serie in s["series"]:
        if any(_fold(k) in haystack for k in serie.get("keywords", [])):
            return str(serie["name"])
    return str(s["fallback"])


def state_path() -> Path:
    return config.PROJECTS_DIR / "playlists.json"


def load_state() -> dict[str, str]:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def playlist_url(playlist_id: str) -> str:
    return f"https://www.youtube.com/playlist?list={playlist_id}"


def description_line(serie: str, playlist_id: str | None) -> str | None:
    return f"📚 Mais livros da série {serie}: {playlist_url(playlist_id)}" if playlist_id else None


def ensure_playlist(youtube: Any, serie: str, cfg: dict[str, Any]) -> tuple[str, bool]:
    """Id da playlist da série (cria se ainda não existe). Devolve (id, criada_agora)."""
    state = load_state()
    if serie in state:
        return state[serie], False
    s = settings(cfg)
    body = {
        "snippet": {
            "title": f"{s['title_prefix']}{serie}"[:150],
            "description": f"Resumos em vídeo dos livros da série {serie}, do canal.",
            "defaultLanguage": cfg.get("youtube", {}).get("default_language", "pt-BR"),
        },
        "status": {"privacyStatus": s["privacy"]},
    }
    resp = youtube.playlists().insert(part="snippet,status", body=body).execute()
    state[serie] = resp["id"]
    write_json(state_path(), state)
    return resp["id"], True


def add_video(youtube: Any, playlist_id: str, video_id: str) -> None:
    body = {"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
    youtube.playlistItems().insert(part="snippet", body=body).execute()
