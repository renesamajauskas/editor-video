// Baixa os modelos, materiais e a luz de sala do Poly Haven usados pelo cartoon realista
// (motor/cartoon/camada-realista.js e cenarios-realistas.js). Licença CC0: LICENCAS.md.
//
//   node editor/motion/modelos/polyhaven/baixar.mjs            baixa o que falta (perto de 110 MB)
//   node editor/motion/modelos/polyhaven/baixar.mjs croissant  só os nomes pedidos (outro do Poly Haven também serve)
//
// Cada arquivo tem a integridade conferida. O que já está aqui e confere não é baixado de novo.
// Rodar da pasta editor-video. A IA só roda com o ok da pessoa para o download.

import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const PASTA = dirname(fileURLToPath(import.meta.url));
const TODOS = ['lythwood_room', 'laminate_floor_02', 'beige_wall_001', 'oak_veneer_01', 'wooden_table_02', 'dining_chair_02',
  'modern_wooden_cabinet', 'modern_ceiling_lamp_01', 'strawberry_chocolate_cake', 'croissant', 'potted_plant_01', 'potted_plant_02',
  'hanging_picture_frame_01', 'ceramic_vase_01', 'ceramic_vase_02', 'tea_set_01', 'modern_arm_chair_01', 'mid_century_lounge_chair',
  'wooden_display_shelves_01', 'food_apple_01', 'food_avocado_01', 'wooden_bowl_02'];
const RESOLUCAO = '2k';
const CABECALHO = { 'User-Agent': 'editor-video-motion/1.0' };

const md5 = (b) => createHash('md5').update(b).digest('hex');
async function baixar(url, destino, esperado) {
  if (existsSync(destino) && md5(readFileSync(destino)) === esperado) return 0;
  const r = await fetch(url, { headers: CABECALHO });
  if (!r.ok) throw new Error(`${r.status} em ${url}`);
  const b = Buffer.from(await r.arrayBuffer());
  if (md5(b) !== esperado) throw new Error(`arquivo corrompido: ${url}`);
  mkdirSync(dirname(destino), { recursive: true }); writeFileSync(destino, b);
  return b.length;
}

const nomes = process.argv.slice(2).length ? process.argv.slice(2) : TODOS;
let total = 0;
for (const nome of nomes) {
  const r = await fetch(`https://api.polyhaven.com/files/${nome}`, { headers: CABECALHO });
  if (!r.ok) { console.error(`  ${nome}: não encontrado no Poly Haven (${r.status})`); process.exitCode = 1; continue; }
  const info = await r.json(), pasta = join(PASTA, nome);
  let bytes = 0;
  if (info.hdri) {
    const f = info.hdri[RESOLUCAO].hdr; bytes += await baixar(f.url, join(pasta, `${nome}.hdr`), f.md5);
  } else {
    const g = info.gltf?.[RESOLUCAO]?.gltf;
    if (!g) { console.error(`  ${nome}: sem versão glTF ${RESOLUCAO}`); process.exitCode = 1; continue; }
    bytes += await baixar(g.url, join(pasta, `${nome}.gltf`), g.md5);
    for (const [caminho, f] of Object.entries(g.include ?? {})) bytes += await baixar(f.url, join(pasta, caminho), f.md5);
  }
  total += bytes;
  console.log(`  ${nome}: ${bytes ? (bytes / 1e6).toFixed(1) + ' MB baixados' : 'já estava aqui'}`);
}
console.log(`  Pronto: ${(total / 1e6).toFixed(1)} MB baixados.`);
