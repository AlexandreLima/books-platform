---
name: metadados-youtube
description: Gera título (3 opções), descrição com capítulos, tags, comentário fixado, enquete e aviso de afiliado/IA para o vídeo principal e os Shorts de um livro, gravando em out/metadata.json. Use para SEO/metadados de YouTube.
argument-hint: "<slug>"
---

# Metadados do YouTube

Delegue ao agente **especialista-seo-youtube** com os caminhos de `script.json`, `book.yaml` e, se existir, `out/chapters.txt`.

## Saída esperada: `projects/<slug>/out/metadata.json`
```json
{
  "main": {
    "titles": ["...", "...", "..."],
    "description": "texto completo",
    "tags": ["..."],
    "pinned_comment": "...",
    "community_poll": {"question": "...", "options": ["...", "..."]}
  },
  "shorts": [{"id": "short1", "title": "... #shorts", "description": "..."}]
}
```

## Regras da descrição (nesta ordem)
1. As 2 primeiras linhas trazem a promessa do vídeo + palavra-chave (título do livro e autor).
2. `📚 Livro: <link amzn.to>` + `(link de afiliado: posso ganhar comissão, sem custo extra para você)`. Omita se `affiliate_link` for nulo.
3. Capítulos: o primeiro em `00:00`, no mínimo 3 capítulos, cada um com ≥ 10 s (regra do YouTube).
4. Resumo em 3–5 linhas + a opinião do canal.
5. `🎙️ Narração gerada por IA.` e os créditos de música (YouTube Audio Library).
6. 3 hashtags no máximo.

Títulos: ≤ 60 caracteres, com curiosidade + benefício, sem clickbait enganoso. Tags: 10–15, mistura de cauda curta e longa em PT-BR.
