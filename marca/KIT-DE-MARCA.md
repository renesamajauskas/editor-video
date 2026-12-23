# Kit de marca: entrevista que a IA conduz

Use quando `marca/design.md` estiver com `STATUS: PENDENTE_DE_SETUP` ou quando a pessoa pedir "monte meu kit de marca".
O objetivo é preencher todas as seções do `design.md` com a pessoa, sem ela precisar saber termo de design.

## Antes de perguntar

1. Procure o que já existe: arquivos em `marca/logo/`, `marca/fontes/` e `marca/referencias/`, e um `design.md` de outro
   projeto, se a pessoa indicar.
2. Pergunte se ela tem algo pronto para mandar: logo, manual de marca, site, perfil do Instagram, prints de posts que
   gosta. Do que vier, tire cores (código exato), fontes e estilo, e mostre o que achou antes de usar.

## Como entrevistar

- Uma pergunta por vez, na ordem das seções do `design.md`.
- Sempre com opções prontas e uma recomendação, explicando em uma linha por quê. A pessoa pode responder "tanto faz":
  aí vale a recomendação.
- Linguagem simples. Em vez de "paleta" ou "token", pergunte "qual cor tem que aparecer em todo vídeo seu?".
- Nada de perguntar o que dá para descobrir sozinho no material que ela mandou.

## O que perguntar, seção por seção

1. **Quem é a marca:** nome, área, público, tom em três palavras, @ e chamada que usa no fim dos vídeos.
2. **Cores:** a cor principal; se não tiver, mostre três paletas prontas que combinem com a área e o tom. Complete o
   resto da tabela você mesmo, conferindo contraste de leitura no celular (texto sobre fundo, legenda sobre vídeo).
3. **Fontes:** a de títulos e legenda, a de números e a de ênfase. Proponha pares de fontes livres (Google Fonts) com
   português completo. Download só com o ok dela; os arquivos vão em `marca/fontes/`. Depois rode
   `python editor/etapas/conferir-fontes.py` para checar os acentos.
4. **Legenda:** siga `editor/docs/LEGENDAS.md`. Se já houver um vídeo dela, mostre a comparação de estilos nele.
5. **Logo e elementos:** onde o logo aparece, que ícones usar e, só se ela quiser usar cartoon (opcional), como é
   o personagem da marca. Se ela não quiser, escreva "não usa".
6. **Estilo e movimento:** fundo claro ou escuro, temperamento (mostre os exemplos de
   `editor/motion/exemplos/temperamentos/`), referências que gosta e o que nunca usar.
7. **Som:** música, efeitos e assuntos em que o som sai.
8. **Texto na tela:** jeito de escrever, o que é proibido e termos da área (que também vão para `projeto/vocabulario.md`).

## Fechar

1. Preencha o `design.md` inteiro e troque o status para `PRONTO`.
2. Mostre uma prova com a marca aplicada: uma folha de quadros de uma cena de exemplo, ou a legenda num vídeo dela.
3. Ajuste o que ela pedir. A marca pode mudar depois: é só editar o `design.md`.
