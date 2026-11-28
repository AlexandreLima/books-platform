---
name: publicar-youtube
description: Prepara e faz o upload (sempre PRIVADO) do vídeo principal e dos Shorts para o YouTube via API, com thumbnail, legenda e marcação de conteúdo sintético, e lista o que o usuário precisa fazer no YouTube Studio. Use quando o usuário pedir para subir/publicar/agendar.
argument-hint: "<slug>"
---

# Publicar no YouTube

## Checklist antes do upload
- [ ] `out/video.mp4`, `out/short-*.mp4`, `out/thumb-*.png` e `out/metadata.json` existem
- [ ] `/revisar-conformidade <slug>` sem itens bloqueantes (inclusive nos metadados)
- [ ] `.env` com `YT_CLIENT_SECRET_FILE` (veja docs/04-guia-passo-a-passo.md, fase 4)
- [ ] O usuário escolheu o título (das 3 opções) e a thumbnail

## Upload
`cd pipeline && uv run lem publish <slug>`: envia como **private**, com legenda .srt e conteúdo sintético marcado. **Nunca** mude para `public` por código.

> Projetos de API não verificados pelo Google têm os uploads travados como privados até passar pela auditoria de conformidade. Enquanto isso, o caminho é: upload via API (privado) → revisar → publicar/agendar manualmente no Studio. Se continuar travado, faça o upload direto pelo Studio.

## Passos manuais no YouTube Studio (diga ao usuário)
1. Conferir a prévia e a legenda.
2. Em "Conteúdo alterado ou sintético", confirmar **Sim** se a voz de IA for realista.
3. Adicionar a tela final (vídeo recomendado + inscrever-se) e os cards no quiz.
4. Agendar: vídeo longo primeiro e Shorts nos dias seguintes, com "vídeo relacionado" apontando para o longo.
5. Fixar o comentário de `metadata.json` e publicar a enquete na aba Comunidade.
