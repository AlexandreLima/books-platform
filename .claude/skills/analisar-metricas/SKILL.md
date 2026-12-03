---
name: analisar-metricas
description: Analisa métricas do YouTube Analytics coladas ou exportadas pelo usuário (CTR, retenção, views, RPM, comentários) de um ou mais vídeos e propõe ajustes concretos nas diretrizes de roteiro, nos Shorts e nas thumbnails. Use quando o usuário trouxer números do canal.
argument-hint: "<slug ou 'canal'>"
---

# Analisar métricas

1. Leia primeiro o relatório mais recente em `reports/analytics/` e os `projects/<slug>/analytics.json` gravados pelo `lem analytics` (toda segunda, workflow `analytics.yml`). Só peça ao usuário o que faltar ("assistiu vs. passou" dos Shorts, RPM e cliques de afiliado vêm só do Studio). Dados: CTR de impressões, duração média de visualização, % de retenção aos 30 s e no quiz, gráfico de retenção (pontos de queda em mm:ss), views de Shorts → inscritos, RPM e cliques no link de afiliado.
2. Dados colados pelo usuário vão em `projects/<slug>/analytics.json`, com a data (sem apagar o que o `lem analytics` gravou).
3. Delegue ao agente **analista-canal**, passando os caminhos de analytics, script e timeline.
4. Entregue até 5 recomendações priorizadas, cada uma com: o problema (com número), a hipótese, a mudança concreta (arquivo + trecho, ex.: `pipeline/lem/prompts/roteiro.md.j2`) e como medir.
5. Só edite prompts ou temas com o OK do usuário. Mudança nas diretrizes afeta todos os próximos vídeos do `lem daily`; mudanças de política vão em `pipeline/lem/prompts/conformidade.md.j2`.

Referências de saúde (aproximadas): CTR 4–10%, retenção aos 30 s > 70%, retenção aos 30 s abaixo de 60% = gancho falhou; duração média assistida > 40% (meta de 60%+ na faixa ágil de 5–7 min).
