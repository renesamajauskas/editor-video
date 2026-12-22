# As três fases

A pessoa só chama a edição ("edite o vídeo tal"). A IA descobre em que ponto ele está e segue dali.

| Fase | O que sai | A pessoa aprova |
|---|---|---|
| 1. Fala | as frases certas, na ordem e no ritmo certos, com a voz tratada | o áudio, de ouvido |
| 2. Rascunho | o vídeo inteiro em blocos simples, no tempo certo | o rascunho, em movimento |
| 3. Acabamento | o vídeo animado, com som e música | o vídeo final |

Por que nessa ordem: trocar uma frase na fase 1 leva minutos; com tudo animado, custa refazer o vídeo.

**Só com legenda:** fase 1, legenda, música e entrega. Não tem rascunho.
**Só animação:** na fase 1, no lugar da fala, a pessoa aprova o roteiro de textos e ouve a música.
**Peça de uma cena só** (story, slide): não usa fases. Aprova a ideia e depois o vídeo.

## O andamento

Cada vídeo tem um `andamento.md` na pasta do conteúdo (`Operacao/marketing/organico/reels/AAAA-MM-<nome>/`; com o editor
sozinho, `entregas/AAAA-MM-<nome>/`). A IA cria, lê no começo e atualiza a cada passo importante. A pessoa não precisa
abrir. Se já existe a pasta do roteiro, use essa e o mesmo nome em `videos/<nome>/`.

```markdown
# Andamento: <nome>

- Tipo: com animação | só legenda | só animação
- Onde vai ser publicado: Reels | anúncio | Stories
- Objetivo em uma frase:
- Gancho, ordem das frases e chamada:

| Fase | Situação | Aprovada em |
|---|---|---|
| Fala | a fazer | |
| Rascunho | a fazer | |
| Acabamento | a fazer | |

## Decisões
(data, o que foi decidido e por quê; versão reprovada entra com o motivo nas palavras da pessoa)

## Para continuar
(próximo passo, o que a pessoa não quer ver, o que falta resolver)
```

- **Sem `andamento.md`:** se `videos/<nome>/` só tem a gravação, é vídeo novo. Se já há etapas feitas, pergunte em que
  ponto está e crie o arquivo.
- **Só avance com a fase anterior aprovada.** A aprovação é da pessoa, dita na conversa, e vai para o arquivo com a data.
- **O que foi aprovado não é reaberto pela IA.** Problema sério vira aviso, e a pessoa decide.
- **Voltar uma fase pode.** Diga antes o que terá de ser refeito: mudar a fala muda o instante de tudo o que vem depois.
- **Ajuste pequeno em vídeo pronto** (uma palavra da legenda, o volume da música): só no trecho, sem passar pelas fases.
- **Conversa longa:** ao fechar uma fase, ofereça continuar numa conversa nova, para a IA voltar a ver o vídeo com olhos
  frescos. Basta a pessoa repetir o pedido: o `andamento.md` guarda o resto. Se preferir, continue na mesma.

## Fase 1: fala

1. Leia a parte 1 do [CRITERIOS.md](CRITERIOS.md). Confirme quantas gravações são, para que é o vídeo e onde será publicado.
2. Transcreva (01 e 02; com várias gravações, ou se alguma frase pode mudar de lugar, 00 com `--preparar`).
3. Leia tudo e proponha, em poucas linhas: o gancho, a ordem, o que sai e por quê, o fecho e a chamada.
4. Meça o ritmo na gravação crua ([RITMO.md](RITMO.md)) e acerte cortes e pausas (00, ou 03 e 04).
5. Se houver julgadores (veja abaixo), chame história e fala. Entregue a prova de áudio. **Aprovação:** a pessoa ouve.
6. Rode 05 e 06 e, se a voz pedir, `--comparar-timbres`. A 07 só se ainda houver trecho arrastado e a 00 não foi usada.
7. `11-entregar.py <nome> --fase fala` e anote.

## Fase 2: rascunho

1. Leia o `andamento.md` e as partes 1 e 2 do [CRITERIOS.md](CRITERIOS.md). Não repita perguntas já respondidas.
2. Faça o [BRIEFING.md](BRIEFING.md): direção visual, legenda e cenas, com a ficha de cada elemento, em `briefing.md`,
   ao lado do `andamento.md`.
3. Escreva a `cena.html` inteira, do primeiro ao último segundo, **feia de propósito**: formas simples com o nome escrito
   dentro, no lugar, no tamanho e no instante certos, com a voz e a legenda. Sem textura, luz, efeito sonoro ou 3D.
   Se uma ideia só se entende pronta, faça uma amostra curta acabada (no máximo duas por vídeo).
4. Assista, corrija buracos e elementos antes da fala, chame o julgador de rascunho (se houver) e mostre: `render.mjs ... --previa`, ou um vídeo com
   `--limite <duração>`. Avise que os blocos são provisórios: o que se aprova é história, ritmo e posição.
5. **Aprovação:** a pessoa vê em movimento, junto da tabela de cenas. Guarde uma cópia como
   `motion/cena-rascunho-aprovado.html`, anote e rode, se gerou vídeo,
   `11-entregar.py <nome> --fase rascunho --video previas/previa-motion.mp4`.

## Fase 3: acabamento

1. Leia o `andamento.md`, o `briefing.md` e as partes 2 e 3 do [CRITERIOS.md](CRITERIOS.md).
2. Troque cada bloco pelo elemento acabado. **Cenas e instantes não mudam.** Se algo não funcionar, pare e mostre.
   Comece pela cena mais difícil.
3. Ponha efeitos e música conforme o mapa de som (os 19 efeitos curados de `assets/sound-effects/earshot/` entram sozinhos pelo nome, já alinhados pelo ataque real no `sfx.mjs`) e gere uma prévia (`--limite 30`) para a pessoa **ouvir**. Para comparar 2 ou mais opções de música/mix no mesmo volume (e testar no modo alto-falante de celular), rode `python editor/etapas/ouvir-mix.py <opçãoA> <opçãoB> --celular -o videos/<nome>/previas/ouvir-mix`. Se faltar um som no catálogo ou a pessoa não gostar de um efeito, rode `python editor/etapas/criar-som.py "<descrição em inglês>" --nome <nome> --n 3 --video <previa.mp4> --instante <segundo>` e entregue `escolher-som.html` para ela testar as variações sincronizadas no trecho do vídeo (e `--salvar` se quiser guardar no pacote padrão).
4. Gere a folha, corrija os avisos e faça a conferência da parte 3. Depois de renderizar o vídeo completo com áudio e música (em vídeos longos ou 60 fps com 3D, use `--retomar` no `render.mjs` para salvar cache por blocos), rode `python editor/etapas/auditar-video.py <nome> --tiras --html` (confere cor Rec.709 no bitstream vs. container, cadência PTS, flashes de 1 quadro, blocos pretos de WebGL, ritmo visual e gera `revisar-corte.html` com comparação A/B) e `python editor/etapas/auditar-som.py <nome>` (loudness, fase mono, bordas e sincronia dos `CUES`), e, se houver julgadores, chame os de movimento, imagem e **som** em paralelo. Qualquer **bloqueante** do `auditar-video.py` trava a entrega até ser corrigido e reconfirmado no MP4 final recodificado. Para testar se o gancho funciona no mudo antes de publicar, rode `python editor/etapas/estudar-referencia.py <video.mp4> --primeira-impressao -o videos/<nome>/previas/primeira-impressao`.
5. Mostre o vídeo com a lista do que ainda está fraco. A cada versão mostrada, `11-entregar.py <nome> --fase final`.
   Versão reprovada não se apaga.
6. **Aprovação:** com o ok, escreva a legenda do post, que desperta curiosidade em vez de resumir o vídeo, e grave no
   `roteiro.md` depois de aprovada. Registre o estilo em `projeto/historico-estilos.md` e anote.

## Julgadores (opcional)

Julgador é um ajudante que começa do zero e só aponta. Serve quando a ferramenta de IA consegue abrir ajudantes
(no Claude Code, a ferramenta Agent). Sem isso, a conferência da parte 3 do [CRITERIOS.md](CRITERIOS.md) basta, e se
avisa que a peça não passou por julgador. As fichas ficam em [julgadores/](julgadores/): `comum.md` vale para todos.

| Julgador | Fase | Pergunta |
|---|---|---|
| História | fala | O gancho prende? Um trecho puxa o outro? O fecho resolve? |
| Fala | fala | Sobrou hesitação? As pausas têm motivo? As emendas soam naturais? |
| Rascunho | rascunho | O ritmo segura? Há buraco? Cada elemento tem papel e está na hora certa? |
| Movimento | acabamento | Está no instante exato? Há antecipação? Os contatos funcionam quadro a quadro? |
| Imagem | acabamento (e vídeo só com legenda) | A tela é bem usada? Dá para ler? Cobre o rosto? Está na marca? |
| Som | acabamento (e vídeo só com legenda com música) | Volume e pico estão na faixa? A voz fica limpa? Os efeitos caem no quadro sem excesso? |

1. **Material:** sempre da peça completa, com fecho. Vídeo vira folhas de quadros (da pasta `editor-video`):
   `python editor/etapas/folhas-para-julgar.py <video> --dados videos/<nome>/motion/dados.js --saida <pasta temporária>`.
   Para o de imagem, também as folhas grandes: o mesmo comando com `--passo 1.5 --largura 480 --colunas 3 --linhas 2`.
   Para o de **movimento** e **imagem**, também o resultado de `python editor/etapas/auditar-video.py <nome> --tiras` (`auditoria-video.txt` e `tiras-auditoria/`).
   Para o de **som**: `python editor/etapas/auditar-som.py <nome>`, que gera `auditoria-som.txt` (loudness, fase mono, bordas e sincronia nativa dos `CUES`) e (quando o `earshot` completo está instalado) `folha-som.png` em `videos/<nome>/previas/`.
2. **Um ajudante novo por julgador**, sem o histórico da conversa. Dois da mesma fase vão em paralelo.
3. **O pedido diz só:** ler `comum.md` e a ficha dele, onde está o material, o objetivo em uma frase, público, formato
   e rodada, e o que já foi aprovado. Nunca a opinião da pessoa nem o que você suspeita. Se a peça usa o Palito no
   mundo real, rascunho, movimento e imagem leem também `anexo-palito-mundo-real.md`, só para os segundos em que ele aparece.
4. **Conferir cada prova** no quadro antes de mexer. Prova errada é descartada, e isso é dito.
5. Corrigir os erros claros. Gosto e coisa já aprovada vão para a pessoa. No máximo uma rodada na fala e no rascunho e
   duas no acabamento.
6. Gravar em `julgamentos/<julgador>-r<n>.md`, na pasta do conteúdo, e mostrar à pessoa só o resumo.

Notas: só 5 (não funciona), 8 (funciona em parte), 13 (pronto) e 21 (excepcional, raro). Uma nota por critério, sem
média, sempre com o segundo e a prova. A decisão final é sempre da pessoa.
