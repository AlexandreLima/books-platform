# SDD — Software Design Document
## Projeto: **LivroEmMinutos** (nome provisório): gerador de vídeos interativos de resumo de livros

| Item | Valor |
|---|---|
| Versão | 1.0 |
| Data | 28/11/2026 |
| Idioma do conteúdo | Português do Brasil |
| Formato principal | Vídeo horizontal 16:9, 3 a 5 min (máx. 5 min) |
| Formatos derivados | 2–3 Shorts verticais 9:16 (≤ 60 s) + thumbnail |

---

## 1. Visão e objetivos

**Visão:** transformar as notas de leitura de um livro num vídeo curto, didático e interativo (quiz, autoavaliação, desafio), com qualidade de motion design, ao custo de US$ 0 a US$ 0,25 por vídeo e com até 30 min de trabalho humano por vídeo.

**Objetivos mensuráveis**
- O1: do livro aprovado ao MP4 final em menos de 15 min de processamento numa máquina comum (sem GPU no modo motion graphics).
- O2: retenção média acima de 40% (meta de YouTube Analytics) graças a gancho, mudança visual a cada 3–6 s e momentos interativos.
- O3: nenhum vídeo visualmente "igual" ao anterior (temas e layouts variam por livro).
- O4: custo por vídeo ≤ US$ 0,30 no modo "baixo custo" e US$ 0 no modo "grátis".

**Não-objetivos (v1)**
- Avatar ou apresentador falando (talking head)
- Edição em timeline manual tipo Premiere
- Upload em massa automático sem revisão (proibido por design)

---

## 2. Requisitos

### 2.1 Funcionais
| ID | Requisito |
|---|---|
| RF01 | Cadastrar um livro só pelo nome: a pesquisa preenche autor, ano, categoria, ideias-chave e uma análise crítica do canal (`content_origin: ai_draft`, com fontes). Alternativa: notas e opinião escritas pelo usuário (`human`). |
| RF02 | Gerar um **roteiro estruturado em JSON** (schema da seção 6) com cenas tipadas: `hook`, `context`, `idea`, `story`, `quiz`, `self_check`, `challenge`, `recap`, `cta`. |
| RF03 | **Portão de revisão humana:** o roteiro só avança com `status: approved`. Edição via arquivo ou CLI. |
| RF04 | Sintetizar a narração por cena (TTS plugável) e gravar WAV + duração. |
| RF05 | Gerar timestamps palavra a palavra (alinhamento via Whisper) para legendas e sincronia. |
| RF06 | Resolver os visuais de cada cena: ícones/ilustrações (modo grátis) ou imagens geradas (local/API). |
| RF07 | Montar `timeline.json` (frames, assets, legendas, música) e renderizar com Remotion: 1920×1080 a 30 fps, H.264, AAC. |
| RF08 | Gerar 2–3 Shorts 9:16 a partir das melhores cenas (quiz e ideia mais forte). |
| RF09 | Gerar thumbnail 1280×720 (3 variações para teste A/B). |
| RF10 | Gerar metadados: título (3 opções), descrição com **capítulos**, tags, comentário fixado com pergunta e links de afiliado. |
| RF11 | Upload via YouTube Data API como **privado/agendado**, marcando conteúdo sintético quando aplicável. |
| RF12 | Registrar custos por etapa (tokens, caracteres de TTS, imagens) em `cost.json`. |

### 2.2 Não funcionais
| ID | Requisito |
|---|---|
| RNF01 | **Provedores plugáveis** por configuração (`config.yaml`): LLM, TTS, imagem. Trocar de grátis para pago não exige mudar código. |
| RNF02 | **Idempotência e cache:** cada etapa lê e grava artefatos em `projects/<slug>/`. Reexecutar pula o que já existe (hash do input). |
| RNF03 | Segredos só em `.env` (nunca commitados). |
| RNF04 | Somente bibliotecas/modelos com licença que permita uso comercial (ver `01-pesquisa-de-mercado.md`). |
| RNF05 | Logs estruturados e mensagens de erro claras por etapa. |
| RNF06 | Testes automatizados para schema, timeline e provedores (com mocks). |
| RNF07 | Roda em Linux/macOS/Windows (WSL), com Python ≥ 3.11 e Node ≥ 20. |

---

## 3. Arquitetura

```
┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│ 1. ingest    │──▶│ 2. script    │──▶│ 3. review    │──▶│ 4. tts       │
│ book.yaml    │   │ script.json  │   │ (humano)     │   │ audio/*.wav  │
└──────────────┘   └──────────────┘   └──────────────┘   └──────┬───────┘
                                                                │
┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────▼───────┐
│ 8. publish   │◀──│ 7. render    │◀──│ 6. timeline  │◀──│ 5. align +   │
│ YouTube API  │   │ Remotion     │   │ timeline.json│   │    visuals   │
└──────────────┘   └──────────────┘   └──────────────┘   └──────────────┘
```

**Monorepo com duas partes:**
- `pipeline/`: **Python** (orquestração, LLM, TTS, Whisper, imagens, upload). O ecossistema de IA/áudio é melhor em Python.
- `renderer/`: **Remotion (TypeScript/React)**. Recebe `timeline.json` e renderiza. Composições: `MainVideo`, `Short`, `Thumbnail`.
- O contrato entre as duas partes é **apenas o `timeline.json`** (JSON Schema versionado), e o render é chamado via `npx remotion render ... --props=timeline.json`.

> Alternativa 100% MIT: trocar Remotion por **Revideo** (mesma ideia, API diferente). Só é necessário se a equipe passar de 3 pessoas, por causa da licença do Remotion.

### 3.1 Estrutura de diretórios

```
livro-em-minutos/
├── CLAUDE.md
├── config.yaml                 # provedores, voz, estilo, limites
├── .env.example                # ANTHROPIC_API_KEY, AZURE_SPEECH_KEY, FAL_KEY, YT_CLIENT_SECRET...
├── pipeline/
│   ├── pyproject.toml          # uv / ruff / pytest
│   └── lem/
│       ├── cli.py              # Typer: lem new | script | approve | tts | visuals | render | publish | run
│       ├── models.py           # Pydantic: Book, Script, Scene, Timeline
│       ├── stages/             # ingest, script, tts, align, visuals, timeline, render, publish, metadata
│       ├── providers/
│       │   ├── llm/            # manual.py, claude.py, ollama.py
│       │   ├── tts/            # kokoro.py, azure.py, openai.py, elevenlabs.py
│       │   └── image/          # none.py (ícones), comfy_local.py, fal.py
│       ├── prompts/            # templates de prompt (Jinja2)
│       └── themes/             # paletas, fontes, estilos de ilustração
├── renderer/
│   ├── package.json
│   └── src/
│       ├── Root.tsx
│       ├── compositions/       # MainVideo.tsx, Short.tsx, Thumbnail.tsx
│       ├── scenes/             # Hook, Idea, Story, Quiz, SelfCheck, Challenge, Recap, Cta (2–3 variantes cada)
│       ├── components/         # KaraokeCaption, Countdown, ProgressBar, IconBurst, KineticText...
│       └── schema.ts           # zod schema do timeline (espelho do Pydantic)
├── assets/ (music/, sfx/, fonts/, icons/)
├── projects/<slug>/            # book.yaml, script.json, audio/, images/, timeline.json, out/, cost.json
└── tests/
```

---

## 4. Provedores (configuração)

```yaml
# config.yaml
mode: low_cost            # free | low_cost | premium (preset que preenche os campos abaixo)
llm:
  provider: claude        # manual | claude | ollama
  model: claude-sonnet-5-5   # roteiro; auxiliares usam claude-haiku-5-5
  batch: false
tts:
  provider: azure         # kokoro | azure | openai | elevenlabs
  voice: pt-BR-AntonioNeural   # kokoro: pm_alex | pf_dora
  speed: 1.0
image:
  provider: none          # none (ícones/motion) | comfy_local | fal
  model: flux-schnell
video:
  fps: 30
  width: 1920
  height: 1080
  max_duration_s: 300
music:
  library: assets/music   # faixas da YouTube Audio Library
  ducking_db: -20
```

| Preset | LLM | TTS | Imagem | Custo/vídeo |
|---|---|---|---|---|
| `free` | `manual` (Claude Code gera o JSON) ou `ollama` | `kokoro` | `none` ou `comfy_local` | US$ 0 |
| `low_cost` | `claude` Sonnet 5.5 | `azure` ou `openai` | `none` ou `fal` (FLUX schnell) | ≈ US$ 0,10–0,30 |
| `premium` | `claude` Opus 5.5 | `elevenlabs` | `fal` (FLUX dev) | ≈ US$ 1,50–2 |

**Interfaces (Python, `typing.Protocol`):**
```python
class LLMProvider(Protocol):
    def generate_script(self, book: Book, guidelines: str) -> Script: ...
    def generate_metadata(self, script: Script) -> Metadata: ...

class TTSProvider(Protocol):
    def synthesize(self, text: str, out_path: Path) -> AudioResult: ...  # duration_s, chars

class ImageProvider(Protocol):
    def generate(self, prompt: str, style: Theme, out_path: Path) -> ImageResult: ...
```

---

## 5. Etapas do pipeline (detalhe)

1. **ingest:** `lem new "Como Fazer Amigos e Influenciar Pessoas"` cria `book.yaml` e dispara a **pesquisa** (`lem research`): autor, ano, categoria, ideias-chave parafraseadas e uma análise crítica do canal, com fontes e incertezas registradas (`content_origin: ai_draft`). No modo grátis, a skill `/novo-livro` faz a pesquisa no Claude Code. O antídoto contra "conteúdo genérico" passa a ser a análise crítica com fontes + a revisão humana em `lem approve`, que pede confirmação extra para rascunhos de IA. Com `--entrevista`, o usuário escreve notas e opinião (`human`), o que continua sendo o melhor caso.
2. **script:** o LLM gera `script.json` seguindo o schema (seção 6) e as diretrizes editoriais (`prompts/roteiro-system-prompt.md`). Validação Pydantic; se falhar, até 2 tentativas com o erro de validação no prompt. A duração estimada é de 150 palavras/min e precisa caber em 3–5 min.
3. **review:** `lem approve <slug>` mostra o roteiro formatado no terminal e um checklist (fatos corretos? há opinião própria? citações ≤ 2 e curtas?). Só então grava `status: approved`.
4. **tts:** um WAV por cena (cache por hash de texto+voz). Normaliza o áudio (−16 LUFS) e aplica um dicionário de pronúncia (`pronunciation.yaml`, ex.: "Carnegie" → "Cárnegui").
5. **align:** faster-whisper com `word_timestamps=True` em cada WAV gera `words.json`, usado para legenda karaokê e para disparar animações na palavra-chave.
6. **visuals:** para cada cena, `visual.kind` define o asset: `icon` (Iconify), `illustration`, `generated_image`, `chart`, `quote_card`. O tema do livro (paleta, fonte, estilo) é escolhido pelo LLM a partir de `themes/` com uma seed, o que garante variação entre vídeos.
7. **timeline:** converte cenas + durações + assets em frames. Insere pausas de interação (quiz: 5 s de contagem com SFX de tic-tac e música abaixada) e gera a lista de capítulos (timestamps) para a descrição.
8. **render:** o Remotion renderiza `MainVideo`, 2–3 `Short` e 3 `Thumbnail`.
9. **metadata:** o LLM auxiliar (Haiku) gera títulos, descrição com capítulos, tags, comentário fixado e a pergunta da enquete.
10. **publish:** upload como **privado** via YouTube Data API (OAuth), com legenda `.srt` anexada, thumbnail e marcação de conteúdo sintético. A publicação/agendamento final é decisão humana.

---

## 6. Schema do roteiro (`script.json`)

```json
{
  "schema_version": "1.0",
  "status": "draft",
  "book": { "title": "", "author": "", "year": 0 },
  "angle": "Promessa única do vídeo, ex.: '3 técnicas para ser lembrado em qualquer conversa'",
  "theme_id": "warm-editorial",
  "target_duration_s": 270,
  "scenes": [
    {
      "id": "s01",
      "type": "hook",
      "narration": "Texto falado (pt-BR, frases curtas, ≤ 25 palavras por frase).",
      "on_screen_text": "Máx. 7 palavras",
      "emphasis_words": ["lembrado"],
      "visual": { "kind": "icon", "query": "brain sparkle", "layout": "center-burst" },
      "chapter": null
    },
    {
      "id": "s05",
      "type": "quiz",
      "narration": "Pause o vídeo e responda: ...",
      "quiz": {
        "question": "Qual é o som mais doce para uma pessoa?",
        "options": ["Elogio", "O próprio nome", "Uma risada"],
        "correct_index": 1,
        "reveal_narration": "O próprio nome! Carnegie dizia que..."
      },
      "visual": { "kind": "quiz_card", "layout": "three-options" },
      "chapter": "Quiz rápido"
    }
  ],
  "shorts": [
    {
      "id": "short1",
      "title": "Qual é o som mais doce para uma pessoa? #shorts",
      "hook_narration": "Existe uma palavra que todo mundo adora ouvir. Sabe qual é?",
      "scene_ids": ["s05"],
      "cta_narration": "O resumo completo está no canal."
    }
  ],
  "sources": ["Capítulo 3, parte 2"],
  "personal_take": "Opinião do autor do canal (obrigatória)",
  "affiliate_link": null
}
```

**Regras de estrutura (validadas em código):**
- 1 `hook` no início (≤ 15 s), com promessa e pergunta
- 3 a 5 `idea`, cada uma com exemplo concreto ou `story`
- ≥ 1 `quiz` e ≥ 1 entre `self_check` / `challenge`
- `recap` antes do `cta`
- Total de 450–750 palavras de narração
- `personal_take` não vazio
- `shorts`: 1–3, gancho ≤ 15 palavras, `scene_ids` existentes, duração final ≤ 59 s (Short = gancho próprio + cenas reaproveitadas com o mesmo áudio + CTA)

---

## 7. Design visual (renderer)

- **Ritmo:** nenhuma tela fica parada. Toda cena tem movimento contínuo de câmera (zoom lento de 6% + deslocamento, direção variando por cena, `CameraMove`) e, fora quiz e checklist, o visual muda a cada ~4 s em "batidas" (`SceneView`): a 1ª mostra o `on_screen_text` inteiro, as seguintes alternam composição empilhada, dividida e de foco (uma `emphasis_word` grande com grifo animado, `Highlight`), nunca a mesma duas vezes seguidas. Só transformações CSS: o tempo de render não muda de forma perceptível (teste de 21 s: 50,5 s com as batidas contra 49,8 s sem elas).
- **Legenda karaokê** inferior com a palavra atual destacada (Remotion `@remotion/captions` ou componente próprio).
- **Barra de progresso** com marcadores de capítulo no topo.
- **Cenas com 2–3 variantes de layout** cada, escolhidas por seed, para evitar o padrão "template repetido".
- **Temas** (`themes/*.json`): paleta, 2 fontes (Google Fonts com licença OFL), estilo de ícone, textura de fundo e trilha sugerida.
- **Quiz:** cartões entram em sequência, contagem circular de 5 s, revelação com cor e SFX.
- **Áudio:** voz a −16 LUFS, música com ducking de −20 dB durante a fala e SFX discretos: *whoosh* na troca de cena e *pop* grave na entrada de texto de cada batida (`Sfx`). Os sons são sintetizados pelo próprio projeto (`renderer/scripts/gerar_sfx.py` → `renderer/public/sfx/`), então não têm Content ID nem exigem atribuição.
- **Shorts:** layout vertical, legenda grande no centro, gancho nos primeiros 2 s, CTA "vídeo completo no canal".

---

## 8. Conformidade (YouTube e direitos autorais)

| Risco | Mitigação no sistema |
|---|---|
| Conteúdo repetitivo/inautêntico | Campo `personal_take` obrigatório, notas do usuário como entrada, temas e layouts variados, portão de revisão humana, sem modo de upload em massa. |
| IA sem divulgação | Upload marca conteúdo sintético quando a TTS é realista; descrição inclui "Narração gerada por IA". |
| Direito autoral do livro | O prompt proíbe transcrever trechos longos. No máximo 2 citações de até 25 palavras cada, com crédito. Sem capa original como fundo; arte própria com o título em tipografia. |
| Licenças de assets | Só fontes OFL, ícones MIT/CC0, música da YouTube Audio Library e modelos Apache/MIT. Um arquivo `assets/LICENSES.md` registra a origem de cada asset. |
| Fatos errados | Checklist de revisão. O LLM precisa marcar `"confidence": "low"` em afirmações duvidosas. |

---

## 9. Plano de entrega (milestones)

| Fase | Entrega | Critério de aceite |
|---|---|---|
| **M0 Setup** | Monorepo, `uv`, Remotion hello world, CI com testes | `lem --help` funciona e o Remotion renderiza 5 s de teste |
| **M1 Roteiro** | `models.py`, schema, provider `manual` + `claude`, comando `approve` | `script.json` válido gerado para 1 livro |
| **M2 Áudio** | TTS Kokoro + Azure, alinhamento Whisper, normalização | WAVs + `words.json` coerentes |
| **M3 Render MVP** | Cenas `hook`, `idea`, `recap`, `cta` + legenda karaokê + música | MP4 completo de um livro, assistível de ponta a ponta |
| **M4 Interatividade** | Cenas `quiz`, `self_check`, `challenge`, capítulos, barra de progresso | Quiz com contagem e revelação funcionando |
| **M5 Variação** | 3 temas, 2–3 variantes por cena, seeds | Dois livros geram vídeos visualmente distintos |
| **M6 Derivados** | Shorts + thumbnails + metadados | 1 vídeo + 2 Shorts + 3 thumbs por livro |
| **M7 Publicação** | Upload privado via API, `cost.json`, relatório | Vídeo privado no canal com legenda e thumbnail |
| **M8 Imagens IA (opcional)** | Providers `comfy_local` e `fal` | Cenas com `generated_image` coerentes com o tema |

---

## 10. Métricas e iteração

Acompanhe por vídeo, no YouTube Analytics: CTR da thumbnail, retenção aos 30 s, retenção média, % de quem chega ao quiz, comentários por mil views e RPM. Guarde essas métricas em `projects/<slug>/analytics.json` e use-as para ajustar as diretrizes de roteiro (ex.: se a retenção cai na cena 2, encurte o `context`).
