# Efeitos sonoros curados (Earshot)

Pacote de **19 efeitos sonoros (29 arquivos WAV, 5.02 MB)** gerados com o [earshot](https://github.com/Leonxlnx/earshot) (v1.0.0) e aprovados de ouvido para uso imediato nas cenas de motion graphics.

O `editor/motion/sfx.mjs` carrega `nomes.json` automaticamente: quando uma cena pede um desses nomes em `window.CUES`, o som desta pasta toca no lugar do sintetizado em código, revezando as variações quando há mais de um arquivo.

## Licença

Livre para uso comercial, edição de vídeo e redistribuição sem obrigação de crédito. Os arquivos foram renderizados localmente pelo `earshot` (código MIT), cujos modelos aprendidos derivam de gravações em domínio público / CC0 (BigSoundBank, Kenney, VCSL, VSCO-2 CE, Karoryfer e uploads CC0 do Freesound).

## Conteúdo

| Nome no `sfx.mjs` | Arquivo(s) | Design no Earshot |
|---|---|---|
| `click` | `click.wav` | `click/cursor` |
| `tick` | `tick-1.wav`, `tick-2.wav` | `tick/key` |
| `tecla` | `tecla.wav` | `typing_key/thock` |
| `tecla_solta` | `tecla_solta-1.wav`, `tecla_solta-2.wav` | `toggle/key_up` |
| `troca_sopro` | `troca_sopro.wav` | `whoosh/soft` |
| `chicote` | `chicote-1.wav`, `chicote-2.wav` | `whoosh/fast` |
| `swoosh_curto` | `swoosh_curto-1.wav`, `swoosh_curto-2.wav` | `slide/paper` |
| `thump` | `thump.wav` | `kick/soft` |
| `impacto_titulo` | `impacto_titulo-1.wav`, `impacto_titulo-2.wav` | `title/bag` |
| `glitch` | `glitch-1.wav`, `glitch-2.wav` | `glitch/short` |
| `check` | `check-1.wav`, `check-2.wav`, `check-3.wav` | `success/fifth` , `success/rise` , `success/done` |
| `obturador` | `obturador.wav` | `camera/shutter` |
| `dinheiro` | `dinheiro.wav` | `cash_register/open` |
| `bater_porta` | `bater_porta-1.wav`, `bater_porta-2.wav` | `door/knock` |
| `porta_batendo` | `porta_batendo.wav` | `thump/door` |
| `passos` | `passos.wav` | `step/floorboard` |
| `digitacao` | `digitacao-1.wav`, `digitacao-2.wav` | `keyboard/mechanical (aguda)` , `keyboard/laptop` |
| `aplausos` | `aplausos.wav` | `applause/audience` |
| `brasa` | `brasa.wav` | `fire/camp` |

## Quer gerar novos sons ou auditar áudio? (Opcional)

Não é obrigatório instalar nada para usar os arquivos acima. Se quiser liberdade para gerar novos efeitos sob demanda por texto ou auditar mixagem/sincronia automaticamente com a IA, instale o projeto original na sua máquina:

- Repositório oficial: https://github.com/Leonxlnx/earshot
- Geração de sons (leve, só CPU, sem baixar modelos):
  ```bash
  uv tool install --python 3.12 "earshot @ git+https://github.com/Leonxlnx/earshot"
  ```
- Com audição e servidor MCP (baixa modelos locais CLAP + AudioSet, ~2,2 GB em disco):
  ```bash
  uv tool install --python 3.12 "earshot[listen,mcp] @ git+https://github.com/Leonxlnx/earshot"
  ```
