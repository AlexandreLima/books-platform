# Licenças dos assets

Registre aqui **todo** asset adicionado em `assets/` (música, efeitos, fontes, ícones). Só entram assets com uso comercial permitido.

| Arquivo | Tipo | Origem (URL) | Licença | Atribuição exigida? |
|---|---|---|---|---|
| _exemplo_ `music/calm-focus.mp3` | música | YouTube Audio Library | Livre para monetização | Ver a faixa |
| `renderer/public/sfx/whoosh.wav`, `pop.wav` | efeitos sonoros | Sintetizados pelo projeto (`renderer/scripts/gerar_sfx.py`, ruído e senoides) | Próprios (sem restrição) | Não |
| `characters/personagem-referencia.png` (e as variações por figurino em `projects/<slug>/images/character.png`) | personagem das thumbnails | Gerado pelo projeto com a API de imagens da OpenAI (gpt-image), 02/12/2026 | Termos da OpenAI: o conteúdo gerado pertence a quem gera, uso comercial permitido | Não (personagem original; o vídeo já é marcado como conteúdo sintético) |
| Ícones Lucide (`@iconify-json/lucide`, dependência do renderer) | ícones | https://lucide.dev | ISC (uso comercial permitido) | Não |

Fontes recomendadas: Google Fonts (OFL). Ícones: Iconify / Lucide (MIT) / Tabler (MIT). Música: YouTube Audio Library, Pixabay Music.

## Vozes (TTS)
| Provedor | Uso comercial | Observações |
|---|---|---|
| OpenAI TTS (`gpt-4o-mini-tts`, `tts-1`, `tts-1-hd`) | Permitido (o áudio gerado pertence a quem gera) | As políticas da OpenAI exigem informar ao público que a voz é gerada por IA: mantenha `youtube.synthetic_media: true` e "Narração gerada por IA" na descrição. Modelos desligados em 2027-01-06. |
| Azure AI Speech (vozes neurais pt-BR) | Permitido (termos dos Serviços Online da Microsoft) | Vozes prontas como `pt-BR-AntonioNeural` podem ser usadas comercialmente; mantenha a divulgação de voz sintética. Não use voz neural personalizada sem a aprovação da Microsoft. |
| Kokoro-82M (`hexgrad/Kokoro-82M`, vozes `pm_alex`, `pm_santa`, `pf_dora`) | Permitido (Apache 2.0) | Roda local, sem custo. Fonética via espeak-ng (GPL-3.0, usado como programa/biblioteca à parte; não altera a licença do áudio gerado). Mantenha a divulgação de voz sintética. |
