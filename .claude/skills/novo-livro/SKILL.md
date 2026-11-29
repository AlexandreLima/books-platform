---
name: novo-livro
description: Inicia um novo vídeo de resumo de livro a partir só do nome. Roda `lem new`, pesquisa na web autor, ano, categoria, ideias-chave e críticas, e grava o book.yaml como rascunho de IA (ou entrevista o usuário, se ele quiser dar a própria opinião). Use quando o usuário disser "novo livro", "quero fazer o vídeo do livro X" ou só mandar o nome de um livro.
argument-hint: "<nome do livro> | <slug>"
---

# Novo livro

> No pipeline diário, livros novos entram pelo backlog: `cd pipeline && uv run lem backlog add "<nome>"` (o `lem daily` pesquisa sozinho). Com `mode: low_cost`, `uv run lem new "<nome>"` já pesquisa pela API (Claude + busca na web) e grava o book.yaml; os passos abaixo são do modo grátis (`LEM_MODE=free`).

O usuário pode dar **só o nome do livro**. O sistema descobre o resto. A diferença em relação ao canal "genérico" (política de conteúdo inautêntico do YouTube) vem de: pesquisa com fontes reais, uma **análise crítica do canal** e a revisão humana na aprovação.

## Passos
1. Se ainda não existe `projects/<slug>/book.yaml`, rode:
   `cd pipeline && uv run lem new "<nome do livro>"`
   (isso grava `projects/<slug>/PROMPT_PESQUISA.md`). Se o book.yaml já existe, rode `uv run lem research <slug>`.
2. Leia **inteiro** o `PROMPT_PESQUISA.md` e siga-o:
   - Pesquise com WebSearch (e WebFetch quando precisar). No mínimo 2 fontes confiáveis.
   - Confirme título pt-BR, autor, ano original, categoria e domínio público.
   - Escreva 5 a 8 ideias-chave **parafraseadas** e a análise do canal (2 a 4 frases, com pelo menos uma crítica real).
3. Grave no `book.yaml` (mantenha `slug` e `affiliate_link`):
   - `title`, `author`, `year`, `category`, `public_domain`
   - `notes`: as ideias-chave, uma por linha com "- "
   - `personal_take`: a análise do canal
   - `sources`: as URLs consultadas · `uncertainties`: o que não foi confirmado
   - `target_minutes`: faixa de duração de 5 a 8 (o vídeo terá de N a N+1 min; critérios no prompt) · `angle_hint`: ângulo e tipo de abertura
   - `content_origin: ai_draft`
4. Mostre ao usuário um resumo curto (autor, ano, ideias, análise, incertezas) e siga direto para `/gerar-roteiro <slug>`, a não ser que ele peça para parar e revisar antes.
5. Aprovação: `uv run lem approve <slug> --auto` (revisão automática de conformidade) ou o checklist humano `uv run lem approve <slug>`.

## Se o usuário quiser dar a opinião dele
Se ele disser que leu o livro ou quiser opinar: rode `lem new "<nome>" --entrevista`, faça a pesquisa dos metadados mesmo assim e entreviste-o (uma pergunta por vez): ideias que marcaram, do que discorda, para quem recomenda. Grave as respostas com as palavras dele e use `content_origin: human`. Opinião humana real é sempre melhor para o canal: ofereça isso uma vez, sem insistir.

## Regras
- **Nunca invente experiência pessoal** ("quando li", "mudou minha vida", "eu apliquei"). Em `ai_draft`, a opinião é do canal, baseada em pesquisa.
- Nada de memória sem fonte: se não achar fontes sobre o livro, pare e diga ao usuário.
- Não copie trechos do livro nem de resenhas. Paráfrase sempre; frases longas e literárias são sinal de cópia.
- Não preencha `affiliate_link` sem o usuário fornecer o link.
