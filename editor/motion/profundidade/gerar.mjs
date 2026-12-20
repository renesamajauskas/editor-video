// Gera o mapa de profundidade de uma foto (perto = claro), para a peça motor/foto-profunda.js.
//
//   node editor/motion/profundidade/gerar.mjs <foto> [<foto> ...]
//
// Sai <foto>-prof.png ao lado da foto. Na primeira vez: npm install nesta pasta. O modelo (95 MB) baixa sozinho e fica
// em node_modules/. A foto não sai do computador.
//
// Modelo: Depth Anything V2 SMALL, licença Apache 2.0. Não trocar pelo Base, Large ou Giant: a licença deles
// (CC BY-NC 4.0) não permite uso comercial.

import { existsSync } from 'node:fs';
import { extname } from 'node:path';

const MODELO = 'onnx-community/depth-anything-v2-small';
const fotos = process.argv.slice(2);
if (!fotos.length) { console.error('Uso: node gerar.mjs <foto> [<foto> ...]'); process.exit(1); }
const faltam = fotos.filter((f) => !existsSync(f));
if (faltam.length) { console.error(`Foto não encontrada: ${faltam.join(', ')}`); process.exit(1); }

const { pipeline, RawImage } = await import('@huggingface/transformers').catch(() => {
  console.error('Falta instalar: rode npm install em editor/motion/profundidade/');
  process.exit(1);
});
const { default: sharp } = await import('sharp');

const estimar = await pipeline('depth-estimation', MODELO, { dtype: 'fp32' });
for (const foto of fotos) {
  const { data, info } = await sharp(foto).rotate().removeAlpha().toColourspace('srgb').raw().toBuffer({ resolveWithObject: true });
  const { depth } = await estimar(new RawImage(new Uint8ClampedArray(data), info.width, info.height, info.channels));
  const destino = foto.slice(0, -extname(foto).length) + '-prof.png';
  // Mapa bem suave de propósito: com as bordas duras que saem do modelo, linha reta entorta e textura fina ondula
  // (testado em fotos nossas). Crescer antes quem está perto mantém o contorno da pessoa dentro da área dela.
  const raio = Math.max(1, Math.round(info.width / 400)), suave = info.width / 48;
  await sharp(Buffer.from(depth.data), { raw: { width: depth.width, height: depth.height, channels: depth.channels } })
    .toColourspace('b-w').median(9).dilate(raio).blur(suave).png().toFile(destino);
  console.log(`  ${info.width}x${info.height} -> ${destino}`);
}
