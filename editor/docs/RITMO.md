# Ritmo, intensidade e timbre da fala

Como ler a fala sílaba por sílaba e pausa por pausa e transformar isso em edição.
Ferramenta: `editor/etapas/analisar-ritmo.py`.

## 1. Medir

```
python analisar-ritmo.py --audio <tomada>.mp3 --transcricao <tomada>.json
python analisar-ritmo.py <nome>
python analisar-ritmo.py <nome> --silabas 12.5 18
```

Meça a gravação crua, antes da etapa 06: o compressor iguala o volume e esconde a intensidade. A
transcrição sozinha não serve para isto, porque não registra "ãh" nem vogal esticada.

| De cada um | O que se mede |
|---|---|
| Sílaba | duração, intensidade (dB), altura (Hz), oscilação da altura (semitons), brilho (timbre) |
| Pausa | duração e o que vem antes: fim de frase, meio da ideia ou palavra de ligação |
| Frase | sílabas por segundo, variação da voz, final (desce ou sobe), sustentação, ênfases |

Tudo é comparado com a própria pessoa, nunca com uma voz ideal.

## 2. Interpretar

| O que aparece | Costuma soar como | O que fazer |
|---|---|---|
| Vogal sustentada com altura parada, em "que", "de", "e", "um" | hesitação, procurando a palavra | cortar a vogal ou a palavra |
| Pausa logo depois de palavra de ligação | hesitação | encurtar para 0,14 s |
| Som sem palavra, "aí", "né", palavra repetida | hesitação | cortar |
| Pausa antes do número ou da virada | autoridade, domínio | manter ou aumentar para 0,5 a 0,6 s |
| Final que desce e voz que chega inteira à última sílaba | firmeza | não mexer |
| Final que sobe sem ser pergunta | insegurança ou ideia aberta | escolher outra tomada, ou emendar direto na frase seguinte |
| Voz que morre no fim | falta de convicção | escolher outra tomada; a etapa 06 aproxima o volume, mas não devolve a energia |
| Sílaba bem mais forte que a frase | ênfase | ancorar ali o número, o zoom ou a animação |
| Voz plana | leitura, monotonia | não mudar a entonação (fica robótico): compensar com corte, zoom ou animação |
| Pausas todas iguais | leitura | curtas dentro da ideia, longas antes da revelação |
| Frase lenta que não é número | ritmo caindo | velocidade de 1,05 a 1,12 |
| Frase lenta que é o número | peso | deixar lenta |
| Final do vídeo com menos energia | cansaço | 1,05 no trecho, pausas mínimas, música e animação subindo |

Limites: nada acima de 1,12, e frases vizinhas com no máximo 8% de diferença de velocidade.

São critérios de edição testados com poucas vozes. Não são regra científica: quando um vídeo novo mostrar
outra coisa, vale o ouvido da pessoa.

## 3. Propor, ouvir, aplicar

1. A IA entrega um plano curto: o que mostrou a medição, os cortes, as pausas e as velocidades, com o motivo.
2. A pessoa aprova. As decisões vão para `ritmo` no `montagem.json` (00) ou para as etapas 04 e 07.
3. Sai uma prova só de áudio. A pessoa ouve e só então o vídeo é montado.
4. O timbre vem por último, na 06, com `--comparar-timbres`.

## 4. Quanto confiar

No vídeo de referência, a ferramenta apontou 10 dos 13 cortes de hesitação escolhidos de ouvido. Escapam palavra
repetida que a transcrição juntou e sons curtos como "ééé" colados em outra palavra. Em outra voz o acerto pode ser menor.

Ela também aponta sílabas longas que são só jeito de falar ("meus", "mais"). Por isso a lista diz onde
escutar, e nunca vira corte automático.
