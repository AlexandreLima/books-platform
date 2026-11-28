# Pesquisa de Mercado — Ferramentas para Vídeos de Resumo de Livros

> Pesquisa feita em 28/11/2026. Preços mudam com frequência e várias fontes são blogs de terceiros que se contradizem. **Confira a página oficial de preços antes de fechar orçamento.** As fontes estão no fim do documento.

---

## 0. Antes de tudo: as regras do YouTube que definem o projeto

Estas regras influenciam a arquitetura mais do que qualquer biblioteca.

| Regra | O que diz | Impacto no projeto |
|---|---|---|
| **Conteúdo inautêntico / repetitivo** (política do YPP, esclarecida em jul/2026) | Canais com vídeos "repetitivos, genéricos ou baseados em template", quase idênticos entre si, perdem a monetização, **com ou sem IA**. A análise olha o **padrão do canal**, não cada vídeo. | O pipeline **não pode** gerar vídeos "mesma voz + mesmo template + texto trocado". Precisa de comentário original, variação visual por livro e uma etapa de revisão humana. |
| **IA não é proibida** | Narração com voz de IA pode ser monetizada se o vídeo tiver valor educativo, comentário original ou transformação. | Escreva um roteiro com **opinião, aplicação prática e crítica**, não uma paráfrase do livro. |
| **Divulgação de conteúdo sintético** | É obrigatório marcar conteúdo **realista** gerado por IA, e a narração com voz sintética realista é citada como exemplo. Desde 2026 o YouTube também rotula automaticamente. O rótulo **não afeta** monetização nem recomendação. | Marque a opção "conteúdo alterado/sintético" no upload sempre que usar voz de IA realista. |
| **Direitos autorais (Brasil, Lei 9.610/98)** | Ideias, métodos e conceitos não são protegidos (art. 8º). Não existe "fair use" amplo, só exceções estreitas. A citação de **pequenos trechos** com fonte é permitida para estudo e crítica (art. 46). | Resuma **ideias** com suas palavras. Use citações curtas e com crédito. **Não use a capa original** como arte principal sem cuidado, e prefira arte própria. Não use trechos de audiobook nem de filmes. |
| **Requisitos do YPP** | 1.000 inscritos + 4.000 h de exibição em 12 meses, **ou** 10 milhões de views em Shorts em 90 dias (valores conhecidos; confirme no YouTube Studio). | Formato de 3 a 5 min soma horas mais rápido que Shorts. Use Shorts como funil. |

**Conclusão:** o diferencial do canal precisa ser **curadoria + comentário + interatividade**. O pipeline automatiza o trabalho braçal (voz, animação, legendas, render). As decisões editoriais continuam sendo suas.

---

## 1. O que torna um vídeo "interativo" no YouTube

O YouTube não tem vídeo ramificado nativo. A interatividade vem do **formato**:

1. **Quiz com contagem regressiva** ("Pause e responda: qual destes é o princípio nº 3?"), com 3 opções na tela, timer de 5 s e revelação.
2. **Autoavaliação** ("Marque mentalmente quantos destes hábitos você já tem"), seguida de pontuação.
3. **Desafio prático** ("Nas próximas 24 h, faça X. Comente 'feito'").
4. **Enquete** em cards ou na aba Comunidade, decidindo o próximo livro.
5. **Capítulos** (timestamps) para navegar pelas ideias do livro.
6. **Telas finais / cards** com "escolha seu caminho": "Quer a versão prática? Clique aqui. Quer a crítica? Clique ali."
7. **Comentário fixado** com a pergunta do vídeo, o que aumenta o engajamento.

Tudo isso pode ser **gerado a partir do roteiro estruturado (JSON)** e renderizado como componentes visuais reutilizáveis (com variação de estilo por livro).

### Problemas comuns em vídeos de resumo gerados por IA (para evitar)

Não consegui assistir ao vídeo de exemplo ("Como Fazer Amigos e Influenciar Pessoas"), porque a página do YouTube não expõe o conteúdo para leitura automática. Estes são os problemas típicos do formato, para você comparar com o seu vídeo:

- Voz robótica, sem pausas nem ênfase, ou com pronúncia errada de nomes próprios
- Imagens de banco genéricas sem relação com a ideia narrada
- Texto demais na tela, ou legenda que não acompanha a fala
- Um ritmo só, sem mudança visual a cada 3–6 s
- Gancho fraco nos primeiros 15 s (é aqui que se perde a maior parte da audiência)
- Lista de ideias sem história, sem exemplo e sem aplicação prática
- Thumbnail sem contraste ou sem promessa clara
- Áudio sem trilha, ou com trilha alta demais (o ideal é −18 a −24 dB abaixo da voz)

---

## 2. Stack 100% gratuita (open source / free tier)

### 2.1 Roteiro (LLM)

| Opção | Custo | Prós | Contras |
|---|---|---|---|
| **Claude Code / Claude.ai (sua assinatura)** | já pago | Melhor qualidade de escrita em PT-BR. O roteiro pode ser gerado "à mão" dentro do Claude Code, que grava o JSON direto no projeto. | Não é uma API automatizada. Exige você no loop, o que **é bom** por causa da política de conteúdo inautêntico. |
| **Ollama + modelo local** (Qwen, Llama, Gemma) | grátis | Offline e sem limites | Qualidade em PT-BR bem inferior, e precisa de GPU/RAM |
| **Gemini API free tier** | grátis | API real | Cota reduzida (fontes indicam cerca de 20 req/dia nos modelos Flash e cerca de 500/dia nos Flash-Lite). Termos do free tier permitem uso dos dados para treino. |

### 2.2 Voz (TTS) em português do Brasil

| Opção | Licença | PT-BR | Observações |
|---|---|---|---|
| **Kokoro-82M** | Apache 2.0 (uso comercial OK) | Sim: `pf_dora` (F), `pm_alex` (M), `pm_santa` (M) | Roda em CPU e é leve. Qualidade "ok" (avaliações de terceiros dão nota C). **Melhor opção grátis com licença limpa.** Há fine-tune pt-PT, mas não pt-BR. |
| **Piper** | Código GPL-3.0, repositório original arquivado | Sim (ex.: `pt_BR-faber`) | Muito rápido, mas a voz é mais robótica. Verifique a licença de cada voz. |
| **XTTS v2 / F5-TTS / Fish Speech (open)** | **Não comercial** (CPML / CC-BY-NC) | Sim, com clonagem | **Não use em canal monetizado.** |
| **edge-tts** | Código GPL, mas usa endpoint **não oficial** da Microsoft | Ótimas vozes (Francisca, Antonio) | A Microsoft indica que uso comercial sem assinatura Azure pode violar os termos, e o endpoint já foi restringido antes. **Risco para canal monetizado.** Serve para protótipo. |
| **Google Cloud TTS free tier** | Termos Google Cloud | Sim | Cerca de 4 M caracteres/mês grátis nas vozes Standard (fonte de terceiros). Vozes melhores têm cota grátis menor. Exige cartão. |
| **Azure Speech F0** | Termos Azure | Sim | 500 mil caracteres/mês, mas pela resposta da Microsoft o **free tier não inclui direito comercial de uso do áudio**. |

**Recomendação grátis:** Kokoro (`pm_alex` ou `pf_dora`) para produção e edge-tts só para testes.

### 2.3 Imagens / visual

| Opção | Licença | Observação |
|---|---|---|
| **Estilo motion graphics / tipografia cinética + ícones** (Iconify, Lucide, unDraw, Open Peeps) | MIT / CC0 / licenças abertas | **Não precisa de geração de imagem.** É o visual mais consistente e "premium" para resumo de livro, e o mais barato. |
| **Z-Image-Turbo** (Alibaba, 6B) | Apache 2.0 (segundo fontes) | Modelo local leve e de qualidade alta. Roda via ComfyUI/diffusers. |
| **FLUX.1 [schnell]** | Apache 2.0 | Rápido, mas precisa de GPU de cerca de 12 GB+ (ou versões quantizadas) |
| **SDXL** | OpenRAIL++ | Leve e com muitos LoRAs de estilo |
| **Qwen-Image** | Varia por versão (2512 = Apache 2.0, e a 2.1 pode ter licença de pesquisa) | Verifique o model card |
| **Pexels / Pixabay API** | Grátis (licença própria) | Vídeos de banco. Genéricos; use com moderação. |
| **GPU grátis** | Google Colab, Kaggle (cerca de 30 h/semana) | Gere as imagens em lote fora da sua máquina |

### 2.4 Composição e render de vídeo

| Ferramenta | Linguagem | Licença | Melhor para |
|---|---|---|---|
| **Remotion** | React/TypeScript | **Grátis para indivíduos e empresas com até 3 pessoas**, inclusive uso comercial. Acima disso, US$ 25/mês por seat ou US$ 0,01/render (mín. US$ 100/mês). | **Recomendado.** Componentes React, ecossistema enorme, templates, `@remotion/captions`, render via CLI ou Node. Ideal para quiz, gráficos e tipografia animada. |
| **Revideo** | TypeScript | MIT | Fork do Motion Canvas focado em render headless/API. Alternativa 100% open source ao Remotion. |
| **Motion Canvas** | TypeScript | MIT | Animações procedurais (estilo explainer). Mais manual. |
| **Manim** | Python | MIT | Animações didáticas/diagramas (estilo 3Blue1Brown) |
| **MoviePy + FFmpeg** | Python | MIT / LGPL | Mais simples. Bom para slideshow + legenda, mas animações limitadas. |

### 2.5 Legendas, música e publicação

- **Timestamps palavra a palavra:** `faster-whisper` / WhisperX (MIT) ou `whisper.cpp` (o Remotion tem integração oficial). Servem para legendas karaokê e para sincronizar animações com a fala.
- **Música:** YouTube Audio Library (grátis e segura para monetização), Pixabay Music.
- **Upload:** YouTube Data API v3. A cota padrão é de 10.000 unidades/dia, mais um balde separado de **100 `videos.insert`/dia** (documentação oficial).
- **Thumbnail:** gerada pelo próprio Remotion (`renderStill`) ou com Pillow.

### 2.6 Projetos open source prontos (referência / inspiração)

| Projeto | Licença | Nota |
|---|---|---|
| **MoneyPrinterTurbo** | MIT | O mais popular (dezenas de milhares de estrelas). Usa LLM + Edge TTS + Pexels + legendas + FFmpeg, com WebUI/API. Focado em short-form e visual genérico, ou seja, **exatamente o padrão que o YouTube desmonetiza**. Bom para estudar o pipeline. |
| **ShortGPT** | MIT | Framework de automação de Shorts (verifique a atividade do repositório) |
| **VUZA** | open source | Alternativa ao MoneyPrinterTurbo, atualizado em 2026 |

---

## 3. Stack de baixo custo (serviços pagos baratos)

### 3.1 LLM via API (roteiro automatizado)

Preços da API Anthropic (por 1 milhão de tokens, nov/2026):

| Modelo | Input | Output | Custo estimado por roteiro* |
|---|---|---|---|
| Claude Haiku 5.5 | US$ 0,10 | US$ 0,50 | **≈ US$ 0,004** |
| Claude Sonnet 5.5 | US$ 2 | US$ 10 | **≈ US$ 0,08** |
| Claude Opus 5.5 | US$ 4 | US$ 20 | **≈ US$ 0,16** |

\*Estimativa: cerca de 10 mil tokens de entrada (instruções + notas do livro) e cerca de 6 mil de saída (roteiro JSON + revisão). Com a **Batch API** o custo cai 50%. Com **prompt caching**, o system prompt repetido fica bem mais barato.

**Recomendação:** use Opus 5.5 ou Sonnet 5.5 para o roteiro (é onde a qualidade faz diferença) e Haiku 5.5 para tarefas auxiliares (títulos, tags, descrição, quiz).

### 3.2 TTS pago (é o maior salto de qualidade percebida)

Um vídeo de 5 min tem cerca de 750 palavras, ou **cerca de 4.500 caracteres**.

| Serviço | Preço (≈) | Custo por vídeo de 5 min | Qualidade PT-BR |
|---|---|---|---|
| Google Cloud Standard/WaveNet | US$ 4 / 1 M chars | US$ 0,02 | Média |
| **OpenAI tts-1 / gpt-4o-mini-tts** | US$ 15 / 1 M chars (tts-1) ou cerca de US$ 0,015/min | **US$ 0,07** | Boa e expressiva (o gpt-4o-mini-tts aceita instruções de tom) |
| **Azure Neural (pago)** | US$ 14–16 / 1 M chars | **US$ 0,07** | Muito boa em PT-BR (Francisca, Antonio, Thalita), com SSML e direito comercial explícito |
| Google Chirp 3 HD | US$ 30 / 1 M chars | US$ 0,14 | Muito boa |
| **Fish Audio (API)** | pay-as-you-go, cerca de 70% mais barato que ElevenLabs (alegação do fornecedor) | cerca de US$ 0,05–0,15 | Muito boa, com clonagem |
| **ElevenLabs** | Starter US$ 5/mês (30 k chars ≈ 6 vídeos); Creator US$ 22/mês (100 k chars ≈ 22 vídeos); API US$ 40–100 / 1 M | US$ 0,20–1,00 | **A melhor**, mas cara em escala. Plano grátis **sem** direito comercial. |

**Recomendação custo-benefício:** Azure Neural pago ou OpenAI gpt-4o-mini-tts (cerca de US$ 0,07/vídeo). Quando o canal monetizar, ElevenLabs Creator ou Fish Audio para uma voz "assinatura" do canal.

### 3.3 Imagens via API

| Serviço | Preço por imagem | 25 imagens/vídeo |
|---|---|---|
| FLUX schnell (fal.ai / Replicate / Together) | cerca de US$ 0,003 | **US$ 0,08** |
| FLUX dev (fal.ai) | cerca de US$ 0,02 | US$ 0,50 |
| Gemini image ("Nano Banana") | cerca de US$ 0,034–0,039 | US$ 0,95 |

### 3.4 Render na nuvem (opcional)

Render local é grátis. Se quiser escalar: Remotion Lambda (paga AWS, centavos por vídeo) ou uma VPS barata com CPU.

---

## 4. Custo por vídeo e viabilidade

| Cenário | Roteiro | Voz | Imagens | Total por vídeo | 30 vídeos/mês |
|---|---|---|---|---|---|
| **A. 100% grátis** | Claude Code (assinatura) | Kokoro | Motion graphics / Z-Image local | **US$ 0** | US$ 0 |
| **B. Baixo custo** (recomendado) | Sonnet 5.5 API | Azure Neural / OpenAI | FLUX schnell | **≈ US$ 0,25** | **≈ US$ 7,50** |
| **C. Premium** | Opus 5.5 | ElevenLabs Creator | FLUX dev / Gemini | **≈ US$ 1,50–2,00** | ≈ US$ 45–60 |

### Receita esperada (estimativa conservadora)

- O RPM (o que **você** recebe por mil views) de canais em português de educação/desenvolvimento pessoal costuma ficar em cerca de **US$ 0,50–3,00** em vídeos longos. As fontes divergem muito (CPM de US$ 1,50 a US$ 10 para "educação" no Brasil), então só o seu YouTube Analytics vai dizer o número real. Shorts pagam bem menos.
- No **Cenário B**, um vídeo de 5 min com 1.000 views já cobre o custo (US$ 0,25 contra cerca de US$ 0,50–3,00 de receita).
- **Receitas extras típicas do nicho de livros**, que muitas vezes rendem mais que o AdSense: links de afiliado (Amazon Associados), parcerias com editoras, venda de resumos em PDF/e-book próprios e membros do canal.

**Resposta direta:** sim, vale a pena, porque o custo por vídeo é marginal. O risco real não é financeiro. É ser enquadrado como **conteúdo repetitivo**, e é isso que a arquitetura do SDD previne.

---

## Fontes

**Políticas YouTube**
- [YouTube – Disclosing use of altered or synthetic content](https://support.google.com/youtube/answer/14328491)
- [YouTube Blog – Improving AI labels](https://blog.youtube/news-and-events/improving-ai-labels-viewers-creators/)
- [Tubefilter – Inauthentic content policy update (jul/2026)](https://www.tubefilter.com/2026/07/13/youtube-inauthentic-content-monetization-policy-update/)
- [TechCrunch – YouTube clarifies AI slop policies](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/)
- [Engadget – YouTube explains AI slop policy](https://engadget.com/2226445/youtube-explains-ai-slop-policy-why-some-creators-wont-get-paid/)
- [vidIQ – YouTube AI monetization 2026](https://vidiq.com/blog/post/youtube-ai-monetization/)
- [YouTube – Fair use](https://support.google.com/youtube/answer/9783148)
- [cut.pro – Lei brasileira e clipes (2026)](https://cut.pro/en/blog/can-i-post-clips-of-another-channel-2026)
- [YouTube Data API – Quota cost](https://developers.google.com/youtube/v3/determine_quota_cost)

**TTS**
- [Kokoro voz pf_dora (Hugging Face)](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/voices/pf_dora.pt)
- [Kokoro pt-PT fine-tune](https://huggingface.co/logus2k/kokoro_tts_eu_pt)
- [Tutorial Kokoro em Python (PT-BR)](https://thomazrb.github.io/posts/python-tts-kokoro)
- [OfflineTTS – pm_alex](https://offlinetts.com/voice/pm-alex/)
- [Codesota – Best open source TTS (out/2026)](https://www.codesota.com/speech/best-open-source)
- [FindSkill – Best open source TTS 2026](https://findskill.ai/blog/best-open-source-tts-2026/)
- [Microsoft Q&A – edge-tts uso comercial](https://learn.microsoft.com/en-us/answers/questions/2088770/are-opensource-edge-tts-free-for-commercial-use)
- [Microsoft Q&A – Unofficial Edge TTS API](https://learn.microsoft.com/en-us/answers/questions/2392491/unofficial-edge-tts-api)
- [edge-tts (GitHub)](https://github.com/rany2/edge-tts)
- [AssemblyAI – TTS API pricing](https://www.assemblyai.com/blog/tts-api-pricing)
- [DEV – TTS API pricing 2026](https://dev.to/leanvox/tts-api-pricing-in-2026-i-went-through-every-provider-so-you-dont-have-to-bem)
- [Awesome Agents – Voice TTS pricing](https://awesomeagents.ai/pricing/voice-tts-pricing/)
- [DEV – ElevenLabs pricing 2026](https://dev.to/techsifted/elevenlabs-pricing-2026-plans-credits-and-api-costs-explained-1549)
- [Fish Audio – Pricing docs](https://docs.fish.audio/developer-guide/models-pricing/pricing-and-rate-limits.md)
- [Activepieces – Fish Audio pricing 2026](https://www.activepieces.com/blog/fish-audio-pricing-plans-and-api-costs-2026)

**Imagens**
- [invideo – AI image model pricing (ago/2026)](https://invideo.io/blog/ai-image-model-pricing/)
- [Apatero – Fal vs Replicate vs Together](https://apatero.com/blog/ai-image-generator-api-costs-2026-fal-replicate-together)
- [DEV – FLUX pricing 2026](https://dev.to/techsifted/flux-ai-pricing-2026-api-costs-hosted-platform-rates-and-free-options-1ol1)
- [Z-Image paper (arXiv)](https://arxiv.org/abs/2511.22699)
- [Z-Image README](https://raw.githubusercontent.com/Tongyi-MAI/Z-Image/main/README.md)
- [Qwen-Image-2.0 review](https://alckasoc.github.io/reviews/qwen-image-2-0-launch-review-2026-05-13.html)

**Vídeo / frameworks**
- [Remotion – License & pricing](https://www.remotion.dev/docs/license/pricing)
- [Remotion – License FAQ](https://www.remotion.dev/docs/license/faq)
- [Remotion vs Motion Canvas](https://www.remotion.dev/docs/compare/motion-canvas)
- [PkgPulse – Remotion vs Motion Canvas vs Revideo](https://www.pkgpulse.com/guides/remotion-vs-motion-canvas-vs-revideo-programmatic-video-2026)
- [AutoAE – Revideo vs Remotion 2026](https://autoae.online/blog/revideo-vs-remotion-2026)
- [GitHub topic – faceless-video-generator](https://github.com/topics/faceless-video-generator)
- [Verdent – MoneyPrinterTurbo guide](https://www.verdent.ai/guides/moneyprinterturbo-github)
- [DEV – MoneyPrinterTurbo limits](https://dev.to/creeta/101k-stars-and-cant-do-long-form-moneyprinterturbos-limit-26jk)

**LLM / receita**
- [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits.md.txt)
- [Apidog – Gemini free tier 2026](https://apidog.com/blog/gemini-api-free-tier/)
- [Fluxnote – YouTube CPM Brazil](https://fluxnote.io/guides/youtube-cpm-brazil)
- [TubeAnalytics – Brazil benchmarks](https://tubeanalytics.net/benchmarks/brazil)
- [Air.io – RPM por nicho 2026](https://air.io/pt/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm)
