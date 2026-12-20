# Loop e leitura

Motor: `tempoLoop`, `respiraLoop` e `tempoDeLeitura` em `editor/motion/motor/gestos.js`. Exemplo: `exemplos/carrossel-loop/`.

## Loop de carrossel

O vídeo do carrossel roda em loop: o último quadro emenda no primeiro. Duas estratégias:

- **Espelho:** a saída é a entrada ao contrário e mais rápida (o que entrou freando sai acelerando).
- **Desfazer:** os elementos se desmontam de outro jeito até o estado do quadro 0.

Tudo que respira ou deriva tem período que divide o loop (`respiraLoop(t, periodo, voltas)`). Desloque o relógio (`tempoLoop(t + desloc, loop)`) para o quadro 0 já mostrar a peça montada: é ele que aparece enquanto a pessoa desliza.

## Tempo de leitura

`tempoDeLeitura(texto, { falado, numero })` dá o mínimo que um texto fica parado: número 1,7 s; até 3 palavras 1 s; frases maiores pelo tamanho. Texto que acompanha a fala pode ser mais curto. Animação que distrai enquanto o texto deve ser lido atrapalha: o texto assenta, depois o resto se mexe.

## Zona segura

As margens de cada formato (Reels, anúncio, Stories, carrossel) ficam numa tabela só, em [LEGENDAS.md](../LEGENDAS.md), seção 8. Diga o formato na cena (`montar({ formato: 'reels-organico' })`): a legenda, as classes `.area-segura`, `.slot-fala-topo` e `.slot-fala-base` e as variáveis `--zona-topo`, `--zona-base`, `--zona-esq` e `--zona-dir` seguem essa tabela. Para ver as faixas: `--guias` na folha ou a tecla G na prévia.

## 60 fps

Vídeo só de motion pode sair a 60 fps: `09-motion-graphics.py <nome> --preparar --sem-video --duracao 60 --fps 60`. Renderize de novo com o mesmo `--fps` se o `dados.js` for regravado.

Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
