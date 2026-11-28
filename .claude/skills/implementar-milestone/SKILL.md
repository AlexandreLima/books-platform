---
name: implementar-milestone
description: Implementa o próximo milestone de desenvolvimento do projeto (M1–M8 do SDD) com testes, seguindo prompts/00-prompts-de-construcao.md. Use quando o usuário pedir para continuar o desenvolvimento, implementar uma etapa do pipeline ou um "M<n>".
argument-hint: "[M<n>]"
---

# Implementar milestone

1. Leia `CLAUDE.md`, `docs/02-SDD.md` §9 e o prompt do milestone em `prompts/00-prompts-de-construcao.md`.
2. Descubra o próximo milestone pendente: rode `cd pipeline && uv run lem --help` (as etapas pendentes aparecem como "M<n> — ...") e veja `pipeline/lem/stages/pending.py`.
3. Planeje (lista curta de arquivos e testes) e confirme com o usuário antes de mudanças grandes.
4. Distribua o trabalho:
   - Código Python (pipeline, providers, CLI) → agente **dev-pipeline**
   - Código Remotion/React (renderer) → agente **dev-remotion**
   - Se mexer em `Timeline`, os dois precisam atualizar `models.py` e `schema.ts` juntos, mais o teste de contrato.
5. Para integrações com a API da Anthropic, use a skill `claude-api` (modelos e SDK atuais). Para outras APIs, consulte a documentação oficial antes de escrever o código.
6. Definição de pronto:
   - `uv run ruff check . && uv run pytest` passando em `pipeline/`
   - `npx tsc --noEmit` passando em `renderer/`
   - A etapa sai de `pending.py` e a CLI funciona no projeto de exemplo `a-arte-da-guerra`
   - Para etapas visuais: stills renderizados e conferidos
7. Resuma o que mudou e o próximo milestone.
