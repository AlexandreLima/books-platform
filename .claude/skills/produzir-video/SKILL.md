---
name: produzir-video
description: Roda o pipeline de produção de um livro já aprovado (TTS, alinhamento, visuais, timeline, render do vídeo principal, Shorts, thumbnails, metadados e revisão final) e diagnostica falhas. Use quando o usuário pedir para "produzir", "renderizar" ou "gerar o vídeo" de um slug. Para o vídeo do dia de ponta a ponta, use /video-diario.
argument-hint: "<slug>"
---

# Produzir vídeo

## Pré-condições
- `uv run lem validate <slug>` mostra `status=approved`. Se não estiver, rode `uv run lem approve <slug> --auto` (aprova só se a conformidade passar) ou peça o checklist humano `uv run lem approve <slug>`.
- `uv run lem info` mostra o preset esperado (free / low_cost / premium) e o `.env` tem as chaves que o preset usa.

## Execução
Rode etapa por etapa (todas a partir de `pipeline/`), conferindo os artefatos:

| Etapa | Comando | Confira |
|---|---|---|
| Narração | `uv run lem tts <slug>` | `projects/<slug>/audio/*.wav`; ouça 1 trecho |
| Legendas | `uv run lem align <slug>` | `words/*.json` com timestamps |
| Visuais | `uv run lem visuals <slug>` | ícones/imagens por cena |
| Timeline | `uv run lem timeline <slug>` | `timeline.json` válido |
| Vídeo | `uv run lem render <slug>` | `out/video.mp4` |
| Shorts | `uv run lem shorts <slug>` | `out/short-*.mp4` (≤ 59 s, 1080x1920) |
| Thumbs | `uv run lem thumbnails <slug>` | `out/thumb-1..3.png` |
| Metadados | `uv run lem metadata <slug>` | `out/metadata.json` (ou use `/metadados-youtube`) |
| Revisão final | `uv run lem compliance <slug> --phase final` | sem `blocker` (divulgações, duração, títulos) |

Ou tudo de uma vez: `uv run lem run <slug>`.

Se uma etapa disser "ainda não implementada", ela pertence a um milestone futuro: ofereça rodar `/implementar-milestone`.

## Controle de qualidade (obrigatório antes de entregar)
Gere stills a cada ~10 s (`cd renderer && npx remotion still src/index.ts MainVideo out/f.png --frame=N --props=...`), olhe as imagens e verifique: texto legível, legenda sincronizada, nada cortado, troca visual a cada 3–6 s. Relate o custo total do `cost.json`.
