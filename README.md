# Editor de vídeo com IA

Edita vídeos curtos verticais (Reels, Shorts, TikTok, stories) com scripts e uma IA de programação no comando.
Você grava falando do seu jeito, errando e repetindo, e o editor entrega o vídeo pronto: sem silêncios e sem as
tentativas erradas, com a voz tratada, legenda animada, motion graphics feitos em código e música no ritmo da
edição. Também faz vídeos só de animação, sem gravação nenhuma.

Tudo roda no seu computador. A IA (Claude Code, Codex, Gemini, Cursor ou outra que leia `AGENTS.md`) conduz o
processo, faz as perguntas e mostra cada etapa para você aprovar. O que depende de ouvido e de gosto é sempre seu.

## Começo rápido

1. Clone ou baixe este repositório numa pasta do seu computador.
2. Abra a pasta na sua ferramenta de IA e diga: **"prepare o editor de vídeo"**. Ela lê o `AGENTS.md`, roda
   `python editor/verificar.py --instalar` e diz o que falta instalar à mão, com o comando certo para o seu sistema.
3. Diga **"monte meu kit de marca"**. A IA entrevista você (ou lê o logo, o site e os prints que mandar) e preenche
   `marca/design.md`: cores, fontes, legenda, logo, estilo de movimento, som e o que nunca usar. A partir daí, legenda e
   animações saem com a sua cara.
4. Ponha o vídeo em `videos/<nome>/original.mp4` e diga **"edite o vídeo <nome>"** (ou use `/editar-video`).

Para uma animação, diga **"crie uma animação sobre ..."** (ou use `/motion`).

## Para a IA que está lendo isto

- As regras do projeto estão em [AGENTS.md](AGENTS.md). Leia antes de qualquer coisa.
- A ordem do trabalho e as aprovações estão em [editor/docs/FASES.md](editor/docs/FASES.md). Os comandos estão em
  [editor/docs/PROCESSO.md](editor/docs/PROCESSO.md).
- Os atalhos `/editar-video` e `/motion` estão em `.claude/skills/` e `.agents/skills/`. Eles só apontam para os guias
  de `editor/docs/`: altere os guias, não os atalhos.
- Downloads, apagar arquivos, commit e push só com o ok da pessoa. Senha e chave nunca passam por você.

## Como funciona

O vídeo passa por três fases, e cada uma termina com a aprovação da pessoa:

| Fase | O que acontece | Quem aprova |
|---|---|---|
| **1. Fala** | Transcrição palavra por palavra, cortes de silêncio e de erros, ritmo, voz tratada | A pessoa ouve a prova de áudio |
| **2. Rascunho** | Briefing (objetivo, gancho, direção visual, legenda) e o vídeo inteiro em blocos simples, no tempo certo | A pessoa vê em movimento, com a tabela de cenas |
| **3. Acabamento** | Cada bloco vira o elemento final, com efeitos, música e revisão quadro a quadro | A pessoa vê o vídeo e ouve o som |

Entre uma fase e outra, revisores (os **julgadores**) olham a peça do zero e apontam o que falha, com nota e prova.

### Mapa completo do fluxo (início ao fim)

```mermaid
flowchart TD
    INICIO(["Início: conferir ambiente do computador"]) --> ENTRADA{"Como você vai começar?"}

    ENTRADA -->|"Várias gravações"| M01
    ENTRADA -->|"Uma gravação"| E01
    ENTRADA -->|"Sem gravação\n(só animação)"| C01

    subgraph MULTI["Várias gravações (montagem das tomadas)"]
        direction TB
        M01["Separar o áudio de cada gravação"]
        M02["Transcrever todas e numerar cada fala"]
        M03["Você escolhe quais falas entram e o ritmo"]
        M04["Cortar silêncios, erros e ajustar pausas"]
        M05["Ouvir prova rápida de áudio e validar"]
        M06["Montar o vídeo contínuo com cor padronizada"]
        M01 --> M02 --> M03 --> M04 --> M05 --> M06
    end

    subgraph UNICA["Uma gravação"]
        direction TB
        E01["Separar o áudio do vídeo"]
        E02["Transcrever palavra por palavra"]
        E03["Cortar pausas mortas"]
        E04["A IA aponta erros e repetições;\nvocê confirma de ouvido"]
        E01 --> E02 --> E03 --> E04
    end

    subgraph FASE1["Fase 1: Acabamento da fala"]
        direction TB
        E05["Suavizar cortes (zoom leve, áudio sem estalo\ne rosto no lugar)"]
        E06["Limpar ruído, equalizar e escolher\no timbre da voz de ouvido"]
        E07["Acelerar de leve trechos arrastados (opcional)"]
        J_FALA["Revisão da história e da fala\n+ sua aprovação de ouvido"]
        ENT_FALA["Guardar a fala pronta e a transcrição"]
        E05 --> E06 --> E07 --> J_FALA --> ENT_FALA
    end

    M06 --> E05
    E04 --> E05

    ENT_FALA --> CAMINHO{"Qual formato você quer?"}

    subgraph CAMA["Caminho A: Só legenda"]
        direction TB
        A01["Comparar estilos e escolher a legenda"]
        A02["Gravar a legenda no vídeo\n(fora dos botões do aplicativo)"]
        A03["Adicionar música de fundo baixando\nquando você fala (opcional)"]
        A01 --> A02 --> A03
    end

    CAMINHO -->|"Só legenda"| A01
    CAMINHO -->|"Vídeo + animações"| B01["Mapear o tempo de cada palavra\ne a posição do rosto"]

    subgraph CAMC["Caminho C: Só animação"]
        direction TB
        C01["Definir duração e ritmo da peça"]
        C02["Escolher ou compor a música primeiro\n(a edição segue a batida, nunca estica a música)"]
        C01 --> C02
    end

    subgraph FASE2["Fase 2: Planejamento e Rascunho"]
        direction TB
        R01["Estudar vídeos de referência (opcional)"]
        R02["Briefing rápido (até 2 rodadas):\nvisual, tabela de cenas e mapa de som"]
        R03["Montar rascunho em blocos simples\ne ver ao vivo no navegador"]
        R04["Revisão do rascunho\n+ sua aprovação em movimento"]
        R01 --> R02 --> R03 --> R04
    end

    B01 --> R01
    C02 --> R01

    subgraph FASE3["Fase 3: Acabamento visual e sonoro"]
        direction TB
        F01["Construir as cenas finais\n(textos, gráficos, 3D, desenho ou fotos)"]
        F02["Encaixar efeitos sonoros e música\nno tempo exato da imagem"]
        F03["Conferir folha de quadros:\ntexto legível, contraste e movimento"]
        F04["Gerar o vídeo final em paralelo\n(com retomada se pausar)"]
        F01 --> F02 --> F03 --> F04
    end

    R04 --> F01

    subgraph AUDIT["Conferência final e aprovação"]
        direction TB
        AUD_V["Conferência automática de imagem\n(cores, cortes, piscadas, travamentos e ritmo)"]
        AUD_S["Conferência de som e sala de comparação\nno mesmo volume (inclusive no modo celular)"]
        J_FIN["Revisores de movimento, imagem e som"]
        APROV{"Você aprova o vídeo final?"}
        AUD_V --> J_FIN
        AUD_S --> J_FIN
        J_FIN --> APROV
    end

    A03 --> AUD_V
    A03 --> AUD_S
    F04 --> AUD_V
    F04 --> AUD_S
    APROV -->|"Ajustar detalhes"| F01

    subgraph FIM["Entrega e limpeza"]
        direction TB
        ENT_FIN["Salvar vídeo final, voz, música e transcrição\nna pasta de entrega (com checagem final)"]
        EFE["Registrar os efeitos usados,\npara pedir igual em outro vídeo"]
        LIMP["Guardar as gravações e mandar a pasta de trabalho\npara a Lixeira (só com sua confirmação)"]
        POST["Depois de postar: pôr o dia no nome da pasta\ne separar o que foi ao ar"]
        ENT_FIN --> EFE --> LIMP --> POST
    end

    APROV -->|"Sim, aprovado"| ENT_FIN
```

### As etapas (scripts em `editor/etapas/`)

| Etapa / Ferramenta | O que faz |
|---|---|
| 00 montar tomadas | Várias gravações: transcreve todas, numera as falas e você escolhe quais entram |
| 01 extrair áudio | Separa o áudio do vídeo |
| 02 transcrever | Parakeet TDT 0.6B v3 (NVIDIA), local: cada palavra com o seu instante |
| 03 remover silêncios | Corta pausas mortas |
| 04 remover erros | A IA acha as tentativas erradas e você confere de ouvido |
| 05 suavizar cortes | Emendas sem estalo, com o rosto no lugar |
| 06 tratar áudio | Ruído (DeepFilterNet), equalização, compressão e volume; timbre escolhido de ouvido |
| 07 ajustar ritmo | Acelera de leve os trechos arrastados, se precisar |
| 08 e 09 | Legenda gravada no vídeo (vários estilos) ou motion graphics feitos em código |
| 10 adicionar música | Trilha sob a voz, com o volume baixando quando há fala |
| 11 entregar | Guarda vídeo, voz, música e transcrição e mede o arquivo final (volume, pico e clarões) |
| `efeitos.py` | Registra os efeitos de cada vídeo, com folha de quadros, para pedir igual depois |
| `limpar.py` | Último passo: guarda as gravações, confere tudo e manda a pasta de trabalho para a Lixeira (só com o seu ok) |
| `arquivar-post.py` | Depois da postagem: o dia no nome da pasta, `final/` com o que foi ao ar e `versoes/` com o resto |
| `estudar-referencia.py` | Grade cega de primeira impressão no mudo e comparador A/B de referências |
| `analisar-musica.py` | Estima BPM real, sugere `--inicio` para virada e exporta `grade.js` (grave, médio, agudo) |
| `auditar-video.py` | Audita MP4 pós-render (BT.709, PTS, flash, bloco preto, ritmo), gera tiras, slit-scan 1:1 e player A/B |
| `auditar-som.py` e `ouvir-mix.py` | Mede loudness, fase mono, bordas e sincronia dos `CUES`, e abre sala A/B nivelada com modo celular |

### O motor de animação (`editor/motion/`)

A animação é uma página HTML em que tudo é função do tempo. O motor fotografa quadro a quadro num navegador sem janela
e monta o MP4, então o vídeo sai liso em qualquer computador. Ele traz:

- **Modelos prontos:** título, lista, cartão, contador, fichas, citação, fecho e legenda cinética casada com a fala.
- **Gestos com física:** curvas de velocidade, preparo, contato e assentamento, câmera que viaja e respira, temperamento
  (sóbrio, firme, vivo, brincalhão).
- **Acabamento:** grão, brilho, glitch, varridas, track matte, paralaxe.
- **GSAP:** texto entrando por máscara, traço se desenhando, ícone virando outro, cartões se reorganizando.
- **3D (Three.js):** mockup de celular, objetos, texto 3D, mão e seta do mouse tocando numa tela.
- **Cartoon (opcional):** personagem de desenho em mundo 3D, em dois visuais (com contorno, ou boneco desenhado dentro de um
  ambiente realista com modelos do Poly Haven). Só entra se você pedir; sem ele, o resto do editor funciona igual.
- **Foto com profundidade:** uma foto parada ganha câmera e profundidade (Depth Anything V2, local).
- **Luz real (opcional):** a versão final do cartoon realista calculada no Blender, no seu computador ou de graça no Kaggle.
- **Som:** 61 efeitos sintetizados em código, música lo-fi no ritmo da edição e trilha composta para a peça.
  A música nunca é acelerada nem esticada: a edição cai na grade dela.

Os exemplos de `editor/motion/exemplos/` são um catálogo. Cada vídeo usa só o que o contexto pede.

## O que instalar

`python editor/verificar.py --instalar` confere e instala o que dá. Programas do sistema você instala uma vez:

| Programa | Para quê | Como |
|---|---|---|
| Python 3.10+ (64 bits) | Etapas do editor | python.org (no Mac, o de python.org, não o do Homebrew) |
| FFmpeg 7+ completo | Cortes, áudio, legenda | Windows: `winget install -e --id Gyan.FFmpeg`. Mac: `brew install ffmpeg-full` e `brew link --force ffmpeg-full` |
| Node.js 22+ | Motor de animação | nodejs.org; depois o `verificar.py` instala o resto |
| DeepFilterNet (opcional) | Limpeza de ruído | O `verificar.py` mostra o link do seu sistema; salve em `ferramentas/` |
| Blender 5.2 (opcional) | Luz real do cartoon | blender.org, só se for usar |

Espaço: uns 6 GB livres. Na primeira transcrição o modelo de fala é baixado (cerca de 2,5 GB).

## Estrutura

```
AGENTS.md        regras para a IA (CLAUDE.md só aponta para ele)
.claude/ .agents/ atalhos /editar-video e /motion
editor/
  etapas/        00 a 11, verificar ambiente, folhas para os julgadores, limpeza
  motion/        render, motor/, exemplos/, modelos/ (3D), profundidade/, luz-real/, música e efeitos
  docs/          FASES, CRITERIOS, PROCESSO, BRIEFING, LEGENDAS, RITMO, DESEMPENHO, MOTION,
                 julgadores/ (revisores) e motion/ (capítulos: curvas, câmera, GSAP, 3D, cartoon...)
marca/           design.md (a identidade), KIT-DE-MARCA.md (a entrevista), fontes/, logo/, referencias/
assets/          trilhas e efeitos sonoros, com as licenças
projeto/         vocabulário da transcrição, histórico de estilos e catálogo de efeitos deste projeto
ferramentas/     programas de terceiros (deep-filter), fora do git
videos/<nome>/   um vídeo por pasta; do git só entram a cena e o briefing
```

## Licença

Qualquer pessoa pode usar o editor de graça para fazer os próprios vídeos, inclusive os do seu trabalho, e estudar o código. Não pode
revender nem redistribuir o código. Os vídeos que você faz são seus. Leia [LICENSE](LICENSE).

## Licenças de terceiros e assets

| Item | Licença | Onde fica |
|---|---|---|
| Trilha `soundtrack-lofi` (autor do editor) | CC0 1.0 (Domínio Público) | `assets/soundtracks/LEIAME.md` |
| Parakeet TDT 0.6B v3 (NVIDIA) | CC-BY-4.0, com crédito à NVIDIA | Baixado na primeira transcrição |
| Three.js, postprocessing, Playwright | MIT, Zlib, Apache 2.0 | Instalados pelo `npm install` |
| GSAP | Licença padrão da GSAP (gratuita) | Instalado pelo `npm install` |
| Código do cartoon (contorno, luz, texturas) | MIT, adaptado de terceiro | `editor/motion/motor/cartoon/LICENCA-MIT.txt` |
| Foto com profundidade (cinematic-skills) e Depth Anything V2 Small | MIT e Apache 2.0 | `editor/motion/profundidade/` |
| Modelos 3D e luz de sala do Poly Haven | CC0 | Baixados por `baixar.mjs`; lista em `editor/motion/modelos/polyhaven/LICENCAS.md` |
| Mãos 3D, seta do mouse (Lucide) | CC0, ISC | `editor/motion/modelos/mao/LEIAME.md` e `licencas/lucide-ISC-LICENSE.txt` |
| Fontes Archivo, Instrument Serif, JetBrains Mono, Space Grotesk | OFL | Pacotes de fonte do `npm install` |
| DeepFilterNet | MIT/Apache 2.0 | Baixado à parte |
| FFmpeg, Blender | GPL | Instalados à parte, não acompanham o projeto |
| Efeitos sintetizados, Kenney e Earshot | CC0 (Kenney/sintetizados), MIT + modelos CC0 (Earshot) | `assets/sound-effects/LEIAME.md` e `earshot/LEIAME.md` |
| Auditoria pós-render, sala A/B, comparador de referências, análise musical, render retomável e curvas adaptados de [Leonxlnx/cinetic](https://github.com/Leonxlnx/cinetic) | MIT | `editor/LICENCA-cinetic.txt` |
| Sons do Mixkit e do Pixabay | Proíbem redistribuir | Nunca entram no repositório: ficam só no computador de quem baixou |

## Privacidade

Vídeos, gravações e transcrições ficam fora do git (`.gitignore`). Se o vídeo mostra tela de sistema, ela é refeita em
código com dados fictícios, nunca print com dado de cliente ou paciente.
