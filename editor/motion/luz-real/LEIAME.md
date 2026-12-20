# Luz real: cenário calculado no Blender, boneco desenhado pelo motor

Versão final do estilo **Palito no mundo real** (cena da `camadaRealista`). O rascunho continua no motor, em minutos. Só depois de aprovar história, câmera e ritmo é que o cenário vai para o cálculo pesado. A câmera se mexe normalmente: todo quadro é calculado (movimento de câmera vale mais que realismo extremo).

**O que precisa:** Blender 5.2 instalado (blender.org, grátis) para as fotos de teste e, para o vídeo inteiro, uma conta grátis no Kaggle (kaggle.com). Os modelos 3D baixados (`editor/motion/modelos/polyhaven/baixar.mjs`). Todos os comandos rodam da pasta `editor-video`.

## Passos

1. **Rascunho:** `node editor/motion/render.mjs <cena.html> --saida rascunho.mp4`. Aprovar.
2. **Empacotar:** `node editor/motion/luz-real/exportar.mjs <cena.html> <pasta>`, copiar `editor/motion/modelos/polyhaven/lythwood_room/lythwood_room.hdr` como `ambiente.hdr` e `editor/motion/luz-real/render.py` para a pasta, e rodar `python editor/motion/luz-real/empacotar.py <pasta>`. A pasta fica dentro de `videos/<nome>/`.
3. **Foto de cada plano, aqui:** `blender -b --factory-startup -P editor/motion/luz-real/render.py -- --pasta <pasta> --saida <fotos> --largura 360 --amostras 48 --quadros 30,126`. Perto de 13 s por foto. Aprovar luz e cor.
4. **Kaggle:** dividir em partes de até 10 MB (`split -b 9900000 -d -a 1 pacote.zip cenario.p`), montar o caderno com `python editor/motion/luz-real/caderno.py <caderno.ipynb>` (sem `--quadros` calcula o vídeo inteiro) e seguir "A IA operando o Kaggle", abaixo.
5. **Juntar, aqui:** baixar e abrir `quadros.zip` numa pasta dentro de `videos/<nome>/` e rodar `node editor/motion/render.mjs <cena.html> --luz-real <pasta> --saida final.mp4`. Legenda, som e expressão do rosto podem mudar sem recalcular o cenário. Câmera, posição do boneco ou objeto: recalcular.

## O que roda no Kaggle

- **Blender 5.2.6**, o mesmo programa do computador, baixado do site oficial (download.blender.org) a cada execução, com a assinatura do arquivo conferida. Nada fica instalado na conta.
- Motor de luz **Cycles**, nas duas placas de vídeo (OptiX, ou CUDA se faltar), com limpeza de ruído. Cada placa calcula metade dos quadros.
- O código é o `render.py` que vai dentro do pacote: o mesmo que roda aqui. Por isso a imagem do Kaggle é igual à do computador (conferido: diferença de 0,3 em 255 nos 10 quadros comparados).
- Entra: o pacote da cena (sala em `.glb`, câmera e posições por quadro, luz do ambiente). Sai: `quadros.zip`, um `.jpg` por quadro, só do cenário.

## A IA operando o Kaggle

Feito pela IA no navegador do app, onde a pessoa já entrou na conta do Kaggle. Senha e chave nunca passam pela IA: se pedir login, a pessoa entra.

**Primeira vez numa cena (conjunto novo):**
1. `kaggle.com/datasets` > New Dataset. Título curto da cena (ex.: `cena-3d-consultorio`). Subir as partes `cenario.p0`, `cenario.p1`... Deixar **Private**. Create.
2. Na página do conjunto: Code > New Notebook (já nasce com o conjunto anexado).
3. File > Import Notebook > o `.ipynb` gerado pelo `caderno.py`.
4. Settings > Accelerator > **GPU T4 x2**. Internet ligada.
5. **Save Version** > opções avançadas: salvar a saída > Save. Nunca Run All nem o play: deixam a máquina ligada gastando horas.

**Cena já enviada, só outra execução:** abrir o caderno da cena, Edit, trocar a linha `QUADROS` (ou reimportar o caderno), conferir GPU T4 x2 e Save Version. Se o cenário mudou (câmera, posição, objeto), subir as partes novas no mesmo conjunto como nova versão (New Version) antes.

**Depois:** não ficar olhando a página (gasta tokens). A pessoa avisa e baixa o `quadros.zip` da aba Output. A IA abre o zip numa pasta nova dentro de `videos/<nome>/` e faz o passo 5.

## O que a cena precisa ter

`window.CENA3D = { ...k, bonecos: [palitoVolume], moveis: [grupos que se mexem], somem: [grupos que aparecem e somem], lente }`, como em `editor/motion/exemplos/cartoon-consultorio-volume/cena.html`. O resto do cenário é tratado como parado.

## Quem é calculado onde

| Elemento | Kaggle | Motor, na junção |
|---|---|---|
| Sala e móveis parados | imagem final | só tapa o que está atrás |
| Objeto que se mexe (mouse, caneca, maçã) | imagem final, com sombra e reflexo | só tapa: a mão na frente aparece, a de trás some |
| Boneco | invisível, só a sombra dele | desenhado por cima |
| Legenda, som, rosto e boca | não vai | aqui |

- Objeto que se mexe entra em `moveis`. Hoje vão só posição, giro e tamanho. **Ainda não feito:** objeto que muda de forma (maçã sendo mordida, líquido baixando) ou que surge e some em `moveis`. Precisa de uma versão do objeto por mordida, mostrada na hora certa. Fazer e testar antes da primeira cena de comer.
- `segurar` (objeto na mão) está pronto, mas não foi testado neste processo.

## Kaggle: tempo, horas e uso (medido)

- Placa T4 x2, 1080 x 1920, 96 amostras: 16 a 24 s por quadro em cada placa, 10 quadros em 105 s. O vídeo de 375 quadros dá perto de 1 hora (conta) contra 17 horas num notebook comum. Preparo: 45 s.
- A conta mostra 30 horas de placa por semana. Refazer gasta de novo: aprovar o rascunho e as fotos dos planos antes.
- Rodar sempre por **Save Version**: a máquina desliga ao terminar. Run All ou o play dentro do Edit abre uma sessão que continua gastando horas.
- A fila varia e o teste esperou mais de 5 minutos. O resultado sai na aba Output (`quadros.zip`) e o tempo de cada quadro na aba Logs.
- A IA não fica consultando a página, porque isso gasta tokens: a pessoa avisa quando terminar.

**Estado:** processo validado de ponta a ponta numa cena de consultório de 12,5 s (375 quadros, 1080, 96 amostras): calculado no Kaggle, igual ao do computador, e juntado com o boneco em 2 minutos.

## Cuidados

- Sobe só cenário e boneco. Nunca tela de sistema, gravação de voz ou dado de paciente.
- As luzes de `render.py` são as do consultório de dia (`cartoon-consultorio-volume`). Outro ambiente precisa das suas.
- Precisa de um quadro por instante do vídeo: se faltar, o render para e diz qual.

## Tempo num notebook comum (48 amostras, só processador)

| Largura do cenário | Por quadro | 12,5 s de vídeo (375 quadros, conta) |
|---|---|---|
| 360 | 13 s | 1h20 |
| 540 | 28 s | 3 h |
| 720 | 57 s | 6 h |
| 1080 | 165 s | 17 h |

O boneco sai sempre em tamanho cheio; só o cenário é ampliado. Com 540 a perda é pequena.
