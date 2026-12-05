# Vídeo diário automático (`lem daily`)

Canal: [@falandosobrelivros](https://www.youtube.com/@falandosobrelivros) (`youtube.channel_handle` no `config.yaml`).

Um vídeo de livro por dia, sem portão manual: o backlog fica num GitHub Project, a revisão de conformidade
substitui o checklist humano e o upload sai **privado com publicação agendada** (janela de veto).

## Como funciona
```
05:00 (Brasília): 1º vídeo na VPS → se der certo, 2º no GitHub (.github/workflows/video-diario.yml) → uv run lem daily
  1. GitHub Project: pega o item "Em produção" (retomada) ou o 1º do "Backlog" → "Em produção"
  2. lem research   Claude + busca na web → book.yaml (ai_draft, fontes reais)
  3. lem script     Claude Sonnet 5.5 → script.json
  4. lem compliance --phase script   bloqueou? regenera o roteiro com as correções (até 2x) → senão "Bloqueado"
     passou → aprovado automaticamente (approved_by: auto:compliance)
  5. tts (Azure) → align → timeline → render → shorts → thumbnails → metadata
  6. lem compliance --phase final    (divulgação Amazon, mídia sintética, duração, títulos)
  7. lem publish    privado + publishAt = hoje 07:00 → item "Agendado" com os links
```
Qualquer falha marca o item como **Bloqueado** e escreve o motivo no corpo do item. Rodar de novo retoma
de onde parou. O log fica na execução do Actions (aba **Actions → Vídeo diário**); um livro bloqueado faz a
execução falhar, e o GitHub te avisa por e-mail. Ao final, o workflow grava `book.yaml`, `script.json`,
`cost.json` e os relatórios de volta na `main` (commit `[skip ci]`), para a checagem de repetição e a retomada,
e guarda o MP4 e as thumbnails como artefato por 7 dias.

**Janela de veto:** o vídeo fica privado até o horário agendado. Para vetar, abra o YouTube Studio e troque
a visibilidade de "Programado" para "Privado" (ou exclua). Horário e atraso: `automation` no `config.yaml`.

## O que a revisão de conformidade checa
| Política | Como |
|---|---|
| YouTube: conteúdo inautêntico/repetitivo (YPP) | similaridade com os últimos 15 roteiros, gancho repetido, tema visual repetido + parecer do LLM |
| Honestidade da origem (ai_draft) | bloqueia "quando li", "mudou minha vida" etc.; exige fontes |
| Desinformação / promessas | bloqueia "garantido", "fique rico", "cura…"; cenas de confiança baixa viram aviso |
| Direitos autorais | ≤ 2 citações curtas (models.py), paráfrase, parecer do LLM |
| Conteúdo sintético | `containsSyntheticMedia` ligado e aviso "Narração gerada por IA" na descrição |
| Amazon Associados / CONAR | link amzn.to/amazon.com.br, declaração "Como Associado da Amazon, ganho com compras qualificadas", sem preços/promoções |
| Metadados enganosos / anunciantes | títulos em caixa alta, clickbait, temas sensíveis (LLM) |

Relatórios em `projects/<slug>/out/compliance-script.json` e `compliance-final.json`.

## Configuração (uma vez)

### 1. GitHub Project "books platform project"
1. github.com → seu perfil → **Projects → New project → Board**. Nome: `books platform project`.
2. No campo **Status**, deixe as opções exatamente: `Backlog`, `Em produção`, `Agendado`, `Bloqueado`
   (pode ter outras; os nomes podem mudar em `automation.backlog.statuses`).
3. Anote o número na URL (`github.com/users/AlexandreLima/projects/<número>`) e coloque em
   `automation.backlog.project_number` no `config.yaml`.
4. Crie um token clássico em github.com/settings/tokens com o escopo **project** e grave em `GH_PROJECT_TOKEN` no `.env`.
5. Cada card = um livro. Título: `Hábitos Atômicos` ou `Hábitos Atômicos — James Clear`. A ordem da coluna
   Backlog é a ordem de produção. Também dá para adicionar pelo terminal: `uv run lem backlog add "Livro 1" "Livro 2"`.
6. Confira: `uv run lem backlog check` e `uv run lem daily --dry-run`.

### 2. Secrets do repositório (GitHub → Settings → Secrets and variables → Actions)
| Secret | Valor |
|---|---|
| `ANTHROPIC_API_KEY` | chave da Anthropic |
| `AZURE_SPEECH_KEY` | chave do recurso Speech |
| `AZURE_SPEECH_REGION` | `eastus` |
| `GH_PROJECT_TOKEN` | token clássico com escopo `project` (o token padrão do Actions não acessa Projects de usuário) |
| `YT_CLIENT_SECRET_JSON` | conteúdo inteiro do `client_secret.json` do Google Cloud |
| `YT_TOKEN_JSON` | conteúdo inteiro do `.secrets/youtube_token.json` gerado pelo `lem youtube-login` |

No Mac, as mesmas chaves vão no `.env` (nunca no git) para rodar `scripts/lem-daily.sh` localmente.

### 3. YouTube (OAuth) — exige ação sua
1. Siga a Fase 4 do `docs/04-guia-passo-a-passo.md` (projeto no Google Cloud, cliente OAuth "App para computador").
2. **Publique a tela de consentimento** (status "Em produção"); em "Teste" o login expira a cada 7 dias e o job diário para.
3. Faça o login **no Mac** (precisa de navegador): `cd pipeline && uv sync --extra youtube && uv run lem youtube-login`.
   Depois cole o conteúdo de `.secrets/youtube_token.json` no secret `YT_TOKEN_JSON`.
4. ⚠️ **Auditoria da API:** projetos do Google Cloud não auditados têm os uploads travados como privados, e o
   agendamento não chega a publicar. Peça a auditoria no formulário *YouTube API Services – Audit and Quota Extension*.
   Até sair, o pipeline continua subindo e agendando; se o vídeo ficar travado, publique pelo Studio.

### 4. Ligar o agendamento
O workflow roda uma vez por dia, às 05:00 (Brasília), e gera dois vídeos em sequência: o 1º na VPS e o 2º no
runner do GitHub. O 2º só começa se o 1º terminar com sucesso (`needs`); se o 1º falhar, o dia fica com nenhum
vídeo novo e o run seguinte retoma o livro. Os dois sobem agendados para as 07:00 do mesmo dia
(`automation.publish_delay_days: 0`). Se um deles ficar pronto depois das 07:00 (cron do GitHub atrasado, render
lento), ele é agendado para 15 min depois do upload (`automation.min_lead_minutes`), porque o YouTube recusa
`publishAt` no passado. Cada vídeo roda em `.github/workflows/lem-daily.yml`, chamado duas vezes; o 2º faz checkout
da ponta da `main` para ver o estado gravado pelo 1º e não repetir livro. Para testar agora: **Actions → Vídeo
diário → Run workflow** (`ambos`, `vps` ou `github`; dá para informar um livro e, em `vps`/`github`, o horário). Para pausar: **Actions → Vídeo diário → ⋯ → Disable workflow**.

**Quantos vídeos por dia:** `automation.long_videos_per_day` no `config.yaml`. Com `1` (teste de 03/12 a 17/12/2026,
estudo do algoritmo de 2026), o agendamento e o "ambos" produzem só o 1º vídeo (VPS); o 2º job fica pulado. Volte
para `2` para retomar VPS + GitHub. Disparo manual `github` continua funcionando sozinho.

**Formatos em rodízio e teste A/B:** cada roteiro sai num de 4 formatos (`lem/formats.py`: missões, os erros que o
livro corrige, um caso do começo ao fim, vale a pena ler?), escolhido pelo menos usado nos últimos vídeos e nunca o
mesmo do anterior (`video_format` no book.yaml força um). Depois do upload, `projects/<slug>/out/ab-test.md` traz os 3
títulos, as 3 thumbs (no artefato do run) e o link do Studio para ligar o "Testar e comparar"; o mesmo texto aparece no
resumo do run.

**Séries e links entre vídeos:** com `youtube.playlists.enabled`, o vídeo principal entra na playlist da série do
livro logo depois do upload (série escolhida por palavras do título/categoria em `lem/playlists.py`; a playlist é
criada na 1ª vez e o id fica em `projects/playlists.json`). Quando a série já tem playlist, o link dela vai na descrição.
Os Shorts sobem com "▶ Vídeo completo: <link>" no topo da descrição. Falha aqui é só aviso.

**Tela final (manual, uma vez):** a API não cria tela final. No YouTube Studio → Personalização → Layout → Tela
final padrão (ou em qualquer vídeo → Editor → Tela final → "Importar de vídeo"): elementos "Vídeo: melhor para o
espectador" + "Playlist" + "Inscrever-se", nos últimos 20 s. Ela passa a valer para os próximos uploads.

### 5. Métricas do canal (toda segunda)
`.github/workflows/analytics.yml` roda `lem analytics` às 08:00 de segunda e grava `reports/analytics/<data>.md` e
`projects/<slug>/analytics.json` (views, views engajadas, CTR, % assistida, retenção aos 30 s, maiores quedas com a
cena do roteiro, fontes de tráfego). Só leitura, com token próprio: no Mac, `cd pipeline && uv run lem
youtube-login --analytics` e cole `.secrets/youtube_analytics_token.json` no secret `YT_ANALYTICS_TOKEN_JSON`. Depois,
`/analisar-metricas canal` transforma o relatório em ajustes.

**Onde roda:** desde 30/11/2026 o 1º vídeo usa um runner self-hosted na VPS da Hostinger (KVM 4: 4 vCPU, 16 GB),
dentro do projeto Docker `books-runner` (`infra/vps-runner/docker-compose.yml`), então não gasta os minutos
do Actions. Cada execução leva ~25–40 min (instalação com cache ~3 min, pesquisa/roteiro/revisões ~5 min,
narração ~2 min, legendas ~5 min, render do vídeo e dos 3 Shorts ~12–22 min, upload ~3 min). O `timeout` é
de 90 min. Se o runner estiver fora do ar, o job da VPS fica na fila; para rodá-lo no GitHub, dispare
manualmente com `runner: github`. O 2º vídeo usa ~25–40 min/dia dos 3.000 min/mês do Actions. O CI e o
workflow do Instagram (07:40, com repescagem às 08:40) continuam nos runners do GitHub.

## Custo por vídeo (estimado)
Pesquisa + roteiro + revisões + metadados no Claude: ≈ US$ 0,15–0,30 · Azure Speech: ≈ US$ 0,06 ·
YouTube API: grátis (cota de 10.000 unidades/dia; 1 vídeo + 3 Shorts usam ~1.700 unidades + 4 uploads).
O total de cada livro fica em `projects/<slug>/cost.json`.

## Por que publicação agendada e não pública direta
O YPP reprova canais com "conteúdo produzido em massa ou repetitivo". Enquanto o canal não tem histórico,
a janela de veto deixa um humano ver cada vídeo sem travar o ritmo diário. Para só subir privado, use
`automation.release: private`.
