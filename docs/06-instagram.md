# Instagram automático

O vídeo diário também vira posts no Instagram, sem trabalho manual, pela Instagram Graph API.
**Regra:** o Instagram nunca impede o upload do YouTube. Ele roda depois do upload, em etapas
isoladas, e uma falha só aparece como aviso na execução do Actions.

## O que sai sozinho

| Post | Quando | Conteúdo |
|---|---|---|
| Story | dia em que o vídeo fica público, 07:30 | thumbnail do vídeo + "Vídeo novo no canal!" + "Link na bio" |
| Reel 1 | mesmo dia, 07:30 (logo depois do Story) | 1º Short, com legenda e hashtags |
| Carrossel | +1 dia, 07:30 | capa + 3 a 5 lições + slide "Salve para lembrar", nas cores da capa (4:5) |
| Reel 2 | +2 dias, 07:30 | 2º Short |

Os horários contam a partir do `publishAt` do YouTube (07:00 em Brasília) mais `instagram.delay_minutes`.
Tudo isso é configurável no bloco `instagram:` do `config.yaml`.

**Continua manual:** enquetes e caixinhas de pergunta nos Stories, a figurinha de link e o link na bio.
A API não oferece nenhum desses. A legenda dos posts diz "link na bio", então troque o link da bio
pelo do vídeo novo (ou use uma página de links que já aponte para o canal).

## Como funciona

1. **`lem instagram prepare`**, no fim do workflow *Vídeo diário*, depois do upload do YouTube
   (`continue-on-error`, até 10 min):
   - legendas e hashtags: o `lem metadata` já pede ao Claude o bloco `instagram` (título e lições do
     carrossel, legenda dos Reels e do carrossel, texto do Story, hashtags). Se faltar, tudo é derivado
     do roteiro e dos metadados do YouTube;
   - o pipeline acrescenta o link do livro, o @ do canal, o aviso "Narração gerada por IA" nos Reels e,
     com link **amzn.to/tag= (afiliado)**, `#publi` + "Como Associado da Amazon, ganho com compras
     qualificadas". Link comum da Amazon não leva aviso;
   - renderiza os slides (composição `Carousel`) e o Story (composição `Story`) no Remotion e converte
     para JPEG, o único formato de imagem que a API aceita;
   - sobe as imagens e os Shorts para uma release pré-lançamento **`ig-<slug>`** deste repositório.
     A API só busca imagens por URL pública, e o repositório é público;
   - grava o plano em `projects/<slug>/out/instagram.json` (versionado pelo workflow).
2. **`lem instagram publish`**, no workflow *Instagram* (todo dia às 07:40 de Brasília, com repescagem às 08:40, ou à mão em
   *Actions → Instagram → Run workflow*): publica o que venceu. Cada post tem até 3 tentativas, uma por
   execução. Quando todos saem, a release `ig-<slug>` é apagada.
   - Reels sobem pelo upload resumable (os bytes do vídeo), sem depender de a Meta baixar por URL.
3. **`lem instagram check`** confere a validade do token e avisa quando faltam 10 dias ou menos.

`lem instagram status` mostra o que está planejado, publicado ou com falha.

## Configuração (uma vez)

1. **Conta profissional:** no app do Instagram, mude a conta para *Criador de conteúdo* ou *Empresa* e
   ligue-a a uma Página do Facebook (Configurações → Central de contas).
2. **App da Meta** (o seu app pessoal pode ficar em **modo de desenvolvimento**, porque só publica na sua
   própria conta, que tem função de administrador no app):
   - em developers.facebook.com → Meus apps, adicione o produto *Instagram* (API com login do Facebook);
   - permissões: `instagram_basic`, `instagram_content_publish`, `pages_show_list`,
     `pages_read_engagement` e `business_management`.
3. **Token:** no Graph API Explorer, escolha o app, marque as permissões acima e gere um *User Token*.
   Troque-o por um de ~60 dias no seu Mac (com `META_APP_ID` e `META_APP_SECRET` no `.env`):
   ```bash
   cd pipeline && uv run lem instagram token "<token curto>"
   ```
4. **IG_USER_ID:** no Explorer, consulte `me/accounts?fields=instagram_business_account{id,username}`.
   O `id` dentro de `instagram_business_account` é o IG_USER_ID.
5. **Secrets do repositório** (Settings → Secrets and variables → Actions): `IG_ACCESS_TOKEN`,
   `IG_USER_ID`, `META_APP_ID`, `META_APP_SECRET`. Sem `IG_ACCESS_TOKEN`/`IG_USER_ID` a etapa se desliga.

> A chave secreta do app é um segredo. Se ela foi colada em algum chat ou arquivo, **redefina-a** no
> painel do app (Configurações → Básico → Chave secreta do app → Redefinir) e use só a nova, no secret.

### Renovar o token

O token de usuário vale ~60 dias. Quando o `lem instagram check` avisar, rode de novo
`uv run lem instagram token "<token atual>"` e atualize o secret `IG_ACCESS_TOKEN`.

## Diagnóstico

- **Post com falha:** veja o aviso na execução do workflow *Instagram* ou `error` no `instagram.json`.
  Para tentar de novo um post que esgotou as tentativas, mude o `status` dele para `pending` e zere
  `attempts`.
- **Código 190:** token expirado ou revogado. Gere outro (passo 3).
- **Limite:** a API aceita até 100 posts por conta em 24 h; o pipeline usa no máximo 2 por dia.
- **Refazer o plano de um livro:** apague `projects/<slug>/out/instagram.json` e rode
  `lem instagram prepare <slug>` numa máquina com os Shorts em `out/`.
