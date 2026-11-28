---
name: implementar-milestone
description: Implementa o próximo milestone ou melhoria do pipeline (SDD, prompts/00-prompts-de-construcao.md) com testes. Use quando o usuário pedir para continuar o desenvolvimento, implementar uma etapa do pipeline ou um "M<n>".
argument-hint: "[M<n>]"
---

# Implementar milestone

1. Leia `CLAUDE.md`, `docs/02-SDD.md` §9 e o prompt do milestone em `prompts/00-prompts-de-construcao.md`.
2. Já prontos: M1 (pesquisa/roteiro pela API), M2–M3 (TTS, legendas, render), M6–M7 (Shorts, thumbnails, metadados, upload) e a automação diária (`lem compliance`, `lem daily`, backlog, GitHub Actions). Pendentes conhecidos: música (assets/music vazio) e imagens geradas (M8). Descubra o próximo: rode `cd pipeline && uv run lem --help` (as etapas pendentes aparecem como "M<n> — ...") e veja `pipeline/lem/stages/pending.py`.
3. Planeje (lista curta de arquivos e testes) e confirme com o usuário antes de mudanças grandes. Abra PRs pequenos direto contra a `main` (sem empilhar PRs).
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
