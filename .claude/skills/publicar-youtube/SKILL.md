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
1. `cd pipeline && uv sync --extra youtube` (uma vez).
2. Confira o plano sem rede: `uv run lem publish <slug> --thumb <1-3> [--shorts] --dry-run`. Ele gera `out/captions.srt` e mostra título, vídeo, thumbnail e legenda de cada item.
3. **Só com o OK explícito do usuário**, rode sem `--dry-run`. Na primeira vez abre o navegador para o OAuth e grava o token em `YT_TOKEN_FILE`.
   - Envia como **private** (fixo no código), com `containsSyntheticMedia` conforme `youtube.synthetic_media`, thumbnail escolhida, legenda .srt e o título de `main.selected_title`.
   - Upload resumable com retry. A cota do dia fica em `.secrets/youtube-quota.json` (100 uploads + 10.000 unidades; thumbnail = 50, legenda = 400) e o comando para antes de estourar.
   - O que subiu vai para `out/published.json` (com os links); rodar de novo não reenvia.
**Nunca** mude para `public` por código.

> Projetos de API não verificados pelo Google têm os uploads travados como privados até passar pela auditoria de conformidade. Enquanto isso, o caminho é: upload via API (privado) → revisar → publicar/agendar manualmente no Studio. Se continuar travado, faça o upload direto pelo Studio.

## Passos manuais no YouTube Studio (diga ao usuário)
1. Conferir a prévia e a legenda.
2. Em "Conteúdo alterado ou sintético", confirmar **Sim** se a voz de IA for realista.
3. Adicionar a tela final (vídeo recomendado + inscrever-se) e os cards no quiz.
4. Agendar: vídeo longo primeiro e Shorts nos dias seguintes, com "vídeo relacionado" apontando para o longo.
5. Fixar o comentário de `metadata.json` e publicar a enquete na aba Comunidade.
