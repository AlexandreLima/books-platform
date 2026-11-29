"""Backlog de vídeos no GitHub Projects (v2), via GraphQL.

Cada item do Project é um livro (o título do item é o nome do livro; "Nome — Autor" também funciona).
A coluna/campo de status (padrão "Status") controla o fluxo do `lem daily`:

    Backlog → Em produção → Agendado          (caminho feliz)
                         ↘ Bloqueado          (revisão de conformidade ou erro; motivo no corpo do item)

Credencial: GH_PROJECT_TOKEN no .env (token clássico com o escopo `project`, ou fine-grained com
acesso de leitura e escrita a Projects). O dono e o número do Project vêm de `automation.backlog` no config.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from slugify import slugify

API = "https://api.github.com/graphql"
Transport = Callable[[str, dict[str, Any]], dict[str, Any]]

DEFAULT_STATUSES = {
    "backlog": "Backlog",
    "in_progress": "Em produção",
    "scheduled": "Agendado",
    "blocked": "Bloqueado",
}

PROJECT_QUERY = """
query($owner: String!, $number: Int!) {
  repositoryOwner(login: $owner) {
    ... on User { projectV2(number: $number) { ...P } }
    ... on Organization { projectV2(number: $number) { ...P } }
  }
}
fragment P on ProjectV2 {
  id title
  fields(first: 50) { nodes { ... on ProjectV2SingleSelectField { id name options { id name } } } }
}
"""

ITEMS_QUERY = """
query($id: ID!, $field: String!, $after: String) {
  node(id: $id) { ... on ProjectV2 {
    items(first: 100, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes {
        id
        status: fieldValueByName(name: $field) { ... on ProjectV2ItemFieldSingleSelectValue { name } }
        content {
          __typename
          ... on DraftIssue { id title body }
          ... on Issue { id title body url }
        }
      }
    }
  } }
}
"""

SET_STATUS = """
mutation($project: ID!, $item: ID!, $field: ID!, $option: String!) {
  updateProjectV2ItemFieldValue(input: {projectId: $project, itemId: $item, fieldId: $field,
                                        value: {singleSelectOptionId: $option}}) { projectV2Item { id } }
}
"""
UPDATE_DRAFT = """
mutation($id: ID!, $body: String!) {
  updateProjectV2DraftIssue(input: {draftIssueId: $id, body: $body}) { draftIssue { id } }
}
"""
ADD_COMMENT = """
mutation($id: ID!, $body: String!) { addComment(input: {subjectId: $id, body: $body}) { clientMutationId } }
"""
ADD_DRAFT = """
mutation($project: ID!, $title: String!, $body: String) {
  addProjectV2DraftIssue(input: {projectId: $project, title: $title, body: $body}) {
    projectItem { id content { ... on DraftIssue { id } } }
  }
}
"""


def http_transport(token: str) -> Transport:  # pragma: no cover - rede
    def call(query: str, variables: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            API,
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read())
        if payload.get("errors"):
            raise RuntimeError(f"GitHub GraphQL: {payload['errors'][0].get('message')}")
        return payload["data"]

    return call


@dataclass
class Item:
    id: str
    title: str
    status: str | None
    content_type: str  # DraftIssue | Issue
    content_id: str
    body: str = ""
    url: str | None = None

    @property
    def book_title(self) -> str:
        title = re.sub(r"^\s*\[[^\]]*\]\s*", "", self.title)  # "[Criar vídeo] Livro" -> "Livro"
        for sep in (" — ", " - ", " | "):
            if sep in title:
                return title.split(sep, 1)[0].strip()
        return title.strip()

    @property
    def author(self) -> str:
        title = re.sub(r"^\s*\[[^\]]*\]\s*", "", self.title)
        for sep in (" — ", " - ", " | "):
            if sep in title:
                return title.split(sep, 1)[1].strip()
        return ""

    @property
    def slug(self) -> str:
        return slugify(self.book_title)


STOPWORDS = {"a", "o", "as", "os", "de", "da", "do", "das", "dos", "e", "the", "of"}


def book_key(title: str) -> str:
    """Compara livros sem acento, caixa, artigos e preposições ("A Arte de Guerra" = "A Arte da Guerra")."""
    words = slugify(re.sub(r"^\s*\[[^\]]*\]\s*", "", title)).split("-")
    return "-".join(w for w in words if w and w not in STOPWORDS)


class Backlog:
    def __init__(self, cfg: dict[str, Any], transport: Transport | None = None) -> None:
        bl = cfg.get("automation", {}).get("backlog", {})
        self.owner = bl.get("owner", "")
        self.number = int(bl.get("project_number") or 0)
        self.field_name = bl.get("status_field", "Status")
        self.statuses = {**DEFAULT_STATUSES, **(bl.get("statuses") or {})}
        if not self.owner or not self.number:
            raise ValueError(
                "Configure automation.backlog.owner e automation.backlog.project_number no config.yaml "
                "(o número aparece na URL do Project: github.com/users/<dono>/projects/<número>)."
            )
        if transport is None:
            token = os.environ.get("GH_PROJECT_TOKEN") or os.environ.get("GITHUB_TOKEN")
            if not token:
                raise RuntimeError("Defina GH_PROJECT_TOKEN no .env (token do GitHub com acesso a Projects).")
            transport = http_transport(token)
        self.call = transport
        self._project: dict[str, Any] | None = None

    # ------------------------------------------------------------------ leitura

    @property
    def project(self) -> dict[str, Any]:
        if self._project is None:
            data = self.call(PROJECT_QUERY, {"owner": self.owner, "number": self.number})
            project = (data.get("repositoryOwner") or {}).get("projectV2")
            if not project:
                raise RuntimeError(f"Project {self.owner}/{self.number} não encontrado (ou o token não tem acesso).")
            self._project = project
        return self._project

    @property
    def status_field(self) -> dict[str, Any]:
        for f in self.project["fields"]["nodes"]:
            if f and f.get("name") == self.field_name:
                return f
        raise RuntimeError(f"O Project não tem o campo de seleção '{self.field_name}'.")

    def missing_statuses(self) -> list[str]:
        names = {o["name"] for o in self.status_field["options"]}
        return [name for name in self.statuses.values() if name not in names]

    def items(self) -> list[Item]:
        out: list[Item] = []
        after = None
        while True:
            data = self.call(ITEMS_QUERY, {"id": self.project["id"], "field": self.field_name, "after": after})
            page = data["node"]["items"]
            for node in page["nodes"]:
                content = node.get("content") or {}
                kind = content.get("__typename")
                if kind not in ("DraftIssue", "Issue"):
                    continue
                out.append(
                    Item(
                        id=node["id"],
                        title=content.get("title", ""),
                        status=(node.get("status") or {}).get("name"),
                        content_type=kind,
                        content_id=content["id"],
                        body=content.get("body") or "",
                        url=content.get("url"),
                    )
                )
            if not page["pageInfo"]["hasNextPage"]:
                return out
            after = page["pageInfo"]["endCursor"]

    def candidates(self) -> list[Item]:
        """'Em produção' primeiro (falha de ontem), depois o 'Backlog', na ordem do Project."""
        items = self.items()
        return [i for key in ("in_progress", "backlog") for i in items if i.status == self.statuses[key]]

    def next_item(self) -> Item | None:
        found = self.candidates()
        return found[0] if found else None

    # ------------------------------------------------------------------ escrita

    def set_status(self, item: Item, key: str) -> None:
        name = self.statuses[key]
        option = next((o["id"] for o in self.status_field["options"] if o["name"] == name), None)
        if option is None:
            raise RuntimeError(f"Crie a opção '{name}' no campo '{self.field_name}' do Project.")
        self.call(
            SET_STATUS,
            {"project": self.project["id"], "item": item.id, "field": self.status_field["id"], "option": option},
        )
        item.status = name

    def note(self, item: Item, text: str) -> None:
        """Registra o resultado no item: corpo do rascunho (draft) ou comentário (issue)."""
        if item.content_type == "DraftIssue":
            body = f"{item.body.rstrip()}\n\n{text}".strip()
            self.call(UPDATE_DRAFT, {"id": item.content_id, "body": body})
            item.body = body
        else:
            self.call(ADD_COMMENT, {"id": item.content_id, "body": text})

    def add(self, title: str, body: str = "") -> str:
        return self.add_item(title, body).id

    def add_item(self, title: str, body: str = "") -> Item:
        """Cria um rascunho no Project. O Item traz o id do rascunho, que `note` precisa para editar o corpo."""
        data = self.call(ADD_DRAFT, {"project": self.project["id"], "title": title, "body": body})
        node = data["addProjectV2DraftIssue"]["projectItem"]
        content_id = (node.get("content") or {}).get("id", "")
        return Item(node["id"], title, None, "DraftIssue", content_id, body=body)
