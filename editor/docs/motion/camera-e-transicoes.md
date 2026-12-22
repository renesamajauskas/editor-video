# Câmera e transições

Motores: `cameraMundo` em `editor/motion/motor/gestos.js`; `cortina` e `paralaxe` em `editor/motion/motor/efeitos.js`. Exemplos: `exemplos/gestos-2d/` (câmera que viaja e recua) e `exemplos/acabamento-3d/` (varridas, corte casado, paralaxe).

## Direção de câmera: decidir antes de animar

A câmera é o lugar de onde a pessoa assiste. Antes do código, cada cena responde, na coluna Câmera do roteiro de cenas:

1. **Motivo:** o que a pessoa deve sentir ou descobrir com esse movimento. Sem resposta, câmera parada.
2. **Movimento:** um principal. Dois no máximo, ligados por um gatilho ("quando ele senta, a câmera contorna").
3. **Começo e fim:** o enquadramento em que sai e aquele em que para, e a palavra ou batida em que chega.
4. **Velocidade:** lenta, constante, rápida que freia.
5. **O que não muda:** altura, tamanho do personagem, foco, lado da câmera.

| A cena precisa de | Câmera | No motor |
|---|---|---|
| Deixar a fala ou a expressão trabalhar | Parada | `cameraViva` (só a deriva leve) |
| Aproximar de uma emoção ou decisão | Aproximação lenta, que chega na palavra forte | `movimentos`, `cameraPorChaves`, `fotoProfunda` |
| Mostrar solidão, ou revelar o todo | Afastamento lento | o mesmo, ao contrário (recuo) |
| Revelar o que estava fora do quadro | Desvio lateral ou vertical, que para na informação | `movimentos`, `cameraPorChaves` |
| Passar a atenção entre duas coisas já na tela | Troca de foco | `foco` e `cInf` da `camadaCartoon` |
| Acompanhar quem anda | Câmera ao lado, na mesma velocidade | `cameraPorChaves` |
| Mostrar um objeto ou o app | Parada, ou volta curta ao redor | `camadaFX`, `camada3d` |
| Susto, descoberta súbita | Aproximação rápida, que assenta logo | `movimentos`; raro em peça sóbria |

- **Parada não é congelada.** Câmera parada quer dizer sem movimento narrativo: a deriva leve continua, e algo segue vivo na cena. Isso não muda a regra de nunca ter quadro morto.
- **Zoom e aproximação são diferentes.** No zoom tudo cresce por igual. Na aproximação o que está perto cresce mais, e o espaço aparece. Para sentir que a câmera entrou na cena, é aproximação.
- **Movimento em toda cena cansa.** Se a anterior se moveu muito, a parada faz a próxima pesar.
- **Exemplo.** Fraco: "boneco no consultório, câmera viva". Bom: "plano médio do boneco sentado; aproxima devagar até o rosto e chega na palavra 'culpa'; altura e lado não mudam".

Esta seção foi adaptada do repositório cinematic-skills (AustinZ21, licença MIT), a partir do guia de Adrian Punk.

## Câmera em camadas e câmera viva

`cameraMundo(el, { inicio, deriva, movimentos, impactos, mao, tremor, obturador, overscan })` move um "mundo" maior que a tela. As camadas se somam: deriva lenta (com respiração opcional), movimentos com curva, tremor por impacto e mão (oscilação leve de câmera na mão). O zoom é em escala logarítmica, então aproximar e afastar têm o mesmo peso.

Para a maioria das cenas, use `cameraViva(el)`: já liga deriva, respiração e a escala mínima para não mostrar a borda ao inclinar, conforme o temperamento.

- **Movimento assumido:** deslocamento de câmera precisa ser sentido (pelo menos 15% da tela ou 12% de zoom). Menor que isso, use deriva.
- **Recuo (pullback):** no fim, a câmera se afasta e mostra tudo que passou. Bom para fechar uma lista ou uma rotina.
- **Tremor:** só em impacto, curto. Tremor forte e contínuo pode incomodar: usar curto e raro. Temperamento sóbrio tem tremor 0.

## Paralaxe

`paralaxe([{ el, fator }], x, y, base)`: camadas mais próximas andam mais. Dá profundidade sem 3D.

Para uma foto só, sem recortar camadas à mão: [foto-profunda.md](foto-profunda.md).

## Corte casado (match cut)

Uma forma termina onde a próxima começa: a tela do celular 3D vira a tela 2D, a gema do ovo vira o O do texto. A câmera chega exatamente no enquadramento da próxima cena (`distanciaTela(alt, fov)` em `tres-objetos.js` acha a distância em que a tela 3D enche o quadro) e o mesmo desenho pinta os dois lados.

## Varridas (wipes) e cortes gráficos

`cortina.iris(el, p, cx, cy)`, `cortina.diagonal(el, p, angulo)` (devolve a borda, para um brilho acompanhar), `cortina.persiana(el, p, n, horizontal)`, `cortina.barra(el, p, de)`, `cortina.fenda(elNova, p, { eixo, pivo })` (abre uma fenda revelando a cena nova em escala 1:1) e `cortina.pixel(elSai, elEntra, p, { celula, pico })` (corte por resolução em potências de 2 com troca seca no ponto mais grosso, sem dissolve). `p` vai de 0 a 1 com uma curva. A varrida pode cair na batida forte da música. Para transferir uma forma ou palavra em pontos de tinta para outra silhueta num `<canvas>` 2D mantendo vizinhança espacial, use `transferirTinta(canvas, mascA, mascB, ...)`.

## Catálogo de transições por estilo

Regras que valem para toda transição invisível:
1. O corte acontece no **pico de velocidade**, onde o motion blur esconde a emenda.
2. A **direção do movimento continua** de uma cena para a outra (não inverter sem motivo).
3. Quem sai usa curva de entrada (`entCub`/`entQuint`); quem entra usa curva de saída (`saiExpo`/`saiQuart`), com sobreposição de 60 a 80%.
4. A transição cai na **batida forte** (início de compasso) e a câmera nunca congela na passagem.

| Transição | Como funciona | Curvas | Melhor estilo |
|---|---|---|---|
| **Morph compartilhado (`Flip` / `MorphSVG`)** | Um cartão ou ícone da cena A muda de posição, tamanho ou forma e vira elemento da cena B. | `curvaHeroica` (`ioQuint`) ou `mola:0.85` | Sóbrio e firme (telas do app, painel -> detalhe). |
| **Corte casado (match cut)** | Uma forma ou tela 3D chega ao mesmo lugar e escala da tela 2D seguinte. | `ioCub` / `ioQuint` na mesma direção | Sóbrio e firme (celular 3D -> interface real). |
| **Empurrão (push)** | A cena B entra empurrando a cena A para fora, as duas juntas. | `ioQuint` com motion blur | Sóbrio e firme (carrosséis, passo a passo). |
| **Varrida com máscara (`cortina`)** | Forma, barra ou texto se abre revelando a próxima cena. | `saiExpo` ou `mola:0.8` | Firme (virada limpa de capítulo). |
| **Cartão que recolhe** | A cena A diminui para cartão (borda arredondada e sombra) e desliza para fora enquanto B entra. | escala `saiQuart`, saída `entCub`, B em `saiExpo` | Firme (demonstração do app e dados). |
| **Zoom atravessando (zoom-through)** | A câmera entra numa tela, número ou letra até encher o quadro e revelar a cena B dentro. | `entQuint` entrando -> `saiExpo` assentando | Firme e vivo (mergulho de produto ou recurso). |
| **Dissolução em movimento** | Crossfade enquanto as duas cenas continuam se movendo na mesma direção. | opacidade `ioCub` + deriva contínua | Sóbrio (conteúdo clínico calmo, encerramento). |
| **Chicotada (whip pan)** | A câmera acelera forte para um lado e entra na cena B na mesma direção. | `entQuint` -> `saiExpo`, obturador 360° | Vivo (ganchos rápidos, troca de energia). |
| **Flash de luz curto** | Pico breve de brilho (2 a 6 quadros) cobrindo o corte na batida forte. | `saiExpo` (2q) + `ioQuad` (6 a 10q) | Vivo (viradas e revelações). |
| **Glitch ou giro 90/180°** | Fatias deslocadas com semente ou rotação forte da câmera no corte. | `ioQuint` + obturador 360° | Raro: só se o roteiro pedir (mito desmontado, erro). |

**Evitar sempre:** corte seco entre dois quadros parados, fade entre imagens paradas sem deriva e troca que inverte a direção por acidente.

## Quando usar

Câmera e transição servem à história: mudar de assunto, mostrar que uma coisa leva à outra, revelar o todo. Uma peça curta com um assunto só muitas vezes não precisa de transição nenhuma.

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
