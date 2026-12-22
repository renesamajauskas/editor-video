# Curvas e gestos

Motor: `editor/motion/motor/gestos.js` (script clássico, carregado depois do `motor.js`). Exemplos: `exemplos/gestos-2d/` e `exemplos/temperamentos/`.

## A ideia

Um gesto é uma cadeia de movimentos pequenos, cada um com a sua curva, somados no mesmo elemento. Um cartão que "chega" não é uma curva só: prepara (recua um pouco), sai rápido, estica no voo, passa do ponto, achata ao pousar, assenta, e o vizinho leva um tranco. Tudo é função pura de `t`.

## Curvas

`curva('nome')` ou `CURVAS.nome`.

- **Saída (`saiQuad` a `saiExpo`):** começa rápida e assenta devagar. É o padrão para entrar na tela e parar.
- **Entrada (`entQuad`, `entCub`, `entQuint`, `entCirc`):** começa parada e termina na velocidade máxima. Queda, partida, saída da tela.
- **Ida e volta (`ioQuad`, `ioCub`, `ioQuint`, `ioSeno`):** de um lugar a outro na tela, câmera.
- **`back:s`:** passa do alvo uma vez (1,2 passa 5%; 1,7 passa 10%; 2,5 passa 19%). `backEnt` recua antes de ir.
- **`mola:zeta`:** 1 não passa; 0,7 passa 4,6%; 0,5 passa 16%; 0,3 passa 37%.
- **`quique:e:n`:** queda com chão; e 0,25 pesado, 0,5 comum, 0,7 borracha.

Opacidade, desfoque, cor e números **nunca** passam do alvo (o motor corta e o `checarCadeia` avisa).

## Cadeia com passagem de bastão

`cadeia(t0, passos)` monta os tempos. Cada passo começa quando o anterior está em ~50% a 75% (depende da curva), não quando ele termina. Opções por passo: `junto` (outra propriedade do mesmo gesto), `atraso`, `em` (fração do anterior), `apos` (pausa deliberada depois do fim). `somar(t, base, movimentos)` devolve o valor de cada propriedade no instante. `marcos` dá o fim de cada passo nomeado: é o instante do contato, bom para som e reação.

Duas regras que o `checarCadeia` confere:

1. Movimento que termina freando passa o bastão antes de parar. Parar por completo e só então começar o próximo fica robótico (use `apos` quando a pausa for de propósito).
2. Movimento que termina acelerando (queda) pousa primeiro e só então reage.

## Pintar

`pintar(el, {x, y, s, sx, sy, r, o, est, ang, vx, vy, blur, ox, oy, ...css})` reescreve o transform inteiro: passe sempre `x` e `y`, senão a posição volta a zero. `est`/`ang` estica na direção do movimento mantendo a área. `vx`/`vy` (px/s) ligam o desfoque de movimento só quando é rápido. `esticaPelaVelocidade(vx, vy)` calcula o esticamento a partir da velocidade.

## Vizinhos, grupos e continuidade entre cortes

- `pancada(t, t0, dur, zeta)`: resposta de mola a um impulso. Vizinho que leva o tranco, botão que afunda.
- `carregarVelocidade(t, t0, v0, dur)`: passagem de velocidade através de um corte. Em `t0` a cena entra com a velocidade `v0` da cena anterior e desacelera exponencialmente até chegar em `0` em `t0 + dur` (use como `alvo + carregarVelocidade(...)`).
- `seguir(t, alvos, meiaVida)`: troca de alvo no meio do movimento mantendo continuidade de velocidade ($C^1$) e sem passar do ponto (aceita números ou objetos `[[t0, {x, y}], ...]`).
- `caminhoSuave(t, chaves)`: spline Hermite monótona (Fritsch-Carlson) passando por 3 ou mais pontos sem parar nem dar overshoot no meio.
- `DEFASAGEM`: nada de um grupo começa junto. `linear`, `centro`, `ponto` (onda de choque a partir do impacto), `diagonal`, `curva`, `semente` (espalha sem `Math.random`), `caber` (a fila nunca demora demais).

## Temperamento

`temperar('sobrio' | 'firme' | 'vivo' | 'brincalhao', ajustes)` muda a personalidade: quanto passa do alvo, mola, achatamento, quique, preparo, ritmo, defasagem, câmera e tremor. O mesmo código com outro temperamento vira outra peça (veja `exemplos/temperamentos/`). Escolha pela marca e pelo assunto: conteúdo clínico sério pede sóbrio ou firme; dica leve pode ser vivo; brincalhão é raro.

## Checagem

A cena declara `window.CHECAR = () => checarCadeia([{ nome, movimentos }, ...])`. A folha de quadros (`render.mjs --quadros` e `09 --folha`) imprime os avisos.

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
