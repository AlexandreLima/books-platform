# Guia passo a passo: do zero ao canal monetizado

> Ordem recomendada. Itens marcados com 💰 têm custo. O preset `free` não exige nenhum serviço pago: você pode pular a Fase 5 inteira no começo.
> Preços e regras mudam: confira sempre a página oficial (links e fontes em `01-pesquisa-de-mercado.md` e `03-afiliados-e-impulsionamento.md`).

---

## Fase 0 — Decisões (30 min)
- [ ] **Nome do canal** e identidade (ex.: "Livro em Minutos"). Verifique se o @handle está livre no YouTube e no Instagram.
- [ ] **Preset inicial:** comece com `free` (US$ 0). Passe para `low_cost` quando validar o formato (≈ US$ 0,25/vídeo).
- [ ] **Lista dos 10 primeiros livros:** misture clássicos muito buscados com 1–2 de domínio público (sem risco autoral).
- [ ] **Orçamento mensal máximo:** sugestão de US$ 10 no início.

## Fase 1 — Contas e segurança (1 h)
1. [ ] Crie um **Gmail dedicado** ao canal e ative a **verificação em 2 etapas** (de preferência com app autenticador ou chave de segurança).
2. [ ] Em youtube.com → foto → *Criar um canal*. Prefira um **canal com conta de marca**, que permite adicionar gerentes depois.
3. [ ] **Verifique o canal por telefone** (YouTube Studio → Configurações → Canal → Qualificação de recursos). Isso libera thumbnails personalizadas e vídeos com mais de 15 min.
4. [ ] Preencha banner, foto, descrição do canal, links e e-mail comercial. O próprio Remotion pode gerar o banner depois.
5. [ ] Ative a verificação em 2 etapas também no GitHub e, mais tarde, na Amazon, na Anthropic e no Azure.
6. [ ] **Higiene do canal** (YouTube Studio, uma vez só):
   - Configurações → Canal → Informações básicas: **palavras-chave do canal** (livros, resumo de livros, resenha, desenvolvimento pessoal, finanças, filosofia).
   - Configurações → Comunidade: moderação **rigorosa** e "reter comentários com links" para revisão.
   - Configurações → Canal → Qualificação de recursos: ative os **3 níveis** (telefone, histórico do canal e documento/vídeo).
   - Configurações → Padrões de upload → Configurações avançadas: deixe **"Permitir capítulos automáticos" desligado** (o pipeline já põe a minutagem na descrição) e mantenha a publicação no feed de inscrições.
7. [ ] **Higiene no dia 1 de cada vídeo:** não compartilhe o link em grupos de família, amigos ou redes pessoais se essas pessoas não leem o nicho. Cliques que saem logo derrubam a retenção inicial e confundem o algoritmo. Divulgue só em comunidades de leitores.

## Fase 2 — Preparar o computador (1 h)
Instale:

| Ferramenta | Windows (PowerShell) | macOS (Homebrew) | Linux (Ubuntu) |
|---|---|---|---|
| Git | `winget install Git.Git` | `brew install git` | `sudo apt install git` |
| Python 3.12 | `winget install Python.Python.3.12` | `brew install python@3.12` | `sudo apt install python3.12` |
| uv | `winget install astral-sh.uv` | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| Node.js 20+ | `winget install OpenJS.NodeJS.LTS` | `brew install node` | via nvm ou NodeSource |
| FFmpeg | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |
| Claude Code | `npm install -g @anthropic-ai/claude-code` | idem | idem |

> No Windows, prefira usar o projeto dentro do **WSL2** (Ubuntu): TTS, Whisper e Remotion funcionam melhor lá.

Confira: `git --version && uv --version && node --version && ffmpeg -version`.

## Fase 3 — Repositório no GitHub (15 min)
1. [ ] Em github.com → *New repository* → nome `livro-em-minutos` → **Private** → sem README (o projeto já tem).
2. [ ] Na pasta do projeto:
   ```bash
   git init -b main
   git add .
   git commit -m "Estrutura inicial do LivroEmMinutos"
   git remote add origin git@github.com:<seu-usuario>/livro-em-minutos.git
   git push -u origin main
   ```
3. [ ] Confira em *Actions* que o CI (lint + testes + typecheck) passou.
4. [ ] Instale as dependências locais:
   ```bash
   cd pipeline && uv sync --extra free     # ou --extra low_cost
   cd ../renderer && npm install
   cp ../.env.example ../.env              # preencha só o que o seu preset usa
   ```
5. [ ] Teste: `cd pipeline && uv run pytest && uv run lem validate a-arte-da-guerra`. Depois `cd renderer && npm run studio` para ver as composições no navegador.

## Fase 4 — API do YouTube (Google Cloud) (40 min, grátis)
Necessária só para o upload automático (`lem publish`). Até lá, dá para subir os vídeos manualmente pelo Studio.

1. [ ] Acesse console.cloud.google.com com o **Gmail do canal** → *Novo projeto* (`livro-em-minutos`).
2. [ ] *APIs e serviços → Biblioteca* → ative a **YouTube Data API v3**.
3. [ ] *Tela de consentimento OAuth* → tipo **Externo** → nome do app, e-mail → escopos: `youtube.upload` e `youtube.force-ssl` → em **Usuários de teste**, adicione o Gmail do canal.
4. [ ] *Credenciais → Criar credenciais → ID do cliente OAuth* → tipo **App para computador** → baixe o JSON.
5. [ ] Salve o JSON em `.secrets/client_secret.json` (a pasta já está no `.gitignore`). Confira o caminho no `.env`.
6. [ ] ⚠️ **Dois avisos importantes:**
   - Em modo "Teste", o login expira a cada 7 dias. Para evitar, publique o app (status "Em produção"). Para uso próprio, o Google mostra um aviso de "app não verificado", que você pode aceitar.
   - Vídeos enviados pela API por **projetos não auditados ficam travados como privados**. Para publicar via API, peça a auditoria pelo formulário *YouTube API Services – Audit and Quota Extension*. Até a aprovação, use a API só para subir como privado e publique pelo Studio. Se o vídeo continuar travado, faça o upload direto pelo Studio.
7. [ ] Cota padrão: 10.000 unidades/dia + 100 uploads/dia. É muito mais do que você vai usar.

## Fase 5 — Serviços pagos (só quando sair do preset `free`) 💰
Faça nesta ordem e **sempre configure limite de gasto**. Cartão internacional: some IOF de compras internacionais (~3,5%).

### 5.1 Anthropic API (roteiro automático): ≈ US$ 0,08 por roteiro com Sonnet 5.5
1. [ ] console.anthropic.com → crie a conta → *Billing* → adicione crédito pré-pago (o mínimo de US$ 5 dura dezenas de vídeos).
2. [ ] *Limits*: defina um limite mensal (ex.: US$ 10).
3. [ ] *API Keys* → crie a chave `livro-em-minutos` → cole em `ANTHROPIC_API_KEY` no `.env`.
4. [ ] Em `config.yaml`: `mode: low_cost`.

> Alternativa sem custo extra: continue usando o Claude Code da sua assinatura para escrever os roteiros (skill `/gerar-roteiro`).

### 5.2 Voz: escolha UMA opção
**Opção A: Azure Speech (recomendada, ≈ US$ 0,07 por vídeo, ótimas vozes pt-BR)**
1. [ ] portal.azure.com → crie a conta (pede cartão; há crédito inicial de teste).
2. [ ] *Criar recurso* → **Speech** (Azure AI services) → região **Brazil South** (ou East US) → tipo **Standard S0**. O tipo gratuito F0 não dá direito comercial ao áudio.
3. [ ] *Chaves e ponto de extremidade* → copie a Key 1 e a região para `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION`.
4. [ ] *Cost Management → Orçamentos* → crie um alerta de US$ 5/mês.
5. [ ] Teste vozes no *Speech Studio* (pt-BR-AntonioNeural, FranciscaNeural, ThalitaNeural) e escolha a do canal em `config.yaml`.

**Opção B: OpenAI TTS (≈ US$ 0,07 por vídeo)**
1. [ ] platform.openai.com → *Billing* → crédito pré-pago + limite → *API keys* → `OPENAI_API_KEY`.

**Opção C: ElevenLabs (premium, US$ 5–22/mês)**
1. [ ] elevenlabs.io → plano **Starter** (US$ 5, ~6 vídeos/mês) ou **Creator** (US$ 22, ~22 vídeos/mês). O plano grátis **não** tem licença comercial.
2. [ ] Escolha ou crie a voz → copie o `voice_id` → `config.yaml` (preset premium) e `ELEVENLABS_API_KEY`.

### 5.3 Imagens geradas (opcional): ≈ US$ 0,003 por imagem
1. [ ] fal.ai → crie a conta → adicione créditos (US$ 5–10) → *Keys* → `FAL_KEY` → `image.provider: fal`.

### Custo mensal estimado (30 vídeos + 60–90 Shorts)
| Preset | Serviços | Custo/mês |
|---|---|---|
| free | nenhum | **US$ 0** |
| low_cost | Anthropic + Azure | **≈ US$ 5–8** |
| premium | Anthropic Opus + ElevenLabs Creator + fal | **≈ US$ 30–50** |

Os Shorts reaproveitam o áudio das cenas do vídeo principal, então quase não somam custo.

## Fase 6 — Produzir os primeiros vídeos (com o Claude Code)
Na pasta do projeto, abra o Claude Code (`claude`) e siga este fluxo:

1. **Desenvolvimento (uma vez):** `/implementar-milestone` repetidamente, até os milestones M2–M6 estarem prontos (narração, render, interatividade, variação visual, Shorts, thumbnails, metadados). M7 (upload automático) e M8 (imagens IA) são opcionais.
2. **Para cada livro:**
   1. `/novo-livro "Nome do livro"`: pesquisa o livro só pelo nome (autor, ano, ideias-chave, análise crítica com fontes). Se você leu o livro e quer dar sua opinião, peça a entrevista
   2. `/gerar-roteiro <slug>`: escreve e valida o roteiro + Shorts
   3. `/revisar-conformidade <slug>`: políticas, direitos autorais e fatos
   4. **Você** revisa e aprova: `cd pipeline && uv run lem approve <slug>`
   5. `/produzir-video <slug>`: narração, vídeo, Shorts, thumbnails
   6. `/criar-shorts <slug>`: ajustes finos nos Shorts (opcional)
   7. `/metadados-youtube <slug>`: títulos, descrição, capítulos e tags
   8. `/publicar-youtube <slug>`: upload privado + checklist do Studio
3. **Cadência sugerida:** 2–3 vídeos longos por semana + 1 Short por dia. Publique 10 vídeos antes de julgar o formato.

## Fase 7 — Amazon Associados (afiliação) 💸 grátis
**Quando:** depois de ter **5 a 10 vídeos publicados**. A Amazon analisa o canal, e há prazo para as primeiras vendas (blogs citam 3 vendas em 180 dias; confira no contrato).

1. [ ] Acesse **associados.amazon.com.br** → entre com uma conta Amazon (pode ser a pessoal).
2. [ ] *Lista de sites e apps*: adicione a URL do canal do YouTube (e do Instagram/TikTok, se usar).
3. [ ] Perfil: ID de associado (ex.: `livroemminutos-20`), tema "Livros", como você gera tráfego ("vídeos de resumo de livros no YouTube").
4. [ ] Dados fiscais (CPF ou CNPJ) e conta bancária brasileira (o pagamento sai a partir de cerca de R$ 30).
5. [ ] Leia e aceite o **Contrato Operacional**.
6. [ ] Gere os links: entre na página do livro na Amazon (logado) → barra **SiteStripe** no topo → *Texto* → link curto **amzn.to**. Não use bit.ly nem outros encurtadores.
7. [ ] Cole o link em `affiliate_link` no `book.yaml` de cada livro. A descrição gerada já inclui o aviso obrigatório.
8. [ ] Para vídeos já publicados, edite a descrição no Studio e acrescente o link + aviso.
9. [ ] Acompanhe o painel (cliques, conversões) e use os relatórios na skill `/analisar-metricas`.

## Fase 8 — Monetização do YouTube (YPP)
1. [ ] Metas para entrar: **1.000 inscritos + 4.000 h de exibição pública em 12 meses**, ou **1.000 inscritos + 10 milhões de views em Shorts em 90 dias**. Confira os valores atuais no Studio, aba *Ganhar dinheiro*, que também pode mostrar um nível inicial com requisitos menores.
2. [ ] Ao atingir: Studio → *Ganhar dinheiro* → aceite os termos → **crie ou vincule uma conta AdSense** (use o mesmo nome do documento).
3. [ ] No AdSense: dados fiscais dos EUA (formulário W-8BEN, para reduzir a retenção sobre views americanas), endereço (o Google envia um PIN pelo correio) e conta bancária.
4. [ ] Aguarde a análise (normalmente algumas semanas). Os revisores olham o **canal inteiro**: aqui a variação visual e a opinião própria fazem diferença.
5. [ ] Ative anúncios nos vídeos existentes e configure *Valor do canal* → membros/Super Thanks quando disponível.

## Fase 9 — Impulsionamento pago (opcional) 💰
Só depois de ter um vídeo com **retenção > 40%**. Teste: **R$ 10–20/dia por 5–7 dias** (≈ R$ 100) via *YouTube Studio → Promover* ou Google Ads. Detalhes, custos e cuidados em `03-afiliados-e-impulsionamento.md`. Lembre: views pagas **não contam** para o YPP, e **nunca compre views ou inscritos** de terceiros.

## Fase 10 — Fiscal e organização
- [ ] Planilha simples de receitas (AdSense, Amazon) e despesas (APIs, planos) por mês. O `cost.json` de cada projeto ajuda.
- [ ] A receita do AdSense vem do exterior e a da Amazon, do Brasil. **Converse com um contador** sobre declarar como pessoa física (carnê-leão) ou abrir CNPJ quando a receita crescer.
- [ ] Guarde os comprovantes de pagamento das ferramentas: podem ser despesas dedutíveis no caso de CNPJ.

---

## Checklist resumido
| # | Etapa | Custo | Quando |
|---|---|---|---|
| 1 | Gmail + 2FA + canal verificado | grátis | Dia 1 |
| 2 | Ferramentas locais + repositório GitHub | grátis | Dia 1 |
| 3 | Desenvolver M2–M6 com `/implementar-milestone` | grátis | Semana 1–2 |
| 4 | Primeiros 10 vídeos + Shorts (preset free) | grátis | Semana 2–5 |
| 5 | Google Cloud / YouTube API (upload automático) | grátis | Opcional |
| 6 | Anthropic + Azure (preset low_cost) | ≈ US$ 5–8/mês | Depois de validar |
| 7 | Amazon Associados | grátis | Com 5–10 vídeos |
| 8 | YPP + AdSense | grátis | 1.000 inscritos + 4.000 h |
| 9 | Teste de impulsionamento | ≈ R$ 100 | Vídeo com boa retenção |
| 10 | ElevenLabs / imagens IA (premium) | ≈ US$ 30–50/mês | Quando o canal faturar |
