---
name: revisar-conformidade
description: Roda e explica a revisão de conformidade de um livro (políticas do YouTube/YPP, mídia sintética, Amazon Associados, CONAR, direitos autorais, precisão) e propõe correções. Use quando um vídeo for bloqueado, antes de aprovar ou antes de publicar.
argument-hint: "<slug>"
---

# Revisar conformidade

1. Rode a revisão automática: `cd pipeline && uv run lem compliance <slug>` (roteiro) e, com o vídeo pronto, `uv run lem compliance <slug> --phase final`. No modo grátis só as checagens determinísticas rodam.
2. Delegue ao agente **revisor-conformidade** com o caminho `projects/<slug>/script.json` (e `out/metadata.json`, se existir). Peça um relatório em 3 níveis:

- **Bloqueante:** precisa corrigir antes de aprovar. Exemplos: citação longa, fato inventado, promessa de resultado em saúde ou finanças, ausência de opinião própria, Short que não se sustenta sozinho.
- **Recomendado:** melhora a qualidade e a retenção.
- **OK:** o que já está bom.

Depois apresente o relatório ao usuário e ofereça aplicar as correções bloqueantes. Ao editar, rode `uv run lem validate <slug>` e `uv run lem compliance <slug>` de novo; sem bloqueios, `uv run lem approve <slug> --auto` aprova.

Referência das regras: `docs/01-pesquisa-de-mercado.md` §0 e `docs/02-SDD.md` §8.
