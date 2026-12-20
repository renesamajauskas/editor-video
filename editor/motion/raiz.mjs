// Onde estão as pastas e o que o navegador da animação pode ler. Usado pelo render.mjs e pela previa.mjs.
//
// O editor roda dentro do Consultório OS ou sozinho. Só as pastas liberadas são servidas à cena: dados
// clínicos, comerciais e financeiros ficam fora do alcance.

import { existsSync, statSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

export const MOTION = dirname(fileURLToPath(import.meta.url));
const PROJETO = resolve(MOTION, '..', '..');
const CONSULTORIO = resolve(PROJETO, '..', '..', '..', '..');
const PREFIXO = '/Operacao/marketing/ferramentas/editor-video';
const NO_CONSULTORIO = existsSync(join(CONSULTORIO, 'Contexto')) && resolve(CONSULTORIO, '.' + PREFIXO) === PROJETO;
export const RAIZ = NO_CONSULTORIO ? CONSULTORIO : PROJETO;
const LIBERADAS = NO_CONSULTORIO ? [join(RAIZ, 'Operacao', 'marketing'), join(RAIZ, 'Contexto', 'marca')]
  : ['editor', 'videos', 'assets', 'marca'].map((p) => join(RAIZ, p));

export const ehArquivo = (f) => existsSync(f) && statSync(f).isFile();
export const liberado = (arquivo) => LIBERADAS.some((p) => arquivo.startsWith(p + sep)) && !/(^|[\\/])\.env[^\\/]*$/i.test(arquivo);

// Arquivo pedido pela cena (caminho de URL já decodificado), ou null se não existe ou não é liberado.
// Com o editor sozinho, o prefixo do Consultório OS nos caminhos das cenas aponta para a própria pasta do editor.
export function arquivoDoPedido(caminho) {
  const pedido = !NO_CONSULTORIO && caminho.startsWith(PREFIXO + '/') ? caminho.slice(PREFIXO.length) : caminho;
  const arquivo = resolve(RAIZ, '.' + pedido);
  return liberado(arquivo) && ehArquivo(arquivo) ? arquivo : null;
}
