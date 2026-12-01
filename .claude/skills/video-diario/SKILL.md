---
name: video-diario
description: Roda, retoma ou investiga o vídeo diário automático (`lem daily`): pega o próximo livro do GitHub Project, gera tudo, passa pela revisão de conformidade e agenda o upload com janela de veto. Use quando o usuário pedir "o vídeo de hoje", "rodar o pipeline diário", "por que o vídeo travou" ou quiser mexer no backlog.
argument-hint: "[--book \"<nome>\"] | backlog | status"
---

# Vídeo diário

Guia completo: `docs/05-automacao-diaria.md`. Delegue a condução ao agente **orquestrador-pipeline**.

## Rodar
1. `cd pipeline && uv run lem info`: precisa mostrar `mode=low_cost` (Claude + Azure).
2. `uv run lem backlog check` e `uv run lem daily --dry-run` (mostra o livro do dia).
3. `uv run lem daily` (ou `--book "<nome>"` para um livro fora do backlog).
   - Agendado: o GitHub Actions roda sozinho às 05:00 (Brasília), dois vídeos em sequência (`.github/workflows/video-diario.yml`, ~25–40 min cada). Para rodar agora na nuvem: `gh workflow run video-diario.yml [-f book="<nome>"]`.
4. Relate: livro, resultado (Agendado/Bloqueado), links, horário da publicação e custo (`projects/<slug>/cost.json`).

## Backlog (GitHub Project "books platform project")
- Listar: `uv run lem backlog list` · Adicionar: `uv run lem backlog add "Livro" "Outro — Autor"`.
- Status usados: Backlog → Em produção → Agendado | Bloqueado. A ordem da coluna Backlog é a ordem de produção.

## Item bloqueado
1. Leia o motivo no corpo do item do Project e em `projects/<slug>/out/compliance-*.json`.
2. Mostre ao usuário os `blocker` (política, evidência, correção) e proponha: ajustar `book.yaml`, regenerar o roteiro (`lem script` + `lem compliance`), ou trocar de livro.
3. Depois de corrigir, mova o item para "Em produção" (ou rode `lem daily --book`).

## Janela de veto
O vídeo sobe privado e agendado para as 07h do mesmo dia. Para vetar: YouTube Studio → vídeo → Visibilidade → Privado. Nunca publique como público por código.
