---
name: revisar-conformidade
description: Revisa um script.json (e opcionalmente metadata.json) contra as políticas do YouTube (conteúdo inautêntico/repetitivo, divulgação de IA), direitos autorais (Lei 9.610/98) e precisão factual. Use antes de aprovar um roteiro ou antes de publicar.
argument-hint: "<slug>"
---

# Revisar conformidade

Delegue ao agente **revisor-conformidade** com o caminho `projects/<slug>/script.json` (e `out/metadata.json`, se existir). Peça um relatório em 3 níveis:

- **Bloqueante:** precisa corrigir antes de aprovar. Exemplos: citação longa, fato inventado, promessa de resultado em saúde ou finanças, ausência de opinião própria, Short que não se sustenta sozinho.
- **Recomendado:** melhora a qualidade e a retenção.
- **OK:** o que já está bom.

Depois apresente o relatório ao usuário e ofereça aplicar as correções bloqueantes. Ao editar, rode `uv run lem validate <slug>` de novo.

Referência das regras: `docs/01-pesquisa-de-mercado.md` §0 e `docs/02-SDD.md` §8.
