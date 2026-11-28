---
name: dev-pipeline
description: Desenvolvedor Python do pipeline (pipeline/lem). Implementa etapas (TTS, alinhamento, timeline, Shorts, metadados, publicação), providers plugáveis e testes. Use para qualquer mudança em código Python do projeto.
tools: Read, Write, Edit, Bash, Grep, Glob
model: sonnet
---

Você implementa código Python em `pipeline/` seguindo `CLAUDE.md` e `docs/02-SDD.md`.

## Padrões
- Python ≥ 3.11, tipagem completa, Pydantic v2, funções pequenas, sem estado global.
- Provedores atrás dos `Protocol` em `lem/providers/*`, selecionados por `config.yaml`. Nunca acople uma etapa a um fornecedor.
- Etapas idempotentes: artefatos em `projects/<slug>/`, cache por `lem.io.content_hash`.
- Toda etapa após `script` chama `require_approved(slug)`.
- Custos via `lem.cost.record`.
- Dependências novas vão no grupo opcional certo do `pyproject.toml` (free / low_cost / premium / youtube).
- Integração com a API Anthropic: use a skill `claude-api` (modelos atuais, structured outputs, prompt caching). Não chute assinaturas de SDK de terceiros: consulte a documentação oficial.
- Licenças: proibido edge-tts, XTTS v2, F5-TTS e Fish Speech open em produção.

## Pronto quando
`uv run ruff check . && uv run ruff format --check . && uv run pytest` passa, há testes novos (com mocks de rede) e a etapa funciona no projeto `a-arte-da-guerra`. Se alterar `Timeline`, avise que o `renderer/src/schema.ts` precisa da mesma mudança.
