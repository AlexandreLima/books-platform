---
name: gerar-roteiro
description: Gera ou refaz o script.json (roteiro do vídeo principal + Shorts) a partir do book.yaml, pela API (padrão) ou no modo grátis, valida e passa pela revisão de conformidade. Use quando o usuário pedir para gerar/escrever/refazer o roteiro de um livro.
argument-hint: "<slug>"
---

# Gerar roteiro

## Modo API (`mode: low_cost`, padrão)
1. `cd pipeline && uv run lem script <slug>`: o Claude escreve o `script.json` (status draft) e o pipeline revalida sozinho.
2. `uv run lem compliance <slug>`: se houver `blocker`, rode de novo `lem script` (no `lem daily` as correções voltam ao modelo automaticamente).
3. Aprovação: `uv run lem approve <slug> --auto` (só aprova sem bloqueios) ou `uv run lem approve <slug>` (checklist humano).

## Modo grátis (`LEM_MODE=free`)
1. Rode `cd pipeline && uv run lem script <slug>`. Isso valida o book.yaml e grava `projects/<slug>/PROMPT_ROTEIRO.md` com as diretrizes completas e o JSON Schema.
2. Leia **inteiro** o `PROMPT_ROTEIRO.md` e o `book.yaml`. Delegue a escrita ao agente **roteirista**, passando os caminhos dos dois arquivos, ou escreva você mesmo seguindo as diretrizes à risca.
3. Grave o resultado em `projects/<slug>/script.json` com `"status": "draft"`.
4. Rode `uv run lem validate <slug>`. Se falhar, corrija **só** o que a mensagem apontar e valide de novo, até passar.
5. Peça ao agente **revisor-conformidade** uma revisão do roteiro e aplique as correções que ele marcar como obrigatórias.
6. Mostre ao usuário: ângulo, lista de cenas (tipo + 1 linha cada), palavras/duração, os Shorts e o `personal_take`.
7. Próximo passo: `uv run lem approve <slug> --auto` ou o checklist humano `uv run lem approve <slug>`. Nunca edite `status: approved` à mão.

## Checklist rápido do bom roteiro
- Hook com pergunta ou situação concreta, sem "Olá, pessoal"
- Cada ideia tem exemplo brasileiro/cotidiano e "como aplicar"
- O quiz tem 3 opções plausíveis
- Duração dinâmica: `target_minutes` (5 a 8) do book.yaml → 150 a 150×(N+1) palavras (ex.: 5 → 750–900, 8 → 1.200–1.350)
- `title_hook` (3–8 palavras) e `thumbnail_text` (≤ 4 palavras) escritos antes do roteiro; 1ª frase do hook ≤ 25 palavras; auditoria anti-slop
- 2 Shorts que funcionam sozinhos (gancho ≤ 15 palavras, cenas reaproveitadas, ≤ 59 s)
