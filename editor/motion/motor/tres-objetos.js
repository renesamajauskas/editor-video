// Peças 3D prontas para as cenas (Three.js): camada com brilho (bloom) e sombras, celular com tela
// animada, texto 3D em camadas, comidas, halter, prato e partículas. Tudo função pura do tempo.
//
//   import { camadaFX, celular, texto3d, ovoCortado, banana, brocolis, batataDoce, halter, prato, particulas, fontesProntas }
//     from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/tres-objetos.js';
//
// camadaFX é a camada3d de tres.js com pós-processamento (brilho que vaza das partes claras) e
// sombras suaves. Devolve também o canvas, para ir dentro de um matte, de uma varrida etc.

import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

export { THREE };

// As fontes da página precisam estar carregadas antes de desenhar texto em canvas (texturas).
// REGRA: nenhuma cor da marca é escrita aqui. Fundo, destaque e tinta vêm do estilo da cena (variáveis CSS).
// Só objetos com cor própria (ovo, madeira, metal, borracha) têm cor fixa. O que for da marca, leia da marca.
// A marca vem do estilo da cena (estilos/consultorio.css): fonte de display, mono e cor de destaque.
const _css = (v, padrao) => getComputedStyle(document.documentElement).getPropertyValue(v).trim() || padrao;
export const FONTE_DISPLAY = _css('--fonte-display', 'sans-serif');
export const FONTE_MONO = _css('--fonte-mono', 'monospace');
export const COR_DESTAQUE = _css('--destaque', '#D9FF3D');
export const COR_FUNDO = _css('--papel', '#0e0e12');
const _escuro = (hex, k = 0.38) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, '0')).join('');
export const fontesProntas = Promise.all([
  document.fonts.load(`900 100px ${FONTE_DISPLAY}`), document.fonts.load(`600 40px ${FONTE_MONO}`),
]);
const _antes = window.PRONTO ?? Promise.resolve();
window.PRONTO = Promise.all([_antes, fontesProntas]);
export function esperar(p) { const a = window.PRONTO; window.PRONTO = Promise.all([a, p]); return p; }

export function camadaFX({ ini = 0, fim = 1e9, montar, fundo = COR_FUNDO, fov = 32, bloom = { forca: 0.7, raio: 0.5, limiar: 0.95 },
  sombras = false, pai = null, exposicao = 1, tom = 'neutral', samples = 4 }) {
  const { w: W, h: H } = window.TELA ?? { w: 1080, h: 1920 };
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  canvas.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px`;
  (pai ?? document.getElementById('tela')).appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = tom === false || tom === 'nenhum' ? THREE.NoToneMapping
    : tom === 'aces' || tom === true ? THREE.ACESFilmicToneMapping
    : THREE.NeutralToneMapping;
  renderer.toneMappingExposure = exposicao;
  if (sombras) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; }
  const cena = new THREE.Scene();
  cena.background = new THREE.Color(fundo);
  const camera = new THREE.PerspectiveCamera(fov, W / H, 0.05, 400);
  camera.position.set(0, 0, 10);
  const alvoRT = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples });
  const comp = new EffectComposer(renderer, alvoRT);
  comp.setPixelRatio(1); comp.setSize(W, H);
  comp.addPass(new RenderPass(cena, camera));
  const passBloom = bloom ? new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), bloom.forca, bloom.raio, bloom.limiar) : null;
  if (passBloom) comp.addPass(passBloom);
  comp.addPass(new OutputPass());
  const v = new THREE.Vector3();
  const projetar = (obj, alvo = null) => {
    (alvo ? v.copy(alvo) : obj.getWorldPosition(v)).project(camera);
    return { x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H, atras: v.z > 1 };
  };
  const ctx = { THREE, cena, camera, renderer, projetar, bloom: passBloom };
  const atualizar = montar(ctx);
  return {
    canvas, ...ctx,
    seek(t) {
      const vis = t >= ini && t < fim;
      canvas.style.display = vis ? 'block' : 'none';
      if (!vis) return;
      atualizar(t);
      camera.updateMatrixWorld();
      comp.render();
    },
  };
}

// ------------------------------------------------------------------ celular
// Corpo arredondado, ilha, botões e uma tela com textura de canvas 2D (desenhar(ctx, t) a cada quadro).
// A tela tem a proporção 9:16 da cena: com a câmera de frente e na distância certa (distanciaTela),
// ela cobre o quadro inteiro, o que permite um corte casado (match cut) para a versão 2D.
export function celular({ alt = 6, cor = '#1a1a1e', aro = '#3a3a42', resolucao = 1080 } = {}) {
  const larg = alt * 9 / 16, borda = alt * 0.035;
  const g = new THREE.Group();
  const corpo = new THREE.Mesh(new RoundedBoxGeometry(larg + 2 * borda, alt + 2 * borda, alt * 0.06, 6, alt * 0.075),
    new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.35, metalness: 0.6, clearcoat: 1, clearcoatRoughness: 0.2 }));
  g.add(corpo);
  const aroM = new THREE.Mesh(new RoundedBoxGeometry(larg + 2.4 * borda, alt + 2.4 * borda, alt * 0.05, 6, alt * 0.08),
    new THREE.MeshStandardMaterial({ color: aro, roughness: 0.25, metalness: 1 }));
  aroM.position.z = -0.002; g.add(aroM);
  const c = document.createElement('canvas');
  c.width = resolucao; c.height = Math.round(resolucao * 16 / 9);
  const ctx2 = c.getContext('2d');
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const tela = new THREE.Mesh(new THREE.PlaneGeometry(larg, alt), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false }));
  tela.position.z = alt * 0.0302; g.add(tela);
  // ilha: pílula plana (forma 2D) por cima da tela
  const iw = larg * 0.3, ih = alt * 0.03, forma = new THREE.Shape();
  forma.moveTo(-iw / 2 + ih / 2, -ih / 2); forma.lineTo(iw / 2 - ih / 2, -ih / 2); forma.absarc(iw / 2 - ih / 2, 0, ih / 2, -Math.PI / 2, Math.PI / 2);
  forma.lineTo(-iw / 2 + ih / 2, ih / 2); forma.absarc(-iw / 2 + ih / 2, 0, ih / 2, Math.PI / 2, Math.PI * 1.5);
  const ilha = new THREE.Mesh(new THREE.ShapeGeometry(forma, 24), new THREE.MeshBasicMaterial({ color: '#000' }));
  ilha.position.set(0, alt / 2 - alt * 0.04, alt * 0.031); g.add(ilha);
  [[0.22, 0.09], [0.08, 0.05], [-0.02, 0.05]].forEach(([y, h], i) => {
    const b = new THREE.Mesh(new RoundedBoxGeometry(0.04, alt * h, 0.08, 2, 0.015), aroM.material);
    b.position.set(i ? -(larg / 2 + borda * 1.25) : larg / 2 + borda * 1.25, alt * y, 0); g.add(b);
  });
  // cantos da tela arredondados no próprio canvas (o desenho limpa com transparente nos cantos)
  return {
    grupo: g, canvas: c, ctx: ctx2, tela, larg, alt,
    desenhar(fn, t) {
      const w = c.width, h = c.height, r = w * 0.11;
      ctx2.save(); ctx2.clearRect(0, 0, w, h);
      ctx2.beginPath(); ctx2.roundRect(0, 0, w, h, r); ctx2.clip();
      fn(ctx2, t, w, h);
      ctx2.restore();
      tex.needsUpdate = true;
    },
  };
}
// distância da câmera (fov vertical em graus) em que um plano de altura alt cobre o quadro inteiro
export const distanciaTela = (alt, fov) => alt / 2 / Math.tan((fov * Math.PI / 180) / 2);

// ------------------------------------------------------------------ texto 3D em camadas
// Sem arquivo de fonte 3D: o texto é desenhado num canvas (com a fonte da página) e empilhado em
// várias lâminas; a da frente é a face, as de trás formam a lateral. Lê bem até uns 50 graus de giro.
export function texto3d(texto, { tam = 1, frente = COR_DESTAQUE, lado = _escuro(COR_DESTAQUE), camadas = 28, profundidade = 0.35,
  fonte = `900 {px}px ${FONTE_DISPLAY}`, condensado = true, brilhoFrente = 1.0 } = {}) {
  const px = 220, c = document.createElement('canvas'), x = c.getContext('2d');
  const f = fonte.replace('{px}', px);
  x.font = f; if (condensado) x.fontStretch = 'condensed';
  const larg = Math.ceil(x.measureText(texto).width) + 40;
  c.width = larg; c.height = Math.ceil(px * 1.15);
  x.font = f; if (condensado) x.fontStretch = 'condensed';
  x.textBaseline = 'middle'; x.fillStyle = '#fff';
  const yTexto = c.height / 2 + px * 0.04;
  x.fillText(texto, 20, yTexto);
  const m = x.measureText(texto);
  // centro do desenho da letra (não da caixa), em unidades da cena, relativo ao centro do plano
  const centro = {
    x: ((20 - m.actualBoundingBoxLeft + 20 + m.actualBoundingBoxRight) / 2 - c.width / 2) / px * tam,
    y: (c.height / 2 - (yTexto - m.actualBoundingBoxAscent + yTexto + m.actualBoundingBoxDescent) / 2) / px * tam,
    alt: (m.actualBoundingBoxAscent + m.actualBoundingBoxDescent) / px * tam,
  };
  const avanco = m.width / px * tam;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const W = tam * larg / px, H = tam * c.height / px;
  const geo = new THREE.PlaneGeometry(W, H);
  const g = new THREE.Group();
  const cf = new THREE.Color(frente).multiplyScalar(brilhoFrente), cl = new THREE.Color(lado);
  for (let i = camadas - 1; i >= 0; i--) {
    const k = i / (camadas - 1);
    const cor = i === 0 ? cf : cl.clone().multiplyScalar(1 - 0.45 * k);
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex, color: cor, alphaTest: 0.5, side: THREE.DoubleSide, toneMapped: i !== 0 }));
    m.position.z = -profundidade * k;
    g.add(m);
  }
  return { grupo: g, larg: W, alt: H, centro, avanco };
}

// ------------------------------------------------------------------ comidas e objetos (formas simples, sem modelo baixado)
const mat = (cor, o = {}) => new THREE.MeshStandardMaterial({ color: cor, roughness: 0.55, ...o });
const sombra = (m) => { m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); return m; };

// meio ovo cozido: clara (meia elipsoide) com a gema em cima. Origem na base.
export function ovoCortado(e = 1) {
  const g = new THREE.Group();
  const clara = new THREE.Mesh(new THREE.SphereGeometry(0.62 * e, 48, 24, 0, Math.PI * 2, 0, Math.PI / 2),
    new THREE.MeshPhysicalMaterial({ color: '#fbf8f1', roughness: 0.35, sheen: 1, sheenColor: '#fff' }));
  clara.scale.set(1, 0.62, 1.3); clara.rotation.x = Math.PI; clara.position.y = 0.384 * e;
  const tampa = new THREE.Mesh(new THREE.CircleGeometry(0.62 * e, 48), mat('#fffdf7', { roughness: 0.6 }));
  tampa.rotation.x = -Math.PI / 2; tampa.scale.set(1, 1.3, 1); tampa.position.y = 0.386 * e;
  const gema = new THREE.Mesh(new THREE.SphereGeometry(0.3 * e, 40, 20, 0, Math.PI * 2, 0, Math.PI / 2),
    new THREE.MeshPhysicalMaterial({ color: '#ffae1a', roughness: 0.45, emissive: '#ff8a00', emissiveIntensity: 0.15, clearcoat: 0.4 }));
  gema.scale.set(1, 0.55, 1.1); gema.position.y = 0.386 * e;
  g.add(clara, tampa, gema);
  return { grupo: sombra(g), gema };
}

// dobra uma cápsula num arco e afina as pontas
function curvar(geo, raio, afina = 0.45) {
  const p = geo.attributes.position, L = geo.boundingBox ? 0 : 0;
  geo.computeBoundingBox();
  const meio = (geo.boundingBox.max.y + geo.boundingBox.min.y) / 2, meiaL = (geo.boundingBox.max.y - geo.boundingBox.min.y) / 2;
  for (let i = 0; i < p.count; i++) {
    let x = p.getX(i), y = p.getY(i) - meio, z = p.getZ(i);
    const u = y / meiaL, k = 1 - afina * u ** 4;
    x *= k; z *= k;
    const a = y / raio;
    p.setXYZ(i, (raio - x) * Math.cos(a) - raio, (raio - x) * Math.sin(a), z);
  }
  geo.computeVertexNormals();
  return geo;
}
export function banana(e = 1) {
  const g = new THREE.Group();
  const corpo = new THREE.Mesh(curvar(new THREE.CapsuleGeometry(0.3 * e, 1.9 * e, 12, 32, 24), 1.25 * e, 0.6), mat('#ffd23f', { roughness: 0.8 }));
  const ponta = new THREE.Mesh(new THREE.CylinderGeometry(0.05 * e, 0.07 * e, 0.22 * e, 10), mat('#5b4a1e'));
  ponta.position.set(-0.55 * e, 1.2 * e, 0); ponta.rotation.z = 0.7;
  g.add(corpo, ponta);
  corpo.position.x = 0.55 * e; ponta.position.x += 0.55 * e;
  g.rotation.x = Math.PI / 2;   // a curva fica deitada no plano da mesa
  const h = new THREE.Group(); g.position.y = 0.26 * e; h.add(g);
  return { grupo: sombra(h) };
}
export function brocolis(e = 1, semente = 3) {
  const g = new THREE.Group();
  const caule = new THREE.Mesh(new THREE.CylinderGeometry(0.16 * e, 0.22 * e, 0.7 * e, 14), mat('#8fbf5a'));
  caule.position.y = 0.35 * e; g.add(caule);
  let s = semente;
  const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const mv = mat('#2f8f3a', { roughness: 0.8, flatShading: true });
  for (let i = 0; i < 16; i++) {
    const a = r() * Math.PI * 2, d = r() * 0.42 * e, b = new THREE.Mesh(new THREE.IcosahedronGeometry((0.2 + r() * 0.12) * e, 1), mv);
    b.position.set(Math.cos(a) * d, 0.78 * e + (0.42 * e - d) * 0.6 + r() * 0.1 * e, Math.sin(a) * d); g.add(b);
  }
  return { grupo: sombra(g) };
}
export function batataDoce(e = 1) {
  const m = new THREE.Mesh(curvar(new THREE.CapsuleGeometry(0.36 * e, 0.9 * e, 10, 24, 12), 4 * e, 0.6), mat('#9b4d3a', { roughness: 0.95 }));
  m.rotation.z = Math.PI / 2; m.position.y = 0.33 * e;
  const g = new THREE.Group(); g.add(m);
  return { grupo: sombra(g) };
}
export function halter(e = 1, { anel = COR_DESTAQUE } = {}) {
  const g = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: '#9aa0a8', metalness: 1, roughness: 0.3 });
  const borracha = new THREE.MeshStandardMaterial({ color: '#16161a', roughness: 0.7 });
  const pega = new THREE.Mesh(new THREE.CylinderGeometry(0.11 * e, 0.11 * e, 1.5 * e, 20), metal);
  pega.rotation.z = Math.PI / 2; g.add(pega);
  for (const lado of [-1, 1]) {
    const peso = new THREE.Mesh(new THREE.CylinderGeometry(0.45 * e, 0.45 * e, 0.5 * e, 6), borracha);
    peso.rotation.z = Math.PI / 2; peso.position.x = lado * 0.95 * e; g.add(peso);
    const a = new THREE.Mesh(new THREE.TorusGeometry(0.4 * e, 0.035 * e, 8, 6), new THREE.MeshBasicMaterial({ color: new THREE.Color(anel), toneMapped: false }));
    a.rotation.y = Math.PI / 2; a.rotation.z = Math.PI / 6; a.position.x = lado * 0.69 * e; g.add(a);
  }
  const h = new THREE.Group(); g.position.y = 0.45 * e; h.add(g);
  return { grupo: sombra(h), corpo: g };
}
export function prato(e = 1, cor = '#f4f1ea') {
  const perfil = [[0, 0], [1.6, 0], [1.75, 0.04], [2.2, 0.2], [2.32, 0.26], [2.3, 0.3], [2.15, 0.27], [1.7, 0.1], [0, 0.08]]
    .map(([x, y]) => new THREE.Vector2(x * e, y * e));
  const m = new THREE.Mesh(new THREE.LatheGeometry(perfil, 96), new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.25, clearcoat: 1, side: THREE.DoubleSide }));
  m.castShadow = true; m.receiveShadow = true;
  return { grupo: m, topo: 0.09 * e };
}

// ------------------------------------------------------------------ partículas
// n pontos com posição base sorteada; mover(t, fn) aplica uma função por partícula (para explosões
// de contato, poeira flutuando etc.). Pontos redondos com brilho suave (textura radial).
export function particulas(n, { cor = _css('--tinta', '#EEEEEE'), tam = 0.08, semente = 7, aditivo = true } = {}) {
  let s = semente;
  const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const base = Array.from({ length: n }, () => [r(), r(), r(), r()]);
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(n * 3);
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const x = c.getContext('2d'), gr = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.35, 'rgba(255,255,255,.6)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = gr; x.fillRect(0, 0, 64, 64);
  const m = new THREE.PointsMaterial({ color: cor, size: tam, map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false,
    blending: aditivo ? THREE.AdditiveBlending : THREE.NormalBlending, sizeAttenuation: true });
  const pts = new THREE.Points(geo, m);
  pts.frustumCulled = false;
  return {
    pontos: pts, material: m,
    mover(t, fn) {
      for (let i = 0; i < n; i++) { const p = fn(base[i], i, t); pos[i * 3] = p[0]; pos[i * 3 + 1] = p[1]; pos[i * 3 + 2] = p[2]; }
      geo.attributes.position.needsUpdate = true;
    },
  };
}
