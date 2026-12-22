# Som e música

Motion e som são desenhados juntos. Motores: `editor/motion/sfx.mjs` (efeitos sonoros sintetizados), `editor/motion/compor.py` (trilha composta) e `editor/motion/musica.py` (fundo rápido sob a voz).

## Efeitos sonoros

- O som segue o que acontece na tela e tem conclusão própria. O whoosh repetido cansa.
- O som cai no contato (o `marcos` da cadeia dá o instante). O visual pode adiantar até ~66 ms em relação ao som ou à palavra falada, nunca atrasar.
- Som que acompanha dado (número subindo, barra crescendo) acelera e desacelera junto.
- Catálogo: `assets/sound-effects/codigo/catalogo.md`. Sons gravados entram por nome em `nomes.json`.
- O pacote curado em `assets/sound-effects/earshot/` (19 efeitos realistas livres para redistribuição) já entra automaticamente via `nomes.json`. Quem quiser gerar novos efeitos sob demanda por texto ou auditar mixagem e sincronia pode instalar opcionalmente o [earshot](https://github.com/Leonxlnx/earshot) (instruções em `assets/sound-effects/earshot/LEIAME.md`).
- **Criar ou trocar um som na hora (quando faltar no catálogo ou a pessoa não gostar na prévia):** a IA traduz o pedido para inglês e roda `python editor/etapas/criar-som.py "<descrição em inglês>" --nome <nome> --n 3 --video <previa.mp4> --instante <segundo>` (aceita `--mais-grave`, `--mais-agudo`, `--mais-curto`, `--mais-suave`, `--duracao` e `--construir` para som composto). O script recorta um trecho leve do vídeo e gera `escolher-som.html`, onde a pessoa testa cada opção já sincronizada no vídeo, escolhe o vencedor ou pede ajuste. Se ela aprovar para uso geral, rode `python editor/etapas/criar-som.py --salvar <arquivo.wav> --nome <nome>` para gravar em `assets/sound-effects/earshot/nomes.json`.
- Auditoria de áudio para o julgamento final: rode `python editor/etapas/auditar-som.py <nome>` e entregue `auditoria-som.txt` (e `folha-som.png`, quando o `earshot` completo estiver instalado) ao julgador em `editor/docs/julgadores/som.md`.

## Música

Três caminhos, decididos no briefing:

1. **Sem música.** Muitas vezes é o certo (voz forte, assunto sério).
2. **Fundo rápido sob a voz:** `09-motion-graphics.py <nome> --musica --estilo-musica lofi|calmo|vibrante`. Andamento fixo.
3. **Trilha composta para a peça:** para vídeo só de motion, showreel ou abertura, quando a música conta. Escreva `videos/<nome>/motion/trilha.py` com o `compor.py` (exemplo completo em `exemplos/acabamento-3d/trilha.py`) e rode `09-motion-graphics.py <nome> --trilha trilha.py`. Uma faixa nova feita fora para a peça também entra: `--trilha minha-faixa.wav`. Para faixas externas, rode `python editor/etapas/analisar-musica.py <faixa> --duracao <s> --virada <seg> --grade videos/<nome>/motion/grade.js` para descobrir o BPM real, o melhor `--inicio` onde a música cresce na virada e gerar os envelopes de bandas (`reagirBanda(t, 'grave' | 'medio' | 'agudo')` no `motor.js`). Para comparar 2 ou mais músicas/mixagens no mesmo volume e testar no modo alto-falante de celular, use `ouvir-mix.py`.

**Regra:** a música nunca é acelerada, desacelerada, esticada ou reaproveitada para caber nos cortes. O andamento é fixo e a **edição cai na grade da música**: a cena marca tudo em compassos (`tc(compasso, batida)` a partir de `window.GRADE`).

## Compor com `compor.py`

`Grade(bpm, compassos)` fixa o andamento; `g.t(c, b)` dá o instante. Instrumentos: `bumbo`, `palma`, `chimbal`, `shaker`, `baixo`, `pluck`, `pad`, `lead`, `ruido_sobe`, `impacto`, `queda`. Mix: `sidechain`, `filtro_movel`, `gagueira`, `energia` (volume por seção), `eco`, `reverb`, `salvar` (grava `trilha.wav` e `grade.js`).

Como pensar a trilha: mapa de seções escrito antes (intro, partes, pausa, drop, recuo, fim), cada troca de cena numa virada; energia diferente por seção (nem tudo no máximo); grave baixo e limpo; fim com cauda curta. Ouça e veja a forma de onda antes de renderizar o vídeo.

Sons baixados de bancos externos (Pixabay e afins) ficam na pasta privada de quem baixou e nunca entram no template nem em pacote distribuído.

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
