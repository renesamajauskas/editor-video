# Foto com profundidade

Peça: `editor/motion/motor/foto-profunda.js`. Exemplo: `editor/motion/exemplos/foto-profunda/cena.html`. Uma foto parada vira cena com câmera: o que está perto anda mais que o fundo. Serve para slide de carrossel em vídeo e para cena de apoio do Reel.

## Como fazer

1. Uma vez por computador, com o ok da pessoa para o download: `npm install` na pasta `editor/motion/profundidade/` (perto de 380 MB). O modelo, de 95 MB, baixa no primeiro uso.
2. Gerar o mapa: `node editor/motion/profundidade/gerar.mjs <foto>` (da pasta `editor-video`). Sai `<foto>-prof.png` ao lado. A foto não sai do computador.
3. Na cena, carregar `motor.js`, `legenda.js`, `modelos.js` e `foto-profunda.js`, nessa ordem:

```js
fotoProfunda({ ini: 0, fim: 5, foto: 'mesa.jpeg', movimento: 'aproximar', alvo: [0.45, 0.35], chega: ['comer', 2.1] })
```

| Opção | O que faz |
|---|---|
| `movimento` | `aproximar` (emoção, decisão), `afastar` (revelar o todo), `lado` (só dar vida, quase imperceptível) |
| `alvo` | `[x, y]` na tela, de 0 a 1: para onde a câmera vai. Também decide o que fica firme |
| `chega` | instante ou palavra em que o movimento termina; depois fica só a deriva |
| `corte` | que parte da foto fica quando ela não tem a proporção da tela |
| `dose` | 0 a 1. O padrão, 1, já é leve e é o limite conferido |
| `entrada`, `saida` | segundos de aparecer e sumir; o padrão é corte seco |
| `naFrente` | a foto cobre os elementos da cena; o padrão é ficar atrás deles |

## Regras

- Foto de pessoa ou ambiente. Tela do produto não: distorce texto e interface.
- A foto precisa ter frente e fundo. Foto chapada só dá zoom.
- Foto com pelo menos 1,3 vez a largura da tela depois do corte, porque a câmera aproxima até 1,3 vez.
- Conferir em tamanho cheio, no começo e no fim do movimento: contorno da pessoa, mãos, objetos finos, linhas retas de mesa e janela. A folha de quadros é pequena e esconde o defeito. Se quebrar, baixar a `dose`.
- A foto fica parada por dentro: ninguém pisca nem mexe. Passando de uns 5 segundos, aparece que é foto.
- Foto de pessoa real só com autorização por escrito. Foto de paciente, nunca.
- Modelo: só o Depth Anything V2 Small (Apache 2.0). Base e Large não permitem uso comercial.

Adaptado do depthshot.js do repositório cinematic-skills (AustinZ21, licença MIT).
