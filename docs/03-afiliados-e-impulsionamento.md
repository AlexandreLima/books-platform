# Afiliação Amazon e impulsionamento pago no YouTube

> Pesquisa de 28/11/2026. Os números vêm em boa parte de blogs de terceiros e divergem entre si. Confira no portal oficial (associados.amazon.com.br) e no simulador do Google Ads.

## 1. Amazon Associados (Brasil)

### Como entrar
1. Acesse **associados.amazon.com.br** e entre com sua conta Amazon.
2. Cadastre o canal do YouTube como "site/app" (URL do canal). Cadastre também todos os outros locais onde vai usar links (Instagram, blog, Telegram).
3. Preencha os dados fiscais (CPF ou CNPJ) e a conta bancária brasileira.
4. Aceite o Contrato Operacional.
5. Gere links pela **SiteStripe** (barra que aparece no topo da Amazon quando você está logado) usando o encurtador oficial **amzn.to**. Encurtadores de terceiros (bit.ly etc.) podem invalidar a comissão.

Custo: **gratuito**, sem mensalidade.

### Regras práticas
- **Aprovação:** blogs citam a exigência de **3 vendas qualificadas em 180 dias** para manter a conta (não confirmado em fonte oficial; confira no contrato).
- **Divulgação obrigatória:** escreva junto do link algo como *"Link de afiliado: posso ganhar comissão, sem custo extra para você"*.
- **Comissão em livros:** cerca de **10%** (físico e Kindle, segundo blogs). A tabela oficial fica no painel.
- **Cookie de 24 h:** você ganha sobre o carrinho inteiro que a pessoa comprar em até 24 h após o clique, não só sobre o livro.
- **Pagamento:** a partir de cerca de **R$ 30** acumulados, por transferência bancária.
- **Bônus fixos:** também há valores fixos por assinaturas indicadas (Kindle Unlimited, Prime, Audible), que costumam valer mais que a venda de um livro.
- A tag "comprável" da Amazon dentro do YouTube Shopping existe **só nos EUA**. No Brasil, o link vai na descrição ou no comentário fixado.

### Quanto rende (exemplo ilustrativo, não é dado medido)
| Premissa | Valor |
|---|---|
| Views | 1.000 |
| Cliques no link (1–3%) | 10–30 |
| Compras (5–10% dos cliques) | 1–3 |
| Livro médio R$ 50 × 10% | R$ 5 por venda |
| **Receita** | **≈ R$ 5–15 por mil views** |

Isso fica na mesma ordem do AdSense e **funciona antes da monetização do YouTube**.

### Como encaixar no projeto
- **Card do livro no GitHub Project:** cole no corpo o link do livro na Amazon (e, se quiser, o print da capa).
  O `lem daily` lê o link: se for amzn.to ou tiver `tag=`, vira `affiliate_link` (com aviso de comissão,
  inclusive nos Shorts, e "inclui promoção paga" no upload); link comum vira `buy_link`
  (`amazon.com.br/dp/<ASIN>`, sem aviso). As cores da capa vêm da imagem do produto pelo ASIN e viram
  `cover_palette` (o print colado no card não baixa com token de API).
- `book.yaml` → `affiliate_link` (amzn.to), `buy_link` e `cover_palette`; o que já estiver lá vale mais que o card
- A descrição gerada traz o link nas 2 primeiras linhas + aviso de afiliado (só quando é link de afiliado)
- O comentário fixado traz a pergunta do vídeo + link
- O CTA falado diz "o link do livro está na descrição", sem empurrar a venda

## 2. Impulsionar ("bombar") vídeos

### Opções
| Opção | Como funciona | Custo |
|---|---|---|
| **YouTube Studio → Promover** | Escolha o vídeo, o objetivo (views ou inscritos), o público, o orçamento total e a data de fim. Nunca cobra acima do orçamento. | O Google diz que funciona a partir de **US$ 5**, mas **recomenda US$ 100+** |
| **Google Ads (campanha de vídeo)** | Mais controle: segmentação por interesse ("leitura", "desenvolvimento pessoal"), palavras-chave e canais. Formatos in-stream e in-feed. | **CPV ≈ R$ 0,03 a R$ 0,30** por visualização no Brasil (faixa de blogs de agências) |

Na prática: **R$ 100 ≈ 330 a 3.300 visualizações**, dependendo da segmentação e da qualidade do vídeo.

### O que você precisa saber
1. **Views e horas pagas NÃO contam para a monetização** (1.000 inscritos + 4.000 h). O Google diz isso na documentação do Promote. Só contam as views orgânicas "subsequentes" (quem gostou e foi assistir a outros vídeos).
2. **Nunca compre views/inscritos de sites terceiros.** Isso viola a política de engajamento falso do YouTube e pode derrubar o canal.
3. Anúncio só amplifica: se a retenção for ruim, você paga para mostrar um vídeo que o algoritmo não vai recomendar.

### Estratégia recomendada
| Fase | O que fazer | Orçamento |
|---|---|---|
| **0–10 vídeos** | Não pague. Publique Shorts derivados (divulgação gratuita), otimize thumbnail/título e meça a retenção. | R$ 0 |
| **Teste** | Escolha **o** vídeo com melhor retenção (> 40%) e CTR. Rode Promote com objetivo "inscritos" ou Google Ads com público de leitura. | **R$ 10–20/dia por 5–7 dias** (≈ R$ 100) |
| **Avaliar** | Meça o custo por inscrito e as views subsequentes. Se o inscrito custar menos de ≈ R$ 1–2 e as views subsequentes aparecerem, escale aos poucos. Senão, melhore o vídeo antes. | — |
| **Escala** | Impulsione só os vídeos "perenes" (livros clássicos que vendem sempre), que também geram comissão de afiliado contínua. | 10–20% da receita do canal |

Alternativas gratuitas que costumam render mais que anúncio no início: Shorts, colaboração com outros canais de livros, comunidades de leitores (grupos, Reddit, Skoob) e aba Comunidade com enquetes.

## Fontes
- [Divulga Ninja – Como se afiliar na Amazon 2026](https://www.divulganinja.com.br/blog/como-se-afiliar-na-amazon-passo-a-passo-2026)
- [Divulga Ninja – Quanto ganha um afiliado Amazon 2026](https://www.divulganinja.com.br/blog/quanto-ganha-um-afiliado-amazon-no-brasil-2026/)
- [Divulga Ninja – Regras e transparência](https://www.divulganinja.com.br/blog/programa-associados-amazon-regras-aprovacao-canais-divulgar-transparencia)
- [Plusdin – Como ser afiliado da Amazon 2026](https://plusdin.com.br/como-ser-afiliado-da-amazon/)
- [E-commerce na Prática – Como ser afiliado Amazon](https://ecommercenapratica.com/blog/como-ser-afiliado-amazon/)
- [Cupom Online – Afiliado Amazon vale a pena?](https://www.cupomonline.com.br/afiliado-amazon-vale-a-pena/)
- [QUASA – YouTube integra Amazon (só EUA)](https://quasa.io/pt/media/youtube-integra-amazon-comissao-chega-sem-link-na-descricao)
- [YouTube – Tag Amazon products with YouTube Shopping](https://support.google.com/youtube/answer/17105501)
- [YouTube – Get started with YouTube Promote](https://support.google.com/youtube/answer/12199105)
- [Google – YouTube Promote creator playbook](https://services.google.com/fh/files/misc/youtube_promote_creator_playbook_us.pdf)
- [Chartlex – YouTube Promote review 2026](https://www.chartlex.com/blog/marketing/youtube-promote-review-2026)
- [V4 Company – YouTube Ads](https://v4company.com/marketing-digital/youtube-ads)
- [Divulga Ninja – Google Ads vs YouTube Ads 2026](https://www.divulganinja.com.br/blog/google-ads-vs-youtube-ads-comparativo-completo-2026)
- [Google Ads – Formatos de anúncio em vídeo](https://support.google.com/google-ads/answer/2375464?hl=pt-BR)
- [Dynamoi – Do YouTube ads count toward monetization? (No)](https://dynamoi.com/learn/youtube-music-promotion/do-youtube-ads-count-toward-watch-time-and-monetization)
