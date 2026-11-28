# Vídeo diário automático (`lem daily`)

Um vídeo de livro por dia, sem portão manual: o backlog fica num GitHub Project, a revisão de conformidade
substitui o checklist humano e o upload sai **privado com publicação agendada** (janela de veto).

## Como funciona
```
06:00 (Brasília)  timer do systemd na VPS → scripts/lem-daily.sh → uv run lem daily
  1. GitHub Project: pega o item "Em produção" (retomada) ou o 1º do "Backlog" → "Em produção"
  2. lem research   Claude + busca na web → book.yaml (ai_draft, fontes reais)
  3. lem script     Claude Sonnet 5.5 → script.json
  4. lem compliance --phase script   bloqueou? regenera o roteiro com as correções (até 2x) → senão "Bloqueado"
     passou → aprovado automaticamente (approved_by: auto:compliance)
  5. tts (Azure) → align → timeline → render → shorts → thumbnails → metadata
  6. lem compliance --phase final    (divulgação Amazon, mídia sintética, duração, títulos)
  7. lem publish    privado + publishAt = amanhã 12:00 → item "Agendado" com os links
```
Qualquer falha marca o item como **Bloqueado** e escreve o motivo no corpo do item. Rodar de novo retoma
de onde parou (as etapas têm cache). Logs em `logs/daily-AAAA-MM-DD.log` e no `journalctl -u lem-daily`.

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

### 2. Chaves no `.env` (na VPS e no Mac; nunca no git)
`ANTHROPIC_API_KEY`, `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION=eastus`, `GH_PROJECT_TOKEN`,
`YT_CLIENT_SECRET_FILE`, `YT_TOKEN_FILE`.

### 3. YouTube (OAuth) — exige ação sua
1. Siga a Fase 4 do `docs/04-guia-passo-a-passo.md` (projeto no Google Cloud, cliente OAuth "App para computador").
2. **Publique a tela de consentimento** (status "Em produção"); em "Teste" o login expira a cada 7 dias e o job diário para.
3. Faça o login **no Mac** (precisa de navegador): `cd pipeline && uv sync --extra youtube && uv run lem youtube-login`.
   Depois copie `.secrets/youtube_token.json` para a mesma pasta na VPS.
4. ⚠️ **Auditoria da API:** projetos do Google Cloud não auditados têm os uploads travados como privados, e o
   agendamento não chega a publicar. Peça a auditoria no formulário *YouTube API Services – Audit and Quota Extension*.
   Até sair, o pipeline continua subindo e agendando; se o vídeo ficar travado, publique pelo Studio.

### 4. VPS (Hostinger)
```
cd /root/projetos/books-platform && git pull
scripts/setup-vps.sh          # instala uv, Node 22, libs do Chromium e ativa o timer das 06:00
systemctl start lem-daily     # teste imediato
journalctl -u lem-daily -f
```

## Custo por vídeo (estimado)
Pesquisa + roteiro + revisões + metadados no Claude: ≈ US$ 0,15–0,30 · Azure Speech: ≈ US$ 0,06 ·
YouTube API: grátis (cota de 10.000 unidades/dia; 1 vídeo + 3 Shorts usam ~1.700 unidades + 4 uploads).
O total de cada livro fica em `projects/<slug>/cost.json`.

## Por que publicação agendada e não pública direta
O YPP reprova canais com "conteúdo produzido em massa ou repetitivo". Enquanto o canal não tem histórico,
a janela de veto deixa um humano ver cada vídeo sem travar o ritmo diário. Para só subir privado, use
`automation.release: private`.
