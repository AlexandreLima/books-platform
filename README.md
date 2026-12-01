# LivroEmMinutos

Gerador de **vídeos interativos de resumo de livros** (5–9 min, PT-BR) e **Shorts verticais** para YouTube, construído para ser desenvolvido e operado com o **Claude Code**.

- Roteiro estruturado com quiz, autoavaliação e desafio
- Narração por TTS plugável: Kokoro (grátis), Azure/OpenAI (barato) ou ElevenLabs (premium)
- Animação em motion graphics com Remotion: vídeo 16:9, Shorts 9:16 e thumbnails
- Revisão humana obrigatória e regras editoriais validadas em código, para evitar a política de "conteúdo repetitivo" do YouTube

## Arquitetura
![Arquitetura do vídeo diário: GitHub Project → GitHub Actions → lem daily → Remotion → YouTube agendado → @falandosobrelivros](docs/arquitetura.svg)

Todo dia às 05:00 (Brasília) o GitHub Actions gera dois vídeos, um depois do outro (o 2º só se o 1º der certo). Cada um pega o próximo livro do backlog no GitHub Project e roda `lem daily`: pesquisa e roteiro com Claude, revisão de conformidade (refaz o roteiro até 2 vezes antes de bloquear), narração no Azure Speech, legendas com faster-whisper e timeline. O Remotion renderiza o vídeo principal, os Shorts e as thumbnails; depois vêm os metadados, a revisão final e o upload **privado com publicação agendada** para as 07:00 do mesmo dia, o que deixa uma janela de veto no YouTube Studio. Detalhes em [`docs/05-automacao-diaria.md`](docs/05-automacao-diaria.md).

Para editar o desenho, abra [excalidraw.com](https://excalidraw.com) e use **Abrir** com [`docs/arquitetura.excalidraw`](docs/arquitetura.excalidraw) (o próprio `arquitetura.svg` também carrega a cena). Depois exporte de novo como SVG com "Incorporar cena" ligado.

## Começo rápido
```bash
cd pipeline && uv sync && uv run pytest && uv run lem validate a-arte-da-guerra
cd ../renderer && npm install && npm run studio
```
Depois, no Claude Code: `/implementar-milestone` para continuar o desenvolvimento e `/novo-livro "Nome do livro"` para começar um vídeo: basta o nome, o resto é pesquisado.

## Documentação
| Arquivo | Conteúdo |
|---|---|
| [`docs/04-guia-passo-a-passo.md`](docs/04-guia-passo-a-passo.md) | **Comece aqui:** contas, serviços pagos, API do YouTube, afiliação Amazon, monetização |
| [`docs/05-automacao-diaria.md`](docs/05-automacao-diaria.md) | Vídeo diário automático: backlog, Actions, conformidade, agendamento |
| [`docs/06-instagram.md`](docs/06-instagram.md) | Instagram automático: Reels dos Shorts, carrossel, Story e configuração do app da Meta |
| [`docs/02-SDD.md`](docs/02-SDD.md) | Especificação técnica: requisitos, arquitetura, schema, milestones |
| [`docs/01-pesquisa-de-mercado.md`](docs/01-pesquisa-de-mercado.md) | Ferramentas grátis e baratas, custos, regras do YouTube |
| [`docs/03-afiliados-e-impulsionamento.md`](docs/03-afiliados-e-impulsionamento.md) | Amazon Associados e custo de impulsionar vídeos |
| [`prompts/00-prompts-de-construcao.md`](prompts/00-prompts-de-construcao.md) | Prompts por milestone (usados pela skill `/implementar-milestone`) |
| [`CLAUDE.md`](CLAUDE.md) | Regras permanentes para o Claude Code |

## Status
| Milestone | Estado |
|---|---|
| M0 Setup (monorepo, CLI, CI, renderer base) | ✅ pronto |
| M1 Roteiro (schema + validação + modo manual + aprovação) | ✅ modo manual pronto · ⏳ provider Claude API |
| M2 Áudio (TTS + Whisper) | 🟡 `lem tts` pronto com Kokoro (grátis), OpenAI e Azure · ⏳ ElevenLabs e alinhamento Whisper |
| M3 Render do vídeo principal | 🟡 composições prontas; falta gerar o timeline a partir do pipeline |
| M4 Interatividade (quiz, checklist, capítulos) | 🟡 componentes prontos; faltam capítulos e SFX |
| M5 Variação visual (temas, variantes) | 🟡 3 temas; faltam fontes e variantes |
| M6 Shorts, thumbnails e metadados | ✅ `lem shorts`, `lem thumbnails` e `lem metadata` (manual ou Claude Haiku) |
| M7 Publicação via API | ✅ `lem publish` (sempre privado, com `--dry-run`) |
| M8 Imagens geradas por IA (opcional) | ⏳ |
