---
name: novo-livro
description: Inicia um novo vídeo de resumo de livro. Cria projects/<slug>/book.yaml com `lem new` e entrevista o usuário para preencher notas, destaques, opinião pessoal e link de afiliado. Use quando o usuário disser "novo livro", "quero fazer o vídeo do livro X" ou similar.
argument-hint: "<título do livro> [autor]"
---

# Novo livro

Objetivo: sair daqui com um `book.yaml` rico em **entrada humana**. É ela que diferencia o canal de "conteúdo repetitivo" (política do YouTube) e alimenta o roteiro.

## Passos
1. Se faltar título ou autor, pergunte. Rode:
   `cd pipeline && uv run lem new "<título>" --author "<autor>" [--year AAAA] [--category "<categoria>"]`
2. Abra `projects/<slug>/book.yaml` e **entreviste o usuário** (uma pergunta por vez, em português):
   - Quais 3 a 5 ideias do livro mais te marcaram? Tem algum exemplo da sua vida?
   - O que você discorda ou acha exagerado no livro?
   - Para quem você recomendaria e para quem não?
   - Quer incluir link de afiliado (amzn.to)? Ainda não tem? Siga sem ele (veja docs/04-guia-passo-a-passo.md, fase 6).
   - O livro está em domínio público?
3. Grave as respostas em `notes` (lista com marcadores) e `personal_take` (2 a 4 frases, no tom do usuário). **Não invente opinião:** se o usuário não souber, deixe claro no arquivo que falta preencher.
4. Mostre o book.yaml final e indique o próximo passo: `/gerar-roteiro <slug>` (modo grátis) ou `uv run lem script <slug>` (modo API).

## Regras
- Não copie trechos do livro para as notas: resuma com as palavras do usuário.
- Se o usuário só tiver lido um resumo, registre isso nas notas. O roteiro deve ter cautela com detalhes.
