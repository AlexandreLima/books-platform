# CLAUDE.md — LivroEmMinutos

Gerador de vídeos interativos (5–9 min conforme o livro, 16:9) de resumo de livros em **português do Brasil** + **Shorts verticais** (9:16, ≤ 59 s) + thumbnails, para YouTube.
Especificação: `docs/02-SDD.md`. Pesquisa: `docs/01-pesquisa-de-mercado.md`. Passo a passo operacional: `docs/04-guia-passo-a-passo.md`. Vídeo diário automático: `docs/05-automacao-diaria.md`. Instagram: `docs/06-instagram.md`. **Leia o SDD antes de implementar qualquer etapa.**

## Estrutura
```
pipeline/            Python (uv): CLI `lem`, modelos, etapas, providers
  lem/models.py      fonte da verdade: Book, Script (+ShortSpec), ComplianceReview, MetadataDraft, Timeline
  lem/stages/        research, script, compliance, approve, tts, align, timeline, render, shorts,
                     thumbnails, metadata, publish, instagram · pending.py lista o que falta
  lem/daily.py       `lem daily`: orquestra o vídeo do dia de ponta a ponta
  lem/formats.py     rodízio de 4 formatos de roteiro (missoes, erros, caso, vale_a_pena)
  lem/abtest.py      out/ab-test.md: 3 títulos + 3 thumbs para o "Testar e comparar" do Studio
  lem/playlists.py   playlist por série temática (projects/playlists.json) e link do longo nos Shorts
  lem/backlog.py     backlog no GitHub Project (GraphQL)
  lem/instagram_api.py  Graph API do Instagram + mídias na release pública ig-<slug>
  lem/providers/     llm/ (claude, manual) tts/ (azure, openai, kokoro) image/
  lem/prompts/       pesquisa.md.j2, roteiro.md.j2, conformidade.md.j2, metadados.md.j2
  lem/themes/        temas visuais (paleta + fontes)
renderer/            Remotion 4 (React/TS): MainVideo, Short, Thumbnail, Carousel, Story (Instagram)
  src/schema.ts      espelho zod de Timeline (manter em sincronia com models.py)
projects/<slug>/     book.yaml, script.json (versionados) + audio/, out/ (ignorados)
.github/workflows/   ci.yml · video-diario.yml (2 vídeos em sequência às 05:00 de Brasília, no ar às 07:00)
                     · instagram.yml (lem instagram publish às 07:40)
.claude/skills/      fluxos: /video-diario /novo-livro /gerar-roteiro /revisar-conformidade
                     /produzir-video /criar-shorts /metadados-youtube /publicar-youtube
                     /analisar-metricas /implementar-milestone
.claude/agents/      orquestrador-pipeline, roteirista, revisor-conformidade, editor-shorts,
                     especialista-seo-youtube, dev-pipeline, dev-remotion, analista-canal
```

## Comandos
- `cd pipeline && uv sync` (+ `--extra free|low_cost|premium|youtube` conforme o preset)
- `uv run lem new "<nome do livro>"` (pesquisa automática) · `uv run lem research <slug>`
- `uv run lem --help` · `uv run lem validate <slug>` · `uv run lem approve <slug> [--auto]`
- `uv run lem compliance <slug> [--phase script|final]` · `uv run lem daily [--book "<nome>"] [--dry-run]`
- `uv run lem backlog list|add|check` · `uv run lem youtube-login [--analytics]` · `uv run lem analytics` (métricas → reports/analytics/)
- `uv run pytest` · `uv run ruff check . && uv run ruff format --check .`
- `cd renderer && npm install && npm run studio` (preview) · `npx tsc --noEmit`
- Still para conferência visual: `npx remotion still src/index.ts <MainVideo|Short|Thumbnail> out/x.png --frame=N`

## Regras do projeto
- Provedores (LLM, TTS, imagem) são plugáveis via `config.yaml` (`mode: free | low_cost | premium`; padrão `low_cost` = Claude + Azure Speech; `LEM_MODE=free` sobrescreve). Nunca acople uma etapa a um fornecedor.
- Etapas idempotentes: artefatos em `projects/<slug>/`, cache por hash do input. Custos registrados com `lem.cost.record`.
- **Portão de aprovação:** nada após `script` roda sem `status: approved` (`require_approved`). Só dois caminhos aprovam: `lem approve` (checklist humano, `approved_by: human`) ou a revisão automática de conformidade sem bloqueios (`lem approve --auto` / `lem daily`, `approved_by: auto:compliance`). Nenhum agente ou skill edita `approved` à mão nem ignora um `blocker`.
- **Instagram nunca bloqueia o YouTube:** roda depois do upload, isolado (`continue-on-error`, workflow próprio); falha só avisa. Sem `IG_ACCESS_TOKEN` se desliga.
- **Publicação:** o upload é sempre `private`. No `lem daily` ele sai agendado (`publishAt`, 07h de Brasília do mesmo dia) e o usuário pode vetar no YouTube Studio; nunca publique como `public` direto por código.
- Vídeo com link de afiliado precisa da declaração "Como Associado da Amazon, ganho com compras qualificadas"; narração por IA sempre com `containsSyntheticMedia` e aviso na descrição.
- Livro criado só pelo nome = `content_origin: ai_draft`: notas e análise geradas por pesquisa, com `sources`. A opinião é **do canal**; nunca invente leitura ou experiência pessoal do apresentador.
- O roteiro precisa de `personal_take`, 3–5 ideias, quiz, self_check/challenge, recap antes do cta, `title_hook`, palavras dentro da faixa `target_minutes` (5→750–900 … 8→1.200–1.350) e ≤ 2 citações curtas. Roteiros `schema_version: "1.0"` (3–5 min, 450–750 palavras) continuam válidos como histórico. Tudo isso é validado em `models.py`.
- Shorts: 1–3 por livro, gancho ≤ 15 palavras, reaproveitam cenas do vídeo principal, funcionam sozinhos e ficam com ≤ 59 s.
- Mudou `Timeline` em `models.py`? Mude `renderer/src/schema.ts` junto e mantenha o teste de contrato.
- Segredos só em `.env` / `.secrets/` (ignorados) e nos secrets do repositório (Actions). Nunca leia nem commite esses arquivos.
- PRs pequenos direto contra a `main`; não empilhe PRs.
- Só use libs, modelos, fontes, ícones e músicas com **uso comercial** permitido; registre em `assets/LICENSES.md`. Proibidos em produção: edge-tts, XTTS v2, F5-TTS, Fish Speech open.
- Conteúdo do livro: só paráfrase. Nada de capa original como arte principal (a miniatura pequena e temporária de `video.cover_thumb` é a exceção: canto da tela, poucos segundos, imagem sem alteração).

## Modelos Claude (quando `llm.provider = claude`)
Pesquisa (com `web_search`), roteiro e revisão de conformidade: `claude-sonnet-5-5` (low_cost) ou `claude-opus-5-5` (premium). Auxiliares (títulos, tags): `claude-haiku-5-5`. Use o SDK `anthropic` com structured outputs e prompt caching. Consulte a skill `claude-api` antes de escrever a integração.

## Estilo de código
Python tipado (Pydantic v2), funções pequenas, testes com mocks de rede. TypeScript estrito; animações só com `useCurrentFrame`/`spring`/`interpolate`. Mensagens de erro em português e acionáveis.
