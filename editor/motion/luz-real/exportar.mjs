// Empacota uma cena da camadaRealista para calcular o cenário no Blender com luz real (aqui ou no Kaggle). Ver LEIAME.md.
//   node editor/motion/luz-real/exportar.mjs <cena.html> <pasta de saída>   (da pasta editor-video)
// Grava sala.glb (parado), moveis.glb (bonecos e objetos que se mexem, só para sombra ou posição) e quadros.json (câmera, lente e posições).
// A cena precisa expor window.CENA3D = { ...k, bonecos: [palitoVolume], moveis: [grupos], somem: [grupos], lente: { abertura, foco } }.
import { createRequire } from 'node:module'; import { createServer } from 'node:http';
import { createReadStream, existsSync, mkdirSync, writeFileSync, statSync } from 'node:fs'; import { extname, join, resolve, relative, sep, dirname } from 'node:path'; import { fileURLToPath } from 'node:url'; import { RAIZ, arquivoDoPedido } from '../raiz.mjs';
const AQUI = dirname(fileURLToPath(import.meta.url)), { chromium } = createRequire(join(AQUI, '../render.mjs'))('playwright');
const [cenaArq, saida] = process.argv.slice(2).map((x) => resolve(x)); mkdirSync(saida, { recursive: true });
const T = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.gltf': 'model/gltf+json', '.jpg': 'image/jpeg', '.png': 'image/png' };
const s = createServer((q, r) => { const f = arquivoDoPedido(decodeURIComponent(new URL(q.url, 'http://x').pathname)); if (!f) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': T[extname(f)] ?? 'application/octet-stream' }); createReadStream(f).pipe(r); });
await new Promise((r) => s.listen(0, '127.0.0.1', r));
const angulo = process.platform === 'win32' ? ['--use-angle=d3d11']
  : process.platform === 'darwin' ? ['--use-angle=metal'] : [];
const b = await chromium.launch({ args: [...angulo, '--ignore-gpu-blocklist', '--enable-gpu'] }), p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
p.on('pageerror', (e) => console.error('ERRO', e.message));
await p.goto(`http://127.0.0.1:${s.address().port}/${relative(RAIZ, cenaArq).split(sep).join('/')}`); await p.evaluate(() => window.PRONTO);
const r = await p.evaluate(async () => {
  window.seek(0.01); const { THREE, cena, camera, bonecos, moveis = [], somem = [] } = window.CENA3D, { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
  const b64 = (buf) => { let x = ''; const u = new Uint8Array(buf); for (let i = 0; i < u.length; i += 32768) x += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(x); };
  const exp = (o) => new GLTFExporter().parseAsync(o, { binary: true, onlyVisible: true, maxTextureSize: 2048 }).then(b64);
  const fios = bonecos.flatMap((q) => q.fios), fora = new Set(), vivos = [];
  for (const q of bonecos) for (const raiz of [q.grupo, ...q.soltas]) raiz.traverse((o) => { fora.add(o); const m = o.material; if (o.isMesh && !fios.includes(o) && m.side !== THREE.BackSide && !m.transparent && o.geometry.attributes.position) vivos.push([o, 'boneco']); });
  for (const g of moveis) g.traverse((o) => { fora.add(o); if (o.isMesh) vivos.push([o, 'movel']); });
  somem.forEach((g, i) => { let n = 0; g.traverse((o) => { o.name = `some${i}_${n++}`; }); });
  const solto = new THREE.Scene(); vivos.forEach(([o, tipo], i) => { const m = new THREE.Mesh(o.geometry, o.material.isShaderMaterial ? new THREE.MeshStandardMaterial({ color: o.material.uniforms.cor.value, roughness: 1 }) : o.material); m.name = `${tipo}_${i}`; solto.add(m); });
  const moveisGlb = await exp(solto), antes = []; cena.traverse((o) => { if (fora.has(o) || o.isLight) { antes.push([o, o.visible]); o.visible = false; } });
  const sala = await exp(cena); for (const [o, v] of antes) o.visible = v;
  const { fps, duracao } = window.DADOS, n = Math.round(fps * duracao), quadros = [], c = (x) => +x.toFixed(5);
  for (let i = 0; i < n; i++) { const t = i / fps; window.ATUALIZAR3D(t); cena.updateMatrixWorld(true); camera.updateMatrixWorld();
    quadros.push({ cam: camera.matrixWorld.elements.map((x) => +x.toFixed(7)), fov: camera.fov, ...window.CENA3D.lente, some: somem.map((g) => g.visible),
      pecas: vivos.map(([o]) => (bonecos.some((q) => !q.grupo.visible && q.soltas.concat(q.grupo).some((z) => { let a = o; while (a) { if (a === z) return true; a = a.parent; } return false; })) ? null : o.matrixWorld.elements.map(c))),
      fios: fios.map((f) => ({ r: f.geometry.parameters.radius, p: f.geometry.parameters.path.getPoints(20).map((v) => [c(v.x), c(v.y), c(v.z)]) })) }); }
  return { sala, moveisGlb, json: JSON.stringify({ fps, tela: window.TELA, nomes: vivos.map(([, tipo], i) => `${tipo}_${i}`), quadros }) };
});
writeFileSync(join(saida, 'sala.glb'), Buffer.from(r.sala, 'base64')); writeFileSync(join(saida, 'moveis.glb'), Buffer.from(r.moveisGlb, 'base64')); writeFileSync(join(saida, 'quadros.json'), r.json);
for (const f of ['sala.glb', 'moveis.glb', 'quadros.json']) console.log(f, (statSync(join(saida, f)).size / 1e6).toFixed(1) + ' MB'); await b.close(); s.close();
