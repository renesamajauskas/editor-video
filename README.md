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
    INICIO(["Início da sessão\nverificar.py --se-preciso"]) --> ENTRADA{"Qual é o material?"}

    %% --- ENTRADAS ---
    ENTRADA -->|"Várias tomadas"| E00["00-montar-tomadas.py\nTranscreve todas, analisar-ritmo.py,\nmontagem.json + --ouvir"]
    ENTRADA -->|"1 gravação"| E01["01 extrair áudio -> 02 transcrever\nParakeet local + vocabulario.md"]
    ENTRADA -->|"Sem gravação\n(só animação)"| C_PREP["09-motion-graphics.py\n--preparar --sem-video --duracao N"]

    E01 --> E03["03-remover-silencios.py\nCorta pausas mortas"]
    E03 --> E04["04-remover-erros.py\n--sugerir + validação de ouvido"]

    %% --- FASE 1: FALA ---
    subgraph FASE1["Fase 1: Fala (vídeo gravado)"]
        direction TB
        E05["05-suavizar-cortes.py\nPunch-in/out, J/L-cut, rosto"]
        E06["06-tratar-audio.py\nDeepFilterNet, EQ, -16 LUFS,\n--comparar-timbres de ouvido"]
        E07["07-ajustar-ritmo.py (opcional)\nAcelera trechos arrastados + --aplicar"]
        J_FALA["Julgadores: História + Fala\n+ Aprovação de ouvido"]
        ENT_FALA["11-entregar.py --fase fala\nTranscrição, voz e sem-animacao.mp4"]
        E05 --> E06 --> E07 --> J_FALA --> ENT_FALA
    end

    E00 --> E05
    E04 --> E05

    ENT_FALA --> CAMINHO{"Qual caminho seguir?"}

    %% --- CAMINHO A: LEGENDA PURA ---
    subgraph CAMA["Caminho A: Legenda pura"]
        direction TB
        A_COMP["comparar-legendas.py\nEscolhe estilo + 08 SRT (opcional)"]
        A_LEG["09-adicionar-legendas.py\nFINAL-legenda.mp4 (área segura)"]
        A_MUS["10-adicionar-musica.py (opcional)\nTrilha com ducking sob a voz"]
        A_COMP --> A_LEG --> A_MUS
    end

    CAMINHO -->|"A. Só legenda"| A_COMP

    %% --- PREPARO DOS CAMINHOS B E C ---
    CAMINHO -->|"B. Gravado + Motion"| B_PREP["09-motion-graphics.py --preparar\nGera dados.js, roteiro.txt e cena.html"]
    C_PREP --> TRILHA_C["Trilha primeiro (andamento fixo)\ncompor.py ou analisar-musica.py\n(--virada + grade.js com bandas)"]

    %% --- FASE 2: RASCUNHO ---
    subgraph FASE2["Fase 2: Rascunho (Caminhos B e C)"]
        direction TB
        REF["estudar-referencia.py (opcional)\n--primeira-impressao (mudo) e --par A/B"]
        BRIEF["BRIEFING.md (até 2 rodadas)\nDireção visual, tabela de cenas,\nmapa de som e teste de emenda"]
        RASC["Rascunho em blocos simples\nPrévia ao vivo: render.mjs --previa"]
        J_RASC["Julgador: Rascunho\n+ Aprovação em movimento"]
        ENT_RASC["11-entregar.py --fase rascunho"]
        REF --> BRIEF --> RASC --> J_RASC --> ENT_RASC
    end

    B_PREP --> REF
    TRILHA_C --> REF

    %% --- FASE 3: ACABAMENTO ---
    subgraph FASE3["Fase 3: Acabamento (Motion + Som)"]
        direction TB
        CENA["Cena completa em cena.html\nMotor, gestos, efeitos, GSAP, 3D,\ncartoon, foto-profunda, luz real opcional"]
        SOM["Som e música na grade\nsfx.mjs (alinhamento de ataque), criar-som.py,\nmusica.py / compor.py / analisar-musica.py"]
        REV["Revisão antes do render\n--folha (QA visual + movimento)\n+ render.mjs --previa"]
        RENDER["Render paralelo: render.mjs\n--retomar por blocos (SHA-256),\nmaster 2-pass -16 LUFS + limiter 4x\n(+ etapa 10 se houver voz)"]
        CENA --> SOM --> REV --> RENDER
    end

    ENT_RASC --> CENA

    %% --- AUDITORIA E JULGADORES FINAIS ---
    subgraph AUDIT["Auditoria pós-render e Julgadores finais"]
        direction TB
        AUD_V["auditar-video.py\nBT.709, PTS, flash, bloco preto, ritmo,\n--tiras, --detalhe 1:1 e --html A/B"]
        AUD_S["auditar-som.py + ouvir-mix.py\nLUFS, fase mono, bordas, cues,\nsala A/B nivelada + modo celular"]
        J_FIN["Julgadores: Movimento + Imagem + Som\nfolhas-para-julgar.py + relatórios"]
        APROV{"Aprovado pela pessoa?"}
        AUD_V --> J_FIN
        AUD_S --> J_FIN
        J_FIN --> APROV
    end

    A_MUS --> AUD_V
    A_MUS --> AUD_S
    RENDER --> AUD_V
    RENDER --> AUD_S
    APROV -->|"Ajustes (nota 5 ou 8)"| CENA

    %% --- ENTREGA ---
    subgraph FIM["Entrega e limpeza"]
        direction TB
        ENT_FIN["11-entregar.py --fase final --versao vN\nSalva vídeo, áudio, música, ARQUIVOS.md\ne checagem de volume, pico e clarões"]
        LIMP["limpar.py --confirmar (opcional)\nEnvia intermediários para a Lixeira"]
        ENT_FIN --> LIMP
    end

    APROV -->|"Sim"| ENT_FIN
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
- **Cartoon:** personagem de desenho em mundo 3D, em dois visuais (com contorno, ou boneco desenhado dentro de um
  ambiente realista com modelos do Poly Haven).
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
projeto/         vocabulário da transcrição e histórico de estilos deste projeto
ferramentas/     programas de terceiros (deep-filter), fora do git
videos/<nome>/   um vídeo por pasta; do git só entram a cena e o briefing
```

## Licença

O código próprio deste editor é licenciado para **uso pessoal** (todos os direitos reservados). Leia [LICENSE](LICENSE).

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
| Auditoria pós-render, sala A/B, comparador de referências, análise musical, render retomável e curvas adaptados de [Leonxlnx/cinetic](https://github.com/Leonxlnx/cinetic) | MIT | `editor/etapas/` e `editor/motion/` |
| Sons do Mixkit e do Pixabay | Proíbem redistribuir | Nunca entram no repositório: ficam só no computador de quem baixou |

## Privacidade

Vídeos, gravações e transcrições ficam fora do git (`.gitignore`). Se o vídeo mostra tela de sistema, ela é refeita em
código com dados fictícios, nunca print com dado de cliente ou paciente.
