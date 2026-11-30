"""Clientes HTTP do Instagram (Graph API) e da hospedagem pública das mídias (GitHub Releases).

- A Graph API só aceita imagens por URL pública (JPEG). As mídias de cada livro sobem para uma release
  pré-lançamento `ig-<slug>` deste repositório (público) e são apagadas quando todos os posts saem.
- Reels sobem pelo upload resumable (rupload.facebook.com), direto dos bytes: não dependem de a Meta
  conseguir baixar um vídeo por URL.
- Só usa a biblioteca padrão (urllib). Toda chamada passa por `Http`, trocado por um dublê nos testes.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_HOST = "graph.facebook.com"
DEFAULT_VERSION = "v24.0"
RUPLOAD = "https://rupload.facebook.com/ig-api-upload"


class InstagramError(RuntimeError):
    """Falha da Graph API ou da hospedagem, com mensagem em português."""


@dataclass
class Response:
    status: int
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)

    def json(self) -> dict[str, Any]:
        try:
            return json.loads(self.body or b"{}")
        except ValueError:
            return {"raw": self.body[:300].decode("utf-8", "replace")}


Http = Callable[..., Response]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:  # noqa: D401 - devolve o 30x como resposta
        return None


def urllib_http(
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    data: bytes | dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    follow: bool = True,
    timeout: float = 300,
) -> Response:  # pragma: no cover - rede
    if params:
        url = f"{url}{'&' if '?' in url else '?'}{urllib.parse.urlencode(params)}"
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return Response(resp.status, resp.read(), dict(resp.headers))
    except urllib.error.HTTPError as e:
        return Response(e.code, e.read() or b"", dict(e.headers or {}))


def _error(what: str, resp: Response) -> InstagramError:
    err = resp.json().get("error", {}) if isinstance(resp.json().get("error"), dict) else {}
    msg = err.get("error_user_msg") or err.get("message") or resp.json().get("message") or resp.json()
    hint = ""
    if resp.status in (400, 401) and err.get("code") == 190:
        hint = " O token expirou ou foi revogado: gere outro e atualize o secret IG_ACCESS_TOKEN."
    return InstagramError(f"{what}: HTTP {resp.status} — {msg}.{hint}")


# --------------------------------------------------------------------------- Graph API


class GraphClient:
    """Publicação de conteúdo (Reels, carrossel, Story) numa conta profissional do Instagram."""

    def __init__(
        self,
        token: str,
        user_id: str,
        *,
        host: str = DEFAULT_HOST,
        version: str = DEFAULT_VERSION,
        http: Http = urllib_http,
        sleep: Callable[[float], None] = time.sleep,
        poll_s: float = 5.0,
        max_wait_s: float = 600.0,
    ) -> None:
        self.token, self.user_id, self.version = token, user_id, version
        self.base = f"https://{host}/{version}"
        self.http, self.sleep, self.poll_s, self.max_wait_s = http, sleep, poll_s, max_wait_s

    def _call(self, method: str, path: str, what: str, **params: Any) -> dict[str, Any]:
        params["access_token"] = self.token
        if method == "GET":
            resp = self.http("GET", f"{self.base}/{path}", params=params)
        else:
            resp = self.http("POST", f"{self.base}/{path}", data=params)
        if resp.status >= 400:
            raise _error(what, resp)
        return resp.json()

    # contêineres -------------------------------------------------------------

    def image_container(self, image_url: str, *, carousel_item: bool = False, story: bool = False) -> str:
        params: dict[str, Any] = {"image_url": image_url}
        if carousel_item:
            params["is_carousel_item"] = "true"
        if story:
            params["media_type"] = "STORIES"
        return self._call("POST", f"{self.user_id}/media", "criar o contêiner da imagem", **params)["id"]

    def carousel_container(self, children: list[str], caption: str) -> str:
        return self._call(
            "POST",
            f"{self.user_id}/media",
            "criar o carrossel",
            media_type="CAROUSEL",
            children=",".join(children),
            caption=caption,
        )["id"]

    def reel_container(self, video: Path, caption: str, *, share_to_feed: bool = True) -> str:
        data = self._call(
            "POST",
            f"{self.user_id}/media",
            "criar o contêiner do Reel",
            media_type="REELS",
            upload_type="resumable",
            caption=caption,
            share_to_feed="true" if share_to_feed else "false",
        )
        container = data["id"]
        payload = video.read_bytes()
        resp = self.http(
            "POST",
            f"{RUPLOAD}/{self.version}/{container}",
            data=payload,
            headers={"Authorization": f"OAuth {self.token}", "offset": "0", "file_size": str(len(payload))},
        )
        if resp.status >= 400:
            raise _error(f"enviar o vídeo {video.name}", resp)
        return container

    def wait_ready(self, container: str) -> None:
        waited = 0.0
        while True:
            data = self._call("GET", container, "consultar o processamento", fields="status_code,status")
            code = data.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"O Instagram recusou a mídia ({code}): {data.get('status', 'sem detalhe')}")
            if waited >= self.max_wait_s:
                raise InstagramError(f"A mídia ainda processava após {int(waited)} s; tente na próxima execução.")
            self.sleep(self.poll_s)
            waited += self.poll_s

    def publish(self, container: str) -> str:
        self.wait_ready(container)
        return self._call("POST", f"{self.user_id}/media_publish", "publicar", creation_id=container)["id"]

    def permalink(self, media_id: str) -> str | None:
        try:
            return self._call("GET", media_id, "ler o link", fields="permalink").get("permalink")
        except InstagramError:
            return None

    # posts completos -----------------------------------------------------------

    def post_reel(self, video: Path, caption: str) -> str:
        return self.publish(self.reel_container(video, caption))

    def post_carousel(self, image_urls: list[str], caption: str) -> str:
        children = [self.image_container(u, carousel_item=True) for u in image_urls]
        for child in children:
            self.wait_ready(child)
        return self.publish(self.carousel_container(children, caption))

    def post_story(self, image_url: str) -> str:
        return self.publish(self.image_container(image_url, story=True))


def token_info(token: str, app_id: str, app_secret: str, *, host: str = DEFAULT_HOST, http: Http = urllib_http) -> dict:
    """debug_token: validade e escopos do token (usa o token de app META_APP_ID|META_APP_SECRET)."""
    resp = http(
        "GET",
        f"https://{host}/debug_token",
        params={"input_token": token, "access_token": f"{app_id}|{app_secret}"},
    )
    if resp.status >= 400:
        raise _error("verificar o token", resp)
    return resp.json().get("data", {})


def exchange_token(
    short_token: str,
    app_id: str,
    app_secret: str,
    *,
    host: str = DEFAULT_HOST,
    version: str = DEFAULT_VERSION,
    http: Http = urllib_http,
) -> dict:
    """Troca um token curto (Graph API Explorer) por um de longa duração (~60 dias)."""
    resp = http(
        "GET",
        f"https://{host}/{version}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_token,
        },
    )
    if resp.status >= 400:
        raise _error("trocar o token", resp)
    return resp.json()


# --------------------------------------------------------------------------- hospedagem (GitHub Releases)


class ReleaseHost:
    """Mídias públicas numa release pré-lançamento `ig-<slug>` (repositório público)."""

    API = "https://api.github.com"
    UPLOADS = "https://uploads.github.com"

    def __init__(self, repo: str, token: str, *, http: Http = urllib_http) -> None:
        self.repo, self.token, self.http = repo, token, http

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            **(extra or {}),
        }

    @staticmethod
    def tag(slug: str) -> str:
        return f"ig-{slug}"

    def release(self, slug: str, title: str) -> dict[str, Any]:
        resp = self.http("GET", f"{self.API}/repos/{self.repo}/releases/tags/{self.tag(slug)}", headers=self._headers())
        if resp.status == 200:
            return resp.json()
        body = {
            "tag_name": self.tag(slug),
            "name": f"Instagram: {title}",
            "body": "Mídias dos posts do Instagram (lem instagram). Apagada sozinha quando todos os posts saem.",
            "prerelease": True,
        }
        resp = self.http(
            "POST",
            f"{self.API}/repos/{self.repo}/releases",
            data=json.dumps(body).encode(),
            headers=self._headers({"Content-Type": "application/json"}),
        )
        if resp.status >= 400:
            raise _error("criar a release das mídias", resp)
        return resp.json()

    def upload(self, release: dict[str, Any], path: Path) -> str:
        """Sobe (ou reaproveita) o arquivo e devolve a URL pública de download."""
        for asset in release.get("assets", []):
            if asset.get("name") == path.name:
                return asset["browser_download_url"]
        ctype = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4"}.get(
            path.suffix, "application/octet-stream"
        )
        resp = self.http(
            "POST",
            f"{self.UPLOADS}/repos/{self.repo}/releases/{release['id']}/assets",
            params={"name": path.name},
            data=path.read_bytes(),
            headers=self._headers({"Content-Type": ctype}),
        )
        if resp.status >= 400:
            raise _error(f"subir {path.name}", resp)
        return resp.json()["browser_download_url"]

    def resolve(self, url: str) -> str:
        """URL final (o download da release redireciona para um endereço assinado): a Meta baixa sem seguir 302."""
        try:
            resp = self.http("HEAD", url, follow=False)
        except Exception:  # noqa: BLE001 - na dúvida, entrega a URL original
            return url
        location = {k.lower(): v for k, v in resp.headers.items()}.get("location")
        return location if resp.status in (301, 302, 303, 307, 308) and location else url

    def download(self, url: str, dest: Path) -> Path:
        resp = self.http("GET", url)
        if resp.status >= 400:
            raise _error(f"baixar {dest.name}", resp)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.body)
        return dest

    def delete(self, slug: str) -> None:
        resp = self.http("GET", f"{self.API}/repos/{self.repo}/releases/tags/{self.tag(slug)}", headers=self._headers())
        if resp.status != 200:
            return
        self.http("DELETE", f"{self.API}/repos/{self.repo}/releases/{resp.json()['id']}", headers=self._headers())
        self.http("DELETE", f"{self.API}/repos/{self.repo}/git/refs/tags/{self.tag(slug)}", headers=self._headers())
