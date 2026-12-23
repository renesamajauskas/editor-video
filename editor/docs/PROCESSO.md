# Processo de edição

Mapa do processo inteiro, do vídeo gravado (ou só de uma ideia) até o arquivo final. É a base para
transformar o projeto numa skill que possa ser levada para outros projetos (ou vendida).

Cada vídeo tem a sua pasta, `videos/<nome>/`, e cada etapa acha a saída da anterior só pelo nome do
vídeo (veja `editor/etapas/pastas.py`). Os comandos abaixo rodam de dentro de `editor/etapas/`
(os do motor, `node editor/motion/...`, da raiz do projeto).

Este arquivo explica os comandos. A ordem do trabalho e o que a pessoa aprova estão em [FASES.md](FASES.md); o que
faz um vídeo bom, em [CRITERIOS.md](CRITERIOS.md).

## Visão geral

```
                    gravação                                   sem gravação
                       │                                             │
 01 áudio → 02 transcrição → 03 silêncios → 04 erros → 05 cortes      │
            → 06 áudio → 07 ritmo (opcional)                         │
                       │                                             │
          ┌────────────┴────────────┐                                │
   A. legenda pura           B. com animação                 C. só animação
   08 SRT (opcional)         09-motion-graphics              09-motion-graphics
   09-adicionar-legendas     (briefing, cenas, render)       --sem-video
   10 música                 --musica (chama o 10)           --musica
          │                         │                                │
   FINAL-legenda.mp4         FINAL-motion.mp4                FINAL-motion.mp4
   (+ -com-musica)           (+ -com-musica)                 (já com música)
```

## Antes de gravar: enquadramento para vídeo falado em tela cheia

Quando o vídeo for de pessoa falando direto para a câmera em tela cheia (Reels 9:16, sem recortes ou tela dividida), o enquadramento certo na gravação evita ter que dar zoom depois e libera espaço para legendas e cards sem cobrir rosto nem botões do Instagram:

- **Olhos na linha dos 33,5% (terço superior):** posicione a câmera deixando um respiro bom acima da cabeça (a faixa de `13%` a `23%` fica livre para cards) e enquadrando até o peito e as mãos.
- **Legendas entram na faixa central (`y: 'fala'`):** `52%` no Reels orgânico (ou `47%` em anúncio pago), logo abaixo do queixo.
- **Cards, prints e gráficos:** entram na caixa acima da cabeça (`13%` a `23%` no orgânico / `14%` a `24%` em anúncio) ou na altura das mãos (`58%` a `76%` no orgânico / `52%` a `65%` em anúncio), sempre centralizados e livres da coluna de botões da direita (`13%`).

## Gravação em várias tomadas: etapa 00

Quando a pessoa gravou em vários arquivos, a 00 faz o papel da 01 à 04 (extrai, transcreve, escolhe e
corta) e entrega direto para a 05.

1. **Confira se chegou tudo** antes de montar: pergunte quantos arquivos são e veja se o roteiro está coberto.
2. `python 00-montar-tomadas.py <nome> --preparar "<pasta das gravações>"` transcreve cada tomada e escreve
   `partes/transcricao.md`, com as falas numeradas. A pessoa escolhe pelos números o que entra e o que sai.
3. A IA escreve `montagem.json` (formato no início do script): trechos e, em `ritmo`, as pausas e velocidades.
4. **Ritmo:** `python analisar-ritmo.py --audio <tomada>.mp3 --transcricao <tomada>.json` lê a fala sílaba
   por sílaba e pausa por pausa (duração, intensidade, altura, timbre) e aponta hesitação e firmeza. Como
   interpretar: [RITMO.md](RITMO.md). Com isso a IA propõe um plano e a pessoa aprova.
   Ponto de partida: pausa de 0,14 s dentro da ideia, 0,26 s em fim de frase, 0,22 s nas emendas, 0,5 a 0,6 s
   antes da informação mais importante, velocidade de 1,05 a 1,12 só nas frases arrastadas.
5. `--simular` mostra os cortes; `--ouvir` gera `provas/montagem.m4a` e avisa palavra que sumiu. Corrija e
   repita: a montagem do vídeo demora bem mais que a prova.
6. Com a prova aprovada de ouvido, rode sem opção e siga para a 05.

Pausa inserida congela a imagem: não use com o rosto em close no gancho.

## Parte comum (vídeo gravado): etapas 01 a 07

| Etapa | Comando | O que faz | Saída | Quem decide |
|---|---|---|---|---|
| 01 extrair áudio | `python 01-extrair-audio-do-video.py <nome>` (ou um arquivo com `--mover`) | tira o MP3 do vídeo original | `audio/<nome>.mp3` | automático |
| 02 transcrever | `python 02-transcrever-audio.py <nome>` | Parakeet TDT 0.6B v3 (onnx_asr, local): texto e tempo de cada palavra | `transcricoes/<nome>.json` e `.txt` | automático, mas **conferir** (veja "Armadilhas") |
| 03 remover silêncios | `python 03-remover-silencios.py <nome>` | corta as pausas maiores que `--silencio-minimo`, com margem | `etapas/03-sem-silencio/` | automático |
| 04 remover erros | `python 04-remover-erros.py <nome> --sugerir`, depois `python 04-remover-erros.py <nome>` | corta repetições, falsos começos e gaguejadas listados em `analise-erros.json`; ajusta cada corte ao ponto mais silencioso | `etapas/04-sem-erros/` | **IA monta a análise, a pessoa valida de ouvido** |
| 05 suavizar cortes | `python 05-suavizar-cortes.py <nome>` | punch-in/out, micro-crossfade de áudio, J/L-cut; detecta o rosto | `etapas/05-suavizados/` + `relatorio-transicoes.json` | automático |
| 06 tratar áudio | `python 06-tratar-audio.py <nome>` | passa-alta, DeepFilterNet (ruído), equalização de voz, compressor, -16 LUFS. `--comparar-timbres 30 20` gera provas de timbre (a partir do segundo 30, com 20 s) e `--timbre` aplica o escolhido | `etapas/06-audio-tratado/` | automático; **o timbre a pessoa escolhe de ouvido** |
| 07 ajustar ritmo | `python 07-ajustar-ritmo.py <nome>`, depois `--aplicar` | acelera trechos arrastados e desacelera atropelados (opcional) | `etapas/07-ritmo/` + `relatorio-ritmo.json` | **a pessoa aprova** pelos comparativos |

Depois do 05 e do 07, os tempos das palavras mudam: o 08, o 09 e o motion remapeiam a transcrição do 04
pelas emendas do 05 e pelo mapa do 07. Por isso a transcrição de referência é sempre a do 04.

## Caminho A: legenda pura

| Etapa | Comando | O que faz |
|---|---|---|
| 08 gerar legenda | `python 08-gerar-legenda.py <nome>` | SRT agrupado em frases (opcional; também serve como faixa de legenda) |
| 09 adicionar legendas | `python 09-adicionar-legendas.py <nome> --estilo destaque` | grava a legenda no vídeo, palavra a palavra. Estilos: `destaque`, `palavra`, `karaoke`, `revelacao`, `tarja`, `caixa`, `palavras-chave`, `classica` e `faixa` (não queima: vira faixa que o player liga e desliga). Escolha e conferência: [LEGENDAS.md](LEGENDAS.md); `comparar-legendas.py` mostra estilos lado a lado. `--formato reels-organico` mantém a legenda fora do que a interface cobre; `--altura auto` põe a legenda abaixo do rosto; `--limite 8` faz uma prévia |
| 10 adicionar música | `python 10-adicionar-musica.py <nome>` (`-m outra.mp3`, `-m gerada`) | música de fundo com ducking sob a voz, equalização e volume final normalizado |

Saídas: `FINAL-legenda.mp4` e `FINAL-legenda-com-musica.mp4` (no tamanho do original, 4K se gravado em 4K).
O 10 usa o vídeo final mais recente; quando há o de legenda e o de animação, `--de legenda|motion` escolhe.

## Caminho B: com animação (vídeo gravado)

1. **Preparar:** `python 09-motion-graphics.py <nome> --preparar` gera `videos/<nome>/motion/dados.js` (palavras com os
   tempos do vídeo final, caixa do rosto), `roteiro.txt` (a fala com os tempos e as pausas) e uma
   `cena.html` inicial, só com a legenda.
2. **Briefing** (`editor/docs/BRIEFING.md`): a IA lê o roteiro inteiro e faz no máximo 2 rodadas de perguntas
   com opções prontas (intenção, sensação, quantidade de animação, música; direção visual com 3 propostas
   e o que evitar), consultando `projeto/historico-estilos.md` para não repetir. Depois mostra o
   **roteiro de cenas** (tempo, fala, tratamento, modelo ou cena nova) junto do rascunho em blocos simples e
   espera a aprovação.
3. **Cenas:** a IA escreve `videos/<nome>/motion/cena.html` combinando o motor (`editor/motion/motor/`): modelos
   prontos (`modelos.js`: etiqueta, carimbo, título, lista com morph, cartão, contador, fichas, citação,
   fecho), cenas novas, um estilo (`motor/estilos/`: vibrante, calmo, laboratório ou um novo, com fontes,
   fundo e legenda próprios), 3D quando faz sentido (`motor/tres.js`), legenda cinética (`legenda.js`)
   e efeitos sonoros conforme o mapa de som aprovado (`editor/docs/BRIEFING.md`; o som de dados sai de
   `somDosDados`, e os demais são cues de `editor/motion/sfx.mjs` ou arquivos de `assets/sound-effects/`).
4. **Revisão:** `python 09-motion-graphics.py <nome> --folha 3,18.5,42` gera `previas/folha-motion.jpg`
   (um quadro por cena). A IA olha a folha, corrige o que estiver sobreposto, cortado ou ilegível, e
   mostra à pessoa. A folha também avisa texto cortado, fora da área segura ou sem contraste. Para acertar o
   ritmo, a prévia ao vivo: `node editor/motion/render.mjs videos/<nome>/motion/cena.html --previa`. `--limite 30` gera uma prévia de vídeo dos primeiros segundos.
5. **Render:** `python 09-motion-graphics.py <nome>` gera o `FINAL-motion.mp4` (1080x1920, voz + efeitos).
6. **Música:** `--musica --estilo-musica lofi|calmo|vibrante` cria um fundo rápido sob a voz
   (`editor/motion/musica.py`, andamento fixo), grava `videos/<nome>/motion/grade.js` (as animações usam
   para cair na batida) e chama o 10, que gera o `FINAL-motion-com-musica.mp4`. Para trilha composta para
   a peça, use `--trilha trilha.py` (com `editor/motion/compor.py`) ou `--trilha faixa.wav` (faixa nova feita
   fora). A música nunca é acelerada nem esticada para caber nos cortes: a edição cai na grade dela.
7. **Registro:** respostas e roteiro no `briefing.md`, na pasta do conteúdo; uma linha em
   `projeto/historico-estilos.md`.

## Caminho C: só animação (sem gravação)

1. `python 09-motion-graphics.py <nome> --preparar --sem-video --duracao 60` cria a pasta e um
   `dados.js` sem vídeo base nem palavras.
2. Briefing: duração, nível do conteúdo (leigo, intermediário, técnico), direção visual, música; o
   roteiro de cenas é escrito do zero, a partir do pedido.
3. Trilha composta para a peça (`videos/<nome>/motion/trilha.py` com `editor/motion/compor.py`, ou faixa nova
   feita fora). Cenas marcadas em compassos (`compasso(n)`) na grade dela: toda troca de cena cai na
   música. Textos curtos, uma ideia por tela. Para 60 fps, `--fps 60` no passo 1.
4. `python 09-motion-graphics.py <nome> --trilha trilha.py` gera o `FINAL-motion.mp4` já com a música (sem
   voz, então sem ducking; volume normalizado em -16 LUFS).

## Entrega: etapa 11

`videos/<nome>/` é só a bancada. O que a pessoa pode precisar depois vai para a pasta do conteúdo
(`entregas/AAAA-MM-<nome>/`), criada se não existir:

- `python 11-entregar.py <nome> --fase fala` quando a fala está pronta: transcrição (texto corrido, por tempo e
  `legenda.srt`), voz tratada, voz original e o vídeo sem animação.
- `python 11-entregar.py <nome> --fase rascunho --video previas/previa-motion.mp4`, com o rascunho aprovado.
- `python 11-entregar.py <nome> --fase final` com o vídeo aprovado: cria `v1`, `v2`..., separa a música e o áudio
  final, refaz o índice `ARQUIVOS.md` e mede o arquivo pronto: volume entre -17 e -13 LUFS, pico até -0,5 dBTP
  e clarões (a tela acendendo por poucos quadros). Fora disso, só avisa.

Se a pasta do roteiro tem outro nome, use `--reel AAAA-MM-tema`.

## Fechamento: efeitos, limpeza e postagem

A ordem e o que perguntar estão no fim do [FASES.md](FASES.md). Os comandos:

- `python efeitos.py <nome>`: lê o `efeitos.md` da pasta do conteúdo, monta uma folha de 8 quadros por efeito em `efeitos/`
  e refaz `projeto/catalogo-efeitos.md`, com os efeitos de todos os vídeos.
- `python limpar.py`: o tamanho de cada bancada. `python limpar.py <nome>`: confere e simula. Com `--confirmar`, copia as
  gravações para `gravacoes/` e o código, os cortes e as imagens usadas para `edicao/bancada/`, compara as cópias e manda a
  bancada inteira para a Lixeira (no Mac e no Linux, para `_lixeira/`), em uma pasta só, com um script que devolve tudo.
  Recusa se faltar algo, se um arquivo não abrir, se o Acabamento não estiver aprovado, se a bancada foi mexida há menos
  de 30 minutos ou se houver nela um arquivo `.nao-limpar`.
- `python limpar.py <nome> --reabrir`: traz a bancada de volta, sem escrever por cima do que existe.
- `python limpar.py --teste teste-<nome>`: descarta uma bancada de teste, que não tem pasta de conteúdo.
- `python arquivar-post.py <pasta do conteúdo> --data DD/MM/AAAA --final v2/<arquivo>.mp4`: depois da postagem, simula a
  arrumação da pasta (dia no nome, `final/` e `versoes/`) e corrige os caminhos nos textos. Com `--confirmar`, faz.

## Peças do projeto

```
editor-video/
├── editor/                    o editor
│   ├── etapas/                00 a 11 (Python) e pastas.py (onde fica cada arquivo)
│   ├── motion/                render.mjs, musica.py, compor.py, sfx.mjs, modelo-cena.html, motor/, exemplos/,
│   │                          modelos/ (3D), profundidade/ (foto com profundidade), luz-real/ (Blender e Kaggle)
│   ├── docs/                  PROCESSO.md (este), FASES.md, CRITERIOS.md, BRIEFING.md, LEGENDAS.md, RITMO.md, DESEMPENHO.md, MOTION.md, motion/ (capítulos)
│   ├── requirements.txt       dependências do Python
│   └── package.json           dependências do Node (node_modules/ fica aqui)
├── assets/
│   ├── soundtracks/           trilhas do autor do editor (livres)
│   └── sound-effects/         codigo/, earshot/ e kenney-*/ (livres); mixkit/ e pixabay/ (só locais)
├── ferramentas/               programas de terceiros: deep-filter.exe
├── projeto/                   o que é deste projeto: vocabulario.md, historico-estilos.md, catalogo-efeitos.md
└── videos/<nome>/             um vídeo por pasta (com motion/ quando há animação)
```

| Onde | O quê |
|---|---|
| `editor/etapas/` | as etapas 00 a 11, `analisar-ritmo.py` (lê a fala sílaba por sílaba), `analisar-musica.py` (BPM real, encaixe de virada e geração de `grade.js` com bandas grave/médio/agudo para músicas externas), `estudar-referencia.py` (comparador A/B de vídeos de referência e grade cega de primeira impressão no mudo), `criar-som.py` (cria ou ajusta efeitos via `earshot` opcional e gera `escolher-som.html` com trecho leve do vídeo sincronizado), `ouvir-mix.py` (sala de audição A/B com loudness igualado, troca sem piscar, modo alto-falante de celular e stem só de efeitos), `auditar-video.py` (audita o MP4 decodificado: Rec.709 bitstream vs. container, cadência PTS, flashes de 1 quadro, blocos pretos de WebGL, ritmo visual, tiras de emendas, slit-scan 1:1 e player A/B `--html`), `auditar-som.py` (mede loudness/pico, fase mono, bordas, sincronia nativa dos `CUES` e folha visual via `earshot` opcional), `desempenho.py` (ajusta ao computador), `pastas.py` (raiz do projeto, pastas do editor, assets, ferramentas e de cada vídeo) e `limpar.py` (manda os vídeos intermediários de um vídeo finalizado para a Lixeira; só simula sem `--confirmar`) |
| `editor/verificar.py` | confere e instala o ambiente; `--se-preciso` responde numa linha se este computador já foi verificado (impressão digital da máquina em `editor/.ambiente.json`) |
| `editor/motion/render.mjs` | render das cenas: servidor HTTP local, Chromium sem janela (Playwright), um processo por parte, print em JPEG, placa de vídeo quando houver (cai sozinho no software) |
| `editor/motion/motor/` | motor das cenas: `motor.js` (molas, trilhas, câmera do vídeo, grade de batidas, `montar`), `legenda.js`, `modelos.js`, `gestos.js`, `efeitos.js`, `tres.js` e `tres-objetos.js` (3D), `gsap-ponte.js` (GSAP), `cartoon/` (opcional: personagem de desenho em mundo 3D), `foto-profunda.js`, `base.css`, `estilos/` |
| `editor/motion/modelos/polyhaven/` | `baixar.mjs` baixa, com o ok da pessoa, os modelos 3D CC0 do cartoon realista (não vêm no pacote) |
| `editor/motion/profundidade/` | `gerar.mjs` cria o mapa de profundidade de uma foto (pacote próprio, instalado só quando usado) |
| `editor/motion/luz-real/` | versão final do cartoon realista com luz calculada no Blender, aqui ou no Kaggle (`LEIAME.md`) |
| `editor/motion/musica.py` | música sintetizada (lo-fi, calma, vibrante) no ritmo da edição |
| `editor/motion/sfx.mjs` | 61 efeitos sonoros sintetizados; também mistura arquivos de som |
| `editor/motion/modelo-cena.html` | cena inicial copiada pelo `--preparar` |
| `editor/docs/BRIEFING.md` | perguntas antes de criar as cenas |
| `assets/sound-effects/` | efeitos sonoros: de código, `earshot/` (19 sons curados livres para redistribuição), Kenney (CC0), Mixkit, Pixabay; `LEIAME.md` com licenças e registro de downloads |
| `assets/soundtracks/` | trilhas próprias (`soundtrack-lofi-flat.mp3` é a padrão do 10; `soundtrack-lofi.mp3`), criadas pelo autor do editor |
| `ferramentas/deep-filter.exe` | DeepFilterNet (redução de ruído do 06) |
| `projeto/vocabulario.md` | termos que a transcrição costuma errar (do negócio do usuário) |
| `projeto/historico-estilos.md` | estilos já usados nos vídeos deste projeto (o briefing lê para não repetir) |
| `projeto/catalogo-efeitos.md` | efeitos já usados, com folha de quadros e como refazer (criado pelo `efeitos.py`) |

## Armadilhas

- **Idioma na transcrição:** em pedaço longo o modelo pode passar para o inglês. O 02 já corta nas pausas, em
  pedaços de até 6 s. Uma vogal esticada no ponto de corte pode sair como palavra dobrada.
- **Timbre:** compare sempre no mesmo volume; o mais alto parece melhor.
- **Transcrição (02):** não registra hesitações ("ãh") nem vogais esticadas; só o início de cada palavra
  é confiável (palavras curtas têm duração fixa de ~0,08 s). Nos primeiros 30 s de um vídeo novo, o
  modelo às vezes traduz ou inventa: conferir o início. Revisar com `projeto/vocabulario.md`.
- **Erros (04):** o `--sugerir` lista vários candidatos; conferir todos os que ficam entre as palavras
  vizinhas ao erro, não só o primeiro. A IA não ouve: gerar prévias curtas de áudio (variações de corte)
  e pedir a validação da pessoa antes de refazer a cadeia 04 → 10.
- **Tempos das palavras:** o fim de uma palavra antes de uma pausa vem esticado (ex.: "fase." terminando
  3,5 s depois). Nas cenas, ancore sempre no início da palavra (`P('palavra', perto).i`).
- **Cenas:** nunca use `visibility` nos filhos para esconder (um filho `visible` fura o `hidden` do pai):
  use `display` (`mostrar()`). Tudo tem que ser função pura do tempo `t` (nada de relógio, `Math.random`
  ou estado entre quadros), senão o render paralelo quebra.
- **Música gerada:** a cena relê a grade depois de gerar a música; se os momentos fortes mudarem, a
  música é gerada de novo (a 09 já faz isso). Num vídeo só de animação, a grade é regular a partir do zero.
- **Revisão:** sempre gerar e olhar a folha de quadros antes do render completo; a IA não ouve música
  nem efeitos: a pessoa avalia o som.
- **Variedade:** sem uma direção visual, a IA tende a repetir o último estilo ou só trocar a paleta. O
  briefing e o histórico de estilos existem para evitar isso.

## Licenças

| Item | Pode ser redistribuído? |
|---|---|
| scripts, motor, modelos e estilos do editor | sim |
| Three.js (MIT), Playwright (Apache 2.0), fontes Archivo, Instrument Serif, JetBrains Mono, Space Grotesk (OFL) | sim, com os arquivos de licença |
| DeepFilterNet (MIT/Apache 2.0) | sim, com o aviso de licença |
| Parakeet TDT 0.6B v3 (NVIDIA, CC-BY-4.0) | uso comercial permitido, **com crédito à NVIDIA** na documentação; o modelo é baixado na instalação |
| FFmpeg (a versão instalada é GPL) | **não embutir**: o comprador instala |
| sons de código, `earshot/` (renderizados via [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot), MIT / modelos CC0) e Kenney (CC0) | sim (o pacote `earshot` em si é opcional e não vai embutido) |
| sons do Mixkit e do Pixabay | **não** (as licenças proíbem distribuir dentro de ferramenta ou template) |
| `assets/soundtracks/` (trilhas lo-fi) | sim: criadas pelo autor do editor, livres para uso |
| Mãos 3D (CC0) e seta do mouse (Lucide, ISC) | sim, veja `editor/motion/modelos/mao/LEIAME.md` |
| GSAP (licença padrão da GSAP, gratuita) | não vai no pacote: instalado pelo `verificar.py --instalar` |
| postprocessing (Zlib) | não vai no pacote: instalado pelo `verificar.py --instalar` |
| Código do cartoon adaptado de projeto MIT | sim, com `editor/motion/motor/cartoon/LICENCA-MIT.txt` |
| Auditoria pós-render, sala A/B, comparador de referências, análise de música externa, render retomável, alinhamento de ataque, transições e curvas de continuidade adaptados de [Leonxlnx/cinetic](https://github.com/Leonxlnx/cinetic) (MIT) | sim (código adaptado em `auditar-video.py`, `auditar-som.py`, `ouvir-mix.py`, `estudar-referencia.py`, `analisar-musica.py`, `sfx.mjs`, `render.mjs`, `motor.js`, `gestos.js` e `efeitos.js`) |
| Foto com profundidade, adaptada do cinematic-skills (MIT); Depth Anything V2 Small (Apache 2.0) | código sim, com `editor/motion/profundidade/LICENCA-cinematic-skills.txt`; o modelo é baixado no primeiro uso |
| Modelos e luz de sala do Poly Haven (CC0) | não vão no pacote: cada computador baixa com `baixar.mjs`; lista em `editor/motion/modelos/polyhaven/LICENCAS.md` |
| Blender (GPL) | **não embutir**: instalado só por quem usa a luz real |

## Marca, formatos e interação 3D

- `projeto/identidade.py` lê `marca/design.md` a cada execução: define cores, fonte, fonte de ênfase e estilo preferido da legenda (09-adicionar-legendas) e regrava `editor/motion/motor/estilos/consultorio.css` (09-motion-graphics). Com o design pendente, valem os padrões neutros. Arquivos .ttf ou .otf em `marca/fontes/` dispensam instalar a fonte no computador.
- A tela da cena segue `window.TELA` (padrão 1080x1920).
- `editor/motion/motor/interacao3d.js` traz mão e seta do mouse em 3D; modelos em `editor/motion/modelos/mao/`, exemplo em `editor/motion/exemplos/interacao-3d/`. Regras em `editor/docs/MOTION.md`.
- O render serve à cena apenas `editor/`, `videos/`, `assets/` e `marca/`.
