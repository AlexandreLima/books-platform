---
name: criar-shorts
description: Planeja, ajusta e renderiza os Shorts verticais (9:16, ≤ 59 s) derivados de um livro. Escolhe os melhores momentos, escreve ganchos e gera os arquivos. Use quando o usuário pedir Shorts, cortes ou vídeos verticais.
argument-hint: "<slug> [quantidade]"
---

# Criar Shorts

Os Shorts são o funil de descoberta do canal. Cada Short precisa funcionar **sozinho**, sem depender do vídeo longo.

## Passos
1. Leia `projects/<slug>/script.json` (campo `shorts` + cenas com `short_candidate: true`).
2. Delegue ao agente **editor-shorts**: ele avalia os candidatos e propõe até 3 Shorts com:
   - `hook_narration` (≤ 15 palavras, prende nos 2 primeiros segundos)
   - `scene_ids` (1–3 cenas; o quiz costuma ser o melhor Short)
   - `cover_text` (2–4 palavras de impacto: capa no 1º quadro e thumbnail do Short no feed)
   - `title` (≤ 100 caracteres, termina com `#shorts`)
   - Estimativa de duração: (palavras do gancho + cenas + CTA) / 150 × 60 ≤ 55 s
3. Mostre a proposta. Com o OK do usuário, atualize `shorts` no script.json e rode `uv run lem validate <slug>`.
   - Se o roteiro já estava aprovado, mudar os Shorts exige nova aprovação (`lem approve`).
4. Renderize: `uv run lem shorts <slug>` (após tts/align). Saída em `out/short-<id>.mp4` + a capa `out/short-<id>-cover.jpg` (vai como thumbnail do Short no upload).
5. Controle de qualidade: stills em 1 s, no meio e 2 s antes do fim. Verifique que nada importante fica nos 15% inferiores (área da interface do YouTube) e que a legenda não cobre o texto principal.

## Boas práticas
- O gancho é uma pergunta ou afirmação contraintuitiva, nunca "Neste vídeo...".
- O CTA final aponta para o vídeo completo ("Resumo completo no canal").
- Publique os Shorts 1–3 dias depois do vídeo longo, um por dia, e vincule o vídeo relacionado no YouTube Studio.
