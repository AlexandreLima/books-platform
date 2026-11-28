# Prompts para construir o projeto no Claude Code

Como usar: no Claude Code, rode `/implementar-milestone` (ele lê este arquivo) ou cole **um prompt por vez**, na ordem. Revise e teste cada fase antes de seguir. Dica: comece cada fase em modo plano (Shift+Tab).

> **Estado atual:** o M0 já está feito (estrutura, CLI, CI, composições Remotion, Skills e Agents). No M1, o schema, a validação, o modo manual e o `approve` já existem; falta só o provider `claude`. Os prompts abaixo continuam como referência do escopo de cada milestone.

---

## Prompt 0 — Kickoff / Setup (M0) ✅ já executado

```
Leia CLAUDE.md, docs/02-SDD.md e docs/01-pesquisa-de-mercado.md.
Implemente o milestone M0 do SDD:
- Monorepo com pipeline/ (Python 3.11+, uv, Typer, Pydantic v2, pytest, ruff) e renderer/ (Remotion + TypeScript + zod).
- Estrutura de diretórios exatamente como no SDD §3.1 (pastas vazias com .gitkeep onde fizer sentido).
- config.yaml com os presets free | low_cost | premium do SDD §4 e .env.example (sem valores reais).
- CLI `lem` com os subcomandos stub: new, script, approve, tts, align, visuals, timeline, render, metadata, publish, run.
- Uma composição Remotion "Hello" de 5 s e um script que a renderiza.
- .gitignore cobrindo .env, projects/*/out, caches, node_modules, .venv.
- GitHub Actions rodando ruff + pytest + tsc.
Ao final, rode os testes e o render de teste e me mostre os comandos para reproduzir.
```

## Prompt 1 — Modelos e roteiro (M1) (itens 1, 2, 3 e 5 já prontos; falta o 4)

```
Implemente o M1 do SDD:
1. pipeline/lem/models.py: Book, Scene (com os tipos hook, context, idea, story, quiz, self_check, challenge, recap, cta), Quiz, Visual, Script (schema do SDD §6) e os validadores das regras de estrutura (1 hook no início, 3–5 ideias, ≥1 quiz, ≥1 self_check/challenge, recap antes do cta, 450–750 palavras, personal_take não vazio, ≤2 citações de até 25 palavras).
2. `lem new "<título>" --author "<autor>"` cria projects/<slug>/book.yaml com campos para notas, destaques e opinião pessoal.
3. Provider LLM `manual`: gera projects/<slug>/PROMPT_ROTEIRO.md (o prompt completo, montado a partir de prompts/roteiro-system-prompt.md + book.yaml) para eu colar no Claude e salvar a resposta em script.json. Depois valida.
4. Provider LLM `claude`: SDK oficial `anthropic`, modelo configurável (padrão claude-sonnet-5-5), structured outputs com o JSON Schema gerado do Pydantic, prompt caching no system prompt, até 2 tentativas de correção com o erro de validação, e registro de tokens/custo em cost.json.
5. `lem approve <slug>`: mostra o roteiro formatado (rich), roda o checklist do SDD §5 item 3 e grava status: approved.
6. Testes: schema válido/inválido, contagem de palavras, provider claude com mock.
Use prompts/roteiro-system-prompt.md como template Jinja2.
```

## Prompt 2 — Áudio (M2)

```
Implemente o M2 do SDD:
- TTSProvider Protocol + providers kokoro (vozes pt-BR pm_alex/pf_dora, lang_code 'p'), azure (pt-BR-AntonioNeural/FranciscaNeural, SSML com pausas) e openai (gpt-4o-mini-tts com instrução de tom). Seleção via config.yaml.
- `lem tts <slug>`: um WAV por cena em projects/<slug>/audio/, cache por hash(texto+voz+provider), normalização para -16 LUFS (pyloudnorm ou ffmpeg loudnorm) e dicionário pronunciation.yaml aplicado antes da síntese.
- `lem align <slug>`: faster-whisper (modelo small, language="pt", word_timestamps=True) gerando words.json por cena.
- Registrar caracteres e custo estimado em cost.json.
- Testes com áudio sintético curto e providers mockados.
Recuse rodar se script.json não estiver approved.
```

## Prompt 3 — Render MVP (M3)

```
Implemente o M3 do SDD:
- `lem timeline <slug>`: monta timeline.json (fps 30, frames por cena = duração do áudio + respiro de 0,3 s, assets, palavras com frame inicial/final, faixa de música escolhida de assets/music). Espelhe o schema em renderer/src/schema.ts (zod) e crie um teste de contrato que valide um timeline gerado pelo Python contra o zod.
- Renderer: composição MainVideo (1920x1080) que lê o timeline via props e renderiza as cenas hook, idea, recap e cta, com KaraokeCaption (palavra atual destacada), KineticText para on_screen_text, ícones via Iconify (baixados e cacheados localmente) e transições suaves.
- Música com ducking de -20 dB durante a fala.
- `lem render <slug>` chama o Remotion CLI e grava em projects/<slug>/out/video.mp4.
Gere um projeto de exemplo completo (um livro de domínio público, ex.: "A Arte da Guerra") com script.json já aprovado para testar o pipeline de ponta a ponta usando o preset free.
```

## Prompt 4 — Interatividade (M4)

```
Implemente o M4 do SDD:
- Cenas Quiz (pergunta, 3 opções entrando em sequência, contagem circular de 5 s com SFX de tic-tac, música abaixada, revelação com destaque de cor e narração reveal_narration), SelfCheck (checklist animado em que o espectador "marca mentalmente", com pontuação no fim) e Challenge (desafio de 24 h com CTA "comente 'feito'").
- ProgressBar no topo com marcadores de capítulo.
- Geração da lista de capítulos (mm:ss) a partir do timeline, salva em out/chapters.txt (o primeiro capítulo precisa começar em 00:00, regra do YouTube).
- Testes do cálculo de capítulos.
```

## Prompt 5 — Variação visual (M5)

```
Implemente o M5 do SDD para evitar o padrão de "conteúdo repetitivo" do YouTube:
- 3 temas em pipeline/lem/themes/*.json (paleta, 2 Google Fonts OFL, estilo de ícone, textura de fundo, trilha sugerida).
- 2–3 variantes de layout para cada tipo de cena, escolhidas de forma determinística por seed (hash do slug).
- O LLM escolhe theme_id coerente com o livro. Se ausente, escolhe por seed.
- Teste: dois livros diferentes produzem combinações tema/layout diferentes.
Mostre um frame (renderStill) de cada tema para eu comparar.
```

## Prompt 6 — Shorts, thumbnails e metadados (M6)

```
Implemente o M6 do SDD:
- `lem shorts <slug>`: para cada ShortSpec do script.json, sintetiza o hook_narration e o cta_narration (TTS), monta um timeline vertical (format="short", 1080x1920) com gancho + cenas de scene_ids (reaproveitando os WAVs e words já gerados, com frames recalculados) + CTA, valida a duração ≤ 59 s e renderiza com a composição Short já existente em renderer/src/compositions/Short.tsx → out/short-<id>.mp4.
- Composição Thumbnail (1280x720) com 3 variações (renderStill): título curto em tipografia grande, alto contraste, elemento visual do tema. Sem capa original do livro.
- `lem metadata <slug>` com claude-haiku-5-5 (ou manual): 3 títulos (≤ 60 caracteres), descrição com resumo, capítulos, aviso "Narração gerada por IA", créditos de música e link de afiliado opcional, tags, comentário fixado com a pergunta do vídeo e pergunta de enquete para a aba Comunidade. Gravar em out/metadata.json.
```

## Prompt 7 — Publicação (M7)

```
Implemente o M7 do SDD:
- `lem publish <slug>`: OAuth 2.0 (installed app flow, token salvo localmente fora do git) e upload via YouTube Data API v3 com privacyStatus "private", título/descrição/tags do metadata.json, thumbnail escolhida, legenda .srt gerada do words.json e a flag de conteúdo sintético (verifique na documentação atual da API o campo correto, ex.: status.containsSyntheticMedia).
- Upload resumable com retry exponencial.
- Respeitar a cota (100 videos.insert/dia e 10.000 unidades/dia) e avisar se for estourar.
- Relatório final: link do vídeo privado e custo total do cost.json.
Nunca publique como public automaticamente.
```

## Prompt 8 (opcional) — Imagens geradas (M8)

```
Implemente o M8 do SDD:
- ImageProvider Protocol + providers comfy_local (API HTTP do ComfyUI com workflow JSON para Z-Image-Turbo ou FLUX.1 schnell) e fal (FLUX schnell via API, chave em FAL_KEY).
- O prompt de imagem é composto por visual.query + estilo do tema (ex.: "flat editorial illustration, warm palette, no text"), para manter a consistência visual.
- Cache por hash do prompt, registro de custo e fallback automático para o provider none (ícones) em caso de erro.
```

---

## Prompts de manutenção úteis

- **Revisar a qualidade de um vídeo:** "Renderize stills a cada 10 s de projects/<slug>/out/video.mp4 e avalie ritmo visual, legibilidade, contraste e sincronia da legenda. Liste melhorias concretas no renderer."
- **Ajustar pelo Analytics:** "Aqui estão as métricas de retenção do vídeo <slug> (cole). Identifique onde a audiência cai e proponha mudanças nas diretrizes de roteiro em prompts/roteiro-system-prompt.md."
- **Novo livro (modo grátis, sem API):** "Leia projects/<slug>/book.yaml e prompts/roteiro-system-prompt.md e escreva projects/<slug>/script.json seguindo o schema. Depois rode `uv run lem approve <slug>` para validar."
