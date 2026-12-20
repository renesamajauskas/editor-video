# O que faz um vídeo bom

A IA lê a parte 1 antes de mexer na fala, a parte 2 antes de animar e a parte 3 antes de mostrar qualquer versão.

## Parte 1: o vídeo inteiro

Em ordem de peso: (1) a pessoa assiste até o fim, (2) ela faz alguma coisa (comenta, salva, clica, compartilha),
(3) o vídeo cumpre o objetivo, escrito em uma frase antes de começar. Na dúvida, vence o que está mais acima.

- **Gancho:** os primeiros segundos dão um motivo para ficar: curiosidade, riso, uma dor conhecida, surpresa visual.
  Quando houver, ofereça duas versões tiradas da própria gravação.
- **Meio:** um trecho puxa o outro ("por causa disso", "mas aí"). Se dois trechos trocam de lugar sem ninguém notar,
  a história está fraca.
- **Ritmo:** pausa só com motivo, e algo continua vivo na tela. Tela esperando o próximo elemento é buraco.
- **Quantidade:** segue o objetivo. Assunto delicado ou explicação pedem tela limpa; anúncio pode ser mais rico.
  Muita coisa não é defeito, desde que cada coisa tenha papel.
- **Uso da tela:** em cada trecho, ou a pessoa ou a animação é a principal, e ocupa a tela de verdade.
- **Entre cenas:** algo atravessa o corte (objeto, cor, movimento) ou volta depois com outro sentido.
- **Som:** a música dá a emoção; o efeito entra quando diz algo que a música não disse. Silêncio também é recurso.
- **Legenda:** é apoio. O vídeo se entende sem som, e ela some quando a frase já aparece grande na tela.
- **Fecho:** resolve o que o gancho abriu. Uma chamada só, que nasce da história, com tempo para ler.

Limites: mudar uma frase de lugar não pode mudar o sentido do que a pessoa disse. Promessa de resultado, caso de
paciente e dado de saúde seguem as regras do conselho profissional e o que a pessoa aprovou.

## Parte 2: cada elemento

Elemento é tudo o que entra: texto, cartão, ícone, objeto, transição, som.

1. **Papel:** dá para dizer em uma frase por que ele está ali. Sem papel, sai.
2. **Jeito próprio:** o que pesa cai pesado, o que alivia sobe leve. Papéis diferentes não se mexem igual.
3. **Tempo exato:** o momento principal (a chegada, o contato) cai na palavra ou na batida. O instante vem do `dados.js`
   ou da grade da música, nunca de olho. A imagem pode adiantar até 2 quadros e nunca atrasa.
4. **Preparo e assentamento:** um pequeno recuo antes, uma acomodação depois. Opacidade, cor e número não passam do alvo.
5. **Contato:** quando dois elementos se tocam, encostam de verdade, os dois reagem e o som cai no contato.

Em peça sóbria tudo isso continua existindo, só que discreto.

**Ficha**, uma linha por elemento, no `briefing.md`:

| Elemento | Papel | Palavra ou batida, e instante | Movimento | Com quem interage | Som | Conferido |
|---|---|---|---|---|---|---|

"Conferido" só depois de ver em movimento.

**Palito no mundo real** (só quando a peça usa esse estilo):

- O ambiente vai ao máximo de realismo; o boneco continua desenho.
- Quem conversa olha para quem escuta. Olhar para a câmera, só quando fala com quem assiste.
- O boneco pertence ao lugar: pisa, senta, segura e faz sombra.
- Cada plano tem um ponto de vista que conta algo novo. Movimento de câmera vale mais que realismo extremo.
- Câmera, posição e objeto se aprovam no rascunho, antes do cálculo pesado.

Como fazer: `editor/docs/motion/cartoon.md`.

## Parte 3: conferência antes de mostrar

1. Ver a peça inteira, como quem assiste pela primeira vez, e corrigir o mais grosseiro.
2. Ver cada entrada quadro a quadro (um quadro a cada 0,5 s; nos contatos, todos) e comparar o instante com a ficha.
3. Conferir o começo e o fim: primeiro quadro bom para capa, legenda até a última palavra, chamada com tempo de leitura.
   Nada cobre boca, olhos nem o objeto de que a fala trata.
4. Reler as partes 1 e 2 e corrigir o que falhar.
5. Mostrar com uma lista curta do que ainda está fraco, sem esconder.

A IA não ouve. Voz, timbre, música e efeitos são aprovados pela pessoa, de ouvido. Se ela não ouviu, não está aprovado.
