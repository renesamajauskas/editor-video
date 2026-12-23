# Cartoon (opcional): personagem de desenho em mundo 3D

Dois visuais, escolhidos no briefing. Uma peça usa um só. Peças em `editor/motion/motor/cartoon/`. Parte do código (contorno, luz, texturas, desfoque de lente) é adaptada de um projeto MIT de terceiros: o aviso está em `editor/motion/motor/cartoon/LICENCA-MIT.txt` e vai junto em toda cópia.

**Opcional.** O padrão é não usar: entra só se a pessoa pedir ou escolher no briefing. Este guia só é lido nesse caso. Os modelos 3D do Poly Haven e o Blender servem só ao cartoon realista, e o resto do editor funciona sem eles.

## Visual 1: cartoon com contorno

Mundo 3D com contorno de tinta, sombra, luz e desfoque de lente, e personagem desenhado em 2D num cartão que sempre encara a câmera.

- **Camada:** `camadaCartoon({ luz: 'day' | 'golden', solAz, montar })` em `camada.js`. Dentro de `montar(ctx)` estão `THREE`, `cena`, `camera`, `mundo(cor | textura)` (material de 2 tons) e `cartao({ altura, desenhar(g, t) })`. A função devolvida por `montar` recebe `t` e devolve `{ foco, cInf }` (desfoque: 12 a 16 no close, 0 no plano aberto).
- **Câmera:** `cameraPorChaves(chaves, { entrada, saida, mao })`. Ela anda pela distância do caminho e nunca freia a zero nas chaves. A variação vem da velocidade: `ritmo` por chave (rápido no aberto, mais lento no close) e, se o contexto pedir, `respiro` (desacelera para 55%, nunca para). Há também um balanço leve de câmera na mão. Antes de mostrar, medir a velocidade quadro a quadro: ela não pode cair e voltar a subir (o "anda, para, anda").
- **Personagem:** `desenharPalito(g, { pessoa, expr, pose, t, olhar, inclinar, troca, poseAntes })` em `palito.js`. Estilo palito: cabeça grande, tronco e cintura com volume, braços e pernas só em traço, sem orelha, sempre expressivo nos detalhes. Elenco neutro em `ELENCO`: `profissional`, `paciente`, `amiga`, `amigo`, `atleta` e `churrasqueiro`. Roupas: `camiseta`, `blazer` (com camiseta clara vira jaleco) e `kimono`. Personagem próprio da marca entra no `ELENCO`, com nome e acessórios. A troca de expressão ao longo da cena usa `estadoNoTempo(linha, t)`, que dá piscada, impulso da cabeça e braços deslizando.
- **Personagem sentado:** sempre `sentarPalito(ctx, { x, topo, borda, dir, desenhar })`. A perna é só o palito: metade deitada no assento, metade dobrada para baixo, com o mesmo comprimento da perna em pé. Nunca coxa em volume, pé ou tênis. Conferir que o quadril está no assento e que nada importante fica atrás da legenda.
- **Cenários:** `cenarios.js` tem cozinha, mesaRefeicao, consultorio, quintal, academia, escritorio, carro, mercado, rua, parque e praca. Cada um devolve `lugares`, `olhares`, `camera` (sugerida) e `animar(t)`. A cor da marca (`--destaque` do estilo) entra só em detalhe.
- **Exemplos:** `editor/motion/exemplos/cartoon-churrasco-cena/` (cena completa com câmera, sons e expressões), `cartoon-personagens/` (folha do elenco) e `cartoon-cenarios/` (um cenário por render: `cena.html?c=cozinha`).

## Visual 2: Palito no mundo real (cartoon realista)

**Nomes:** **Palito 3D** é o boneco com volume; **Palito no mundo real** é o estilo completo, boneco de desenho em ambiente realista. É uma opção de animação: só vale quando a peça usa o estilo.

O boneco de desenho dentro de um ambiente 3D com luz e materiais realistas. É o segundo visual do cartoon. O primeiro, com contorno de tinta em tudo (`camadaCartoon`), continua valendo: a escolha entra no briefing, e uma peça usa um visual só.

Peças: `editor/motion/motor/cartoon/camada-realista.js` (a camada) e `editor/motion/motor/cartoon/cenarios-realistas.js` (os ambientes). Exemplos: `editor/motion/exemplos/cartoon-sala-realista/` , `editor/motion/exemplos/cartoon-consultorio-realista/` e `editor/motion/exemplos/cartoon-geladeira-noite/` (história em 6 planos). Copie o cabeçalho (importmap) de um deles.

```js
const camada = camadaRealista({ ini: 0, fim: 5, luz: 'dia', montar: async (k) => {
  const C = await consultorio(k);
  sentarPalito(k, { ...C.assentos.profissional, desenhar: profissional });
  return (t) => { mover(k.camera, t); C.animar(t); return { foco: 4.5 }; };   // distância, em metros, do que fica nítido
} });
```

| O que | Como |
|---|---|
| Ambientes prontos | `salaDeJantar` (festa), `consultorio` e `cozinhaNoite` (geladeira que abre com `abrir(0 a 1)`; usar com `luz: 'noite'`). Devolvem `lugares`, `assentos` (consultório), `olhares`, `camera` e `animar(t)` |
| Luz | `luz: 'dia'` (neutra), `'quente'` (fim de tarde) ou `'noite'` (luar). `sol`, `ar`, `hdri` e `exposicao` trocam só uma parte |
| Boneco em pé | `k.cartao({ altura: 1.75, desenhar })` no lugar devolvido pelo ambiente, mais `k.contato(x, z)` em cada pé |
| Boneco à noite | `k.cartao({ ..., proprio: 0.2, contraluz: (t) => ({ cor, lado, forca }) })`: menos brilho próprio e um filete de luz por dentro do contorno, do lado da luz forte |
| Luz de um objeto | `k.luzMacia(new THREE.SpotLight(...), 0.07)`: geladeira, abajur, tela, com sombra macia |
| Objeto na mão | `objeto: 'celular'`, `'maca'` (com `mordidas`) ou `'caneca'`, com as poses `celular`, `provando`, `cintura`. Outras poses novas: `pensando`, `alcancando`. Expressão nova: `desejo` |
| Boca de fala | `boca: bocaNaFala(DADOS.palavras, t)` |
| Só o braço, ou pelos olhos do personagem | `bracoPalito(k, { raio })` e `mover(de, para, curva)` |
| Plano muito próximo | devolver também `abertura` (0.004 a 0.012); o padrão borra demais |
| Boneco sentado | `sentarPalito(k, ...)`, o mesmo do outro visual |
| Câmera | `cameraPorChaves`, a mesma do outro visual |
| Rascunho | `amostras: 8`. Quase duas vezes mais rápido. No vídeo final, tirar a opção (o padrão é 40). Para só conferir posição, `--quadros` |

### Palito 3D: o boneco com volume (padrão no mundo real)

A regra: **o mundo o mais realista possível, e o personagem sempre estilizado**, com corpo 3D e cara de desenho. Cor chapada, contorno preto, braço de palito e mão de bolinha. Ele existe no espaço: senta de frente para o outro, aparece de lado, de costas e de cima.

Peça: `editor/motion/motor/cartoon/palito-volume.js` (o cabeçalho tem todos os comandos). Exemplos: `editor/motion/exemplos/cartoon-consultorio-volume/` (consulta em 5 planos) e `editor/motion/exemplos/cartoon-elenco-volume/` (elenco e caminhada).

```js
const C = await consultorio(k, { frente: true }), M = C.mesa;         // poltrona de frente para a mesa
const nb = notebook(k, { x: M.x, y: M.y, z: M.z - 0.16 });            // objetos-mesa.js: notebook e mouse3d
const profissional = palitoVolume(k, { pessoa: 'profissional' }).sentar(C.frente.profissional);
// a cada quadro, depois de posicionar a câmera:
profissional.pose({ t, expr: 'feliz', tronco: 0.12, gira: [0.2, 0, 0], mao: digitar(nb, t) });
```

- Movimentos prontos: `sentar`, `emPe`, `andar`, `segurar` / `largar`, e as mãos `digitar`, `usarMouse`, `conversar`.
- O cartão 2D (`cartao`, `sentarPalito`) fica só para peça antiga e para plano em que o personagem está sempre de frente.
- **Quem conversa olha para quem escuta**, não para a câmera. A câmera é que se mexe: perfil dos dois, por cima do ombro, detalhe da mão, de cima.
- Plano de cima: esconder a luminária (`C.luminaria.visible = false`). Boné escuro já sai um tom mais claro, com gomos, para não virar mancha.
- Ainda não testado: luz `'noite'` (baixar `brilho`) e a sala de jantar e a cozinha com este boneco.

### Versão final com luz real

Rascunho no motor, aprovação, cenário calculado no Kaggle, e boneco, legenda e som por cima, aqui. A câmera se mexe à vontade: movimento de câmera vale mais que realismo extremo. Processo, tempos e limites: `editor/motion/luz-real/LEIAME.md`.

### Direção de cena

O cenário não conta a história sozinho. O exemplo da geladeira é o modelo:

- **Cada plano conta uma coisa nova**, perto de 2 segundos: lugar, desejo, objeto, celular, reação, desfecho.
- **Variar a distância e o ponto de vista:** aberto, de dentro do objeto, detalhe da mão, pelos olhos do personagem, rosto.
- **O rosto muda no fato**, não no relógio: a porta abre, o celular vibra, a palavra sai.
- **A luz participa:** algo acende ou apaga e muda o clima.
- **Objeto preso à câmera** (celular na mão): posicionar no mundo a cada quadro, como no exemplo. Filho da câmera sai borrado.
- **Tela de sistema ou app:** desenhada em código (como a tela de bloqueio do exemplo da geladeira) ou réplica feita com o código do próprio app, nunca print. Dados fictícios.

### Regras

- **Contorno preto só no boneco.** Ele é o único desenho da cena, e é isso que o destaca.
- **O boneco tem que pisar no chão:** sombra de contato em pé, e conferir se a almofada não cobre as pernas sentado.
- **Fundo atrás do rosto limpo e mais claro ou mais escuro que ele.** Braço e perna são pretos e somem em móvel preto.
- **Ambiente o mais realista que der, personagem nunca.** Poucos objetos e fundo limpo atrás do rosto. Versão final com luz real: `editor/motion/luz-real/LEIAME.md`.
- Modelos 3D: na primeira vez, com o ok da pessoa, `node editor/motion/modelos/polyhaven/baixar.mjs` (perto de 110 MB). Modelo novo: só do Poly Haven ou do ambientCG (CC0), sem marca de fabricante nem texto visível, anotado em `editor/motion/modelos/polyhaven/LICENCAS.md`.
- Objeto com texto se faz por código.
- **Tempo:** perto de 45 segundos de render por segundo de vídeo na qualidade final (notebook comum). Aprovar movimento e atuação no rascunho antes.
- Conferir em tamanho cheio. A folha de quadros esconde defeito de apoio e de contraste.
