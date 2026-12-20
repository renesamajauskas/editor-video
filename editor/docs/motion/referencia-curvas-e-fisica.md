# Referência: curvas, física do movimento e easing

Referência de números e fórmulas para escolher e medir curvas de velocidade. Complementa `curvas-e-gestos.md` (que descreve o motor `gestos.js`). Os números que batem com o motor estão marcados com "motor". Os que não existem no motor ainda estão em "Ainda não no motor".


## 1. Como medir uma curva

- **Velocidade de pico:** a maior velocidade do movimento, como múltiplo da velocidade média (distância dividida pela duração). Quanto maior, mais "explosivo" o início ou o fim.
- **p@50%:** quanto da distância já foi percorrida na metade do tempo. Valor 0,5 é linear; acima de 0,5 o movimento sai rápido.
- **t95:** fração da duração em que o movimento já está 95% pronto. É o instante em que o olho lê como "terminou".

| Curva | Pico de velocidade | Onde o pico acontece | p@50% | t95 (visualmente pronto) |
|---|---|---|---|---|
| outQuad | 2,0x | início | 0,75 | 0,78 |
| outQuart | 4,0x | início | 0,94 | 0,53 |
| outExpo | 6,9x | início | 0,97 | 0,43 |
| inCubic | 3,0x | fim | 0,125 | 0,98 |
| inQuint | 5,0x | fim | 0,03 | 0,99 |
| inCirc | tende a infinito | fim | 0,13 | 1,00 |
| inOutQuad | 2,0x | meio | 0,50 | 0,84 |
| inOutCubic | 3,0x | meio | 0,50 | 0,77 |
| inOutQuint | 5,0x | meio | 0,50 | 0,68 |

**Leitura prática:**
- outExpo termina visualmente aos 43% da duração. O resto é um assentamento longo e suave, por isso parece premium. Também por isso o próximo movimento pode começar bem cedo.
- inCirc acelera até o fim. Num movimento de 12 quadros, o último quadro sozinho cobre 40% da distância: é um impacto. Use só para batida ou queda forte.

## 2. Equivalentes em cubic-bezier

Para usar em CSS ou em ferramentas que só aceitam bezier. A forma exata é melhor, principalmente em outExpo e inCirc, porque o caráter delas está nos extremos.

| Curva | cubic-bezier |
|---|---|
| outQuad | 0.5, 1, 0.89, 1 |
| outQuart | 0.25, 1, 0.5, 1 |
| outExpo | 0.16, 1, 0.3, 1 |
| inCubic | 0.32, 0, 0.67, 0 |
| inQuint | 0.64, 0, 0.78, 0 |
| inCirc | 0.55, 0, 1, 0.45 |
| inOutQuad | 0.45, 0, 0.55, 1 |
| inOutCubic | 0.65, 0, 0.35, 1 |
| inOutQuint | 0.83, 0, 0.17, 1 |

outIn (quad, cubic, quint) não tem bezier única: use a forma por partes.

## 3. Quando usar cada família

| Curva | Sensação | Usar em |
|---|---|---|
| outExpo | impulso forte no início, freio longo. Confiante, "premium" | entradas, peça que chega ao quadro, revelação de texto e interface, zoom de entrada, logo |
| outQuart | impulso forte e um pouco mais suave | painéis e cartões que deslizam, entradas secundárias, objetos maiores, movimento seguinte a um outExpo |
| outQuad | empurrão leve, calmo | assentamentos sutis, opacidade, movimentos pequenos, metade de subida de um pulo, vídeo calmo |
| inCubic | parte do repouso e acelera | saídas: elemento que sai do quadro, desliza para fora, reduz de escala |
| inQuint | segura e depois é puxado com força | saída dramática, algo sugado para fora, transição de chicotada |
| inCirc | queda livre que termina em impacto | objeto caindo sobre uma superfície, carimbo, título que bate. Sempre com reação de impacto |
| inQuad | queda livre de repouso (gravidade constante) | metade de queda de um pulo, quedas naturais |
| inOutCubic | acelera e freia. Padrão para ir de A até B com os dois pontos parados | mudança de posição, câmera, morph, movimento padrão de transformação |
| inOutQuint | início longo e lento, rajada, parada longa | transição grande de cena, movimento de câmera heroico, mudança dramática de layout |
| outIn (quad, cubic, quint) | corre, fica parado no meio (câmera lenta), corre de novo | rampa de velocidade, "bullet time", atravessar o quadro com pausa. Usar pouco |

**Regra de massa:** objetos maiores ou mais pesados pedem curvas mais suaves e durações maiores. Ícones, pontos e textos pequenos podem usar outExpo rápido. Painéis de tela cheia e câmera usam outQuart, inOutCubic ou inOutQuint.

**Regra do projétil:** objeto jogado para cima e que cai usa outQuad na subida e inQuad na descida, com durações iguais.

**Regra do quique:** cada quique tem cerca de 55 a 60% da altura anterior e cerca de 75% da duração anterior.

**Regra de ouro:** outExpo na entrada e inCubic na saída são os padrões mais fortes, mas a sensação pedida sempre vence. Justifique a escolha num comentário no código.

## 4. Passar do alvo: back, mola, elástico e quique

Estas curvas ultrapassam o alvo ou rebatem. São as mais vivas, e também as mais fáceis de exagerar. Use quique onde o objeto tem motivo para quicar: elasticidade, impulso ou superfície.

- **Back:** o movimento passa do alvo uma vez e assenta. O inBack recua antes de sair (preparação).
- **Mola (amortecida):** oscila em volta do alvo. Passa dos dois lados, com oscilações que somem.
- **Elástico:** mola com amortecimento muito baixo (ζ entre 0,15 e 0,4). Várias oscilações visíveis, mais cartunesco.
- **Quique:** rebate numa superfície. Parábolas com contatos bruscos no chão, nunca atravessa a superfície.

**Regra:** a mola e o elástico passam do alvo nos dois sentidos. O quique nunca passa da superfície: bate e volta, e os contatos são quinas (a velocidade inverte de repente, não faz curva suave).

### 4.1 Back: quanto passa do alvo (s)

| s | Passa do alvo | Caráter |
|---|---|---|
| 0,8 | 2,3% | quase não aparece, premium |
| 1,0 | 3,7% | sutil, confiante |
| 1,2 | 5,3% | pop limpo (bom padrão para interface) |
| 1,70158 | 10,0% | pop "back" clássico |
| 2,0 | 13,2% | com quique |
| 2,5 | 18,9% | brincalhão |
| 3,0 | 25,0% | desenho animado |

O pico de ultrapassagem fica entre 55% e 70% da duração.

### 4.2 Mola: amortecimento (ζ) e quantas oscilações

Passa do alvo = e^(−ζπ / √(1−ζ²)).

| ζ | Passa do alvo | Oscilações visíveis | Sensação | Equivalente no "bounce" da Apple |
|---|---|---|---|---|
| 1,0 | 0% | 0 | suave, sem quique, premium pesado | 0 |
| 0,9 | 0,2% | 0 | firme | 0,1 |
| 0,85 | 0,6% | 0 | um pouco de vida | 0,15 |
| 0,8 | 1,5% | cerca de 1, mínima | mola premium | 0,2 |
| 0,7 | 4,6% | 1 | ágil, tipo iOS | 0,3 |
| 0,6 | 9,5% | 1 a 2 | animado | 0,4 |
| 0,5 | 16,3% | 2 | brincalhão (padrão do Remotion) | 0,5 |
| 0,4 | 25,4% | 2 a 3 | saltitante | 0,6 |
| 0,3 | 37,2% | 3 a 4 | elástico | 0,7 |
| 0,2 | 52,7% | 4 ou mais | gelatina, desenho animado | 0,8 |

Para elástico, use ζ entre 0,15 e 0,4.

### 4.3 Quique: coeficiente de restituição (e)

Cada impacto mantém a fração `e` da velocidade: cada rebote alcança `e²` da altura anterior e dura `e` vezes o tempo no ar anterior. O quique de Penner clássico corresponde a `e = 0,5` com 3 quiques: contatos em 36,4%, 72,7% e 90,9% da duração, e alturas de rebote de 25%, 6,25% e 1,6% da altura anterior. Pare de quicar quando o próximo pico for menor que 1 a 2 px.

| e | Altura do rebote | Material e sensação | Quiques visíveis |
|---|---|---|---|
| 0,2 a 0,35 | 4 a 12% | pesado, seco (livro, celular, caixa, título pesado) | 1 bem pequeno |
| 0,4 a 0,55 | 16 a 30% | objeto comum, ícone de interface, cartão (Penner = 0,5) | 2 a 3 |
| 0,6 a 0,75 | 36 a 56% | borracha, vivo, brincalhão | 3 a 4 |
| 0,8 a 0,9 | 64 a 81% | bola pula-pula, desenho animado | 4 a 6 (raro) |

Referência prática do motor (`quique:e:n`): `e = 0,25` pesado, `0,5` comum, `0,7` borracha.

**Contatos:** use os instantes de contato para disparar esmagamento, tremor, som e partículas. Por exemplo, no quique de Penner, o primeiro contato é em 36,4% da duração.

## 5. Status das regras no motor (`gestos.js`, `gsap-ponte.js` e `render.mjs`)

**Já integrado ao motor:**
- **Câmera viva:** `cameraViva(el)` aplica deriva contínua, respiração orgânica e overscan automático (`escalaOverscan`) conforme o temperamento (`sobrio`, `firme`, `vivo`, `brincalhao`), evitando quadros congelados e bordas expostas ao inclinar.
- **Continuidade e quadros mortos:** `checarCadeia` e `camera.checar` detectam lacunas longas sem movimento, câmera parada e último quadro congelado.
- **Motion blur com regra de obturador:** `definirObturador(graus)` permite escolher o ângulo de obturador (90°, 180° cinema padrão, 225° vivo, 270° brincalhão, 360° chicotada), vinculado ao `temperar(...)` e aplicável por elemento no `pintar` ou na câmera.
- **Anti-padrões e QA automático:** `checarCadeia`, `checarGsap` e `checarCena` rodam automaticamente no `render.mjs --quadros` e avisam no terminal sobre "mesma curva em tudo", curva `linear` em movimento principal, overshoot em opacidade/cor/desfoque, overshoot duplo simultâneo, elementos sem defasagem e movimentos de câmera minúsculos.

**Catalogado na documentação:**
- **Efeitos e transições opcionais:** ver catálogo por estilo em `camera-e-transicoes.md` e `acabamento.md`.
- **Tabela de consulta rápida:** logo abaixo.

## 6. Tabela de consulta rápida (uma tela)

| Situação | Curva (`gestos.js` / GSAP) | Duração (rápido / médio / lento) | Regra de continuidade |
|---|---|---|---|
| **Entrada / destaque / subida** | `saiExpo` / `curvaEntrada` (`expo.out`) | 0,35 s / 0,60 s / 1,00 s | Passa o bastão em ~50% |
| **Entrada suave / painel grande** | `saiQuart` / `curvaPainel` (`quart.out`) | 0,30 s / 0,50 s / 0,80 s | Passa o bastão em ~60% |
| **Ajuste leve / secundário / opacidade** | `saiQuad` / `power1.out` | 0,25 s / 0,40 s / 0,70 s | Passa o bastão em ~70% |
| **Saída normal** | `entCub` / `curvaSaida` (`power2.in`) | 0,25 s / 0,40 s / 0,60 s | Sem passe antecipado (sai inteiro) |
| **Saída dramática / chicotada** | `entQuint` / `power4.in` | 0,30 s / 0,50 s / 0,80 s | Sem passe antecipado |
| **Queda / carimbo / impacto** | `entCirc` / `circ.in` | 0,25 s / 0,40 s / 0,60 s | Pousa 100%, depois reage no quadro do contato |
| **Mover de A para B (padrão)** | `ioCub` / `curvaCamera` (`power2.inOut`) | 0,40 s / 0,70 s / 1,20 s | Passa o bastão em ~72% |
| **Reposicionamento suave** | `ioQuad` / `power1.inOut` | 0,35 s / 0,60 s / 1,00 s | Passa o bastão em ~75% |
| **Transição grande / Flip heroico** | `ioQuint` / `curvaHeroica` (`expo.inOut`) | 0,50 s / 0,90 s / 1,50 s | Passa o bastão em ~68% |
| **Pop de ícone / selo / pílula** | `back:1.2` a `1.7` / `back.out(1.4)` | 0,35 s / 0,50 s / 0,80 s | Próximo passo só após o pico do overshoot |
| **UI física / morph suave** | `mola:0.7` a `0.85` | 0,40 s / 0,70 s / 1,10 s | Passa o bastão em ~52% |
| **Queda com quique no chão** | `quique:0.25` (pesado), `0.5` (comum), `0.7` (borracha) | conforme altura | Squash + som + reação nos instantes de `contatosQuique` |
| **Antecipação (recuo antes de ir)** | `preparo:1.0` a `1.5` / `back.in(1.2)` | 0,15 s a 0,25 s | Recuo de 4 a 10% antes do lançamento |
| **Grupos (defasagem)** | `DEFASAGEM` / GSAP `stagger` | letras 1q, palavras 2 a 3q, cartões 3 a 5q (@30fps) | A fila inteira nunca demora mais que 1x a duração de um item |
| **Câmera** | `cameraViva` + `ioCub`/`ioQuint` | deriva contínua + movimentos >= 15% da tela | Nunca congela; sobrepõe em 65 a 75%; zoom sempre em log |
| **Acento na batida e voz** | `compasso(n)` / `P('palavra', t).i` | 0 a 2 quadros antes da palavra, nunca depois | `sai*` começa na batida; `ent*` termina na batida |

**Resumo das 4 leis de ouro:**
1. Curva `sai*` passa o bastão cedo; curva `ent*` pousa primeiro e só então reage.
2. Nada começa junto (defase grupos) e nada usa a mesma curva em tudo.
3. Todo movimento rápido tem motion blur proporcional à velocidade (180° padrão); parado fica 100% nítido.
4. Nenhum quadro congela: câmera viva ou deriva sutil mantêm a cena respirando até o último quadro.
