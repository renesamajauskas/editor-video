# Legendas: como escolher e como conferir

Leia antes de escolher o estilo de legenda de qualquer vídeo.

## 1. Escolha guiada (obrigatória)

1. Pergunte, em uma frase: **para que é este vídeo?** (ensinar, contar uma história, chamar atenção, divulgar um serviço).
2. Recomende **um** estilo pela tabela abaixo, explicando o motivo em uma linha. Se o `marca/design.md` (seção "Legendas de vídeo") já tiver um estilo preferido e ele servir ao objetivo, recomende o preferido.
3. Gere a comparação no próprio vídeo da pessoa, com o recomendado e mais um ou dois:
   - Legenda pura: `python editor/etapas/comparar-legendas.py <nome> --tipo simples --estilos a,b,c --instante <segundo com fala>`
   - Com animação (depois do `--preparar`): `python editor/etapas/comparar-legendas.py <nome> --tipo animada --estilos a,b,c --instante <segundo com fala>`
4. Abra `videos/<nome>/previas/comparar-<tipo>.jpg`, confira pela lista da seção 4 e só então mostre.
5. Com a escolha feita, pergunte se vale como padrão. Se sim, grave no `marca/design.md`.

A imagem compara o desenho. Para julgar o movimento, gere uma prévia curta em vídeo do escolhido.

## 2. Estilos animados (vídeo com motion)

| Estilo | Como é | Combina com | Evite quando |
|---|---|---|---|
| `pilula` | caixa que cresce palavra a palavra, marcador na palavra falada | ensino, tutorial | a tela já tem muitos cartões e caixas |
| `palavra` | uma palavra grande por vez, no centro | gancho, vídeo curto e enérgico | explicação longa ou fala muito rápida |
| `contorno` | até 3 palavras, sem caixa, a falada em cor | opinião, bate-papo, uso geral | fundo muito poluído |
| `karaoke` | a frase aparece apagada e a cor preenche durante a fala | ritmo calmo, frase que a pessoa quer que repitam | cortes muito picados |
| `chave` | texto pequeno com a palavra-chave grande | conteúdo com um conceito por frase | quem assiste precisa ler cada palavra com folga |
| `discreta` | legenda pequena em caixa escura, sem efeito | assunto sensível, história, cenas que são o destaque | gancho de abertura |

Na cena: `montar({ formato: 'reels-organico', legenda: { estilo: 'contorno', enfase: [P('proteína', 4)] } })`. Sem `estilo`, vale o do `design.md`. Com a pessoa falando em tela cheia e cartões na altura das mãos, use `y: 'fala'`: a legenda fica em 52% da altura (47% em anúncio) e libera o espaço logo abaixo. A `enfase` marca palavras específicas; no `chave`, sem marcação, a palavra mais longa do grupo (7 letras ou mais) é a destacada.

## 3. Estilos simples (legenda pura)

`destaque` (palavra falada colorida), `caixa` (caixa atrás da palavra falada), `palavra`, `karaoke`, `revelacao`, `tarja`, `palavras-chave`, `classica` e `faixa` (legenda que o player liga e desliga). Opções e padrões: `python editor/etapas/09-adicionar-legendas.py --listar-estilos`.

## 4. Conferência antes de entregar

- [ ] **Texto:** nomes, termos de nutrição e números conferidos com a fala.
- [ ] **Acentos:** nenhum `[aviso de fonte]` pendente, e um quadro com palavra acentuada conferido a olho.
- [ ] **Contraste:** a palavra destacada se lê no quadro mais claro e no mais escuro do vídeo, não só em um.
- [ ] **Posição:** legenda dentro das margens do formato (seção 8), longe dos botões e da descrição do Reels.
- [ ] **Rosto e objetos:** a legenda não cobre rosto, mãos mostrando algo nem texto que já está na imagem.
- [ ] **Linhas:** no máximo duas.
- [ ] **Tempo de leitura:** dá para ler sem pausar. Teste assistindo uma vez sem som.
- [ ] **Quebra:** a linha não separa o verbo da preposição, do auxiliar, do pronome ou do "não".
- [ ] **No celular:** conferido na tela pequena antes de publicar.

## 5. Fonte e acentos

Fonte sem as letras do português faz o "É" ou o "ã" sair com outro tamanho ou desenho. O editor confere a cada geração e, quando há problema, imprime `[aviso de fonte]`. Antes de aprovar uma fonte nova: `python editor/etapas/conferir-fontes.py caminho/da/fonte.ttf` (ou o nome dela, se já estiver instalada).

**Quando o aviso aparecer, a IA deve:** contar para a pessoa em palavras simples quais letras são afetadas, mostrar um quadro com uma palavra acentuada, sugerir uma fonte parecida com português completo e esperar a decisão. Não entregar o vídeo sem esse aviso e não trocar a fonte por conta própria.

A conferência pega letra que falta e acento que muda a largura ou encolhe a letra. Não pega todo defeito de desenho: o quadro com palavra acentuada continua sendo a prova final.

## 6. Cores

- Nos estilos com caixa (`pilula`, `caixa`), a cor da marca vai **atrás** da palavra e o texto fica branco ou preto, o que ler melhor.
- Nos estilos que colorem a letra, o editor usa `--brand-caption`, se existir no `design.md`. Senão, a primeira cor da marca clara o bastante para ler sobre contorno preto. Se todas forem escuras, usa amarelo (`#FFE600`).
- Com cor de destaque escura, o `destaque` vira `caixa` sozinho e o programa avisa.

## 7. De onde vêm as regras

**Padrões publicados:**
- Contraste de texto: 4,5:1 para texto normal e 3:1 para texto grande ([W3C, WCAG 2.2, critério 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)). Não há regra própria para texto sobre vídeo; a [WebAIM](https://webaim.org/articles/contrast/) sugere testar a área de menor contraste.
- Linhas, velocidade e quebra: até 42 caracteres por linha, duas linhas, até 17 caracteres por segundo para adultos ([Netflix, guia de legendas em português do Brasil](https://partnerhelp.netflixstudios.com/hc/en-us/articles/215600497-Portuguese-Brazil-Timed-Text-Style-Guide)). É padrão de filme e série, usado aqui como referência.

**Recomendação, sem confirmação oficial:** a área segura de cada formato (seção 8). Os números de Reels e Stories vêm de um [resumo de terceiros](https://www.hopperhq.com/blog/instagram-reel-size/). A interface muda com o tempo: confira no celular.

Os limites de palavras por grupo de cada estilo são escolha de desenho deste editor.

## 8. Posição por formato (fonte única: `editor/motion/motor/legenda.js`)

Cada formato tem margens livres de topo, base e lados. A legenda é mantida dentro delas: na cena com `legenda: { formato: 'reels-anuncio' }` e no 09-adicionar-legendas com `--formato reels-anuncio`. Sem informar o formato, o editor só avisa quando a legenda invade a faixa inferior do Reels. **Não use a mesma posição para todos os formatos.**

| Formato (nome na cena) | O que é | Topo livre | Base livre | Esquerda / Direita livres |
|---|---|---|---|---|
| `reels-anuncio` | Reels em anúncio (1080×1920) | 14% (269 px) | 35% (672 px) | 6% (65 px) / 13% (140 px, botões IG) |
| `reels-anuncio-aviso` | Reels em anúncio com aviso legal | 14% (269 px) | 40% (768 px) | 6% (65 px) / 13% (140 px, botões IG) |
| `stories-anuncio` | Stories em anúncio (1080×1920) | 14% (269 px) | 35% (672 px) | 6% (65 px) / 6% (65 px) |
| `reels-organico` | Reels orgânico (1080×1920) | 13% (250 px) | 22% (422 px) | 6% (65 px) / 13% (140 px, botões IG) |
| `stories-organico` | Stories orgânico (1080×1920) | 14% (269 px) | 22% (422 px) | 6% (65 px) / 6% (65 px) |
| `feed-4x5` | Feed 4:5 | 5% | 5% | 6% / 6% |
| `feed-1x1` | Feed 1:1 | 5% | 5% | 6% / 6% |
| `carrossel-3x4` | Carrossel 3:4 oficial (1080×1440) | 5,6% (80 px) | 8,9% (128 px, reserva do `@`) | 7,4% (80 px) / 7,4% (80 px) |
| `carrossel-4x5` | Carrossel 4:5 (1080×1350) | 6% (81 px) | 9,5% (128 px) | 7,4% (80 px) / 7,4% (80 px) |
| `capa-grade-3x4` | Capa na grade do perfil (3:4) | 12,5% (240 px) | 12,5% (240 px) | 6% (65 px) / 6% (65 px) |

Os valores de **anúncio** (`reels-anuncio` e `stories-anuncio`) seguem a orientação da Meta para anúncios (`14%` topo, `35%` base, `6%` esquerda), com folga maior na direita do Reels (`13%` / 140 px) pela coluna de botões. No **orgânico** (`reels-organico` e `stories-organico`), o Instagram não publica tabela oficial: usamos o consenso atual de editores (2026) de `13%` topo e `22%` base (`422 px`), e marcamos na guia visual a linha de referência de `35%` caso o vídeo venha a ser impulsionado. Para mudar um valor, edite só o bloco entre `// ZONAS-INICIO` e `// ZONAS-FIM` em `legenda.js`: o Python, o `motor.js`, o `qa-visual.js`, o `--previa` e o `--guias` do `render.mjs` leem todos dali.
