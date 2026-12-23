# Instruções para agentes (Claude Code, Codex, Gemini, Cursor e outros)

Este projeto edita vídeos curtos verticais com scripts e IA: da gravação ao vídeo final, com legenda ou
com motion graphics feitos em código, e também vídeos só de animação. O processo completo está em
`editor/docs/PROCESSO.md` e as três fases (fala, rascunho, acabamento) em `editor/docs/FASES.md`; leia antes de editar um vídeo pela primeira vez na sessão. O que faz um vídeo bom está em
`editor/docs/CRITERIOS.md`.

Fale com o usuário e escreva código, comentários, documentos e mensagens de commit em **português do
Brasil**, no mesmo estilo dos arquivos que já existem (nomes de funções e variáveis em português).

## Começo de cada sessão de edição

Antes da primeira etapa de edição da sessão, rode:

```
python editor/verificar.py --se-preciso
```

Se responder "Ambiente ok", siga. Se faltar algo, rode `python editor/verificar.py --instalar` e diga ao
usuário o que ele precisa instalar à mão (FFmpeg, Node.js, DeepFilterNet são programas do sistema). A mensagem
de cada item que falta já traz o comando certo para o computador. Rode
também quando uma etapa falhar por falta de programa.

## Marca

As cores e fontes vêm de `marca/design.md`. Se ele ainda tiver `STATUS: PENDENTE_DE_SETUP`, antes da primeira
edição ofereça montar o kit de marca: uma entrevista que segue `marca/KIT-DE-MARCA.md` e preenche o `design.md`
inteiro (cores, fontes, legenda, logo, estilo, som e texto). Antes de propor qualquer peça, releia as seções 1 e 5 a 8
dele: preferências e o que nunca usar. Antes de escrever qualquer cena com
movimento, leia `editor/docs/MOTION.md` (regras, formatos, mão e seta do mouse em 3D, direção e cartoon, que é opcional e só entra se a pessoa pedir ou escolher) e, dos
capítulos de `editor/docs/motion/`, só os que a peça usa (o índice é `editor/docs/motion/LEIA-ANTES.md`).

## Legendas

Antes de escolher o estilo de legenda, siga `editor/docs/LEGENDAS.md`: pergunte para que é o vídeo, recomende um
estilo, mostre a comparação no vídeo da pessoa (`comparar-legendas.py`) e espere a escolha. Não use sempre o mesmo
estilo só por ser o primeiro. Confira a lista de legibilidade antes de entregar.

Se qualquer etapa imprimir `[aviso de fonte]`, a fonte escolhida não lida bem com os acentos: avise a pessoa em
palavras simples, sugira uma parecida com português completo e espere a decisão.

## Estrutura

| Pasta | O que é |
|---|---|
| `editor/etapas/` | etapas 00 a 11 (Python), `analisar-ritmo.py`, `analisar-musica.py` (BPM/virada/`grade.js`), `estudar-referencia.py` (comparador A/B e gancho no mudo), `auditar-video.py` (pós-render + player A/B), `auditar-som.py` (loudness, fase mono e sincronia), `ouvir-mix.py` (sala A/B nivelada), `desempenho.py` (ajusta ao computador), `pastas.py` (onde fica cada arquivo), `efeitos.py` (histórico dos efeitos), `limpar.py` (limpeza no fim do vídeo) e `arquivar-post.py` (depois da postagem) |
| `editor/motion/` | motor das animações: `render.mjs`, `musica.py` (fundo rápido), `compor.py` (trilha composta), `sfx.mjs`, `motor/`, `exemplos/`, `modelo-cena.html`, `modelos/` (3D), `profundidade/` (foto com profundidade) e `luz-real/` (Blender e Kaggle) |
| `editor/docs/` | `FASES.md` (ordem do trabalho, aprovações e julgadores), `CRITERIOS.md` (o que faz um vídeo bom), `PROCESSO.md` (os comandos), `BRIEFING.md` (perguntas antes de criar animações), `LEGENDAS.md`, `RITMO.md`, `DESEMPENHO.md`, `MOTION.md` (regras de motion), `julgadores/` (fichas dos revisores) e `motion/` (capítulos de motion, lidos sob demanda a partir de `motion/LEIA-ANTES.md`) |
| `editor/verificar.py` | checagem e instalação do ambiente |
| `assets/` | `soundtracks/` e `sound-effects/`, cada um com `LEIAME.md` (licenças e registro de downloads) |
| `ferramentas/` | programas de terceiros (`deep-filter.exe`; quem clona o repositório baixa, como o `verificar.py` explica) |
| `marca/` | `design.md` (identidade completa: cores, fontes, legenda, logo, estilo, som, texto), `KIT-DE-MARCA.md` (a entrevista), `fontes/`, `logo/` e `referencias/` |
| `projeto/` | o que é deste projeto: `vocabulario.md`, `historico-estilos.md` e `catalogo-efeitos.md` (criado pelo `efeitos.py`) |
| `videos/<nome>/` | um vídeo por pasta; caminhos de cada etapa em `editor/etapas/pastas.py` |

As etapas rodam de dentro de `editor/etapas/` (`python 03-remover-silencios.py <nome>`); o motor, da raiz
(`node editor/motion/render.mjs ...`). Os vídeos finais são `FINAL-legenda.mp4` (09-adicionar-legendas)
e `FINAL-motion.mp4` (09-motion-graphics), mais `-com-musica` pelo 10.

## Onde a decisão é do usuário

O agente não ouve áudio. Tudo o que depende de ouvido ou de gosto passa pelo usuário:

- **Transcrição (02):** confira nomes, números e os
  termos de `projeto/vocabulario.md`.
- **Erros de fala (04):** o agente monta a análise (`analise-erros.json`) a partir da transcrição e do
  `--sugerir`; o usuário valida de ouvido. Gere prévias curtas de áudio (variações de corte) antes de refazer
  a cadeia 04 → 10, que é demorada.
- **Várias gravações (00):** o usuário escolhe as falas pelos números de `partes/transcricao.md` e aprova de
  ouvido a prova do `--ouvir` antes de montar o vídeo.
- **Timbre da voz (06):** com `--comparar-timbres`, o usuário escolhe de ouvido.
- **Ritmo (07):** o usuário compara os trechos antes do `--aplicar`.
- **Animações (09-motion-graphics):** siga `editor/docs/BRIEFING.md` antes de escrever qualquer cena:
  no máximo 2 rodadas de perguntas com opções prontas e uma recomendação, depois o roteiro de cenas em
  tabela junto do rascunho em blocos simples. O acabamento só começa com o rascunho aprovado. Consulte `projeto/historico-estilos.md`
  para não repetir os últimos estilos e registre o novo ao terminar.
- **Revisão visual:** gere a folha de quadros (`--folha`), corrija os avisos do QA e olhe antes de mostrar e antes
  do render completo. Para acertar o ritmo com o usuário, use a prévia ao vivo (`render.mjs ... --previa`).
- **Entrega:** terminou a fala ou aprovou o vídeo, rode o `11-entregar.py`.
- **Fechamento:** todo vídeo aprovado termina com o histórico dos efeitos e a limpeza da bancada (simular, mostrar, esperar o
  ok). Depois da postagem, `arquivar-post.py`. Passo a passo no fim do `FASES.md`.
- **Música e efeitos sonoros:** o usuário avalia de ouvido.

## Revisores (julgadores)

Se a sua ferramenta abre ajudantes (no Claude Code, a ferramenta Agent), cada fase chama os julgadores dela, como diz a
seção "Julgadores" de `editor/docs/FASES.md`: história e fala na fase da fala, rascunho no rascunho, movimento, imagem e som
no acabamento. Eles começam do zero, leem só `editor/docs/julgadores/comum.md` e a ficha deles, e só apontam. Sem
ajudantes, faça a conferência da parte 3 do `CRITERIOS.md` e avise que a peça não passou por julgador.

## Regras das cenas (motion graphics)

- Tudo é função pura do tempo `t`: nada de relógio, `Math.random`, `setTimeout` ou estado entre quadros
  (o render é paralelo e fora de ordem). Para aleatório, use `rng(semente)`.
- Para esconder elementos, use `display` (`mostrar()`), nunca `visibility` nos filhos: um filho
  `visible` aparece mesmo com o pai `hidden`.
- Ancore animações no **início** das palavras (`P('palavra', perto).i`): o fim de uma palavra antes de uma
  pausa vem esticado na transcrição.
- A transcrição não registra hesitações ("ãh") nem vogais esticadas; só o início de cada palavra é
  confiável. Nos cortes do 04, confira todos os candidatos do `--sugerir` entre as palavras vizinhas ao erro.
- Vídeo só de animação: o tempo em compassos (`compasso(n)`), na grade da música. Trilha composta para a
  peça (`trilha.py` com `compor.py`, ou faixa nova feita fora) entra com `--trilha`; 60 fps com `--fps 60`.
- **Música nunca estica:** não acelerar, desacelerar, esticar nem reaproveitar música pronta para caber nos
  cortes. A edição cai na grade da música.
- **Nem tudo sempre:** os exemplos de `editor/motion/exemplos/` são catálogo. Cada vídeo usa só as técnicas
  que o contexto pede, cada uma com motivo, propostas no briefing e aprovadas antes de produzir.
- Um estilo novo muda fontes, fundo e legenda, não só a paleta (`editor/motion/motor/estilos/`).
- Conteúdo técnico ou científico: confira os fatos e marque esquemas simplificados como
  "representação simplificada".

## Proteções (não fazer sem o usuário pedir)

- **Nunca apague arquivos de vez.** Para liberar espaço, use `limpar.py` (só simula; com `--confirmar`
  manda a bancada para a Lixeira), e só com o ok do usuário para aquele vídeo. Se ele recusar, resolva o que falta: não
  mova nem apague à mão. Quem esvazia a Lixeira é o usuário.
- **Downloads** (sons, modelos 3D, fontes, o pacote de `editor/motion/profundidade/`) só com aprovação. Os modelos 3D
  do cartoon realista vêm de `node editor/motion/modelos/polyhaven/baixar.mjs` (CC0, perto de 110 MB). Assets novos, com licença que permita uso comercial
  em vídeo, e registrados no `LEIAME.md` da pasta (fonte, licença, data). Os sons de `mixkit/` e
  `pixabay/` não podem ser redistribuídos (ficam fora do git).
- **Git:** commit só quando o usuário pedir; nunca `push` sem pedido. Vídeos ficam fora do repositório
  (só entram `cena.html`, `briefing.md` e `trilha.py` de cada um).
- Não mude a configuração geral do computador nem os codificadores das etapas sem o usuário pedir.
- Senha, chave de API e token nunca passam pelo agente (Kaggle, GitHub, contas de IA): a pessoa entra na conta dela.
