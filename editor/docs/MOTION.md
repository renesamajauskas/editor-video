# motion: peças animadas do editor

Toda animação sai do mesmo motor, em `editor/motion/`. A animação é uma página HTML; o motor pinta cada instante dela, fotografa quadro a quadro e monta o MP4. Nada depende do relógio, então o vídeo sai liso em qualquer computador.

Quem usa: o editor dos Reels (`editor/docs/PROCESSO.md`), slides em vídeo de carrossel, story, anúncio e qualquer peça nova com movimento. Nunca criar outro motor ou outro programa de render dentro da pasta de um post.

Abaixo, `<motor>` = `editor/motion`.

## 0. Nem tudo sempre

O motor tem muita coisa (gestos com física, câmera, 3D, grão, brilho, glitch, varridas, track matte, trilha composta). **Cada peça usa só o que o contexto pede**, e cada técnica entra com um motivo que cabe numa frase. Um vídeo só com 2D, gestos bem feitos e som casado é tão válido quanto um cheio de 3D. Os exemplos em `<motor>/exemplos/` são um catálogo: cada peça escolhe o que usa.

Antes de produzir, proponha ao especialista e espere a aprovação:

- **Temperamento:** sóbrio, firme, vivo ou brincalhão (`temperar()` em `motor/gestos.js`), pela marca e pelo assunto.
- **Técnicas:** só as que servem, cada uma com o motivo.
- **Som:** sem música, fundo rápido sob a voz ou trilha composta para a peça. A música nunca é acelerada nem esticada para caber nos cortes; a edição cai na grade dela.

Os detalhes ficam em capítulos, lidos só quando a peça usa aquilo: `editor/docs/motion/LEIA-ANTES.md`.

## 1. Antes de gerar vídeo

Na raiz do editor: `python editor/verificar.py --se-preciso`. Se faltar algo, rode `python editor/verificar.py --instalar`.

## 2. Como uma cena funciona

Ponto de partida: copie `<motor>/modelo-cena.html` (Reels) ou `<motor>/exemplos/interacao-3d/cena.html` (carrossel, com 3D) para a pasta da peça.

- **Tamanho:** a cena define `window.TELA = { w, h }` antes de carregar o `motor.js`. Carrossel: `{ w: 1080, h: 1440 }`. Reels e story: `{ w: 1080, h: 1920 }`, que é o padrão. A legenda falada é desenhada para a largura de 1080.
- **Sem gravação:** `window.DADOS = { video: null, audio: null, fps: 30, duracao: <segundos> }`.
- **Tempo puro:** tudo é função do instante `t`. Sem `setTimeout`, relógio, `Math.random` ou estado entre quadros.
- **Caminhos:** em peça fora de `editor/`, use caminhos a partir da raiz do projeto (`/<motor>/motor/motor.js`). O render só entrega à cena arquivos de `editor/`, `videos/`, `assets/` e `marca/`.
- **Marca:** `<motor>/motor/estilos/consultorio.css` segue `marca/design.md`. O `09-motion-graphics.py` regrava esse arquivo; em peça fora do editor, rode antes `python calibrar-editor-video.py`.
- **Peças prontas:** `motor/modelos.js` (título, lista, cartão, contador, fichas, citação, fecho), `motor/gestos.js` (curvas, cadeia de gestos, câmera, temperamento), `motor/efeitos.js` (grão, brilho, glitch, varridas, track matte, paralaxe), `motor/tres.js` e `motor/tres-objetos.js` (3D: celular, objetos, texto 3D, bloom).
- **60 fps:** `window.DADOS.fps = 60` deixa o movimento mais liso; o render demora o dobro.

## 3. Revisar e gerar

Da raiz do editor:

```
node <motor>/render.mjs <pasta>/cena.html --quadros 0,1.5,3,6
node <motor>/render.mjs <pasta>/cena.html
```

Primeiro a folha de quadros (`folha.jpg`): conferir texto cortado, sobreposto ou ilegível antes de mostrar ao especialista e antes de gerar o vídeo inteiro (`previa.mp4`). Se a cena declara `window.CHECAR = () => checarCadeia([...])`, a folha também lista os avisos de encadeamento dos gestos.

## 4. Regras de motion

- **Primeiro quadro:** o Instagram mostra o primeiro quadro enquanto a pessoa desliza. Decida peça a peça o que ele mostra e diga ao especialista.
- **Som:** no carrossel o vídeo costuma tocar sem som, então nada importante depende do áudio. No Reels o som faz parte.
- **Slide inteiro ou só o centro:** a cena pode ocupar o slide todo ou animar só o elemento central (esquema, gráfico, ícone). No segundo caso o MP4 continua no tamanho do slide, com título, texto, fundo e rodapé parados.
- **Texto:** quando o vídeo explica o que acontece na tela, as frases entram perto da ação e no momento dela, sem caixa fixa por cima.
- **Gráficos:** eixos, rótulos e legenda ficam fixos; só os dados se movem.
- **Telas de aplicativo:** recriadas por código, sempre com dados fictícios. Nunca usar print com dado de paciente.
- **Sem travessão e sem emoji** no texto da peça; ícones de traço fino (Lucide).

## 5. Mão e seta do mouse em 3D

Peças `mao3d`, `pinca3d` e `seta3d` de `motor/interacao3d.js`. Mão para tela de celular, seta para tela de computador. Basta dizer o instante e o pixel: `{ t, x, y }`.

- **Toque:** `{ t, x, y }`. **Arraste:** acrescente `ate: { x, y }, dur`. **Pinça (zoom):** `pinca: 'abrir' | 'fechar', dur`, com (x, y) entre os dois dedos. A mão se transforma sozinha entre um gesto e outro. O zoom do que está na tela a cena anima junto.
- **Padrão:** mão com luva branca, `escala: 1.5`, toque sutil. Toque forte parece uma dedada: só aumentar se pedirem. `acabamento: 'pele' | 'marca'` muda a cor; `modelo: 'b'` é a mão de pele fotográfica, sem pinça.
- A cena com 3D precisa do `importmap` do Three.js e de `<script type="module">`: copie do exemplo.
- Modelo 3D baixado de fora só entra com a licença conferida.

## 6. Cartoon (opcional): personagem de desenho em mundo 3D

O padrão é não usar. Entra só se a pessoa pedir ou escolher no briefing; a IA pode sugerir como uma das opções, com o motivo, mas não põe por conta própria. Quem não usa pode ignorar esta seção e não precisa baixar nem instalar nada dela. Guia completo: `editor/docs/motion/cartoon.md`. Dois visuais, um por peça:

- **Cartoon com contorno** (`motor/cartoon/camada.js`): mundo 3D desenhado, personagem palito em cartão que encara a câmera.
- **Palito no mundo real** (`motor/cartoon/camada-realista.js`): ambiente o mais realista possível e o boneco sempre desenho, agora com volume (`palito-volume.js`).

Regras que valem nos dois:

- **Câmera:** `cameraPorChaves`, que nunca freia a zero nas chaves. Antes de mostrar, medir a velocidade quadro a quadro: ela não cai e volta a subir.
- **Elenco neutro** (`ELENCO` em `motor/cartoon/palito.js`): profissional, paciente, amiga, amigo, atleta, churrasqueiro. Personagem próprio da marca entra ali, com nome e acessórios.
- **Quem conversa olha para quem escuta.** Olhar para a câmera só quando fala com quem assiste. O boneco pisa, senta, segura e faz sombra.
- **Sentado:** sempre `sentarPalito`. A perna é o palito, metade no assento e metade dobrada; nunca coxa em volume nem pé.
- **Modelos 3D do Poly Haven:** não vêm no pacote. Na primeira peça realista, peça o ok e rode `node editor/motion/modelos/polyhaven/baixar.mjs` (perto de 110 MB, da pasta `editor-video`).
- **Luz real** (Blender, no computador ou no Kaggle) é opcional e só na versão final, depois do rascunho aprovado: `editor/motion/luz-real/LEIAME.md`. Senha e chave do Kaggle nunca passam pela IA.

## 7. Direção: pensar como diretor de cinema

O centro é **a história que a peça conta**, não quem aparece nela. Nunca forçar a presença de uma pessoa onde a história não pede.

A IA tem liberdade para propor cena, metáfora, personagem, enfeite, som e transição sem esperar pedido. O que não passa é a coisa colocada só para preencher. Cada elemento passa por 4 testes:

1. **Conta a história:** serve ao que a peça diz naquele trecho.
2. **Encaixa no todo:** conversa com o que veio antes e com o que vem depois (mesmo mundo visual, mesma lógica). Não é uma ilha.
3. **É plausível:** faz sentido no mundo da peça e para quem assiste.
4. **Na medida:** enfeite pode, exagero sem motivo não. Se tirar o elemento e a peça não perder nada, ele era ruído.

Exemplos do que costuma não passar: etiqueta com frase só para ocupar a tela, diálogo inventado pouco crível, som cômico em assunto sério, efeito sonoro repetindo o que a música já faz, fecho que escurece e apaga a chamada.

- **Tempo:** cada elemento entra na palavra (ou na batida) que ele representa e sai quando o assunto acaba. Nada aparece antes da fala.
- **Espaço:** usar a tela inteira dentro da área segura. Legenda nunca sobre o rosto; quem fala continua bem visível.
- **Fecho:** a última tela fica acesa até o último quadro, a não ser que a história peça outra coisa.
- **Revisar em movimento:** quadros a cada 0,5 s em cada entrada, ou trechos do vídeo. A folha com um quadro por cena não mostra atraso, buraco nem espera.

## Linguagem

Responder em português simples: o que muda para quem vê a peça e a recomendação.
