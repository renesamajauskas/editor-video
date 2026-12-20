# Desempenho

O editor ajusta sozinho o uso do processador, da memória e da placa de vídeo ao computador em que está rodando.
Não é preciso configurar nada. Para ver o que foi escolhido: `python editor/verificar.py --completo`, linha `desempenho (...)`.

---

## 1. Como o editor se adapta a cada computador

Toda a lógica de adaptação fica concentrada em dois pontos:

- **Etapas em Python (03, 04, 05, 07 e 09):** `editor/etapas/desempenho.py`
- **Motor de animações em Node/Playwright:** `editor/motion/render.mjs` (chamado pela etapa `09-motion-graphics.py`)

Ao rodar em qualquer máquina, o sistema lê a quantidade de threads da CPU, a memória RAM instalada, o sistema operacional e testa rapidamente se existe um codificador de vídeo dedicado em hardware realmente mais rápido que a CPU.

### Comportamento automático por perfil de máquina

| Computador | Navegadores em paralelo (`render.mjs`) | Codificador de vídeo (FFmpeg) | WebGL 3D (Chromium) |
|---|---|---|---|
| Notebook simples (8 GB RAM, 8 threads) | 1 processo (evita travar por falta de memória) | CPU (`libx264 veryfast` / `fast`) | Placa local (ou software se não houver) |
| Notebook intermediário (16 GB RAM, 16 threads, Intel Iris Xe) | 4 processos (2 threads por FFmpeg) | CPU (`libx264 veryfast` nas intermediárias, `fast` no final) | Intel Iris Xe (Direct3D 11 no Windows) |
| Desktop ou notebook forte (32 GB RAM, 16 threads, NVIDIA RTX) | 8 processos | GPU NVIDIA (`h264_nvenc`, preset p4/p5, modo CQ) | Placa NVIDIA (Direct3D 11 / Linux GPU) |
| Workstation (64 GB RAM, 24+ threads, NVIDIA) | Até 12 processos | GPU NVIDIA (`h264_nvenc`) | Placa NVIDIA |
| Mac Apple Silicon (M1/M2/M3/M4, 16 a 64 GB RAM) | 4 a 12 processos (conforme RAM e núcleos) | GPU Apple (`h264_videotoolbox`) | Apple Metal (`--use-angle=metal`) |

### Fórmula de paralelismo (RAM + CPU)

Antes, o motor abria até 8 navegadores Chromium + 8 processos do FFmpeg (com 4 threads cada = 32 threads), o que enchia 16 GB de RAM e sufocava notebooks.

Agora, o padrão automático usa:

```text
limite_ram = max(1, piso((RAM_em_GB - 3) / 3))
limite_cpu = max(1, piso(threads_CPU / 2))
processos  = min(12, limite_cpu, limite_ram)
```

No `render.mjs`, cada FFmpeg paralelo também recebe um limite proporcional de threads (`min(3, max(1, piso(threads_CPU / (processos * 2))))`) para deixar metade da CPU sempre livre para os navegadores desenharem e capturarem os quadros.

---

## 2. Perfis de qualidade e velocidade do FFmpeg

Em vez de usar `-preset medium` em todas as etapas, o editor separa os arquivos de bancada (intermediários) da entrega final:

| Perfil | Onde é usado | CPU (`libx264`) | NVIDIA (`h264_nvenc`) | Apple (`h264_videotoolbox`) |
|---|---|---|---|---|
| `intermediario` | Etapas 03, 04, 05 e 07 | `veryfast`, CRF 17 | `p4`, VBR CQ 17 | `q:v 72` |
| `final` | Etapa 09 (legendas) | `fast`, CRF 18 | `p5`, VBR CQ 18 | `q:v 68` |
| `previa` | Prévias com `--limite` | `veryfast`, CRF 18 | `p3`, VBR CQ 19 | `q:v 65` |
| `render.mjs` (motion) | Etapa 09 (animações) e slides em vídeo | `veryfast`, CRF 16 | `p4`, VBR CQ 17 | `q:v 70` |

Nas etapas intermediárias, o CRF foi reforçado de 18 para 17 (e 16 no `render.mjs`) para garantir fidelidade máxima antes da exportação final, mantendo a compressão rápida.

---

## 3. Medições reais de referência

Testado em 16/12/2026 em notebook Windows com Intel Core i7-1260P (16 threads), 16 GB RAM e Intel Iris Xe Graphics, gravando 10 segundos de vídeo vertical (1080x1920, 30 fps):

| Codificador / Preset | Tempo (10 s de vídeo) | Comparação com o padrão antigo |
|---|---|---|
| `libx264 -preset medium` (antigo) | 31,67 s | Referência (1x) |
| `libx264 -preset fast` (novo final) | 11,78 s | 2,7x mais rápido |
| `libx264 -preset veryfast` (novas intermediárias) | 7,85 s | 4,0x mais rápido |
| `h264_qsv` (Intel Quick Sync) | 47,82 s | Mais lento que a CPU neste chip |

No teste do motor 3D (3 segundos / 90 quadros em 1080x1440 com WebGL na Intel Iris Xe):
- Perfil otimizado automático (`3 processo(s)`, `libx264 veryfast`, `2 threads/parte`): **25 segundos** (~3,6 quadros/s, mantendo o computador responsivo).

### Por que o Intel Quick Sync (`h264_qsv`) fica fora do modo automático

Em chips com placa integrada Intel Iris Xe, o Quick Sync apresentou desempenho inferior ao `libx264 veryfast` na CPU e disputa recursos com o WebGL do Chromium. Por isso, o modo `auto` ativa codificação em GPU apenas para **NVIDIA NVENC** e **Apple VideoToolbox**, onde o ganho real é consistente.

---

## 4. Controles manuais (opcionais)

Se algum computador precisar de ajuste fino sem editar código, use as variáveis de ambiente ou flags:

- `EDITOR_CODIFICADOR`: força o codificador nas etapas Python (`auto`, `cpu`, `nvenc`, `videotoolbox`, `qsv`).
- `MOTION_CODIFICADOR`: força o codificador no `render.mjs` (`auto`, `cpu`, `nvenc`, `videotoolbox`). Se não definida, herda `EDITOR_CODIFICADOR`.
- `MOTION_SEM_GPU=1`: força renderização 3D por software (SwiftShader) caso algum driver de placa dê problema.
- `--processos N`: sobrescreve a quantidade automática de navegadores no `render.mjs` e no `09-motion-graphics.py`.
- `--preset <nome>` e `--crf <n>`: sobrescrevem o preset e a qualidade em `09-adicionar-legendas.py` (e `--crf` em 05 e 07).
