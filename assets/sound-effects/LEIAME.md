# Efeitos sonoros para a edição

Efeitos sonoros para as cenas de motion graphics (`09-motion-graphics.py`). Nas cenas, cada som é um
cue em `window.CUES` (ou nos `cues` de um modelo):

- **Sintetizado em código:** `{ t: 12.5, tipo: 'dinheiro', vol: 0.6 }`. A lista fica em `codigo/catalogo.md`
  e dá para ouvir todos de uma vez em `codigo/catalogo.wav`.
- **Arquivo baixado:** `{ t: 12.5, arquivo: 'assets/sound-effects/kenney-rpg-audio/Audio/doorClose_1.ogg', vol: 0.6 }`
  (caminho a partir da raiz do projeto; qualquer formato que o FFmpeg leia).

Para os sons de código, rode de novo `node editor/motion/sfx.mjs --exportar` depois de mudar
`editor/motion/sfx.mjs`.

## Seus sons, chamados pelo nome

Baixou um som? Guarde na pasta da fonte e dê um nome a ele num `nomes.json` dentro da mesma pasta:

```json
{ "yay": "meu-yay.mp3", "risada_malefica": ["risada-1.mp3", "risada-2.mp3"] }
```

Na cena, vale o nome: `somSolto('yay', ['pronto', 12])`. Com vários arquivos num nome, eles se revezam.
Nome igual ao de um som de código (`tiro`, `laser`) faz a sua gravação tocar no lugar. O volume é
igualado sozinho. A licença continua valendo: registre a origem na tabela de downloads.

## Pastas

| Pasta | Origem | Licença |
|---|---|---|
| `codigo/` | sintetizados em `editor/motion/sfx.mjs` | nossos, sem restrição |
| `earshot/` | renderizados com [Leonxlnx/earshot](https://github.com/Leonxlnx/earshot) v1.0.0 | livre para uso comercial e redistribuição sem atribuição (MIT / modelos de gravações CC0) |
| `kenney-*/` | pacotes de áudio de kenney.nl | CC0 (domínio público, sem atribuição) |
| `mixkit/` | mixkit.co, arquivo por arquivo | Mixkit Sound Effects Free License: uso comercial em vídeo, sem atribuição; não pode redistribuir os arquivos soltos, como banco de sons, nem dentro de uma ferramenta ou template |
| `pixabay/` | pixabay.com, arquivo por arquivo | Pixabay Content License: uso comercial, sem atribuição; não pode vender o som sozinho |

## Regras

- Só fontes com licença que permita **uso comercial em vídeo, sem atribuição obrigatória** (as acima).
  Nada de BBC Sound Effects (só uso pessoal/educacional) nem de sons de "sites de download" sem licença
  clara.
- Cada arquivo baixado fica na pasta da sua fonte, com o nome original, e entra na tabela abaixo
  (de onde veio, a licença e a data), para dar para provar a origem se alguém perguntar.
- A pasta não vai para nenhum lugar público: as licenças do Mixkit e do Pixabay não permitem
  redistribuir os arquivos soltos. Se este kit de edição for compartilhado como ferramenta, vão só
  `codigo/`, `earshot/` e `kenney-*/` (livres para redistribuição); `mixkit/` e `pixabay/` ficam de fora.

## O que tem em cada pasta

| Pasta | Sons | Destaques |
|---|---|---|
| `codigo/` | 61 | check, buzina de erro, laser, tiro, explosão, queda de desenho, boing, trombone triste, suspense, plim, grilos, fita voltando, aplausos, pop afinado, notas de subida e queda, virada, conclusão, trocas (sopro e notas), dinheiro, moedas, coração, batidas na porta, porta batendo, passos, TV fora do ar, glitch, ding, sucesso, festa, erro, tic-tac, obturador, digitação, sino, boom, riser, tambor |
| `earshot/` | 29 (19 nomes) | pacote curado pronto para distribuição (`nomes.json` carregado automaticamente): click, tick, tecla, tecla_solta, troca_sopro, chicote, swoosh_curto, thump, impacto_titulo, glitch, check (3 variações), obturador, dinheiro, bater_porta, porta_batendo, passos, digitação (2 variações), aplausos e brasa. Instalação do `earshot` completo é opcional: ver `earshot/LEIAME.md` |
| `kenney-impact-sounds/` | 130 | `footstep_*` (carpete, concreto, grama, neve, madeira), `impactWood_*`, `impactMetal_*`, `impactGlass_*`, `impactBell_*`, `impactPunch_*`, `impactPlate_*` |
| `kenney-rpg-audio/` | 50 | `doorOpen_*`, `doorClose_*`, `footstep*`, `handleCoins*`, `bookFlip*`, `chop`, `creak*`, `drawKnife*`, `metalClick` |
| `kenney-interface-sounds/` | 100 | `click_*`, `confirmation_*`, `error_*`, `glitch_*`, `open_*`, `close_*`, `drop_*`, `bong_*`, `toggle_*`, `switch_*` |
| `kenney-digital-audio/` | 60 | `laser*`, `powerUp*`, `zap*`, `phaserUp*`/`phaserDown*`, `highUp`, `highDown`, `twoTone*`/`threeTone*`, `pepSound*` |
| `kenney-casino-audio/` | 50 | `card-*` (embaralhar, deslizar, colocar), `chip*` (fichas), `dice*` (dados) |
| `mixkit/` | 8 | batendo na porta, porta batendo, coração (batida única e rápido), estática curta e longa, passos de salto alto, aplausos |
| `pixabay/` | 1 | "yay" de um grupo comemorando |

## Registro de downloads

| Data | Arquivo ou pacote | Fonte (URL) | Licença |
|---|---|---|---|
| 2026-10-24 | Impact Sounds (130 sons) | https://kenney.nl/assets/impact-sounds | CC0 (License.txt na pasta) |
| 2026-10-24 | RPG Audio (50 sons) | https://kenney.nl/assets/rpg-audio | CC0 (License.txt na pasta) |
| 2026-10-24 | Interface Sounds (100 sons) | https://kenney.nl/assets/interface-sounds | CC0 (License.txt na pasta) |
| 2026-10-24 | Digital Audio (60 sons) | https://kenney.nl/assets/digital-audio | CC0 (License.txt na pasta) |
| 2026-10-24 | Casino Audio (50 sons) | https://kenney.nl/assets/casino-audio | CC0 (License.txt na pasta) |
| 2026-10-24 | mixkit/batendo-na-porta-197.wav ("Knocking on a thick wooden door") | https://assets.mixkit.co/active_storage/sfx/197/197.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/porta-batendo-194.wav ("Slamming a door") | https://assets.mixkit.co/active_storage/sfx/194/194.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/coracao-batida-unica-490.wav ("Human single heart beat") | https://assets.mixkit.co/active_storage/sfx/490/490.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/coracao-rapido-493.wav ("Fast Heartbeat") | https://assets.mixkit.co/active_storage/sfx/493/493.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/estatica-curta-1456.wav ("Short static noise") | https://assets.mixkit.co/active_storage/sfx/1456/1456.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/estatica-longa-chiados-1448.wav ("Long static noise with crackles") | https://assets.mixkit.co/active_storage/sfx/1448/1448.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/passos-salto-alto-542.wav ("Footsteps on heels on the pavement") | https://assets.mixkit.co/active_storage/sfx/542/542.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | mixkit/aplausos-grupo-pequeno-517.wav ("Small group light applause") | https://assets.mixkit.co/active_storage/sfx/517/517.wav | Mixkit Sound Effects Free License |
| 2026-10-24 | pixabay/yay-grupo-101509.mp3 ("Group_Yay_Cheer", por freesound_community) | https://pixabay.com/sound-effects/people-group-yay-cheer-101509/ | Pixabay Content License |
