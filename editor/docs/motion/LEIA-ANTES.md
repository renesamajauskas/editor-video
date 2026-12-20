# Motion: o que ler e quando

A regra que vale para tudo: **nem tudo sempre.** Os exemplos em `editor/motion/exemplos/` são um catálogo: cada peça escolhe o que usa. Cada peça usa só o que o contexto dela pede, e cada técnica entra com um motivo que dá para dizer em uma frase ("o glitch marca a virada de opinião", "o 3D mostra o app de verdade"). Um vídeo só com 2D, bons gestos e som bem casado é tão válido quanto um cheio de 3D.

Isso vale para a escolha da técnica. O cuidado com cada elemento que entra (papel, tempo exato, antecipação, interação quadro a quadro) é sempre obrigatório: parte 2 de `editor/docs/CRITERIOS.md`.

A escolha é feita no briefing (`editor/docs/BRIEFING.md`, passo da intenção de motion e som): a IA propõe temperamento, técnicas com o motivo de cada uma e o tipo de música; nada é produzido antes da aprovação.

**Cor e fonte da marca nunca são escritas na cena.** Vêm do estilo (`--destaque`, `--acento`, `--papel`, `--tinta`, `--fonte-display`...), que segue o `marca/design.md`. Cor fixa só em objeto que tem cor própria (ovo, madeira, metal).

## Revisar antes de renderizar

O vídeo inteiro leva minutos; revisar não precisa esperar por ele. A ordem é esta:

1. **Prévia ao vivo:** `node editor/motion/render.mjs <pasta>/cena.html --previa`. Abre a cena no navegador com tocar e pausar, meia velocidade, barra de tempo, vídeo, voz e efeitos em sincronia, grade da área segura (tecla G) e recarga ao salvar. É aqui que se acerta o ritmo e o momento de cada palavra.
2. **Folha de quadros:** `... --quadros 0,1.5,3,6`. Além da imagem, avisa movimento sem vida, texto cortado, texto fora da área segura e contraste abaixo de 4,5:1. Com `--guias` (ou `--guias fala`), desenha as faixas por cima. Texto que é só enfeite leva `data-decorativo`.
3. **Vídeo final:** o mesmo comando sem opção, depois que a prévia e a folha estiverem aprovadas.

## Capítulos (ler só o que a peça usa)

| Capítulo | Quando ler |
|---|---|
| [curvas-e-gestos.md](curvas-e-gestos.md) | Sempre que algo se mexe: curvas, cadeia com passagem de bastão, estica e achata, vizinhos que reagem, temperamento. |
| [referencia-curvas-e-fisica.md](referencia-curvas-e-fisica.md) | Números exatos e fórmulas das curvas: velocidade de pico, cubic-bezier, quando usar cada família, tabelas de back, mola e quique. |
| [gsap.md](gsap.md) | Animações ricas com GSAP (`gsap-ponte.js`): texto com máscara (`SplitText`), desenho de gráficos (`DrawSVG`), ícone que vira outro (`MorphSVG`), trajetória curva (`MotionPath`) e reorganização de layout (`Flip`). |
| [camera-e-transicoes.md](camera-e-transicoes.md) | Escolher o movimento de câmera de cada cena (ler sempre no roteiro de cenas), câmera que viaja, recuo, paralaxe, corte casado, varridas (íris, diagonal, persiana, barra), tremor. |
| [acabamento.md](acabamento.md) | Grão, brilho, glitch, track matte (vídeo dentro da letra), máscara de texto, desfoque de movimento. |
| [3d.md](3d.md) | Mockup de celular, objetos (comida, halter, prato), texto 3D, gráfico 3D, luz e bloom. |
| [som-e-musica.md](som-e-musica.md) | Efeitos sonoros casados com o gesto, trilha composta para a peça (`compor.py`), grade de batidas. |
| [loop-e-leitura.md](loop-e-leitura.md) | Carrossel em loop, tempo de leitura, zona segura, primeiro quadro. |
| [cartoon.md](cartoon.md) | Personagem de desenho em mundo 3D: cartoon com contorno ou Palito no mundo real (boneco 3D em ambiente realista), direção de cena e versão final com luz real. Só quando a peça usa cartoon. |
| [foto-profunda.md](foto-profunda.md) | Foto parada que ganha profundidade e câmera, em slide de carrossel ou cena de apoio. |

## Exemplos

| Pasta | O que mostra |
|---|---|
| `exemplos/gestos-2d/` | Só 2D: gestos completos, câmera que viaja entre estações, som em cada contato. |
| `exemplos/acabamento-3d/` | Muito 3D e acabamento, com trilha composta (`trilha.py`). |
| `exemplos/carrossel-loop/` | Loop de carrossel com espelho, temperamento sóbrio. |
| `exemplos/temperamentos/` | Os mesmos gestos em sóbrio, vivo e brincalhão. |
| `exemplos/gsap/` | `SplitText`, `DrawSVG`, `MotionPath`, `MorphSVG` e `Flip` juntos, com câmera viva, na marca do consultório. |
| `exemplos/interacao-3d/` | Mão e seta do mouse em 3D tocando numa tela. |
| `exemplos/cartoon-churrasco-cena/`, `cartoon-personagens/`, `cartoon-cenarios/` | Cartoon com contorno: cena completa, folha do elenco e vitrine dos cenários. |
| `exemplos/cartoon-consultorio-volume/`, `cartoon-elenco-volume/`, `cartoon-geladeira-noite/`, `cartoon-sala-realista/`, `cartoon-consultorio-realista/` | Palito no mundo real (precisam dos modelos 3D baixados). |
| `exemplos/foto-profunda/` | Foto com profundidade (precisa de uma foto sua e do mapa gerado). |

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
