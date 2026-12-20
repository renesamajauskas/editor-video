# Acabamento

Motor: `editor/motion/motor/efeitos.js` (script clássico). Exemplo: `exemplos/acabamento-3d/`.

| Efeito | Função | Para quê |
|---|---|---|
| Grão | `grao(pai, { forca, tam, fps, semente })` | Textura de filme, tira o ar de "vetor limpo". Seis padrões pré-gerados trocados a 24 por segundo. Força baixa (0,04 a 0,08). |
| Brilho (glow) | `brilho(cor, raio, forca)` devolve um `filter` CSS | Texto ou número que precisa acender. No 3D, o bloom do `camadaFX`. |
| Glitch | `glitch(alvo, [{ t, dur, forca }])` | Virada de opinião, "erro", mito desmontado. Curto (0,2 a 0,4 s), em impulsos com semente. |
| Track matte | `matte(caixa, { texto })` e `matteLetras(caixa, { texto, ... })` | Imagem ou cena 3D vista dentro das letras; com `matteLetras` cada letra pode cair ou girar sozinha e a câmera pode atravessar uma letra. |
| Máscara de texto | `.masc > span` com `translateY` | Texto que sobe de dentro de uma linha invisível. Deixe folga embaixo para o pé das letras (`padding-bottom`). |
| Desfoque de movimento | `pintar(el, { vx, vy, obturador })` e `definirObturador(graus)` | Liga sozinho quando o movimento é rápido. 180° é o padrão de cinema; o temperamento ajusta (225° no vivo, 270° no brincalhão). Parado fica nítido. |

## Efeitos de realismo por estilo (menu opcional)

Escolha poucos por peça e mantenha a mesma linguagem do começo ao fim:

| Efeito | O que entrega para quem assiste | Como aplicar no motor | Quando usar |
|---|---|---|---|
| **Deriva de luz e fundo** | Fundo vivo sem distrair da leitura. | Orb/gradiente se movendo em `sine.inOut` longo (8 a 20 s) ou `cameraViva`. | Em qualquer cena com fundo escuro. |
| **Sombra de elevação** | Sensação real de altura e pouso. | Sombra aumenta e suaviza quando o cartão sobe; encolhe e fica nítida no contato. | Sóbrio e firme (cartões, telas do app). |
| **Brilho especular (sheen)** | Superfície de vidro ou painel premium reagindo à luz. | Faixa diagonal sutil (opacidade 10 a 25%) cruzando o cartão em `ioCub`. | Sóbrio e firme (cartões glass, logos, selos). |
| **Antecipação e follow-through** | Movimento com intenção e peso real. | Recuo curto (`preparo:1.0` ou 5 a 10% antes de ir) e filhos atrasados 2 a 4 quadros. | Firme e vivo (morphs, saídas, cartões com texto). |
| **Inclinação 3D leve** | Cartão ou celular com presença física. | `rotateX`/`rotateY` até 15° com perspectiva 1200 px em `ioCub` ou `mola:0.8`. | Firme (mockups de app, vitrines de tela). |
| **Trajetória em arco** | Deslocamento natural em vez de linha reta robótica. | `MotionPathPlugin` do GSAP ([gsap.md](gsap.md)) ou curvas diferentes em `x` e `y`. | Qualquer deslocamento maior que 20% da tela. |
| **Pulso de brilho na batida** | Feedback imediato quando uma meta fecha ou um dado bate. | Pico curto (`saiExpo`, 3 quadros) seguido de queda suave (`ioQuad`, 12 quadros). | Firme e vivo (check concluído, número chave). |
| **Partículas ou tremor no impacto** | Peso físico em batida forte. | `impactos` na `cameraMundo` (só no 1º contato) + partículas com gravidade. | Vivo (ganchos e impactos pontuais). |
| **Aberração cromática na velocidade** | Energia em transições muito rápidas. | Separação RGB proporcional à velocidade (zero em repouso). | Raro: só em chicotadas rápidas do estilo vivo. |

**Evitar:** linhas de velocidade cartunescas e efeito elástico/gelatina em conteúdo clínico ou institucional.

Regras:

- Acabamento é tempero. Grão e brilho podem ficar a peça inteira; glitch e varrida aparecem poucas vezes.
- Brilho forte sobre fundo claro estoura a imagem: suba o limiar ou zere a força naquele trecho.
- Meça o texto (`offsetWidth`) só quando ele estiver visível; medido escondido dá zero.

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
