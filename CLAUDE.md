# CLAUDE.md — LivroEmMinutos

Gerador de vídeos interativos (3–5 min, 16:9) de resumo de livros em **português do Brasil** + **Shorts verticais** (9:16, ≤ 59 s) + thumbnails, para YouTube.
Especificação: `docs/02-SDD.md`. Pesquisa: `docs/01-pesquisa-de-mercado.md`. Passo a passo operacional: `docs/04-guia-passo-a-passo.md`. **Leia o SDD antes de implementar qualquer etapa.**

## Estrutura
```
pipeline/            Python (uv): CLI `lem`, modelos, etapas, providers
  lem/models.py      fonte da verdade: Book, Script (+ShortSpec), Timeline
  lem/stages/        research, script, approve (prontos) · pending.py lista o que falta
  lem/providers/     llm/ tts/ image/ (Protocol + implementações plugáveis)
  lem/prompts/       pesquisa.md.j2 (pesquisa pelo nome), roteiro.md.j2 (diretrizes do roteirista)
  lem/themes/        temas visuais (paleta + fontes)
renderer/            Remotion 4 (React/TS): MainVideo, Short, Thumbnail
  src/schema.ts      espelho zod de Timeline (manter em sincronia com models.py)
projects/<slug>/     book.yaml, script.json (versionados) + audio/, out/ (ignorados)
.claude/skills/      fluxos: /novo-livro /gerar-roteiro /revisar-conformidade /produzir-video
                     /criar-shorts /metadados-youtube /publicar-youtube /analisar-metricas
                     /implementar-milestone
.claude/agents/      roteirista, revisor-conformidade, editor-shorts, especialista-seo-youtube,
                     dev-pipeline, dev-remotion, analista-canal
```

## Comandos
- `cd pipeline && uv sync` (+ `--extra free|low_cost|premium|youtube` conforme o preset)
- `uv run lem new "<nome do livro>"` (pesquisa automática) · `uv run lem research <slug>`
- `uv run lem --help` · `uv run lem validate <slug>` · `uv run lem approve <slug>`
- `uv run pytest` · `uv run ruff check . && uv run ruff format --check .`
- `cd renderer && npm install && npm run studio` (preview) · `npx tsc --noEmit`
- Still para conferência visual: `npx remotion still src/index.ts <MainVideo|Short|Thumbnail> out/x.png --frame=N`

## Regras do projeto
- Provedores (LLM, TTS, imagem) são plugáveis via `config.yaml` (`mode: free | low_cost | premium`). Nunca acople uma etapa a um fornecedor.
- Etapas idempotentes: artefatos em `projects/<slug>/`, cache por hash do input. Custos registrados com `lem.cost.record`.
- **Portão humano obrigatório:** nada após `script` roda sem `status: approved` (`require_approved`). Nenhum agente ou skill marca `approved` sozinho. O upload é sempre `private`; a publicação é manual.
- Livro criado só pelo nome = `content_origin: ai_draft`: notas e análise geradas por pesquisa, com `sources`. A opinião é **do canal**; nunca invente leitura ou experiência pessoal do apresentador.
- O roteiro precisa de `personal_take`, 3–5 ideias, quiz, self_check/challenge, recap antes do cta, 450–750 palavras e ≤ 2 citações curtas. Tudo isso é validado em `models.py`.
- Shorts: 1–3 por livro, gancho ≤ 15 palavras, reaproveitam cenas do vídeo principal, funcionam sozinhos e ficam com ≤ 59 s.
- Mudou `Timeline` em `models.py`? Mude `renderer/src/schema.ts` junto e mantenha o teste de contrato.
- Segredos só em `.env` / `.secrets/` (ignorados). Nunca leia nem commite esses arquivos.
- Só use libs, modelos, fontes, ícones e músicas com **uso comercial** permitido; registre em `assets/LICENSES.md`. Proibidos em produção: edge-tts, XTTS v2, F5-TTS, Fish Speech open.
- Conteúdo do livro: só paráfrase. Nada de capa original como arte principal.

## Modelos Claude (quando `llm.provider = claude`)
Roteiro: `claude-sonnet-5-5` (low_cost) ou `claude-opus-5-5` (premium). Auxiliares (títulos, tags): `claude-haiku-5-5`. Use o SDK `anthropic` com structured outputs e prompt caching. Consulte a skill `claude-api` antes de escrever a integração.

## Estilo de código
Python tipado (Pydantic v2), funções pequenas, testes com mocks de rede. TypeScript estrito; animações só com `useCurrentFrame`/`spring`/`interpolate`. Mensagens de erro em português e acionáveis.
