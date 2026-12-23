# Briefing de motion graphics

Roteiro que a IA segue **antes** de escrever a `cena.html` de um vídeo (etapa `09-motion-graphics.py`).
Objetivo: chegar a um estilo próprio para cada vídeo com o mínimo de perguntas. O usuário só escolhe
entre opções; quem propõe é a IA.

## Regras

- **No máximo 2 rodadas de perguntas antes do roteiro de cenas.** Cada pergunta vem com opções prontas
  (múltipla escolha) e uma recomendação marcada. Nunca faça pergunta aberta sem dar opções.
- **Leia antes de perguntar.** Rode `python editor/etapas/09-motion-graphics.py <nome> --preparar`
  e leia o `roteiro.txt` inteiro. Pergunte só o que a fala não responde, e já traga a sua leitura
  ("pelo roteiro, o tom é acolhedor: confirma?").
- **Nunca repita o último vídeo.** Leia o `projeto/historico-estilos.md` e proponha direções diferentes
  das últimas 3. Se o usuário quiser repetir um estilo, ele pede.
- **Nada de acabamento antes do rascunho aprovado.** A tabela de cenas é mostrada junto do rascunho em blocos simples
  ([FASES.md](FASES.md), fase 2), porque ritmo só se julga em movimento. Em peça de uma cena só, aprove a tabela antes.
- **Cada elemento tem papel.** Veja a parte 2 do [CRITERIOS.md](CRITERIOS.md).
- **Direção com critério:** a IA propõe como diretor de cinema, com autonomia para inventar cena, enfeite e som. O centro é a história da peça, não quem aparece nela. Cada elemento da tabela passa nos 4 testes de `MOTION.md` (seção 7): conta a história, encaixa no todo, é plausível e está na medida. O que não passa sai antes de mostrar.
- **Cartoon é opcional:** o personagem de desenho fica de fora, a não ser que a pessoa peça ou escolha. A IA pode sugerir
  como uma das direções, com o motivo; "você escolhe" não conta como escolha de cartoon.
- **"Tanto faz" e "você escolhe" são respostas válidas:** siga a recomendação e anote isso no briefing.

## Vídeo só de motion (sem voz)

Quando não há gravação (por exemplo, um vídeo explicativo só com animação, música e textos curtos):

- Prepare com `python editor/etapas/09-motion-graphics.py <nome> --preparar --sem-video --duracao <s>`.
- Não há roteiro falado: o roteiro de cenas é escrito do zero, a partir do pedido.
- Na rodada 1, troque "para que é o vídeo" por **duração** e **nível do conteúdo** (leigo, intermediário,
  técnico), e pergunte também a música (aqui ela é a trilha principal, sem voz para abaixar). O
  recomendado é a **trilha composta para a peça** (`videos/<nome>/motion/trilha.py` com o
  `editor/motion/compor.py`, ou uma faixa nova feita fora para este vídeo), que entra com `--trilha`.
- A edição cai na grade da música: a trilha define o BPM (`grade.js`) e as cenas
  marcam o tempo com `compasso(n)`. A música nunca é acelerada, desacelerada ou esticada para caber.
- Movimento mais liso: `--fps 60` no `--preparar` (o render demora o dobro).
- Textos curtos: uma ideia por tela, nada de parágrafo. Em conteúdo científico, confira os números e
  marque esquemas simplificados como "representação simplificada".

## Passo 0: leitura do roteiro (sem perguntar nada)

Anote para si:

- **Assunto e tom da fala:** pessoal, técnico, vendas, humor, sensível (saúde, trauma, luto: tom sóbrio).
- **Duração.** Em vídeos longos (mais de 2 min), há mais respiro entre cenas.
- **Listas faladas:** palavras ditas com pausa entre si, como "cortes... legenda... pausas". São as
  melhores candidatas a lista com morph ou cartão.
- **Momentos fortes:** frases de efeito, números, viradas ("mas o ponto é..."), pausas longas sem fala
  (dá para pôr B-roll) e chamada final.
- **Onde está o rosto** (`dados.js`, campo `rosto`) e quais áreas da tela ficam livres.

## Rodada 1: intenção (4 perguntas numa mensagem só)

Parte disso já foi respondida na fase da fala: leia o `andamento.md` e pergunte só o que falta.

1. **Para que é o vídeo?** educar · gerar conexão · vender ou captar · autoridade · entreter
2. **Como a pessoa deve se sentir?** acolhida · animada · curiosa · levada a sério · inspirada
   (traga a sua leitura do roteiro como recomendação)
3. **Quanto de animação?**
   - **só legenda:** legenda cinética, sem cenas
   - **leve:** legenda e 2 a 4 cenas nos momentos mais fortes
   - **médio:** uma cena a cada 20 a 40 s
   - **intenso:** algo novo a cada frase, B-rolls frequentes
4. **Música?** sem música · fundo rápido sob a voz (`lofi`, `calmo`, `vibrante`) · trilha composta para
   este vídeo (em código, com `compor.py`) · faixa nova feita fora para este vídeo (arquivo)

## Rodada 2: direção visual (2 perguntas numa mensagem só)

5. **Qual direção?** Proponha **3 direções bem diferentes entre si** (use o cardápio abaixo ou crie
   novas), cada uma com nome e uma linha de descrição, mais a opção "tenho uma referência" (link,
   print, perfil, capa de revista, marca). Recomende uma, ligada às respostas da rodada 1.
   Com referência: extraia paleta, fontes, ritmo e entradas de texto, e diga em 3 linhas o que vai
   pegar dela (nunca o conteúdo, logo ou personagens). Para estudar o timing exato de um vídeo de referência (ou comparar com o nosso rascunho lado a lado, mesmo com FPS diferentes), rode `python editor/etapas/estudar-referencia.py <ref.mp4> <nosso.mp4> --par <segA> <segB> --som -o videos/<nome>/previas/comparar-ref`. Para testar se a abertura se explica no mudo, use `--primeira-impressao`.
6. **O que evitar?** Esta pergunta aceita várias escolhas; sugira as que mais apareceram nos últimos
   vídeos. Exemplos: caixa escura na legenda · fundo de papel · carimbo · vídeo em cartão (PIP) ·
   B-roll que esconde o rosto · efeitos sonoros · itálico serifado · muitas cores.

## Rodada 3: roteiro de cenas (aprovado com o rascunho)

Antes da tabela, a **intenção da peça**, uma linha para cada:

- **Objetivo:** em uma frase, o que deve ficar, ou o que a pessoa deve sentir.
- **Gancho:** o que acontece nos primeiros segundos e por que a pessoa fica. Mais de uma versão, se valer testar.
- **Quantidade de elementos:** limpa, média ou rica, e por quê.
- **Chamada:** a ação única, como nasce da história e se há uma intermediária, discreta.

Depois, a **intenção de motion e som**, em poucas linhas. Nem tudo sempre: o motor tem muita
técnica, e cada vídeo usa só o que o contexto pede (veja `editor/docs/motion/LEIA-ANTES.md`).

- **Temperamento:** sóbrio, firme, vivo ou brincalhão, e por quê (marca, assunto, público).
- **Técnicas:** só as que entram, cada uma com o motivo em uma frase ("corte casado do celular 3D para
  a tela 2D: mostra que o app é real"). O que fica de fora não precisa ser listado.
- **Som:** o tipo de música (rodada 1), onde a energia sobe e o papel dos efeitos.

Ao montar as cenas, respeite a área livre do formato (`formato` na cena; tabela em [LEGENDAS.md](LEGENDAS.md), seção 8).
Com a pessoa falando em tela cheia, no Reels orgânico: cartões e prints acima da cabeça (13% a 23% da altura,
classe `slot-fala-topo`) ou na altura das mãos (58% a 76%, classe `slot-fala-base`), olhos perto de 33% e legenda
`y: 'fala'` (52%). Em anúncio as faixas mudam sozinhas. Nenhuma cena fica parada: no mínimo, `cameraViva`.

Quando a peça pede animação rica (o motor tem o GSAP, em [motion/gsap.md](motion/gsap.md)):
- **Tipografia com presença:** frase de impacto entra com `SplitText` (máscara por linha ou palavra), não só com fade.
- **Dados que se constroem:** gráfico ou evolução com `DrawSVG` (traço se desenhando) e `MotionPath` (ponto viajando na curva), com som nos dados.
- **Transformação completa:** `MorphSVG` (um ícone virando outro) ou `Flip` (cartões se reorganizando) com antecipação antes, pulso na virada, reação dos vizinhos e som casado.
- **QA zerado:** `render.mjs --quadros` até sair `QA de movimento: ok (0 avisos)`.

Depois, a tabela. Mostre com o rascunho e espere o ok (ou os cortes e trocas):

| Tempo | Fala (trecho) | Tratamento | Como | Câmera | Som | Por que encaixa |
|---|---|---|---|---|---|---|
| 18,5–30,8 | "consequências: vida social, fobia social, álcool" | lista com morph, vídeo em cartão | modelo `lista` | parada: a lista é que anda | notas na entrada, pop subindo a cada item | os três itens são a fala; o morph liga um ao outro |
| 42,2–44,2 | "isolamento social" | B-roll de título | modelo `titulo` restilizado | aproximação lenta que chega em "social" | sem som (assunto delicado) | pausa visual no ponto mais pesado da fala |
| ... | ... | ... | cena nova: descrever em 1 linha | ... | ... | ... |

A coluna "Câmera" diz o movimento, por que ele existe, onde começa, em que palavra chega e o que não muda ("Direção de câmera" em [motion/camera-e-transicoes.md](motion/camera-e-transicoes.md)). "Parada" é uma resposta boa. A coluna "Por que encaixa" diz em uma frase o papel do elemento e como ele conversa com o resto. Se não houver frase honesta para escrever, o elemento sai.

**Teste de emenda (para cada troca de cena relevante).** Evite 2 cortes secos sem motivo ou 2 movimentos de câmera `aproximação/recuo/zoom` seguidos; declare o que atravessa a emenda:

| Instante | Sai (cena A) | Entra (cena B) | O que atravessa o corte | Tipo de passagem | Na palavra/batida? |
|---|---|---|---|---|---|
| 18,5 s | Pessoa em tela cheia | Lista com cartão PIP | O próprio vídeo recolhe para o topo enquanto os itens entram | Cartão que recolhe | Sim, na palavra "consequências" |

**Mapa de som (a coluna Som).** Sugira o som pelo que acontece na tela e explique em uma linha; a pessoa
aprova, troca ou tira. Silêncio também é escolha.

| O que acontece | Som | Como sai |
|---|---|---|
| Algo novo aparece (cena, assunto, revelação) | duas notas subindo | automático quando o vídeo sai da tela cheia, no máximo a cada 8 s |
| A tela só se reorganiza ou volta para a pessoa | sopro curto | automático |
| Itens entram em sequência | pop que sobe de nota | automático nos modelos |
| Dado sobe, cai ou muda de rumo | nota clara, nota abafada, virada | `somDosDados(valores, tempos)` na cena |
| A ideia fecha | acorde de conclusão | automático no modelo `fecho`; numa cena nova, `{ t, tipo: 'conclusao' }` |
| Impacto, carimbo, número forte | pancada grave | automático nos modelos |
| Assunto delicado ou fala que precisa de calma | nada | `montar({ silencio: [[a, b]] })` |

**Efeitos de situação** (entram só quando o roteiro pede, com `somSolto('nome', ['palavra', segundo])`):

| Situação | Nome |
|---|---|
| Item feito ou confirmado | `check` |
| Resposta errada | `errou` (pã-pãã) ou `erro` (buzina curta) |
| Dinheiro, preço, economia | `dinheiro`, `moedas` |
| Alguém chega | `bater_porta`, `porta_batendo` |
| Humor de queda ou fracasso | `queda_desenho`, `trombone_triste`, `grilos`, `boing` |
| Ação e exagero | `tiro`, `laser`, `explosao`, `boom` |
| Revelação, tensão, ideia | `suspense`, `riser`, `tambor`, `plim` |
| Voltar no tempo | `rebobinar` |
| Comemoração | `aplausos`, `sucesso`, `festa` |

Humor e exagero são escolha da pessoa: proponha com parcimônia (poucos por vídeo) e nunca em assunto
delicado.

Para forçar um som de troca: terceiro item da chave da câmera (`[t, 'cartao', 'sopro']`, `'notas'` ou
`false`). O whoosh antigo continua na biblioteca, mas só entra se a pessoa pedir. Os sons de código
e os pacotes de `assets/sound-effects/` seguem disponíveis para momentos específicos.

Na fase de acabamento, antes do render completo, gere a prévia (`--limite 30`) e peça para a pessoa **ouvir** e aprovar o som:
a IA não ouve.

- Diga quantas cenas são **novas** e quantas **reaproveitam modelos** (`editor/motion/motor/modelos.js`). Na
  intensidade média ou intensa, pelo menos 1/3 das cenas deve ser nova ou bem modificada.
- Diga a **legenda** escolhida (abaixo) e a **música** (estilo e onde a energia sobe).

## Depois da aprovação

1. Grave no `briefing.md`, na pasta do conteúdo (a mesma do `andamento.md`): as respostas, a direção, o que
   evitar, o roteiro de cenas aprovado e a ficha dos elementos.
2. Se a direção pede um estilo que ainda não existe, crie `editor/motion/motor/estilos/<nome>.css`
   (cores, e também fontes, fundo e legenda; não só a paleta). Fontes novas: `npm i -D @fontsource/<fonte>`
   em `editor/` e `@font-face` no estilo.
3. Dê acabamento à `cena.html` do rascunho, gere a folha (`--folha` com 1 quadro por cena) e **olhe a folha antes de
   mostrar**. Corrija o que estiver sobreposto, cortado, ilegível ou genérico.
4. Mostre a folha. Com o ok, rode uma prévia (`--limite`) ou o vídeo inteiro. Antes de mostrar o vídeo,
   faça a conferência da parte 3 do [CRITERIOS.md](CRITERIOS.md) e entregue junto a lista do que ainda falha ou é sutil.
5. Acrescente uma linha ao `projeto/historico-estilos.md`: data, vídeo, direção, legenda, música.

## Cardápio de direções visuais

Ponto de partida para propor. Misture, adapte, invente.

| Direção | Visual | Movimento | Combina com |
|---|---|---|---|
| **Papel e destaque** (o do teste) | papel claro com pontos, pílula colorida, títulos condensados e itálico serifado | molas rápidas, cartões | educativo, tutorial |
| **Editorial de revista** | fundo branco ou creme, serifada grande, fios finos, números enormes, muito espaço vazio | entradas lentas, cortes secos | autoridade, reflexão |
| **Documentário** | vídeo escurecido, texto branco pequeno em caixa-alta espaçada, legenda embaixo e discreta | fades longos, zoom lento | histórias pessoais, assuntos sensíveis |
| **Minimal P&B** | preto, branco e uma cor só; fonte grotesca; sem caixas nem sombras | palavras que surgem e somem no ritmo | autoridade, opinião |
| **Colagem** | recortes de papel, fita adesiva, fotos com borda branca, texturas | objetos que caem e se encaixam com sobra | lifestyle, criativo |
| **Rabiscado** | traços à mão, setas e círculos desenhados sobre o vídeo, fonte manuscrita | o traço "se desenha" | professor, explicação, humor |
| **Tech / interface** | fundo escuro, janelas de app, cursor, fonte mono, verde ou azul | UI que se monta, cursor clicando | produto, IA, ferramentas |
| **Neon noturno** | preto profundo, cores saturadas com brilho, contorno luminoso | pulsos na batida | energia, música, festa |
| **Pastel suave** | tons claros e arredondados, ícones de traço, muito ar | molas lentas e macias | bem-estar, saúde, maternidade |
| **Jornal / manchete** | tarjas, letreiro correndo, "AO VIVO", caixas de manchete | entradas rápidas, letreiro | notícia, polêmica, dados |
| **Cinema** | faixas pretas (2.39:1), legenda amarela clássica, títulos espaçados | lento, fades | storytelling, vídeo longo |
| **Pop / meme** | cores primárias, contornos pretos grossos, ícones grandes, zoom no rosto | tremores, pancadas, zoom | humor, trend |

## 3D (Three.js), pelo contexto

O motor tem duas camadas 3D, renderizadas na placa de vídeo: `editor/motion/motor/tres.js` (`camada3d`,
`luzEstudio`, `carregarGLB`) e `editor/motion/motor/tres-objetos.js` (`camadaFX` com brilho, mockup de
`celular`, `texto3d`, comidas, halter, prato, partículas). Detalhes em `editor/docs/motion/3d.md`.
Proponha 3D quando ele mostra algo que o 2D não mostra: o app num celular de verdade (mockup com corte
casado para a tela 2D), o alimento com volume, uma palavra que ganha peso, um órgão girando, um mergulho
do macro ao micro (músculo → fibra → miofibrila). Se a ideia cabe em 2D, 2D: um vídeo sem 3D, com
gestos bem feitos, é tão bom quanto.

- Formas montadas em código (esferas, cilindros, tubos) funcionam bem para esquemas estilizados.
- Para anatomia realista, é preciso um modelo pronto (.glb) em `videos/<nome>/motion/modelos/`.
  **Peça ao usuário para aprovar o modelo e a licença antes de baixar.**
- Tudo é comandado por `t` (nada de relógio ou física rodando sozinha), para o render paralelo funcionar.
- A cena com 3D carrega o Three.js por importmap e usa `<script type="module">` (veja
  `editor/motion/exemplos/interacao-3d/cena.html`).

## Cardápio de legendas

Todos estes estão prontos (`editor/motion/motor/legenda.js`). Recomende pelo objetivo do vídeo e mostre a comparação no vídeo da pessoa, conforme [LEGENDAS.md](LEGENDAS.md).

- **`pilula`:** caixa que cresce palavra a palavra, marcador na palavra falada.
- **`palavra`:** uma palavra grande por vez, no centro.
- **`contorno`:** sem caixa, texto com contorno, palavra falada em cor.
- **`karaoke`:** a cor vai preenchendo a palavra durante a fala.
- **`chave`:** texto pequeno, palavra-chave grande.
- **`discreta`:** legenda pequena em caixa escura, sem efeito.

Um estilo fora desta lista significa criar uma variação: avise a pessoa e conte isso na estimativa.
