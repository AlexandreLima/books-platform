---
name: metadados-youtube
description: Gera título (3 opções), descrição com capítulos, tags, comentário fixado, enquete e aviso de afiliado/IA para o vídeo principal e os Shorts de um livro, gravando em out/metadata.json. Use para SEO/metadados de YouTube.
argument-hint: "<slug>"
---

# Metadados do YouTube

O pipeline divide o trabalho em duas partes:
- **Criativa** (`out/metadata.draft.json`, schema `MetadataDraft` em `pipeline/lem/models.py`): títulos, abertura, resumo, tags, hashtags, comentário fixado, enquete e textos dos Shorts.
- **Determinística** (`lem metadata`): monta a descrição final na ordem certa, com link de afiliado + declaração do Amazon Associados, capítulos validados (00:00, ≥ 3, ≥ 10 s cada), "🎙️ Narração gerada por IA.", o aviso "⚠️ Conteúdo educativo: não é recomendação de investimento…" quando a categoria do livro é de finanças, e o crédito da música (`assets/music/CREDITS.yaml`).

## Passos
1. `cd pipeline && uv run lem metadata <slug>`.
   - Com `llm.provider: claude`, o Haiku gera o rascunho e o `out/metadata.json` sai pronto. Fim.
   - No modo grátis, o comando grava `projects/<slug>/PROMPT_METADADOS.md` e pede o rascunho.
2. Modo grátis: delegue ao agente **especialista-seo-youtube** com `PROMPT_METADADOS.md`. Ele grava `projects/<slug>/out/metadata.draft.json` seguindo o schema e as regras do prompt.
3. Rode de novo `uv run lem metadata <slug>`: valida o rascunho e grava `out/metadata.json`.
4. Fora do pipeline diário, mostre os 3 títulos e peça para o usuário escolher (`main.selected_title`, índice 0–2); no `lem daily` vai o primeiro.
5. Rode `uv run lem compliance <slug> --phase final` antes de publicar.

## Saída: `projects/<slug>/out/metadata.json`
```json
{
  "main": {
    "titles": ["...", "...", "..."],
    "selected_title": 0,
    "description": "texto completo",
    "tags": ["..."],
    "pinned_comment": "...",
    "community_poll": {"question": "...", "options": ["...", "..."]}
  },
  "shorts": [{"id": "short1", "title": "... #shorts", "description": "...", "tags": ["..."]}]
}
```

Títulos: ≤ 70 caracteres, **sempre começando pelo nome exato do livro** (ex.: "A Arte da Guerra: como vencer sem lutar | Resumo"), depois um gancho curto; sem clickbait enganoso. Shorts: "<Livro>: <gancho> #shorts". O `lem metadata` prefixa o nome do livro se faltar. Tags: 10–15, cauda curta e longa em PT-BR. Hashtags: no máximo 3.
