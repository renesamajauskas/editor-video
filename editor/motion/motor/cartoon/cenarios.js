// Kit de cenários reaproveitáveis do visual cartoon 3D. Cada cenário monta um ambiente
// completo dentro de camadaCartoon({ montar }) e devolve onde colocar personagens e câmera.
//
//   import { cozinha, mesaRefeicao, consultorio, quintal } from '.../motor/cartoon/cenarios.js';
//   montar: (ctx) => { const C = cozinha(ctx); P.position.set(...C.lugares.bancada); ... return (t) => { C.animar(t); ... } }
//
// Retorno: { lugares: {nome: [x, y, z]} (onde o personagem pisa), olhares: {nome: [x, y, z]} (pontos bons para a
// câmera olhar), animar(t) (vapor, folhas, luz piscando; sem estado entre quadros) }.
// Ambientes internos são abertos para a câmera (parede da frente e teto ausentes) e iluminados pelo sol da camada.
// Unidade: metro. O personagem (cartão) tem 1,75 a 1,8 m. Chão em y = 0. A câmera olha de +z para -z.
// Cores: naturais e calmas; a marca aparece só em detalhe (um pano, uma caneca, um livro).

import { ctex, rep, planksHD, stoneHD, grassHD, roofHD } from './paint.js';
const _marca = () => getComputedStyle(document.documentElement).getPropertyValue('--destaque').trim() || '#2f8f6a';   // cor da marca, do estilo da cena

// ---------- texturas próprias ----------
const azulejo = (cor = '#e9eef0', rejunte = '#c9d1d4', n = 8) => ctex('azulejo' + cor + n, 512, 512, (g) => {
  g.fillStyle = rejunte; g.fillRect(0, 0, 512, 512);
  const s = 512 / n;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    g.fillStyle = cor; g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6);
    g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(i * s + 6, j * s + 6, s * 0.35, 4);
  }
});
const piso = (a = '#d8cbb8', b = '#cbbca7', n = 4) => ctex('piso' + a + n, 512, 512, (g) => {
  const s = 512 / n;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { g.fillStyle = (i + j) % 2 ? a : b; g.fillRect(i * s, j * s, s, s); }
  g.strokeStyle = 'rgba(80,60,40,0.25)'; g.lineWidth = 3;
  for (let i = 0; i <= n; i++) { g.beginPath(); g.moveTo(i * s, 0); g.lineTo(i * s, 512); g.moveTo(0, i * s); g.lineTo(512, i * s); g.stroke(); }
});
const lombadas = (semente = 1) => ctex('livros' + semente, 512, 256, (g) => {
  let x = 0, k = semente * 7;
  const cores = ['#7b4a3a', '#3f5a6e', '#c9a25c', '#5f7a4e', '#8a8f96', '#b55a43', '#2f3a48', '#d8d0c0', '#4f7a5a'];
  while (x < 512) { k = (k * 9301 + 49297) % 233280; const w = 18 + (k % 22), h = 180 + (k % 60);
    g.fillStyle = cores[k % cores.length]; g.fillRect(x, 256 - h, w - 2, h);
    g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(x + 3, 256 - h + 20, w - 8, 4); g.fillRect(x + 3, 256 - 30, w - 8, 3);
    x += w; }
});
const quadroArte = (semente = 1) => ctex('quadro' + semente, 512, 384, (g) => {
  g.fillStyle = '#efe6d6'; g.fillRect(0, 0, 512, 384);
  g.fillStyle = '#c98d63'; g.beginPath(); g.arc(170, 220, 90, 0, Math.PI * 2); g.fill();
  g.fillStyle = '#5f8f74'; g.fillRect(250, 120, 180, 200);
  g.strokeStyle = '#33465c'; g.lineWidth = 10; g.beginPath(); g.moveTo(60, 330); g.quadraticCurveTo(250, 60, 470, 300); g.stroke();
});
const vista = () => ctex('vista', 512, 512, (g) => {               // o que se vê pela janela
  const gr = g.createLinearGradient(0, 0, 0, 512); gr.addColorStop(0, '#9cc8ec'); gr.addColorStop(1, '#dcefff');
  g.fillStyle = gr; g.fillRect(0, 0, 512, 512);
  g.fillStyle = '#ffffff'; for (const [x, y, r] of [[120, 120, 40], [170, 110, 55], [230, 125, 38], [380, 200, 30], [420, 190, 42]]) { g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = '#7fa86a'; g.beginPath(); g.moveTo(0, 512); g.lineTo(0, 380); for (let x = 0; x <= 512; x += 32) g.lineTo(x, 370 + 25 * Math.sin(x * 0.03)); g.lineTo(512, 512); g.fill();
  g.fillStyle = '#5f8f3e'; for (const x of [60, 200, 330, 460]) { g.beginPath(); g.arc(x, 350, 45, 0, Math.PI * 2); g.fill(); }
});

// ---------- peças ----------
function pecas({ THREE, cena, mundo }) {
  const add = (m, sombra = true) => { m.castShadow = sombra; m.receiveShadow = true; cena.add(m); return m; };
  const caixa = (w, h, d, mat, x, y, z, ry = 0) => { const m = add(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat)); m.position.set(x, y + h / 2, z); m.rotation.y = ry; return m; };
  const cil = (rt, rb, h, mat, x, y, z, seg = 24) => { const m = add(new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat)); m.position.set(x, y + h / 2, z); return m; };
  const esfera = (r, mat, x, y, z, seg = 16) => { const m = add(new THREE.Mesh(new THREE.SphereGeometry(r, seg, Math.ceil(seg * 0.7)), mat)); m.position.set(x, y, z); return m; };
  const plano = (w, h, mat, x, y, z, rx = 0, ry = 0) => { const m = add(new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat), false); m.position.set(x, y, z); m.rotation.set(rx, ry, 0); return m; };

  // sala aberta para a câmera: chão, parede do fundo e paredes laterais (largura L, fundo z = -P)
  const sala = ({ L = 7, P = 4.5, A = 2.9, parede, chao, rodape = '#f2ede4', lateral = true }) => {
    plano(L + 6, P + 8, chao, 0, 0.001, -P / 2 + 2, -Math.PI / 2).receiveShadow = true;
    caixa(L, A, 0.15, parede, 0, 0, -P - 0.075);
    if (lateral) { caixa(0.15, A, P + 2, parede, -L / 2, 0, -P / 2 + 1); caixa(0.15, A, P + 2, parede, L / 2, 0, -P / 2 + 1); }
    caixa(L, 0.1, 0.03, mundo(rodape), 0, 0, -P + 0.01);
  };
  // janela com moldura, peitoril, travessas e a vista atrás
  const janela = (x, y, z, w = 1.4, h = 1.2) => {
    plano(w, h, mundo(vista(), { lift: 1.25 }), x, y + h / 2, z - 0.06);
    const mol = mundo('#f6f3ee');
    caixa(w + 0.12, 0.08, 0.12, mol, x, y - 0.08, z); caixa(w + 0.12, 0.08, 0.1, mol, x, y + h, z);
    caixa(0.08, h, 0.1, mol, x - w / 2 - 0.02, y, z); caixa(0.08, h, 0.1, mol, x + w / 2 + 0.02, y, z);
    caixa(0.04, h, 0.06, mol, x, y, z); caixa(w, 0.04, 0.06, mol, x, y + h / 2, z);
    caixa(w + 0.3, 0.05, 0.22, mol, x, y - 0.12, z + 0.08);                          // peitoril
  };
  const planta = (x, z, s = 1, y = 0) => {
    cil(0.16 * s, 0.12 * s, 0.32 * s, mundo('#c9714a'), x, y, z, 16);
    const f = mundo('#5f8f3e'), f2 = mundo('#77a352'), folhas = [];
    for (let k = 0; k < 7; k++) { const a = k * 0.9, e = esfera(0.13 * s, k % 2 ? f : f2, x + Math.cos(a) * 0.12 * s, y + (0.45 + 0.08 * (k % 3)) * s, z + Math.sin(a) * 0.1 * s, 10); e.scale.set(1, 1.5, 0.7); e.rotation.z = Math.cos(a) * 0.6; folhas.push(e); }
    return (t) => folhas.forEach((e, k) => { e.rotation.z = Math.cos(k * 0.9) * 0.6 + 0.04 * Math.sin(t * 1.3 + k); });
  };
  const cadeira = (x, z, ry = 0, cor = '#8a5a3a') => {
    const g = new THREE.Group(), m = mundo(cor), b = (w, h, d, px, py, pz) => { const q = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); q.position.set(px, py, pz); q.castShadow = q.receiveShadow = true; g.add(q); };
    b(0.46, 0.05, 0.44, 0, 0.46, 0); for (const [px, pz] of [[-0.2, -0.19], [0.2, -0.19], [-0.2, 0.19], [0.2, 0.19]]) b(0.04, 0.46, 0.04, px, 0.23, pz);
    b(0.46, 0.5, 0.04, 0, 0.75, -0.2); b(0.4, 0.06, 0.03, 0, 0.88, -0.18);
    g.position.set(x, 0, z); g.rotation.y = ry; cena.add(g); return g;
  };
  // prato com comida variada (tipo: 'equilibrado' | 'farto' | 'pizza')
  const prato = (x, y, z, tipo = 'equilibrado') => {
    cil(0.15, 0.12, 0.025, mundo('#f7f4ee'), x, y, z, 28);
    const p = new THREE.Group(); p.position.set(x, y + 0.03, z); cena.add(p);
    const bolo = (r, cor, px, pz, sy = 0.45) => { const e = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 8), mundo(cor)); e.scale.y = sy; e.position.set(px, r * sy * 0.6, pz); e.castShadow = true; p.add(e); };
    if (tipo === 'equilibrado') { bolo(0.06, '#f3ede0', -0.04, -0.02); bolo(0.045, '#5a3426', 0.05, -0.03); bolo(0.05, '#c98a45', 0.02, 0.06, 0.5);
      for (let k = 0; k < 6; k++) bolo(0.022, k % 2 ? '#6fa84a' : '#8cc063', -0.06 + (k % 3) * 0.025, 0.05 + (k > 2 ? 0.02 : 0), 0.8); bolo(0.02, '#d9493a', -0.02, 0.07, 0.9); }
    else if (tipo === 'farto') { for (let k = 0; k < 7; k++) bolo(0.04 + 0.015 * (k % 2), ['#8a4a2e', '#d9a25a', '#6e3420', '#e8c27a'][k % 4], -0.06 + (k % 4) * 0.04, -0.04 + Math.floor(k / 4) * 0.06, 0.8); }
    else { const fatia = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.02, 24, 1, false, 0, Math.PI * 1.5), mundo('#e8b04a')); fatia.position.y = 0.01; fatia.castShadow = true; p.add(fatia);
      for (let k = 0; k < 6; k++) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.008, 12), mundo('#b5423a')); const a = k * 0.8; c.position.set(Math.cos(a) * 0.07, 0.024, Math.sin(a) * 0.07); p.add(c); } }
    return p;
  };
  const copo = (x, y, z, cor = '#f0a646', cheio = 0.7) => { cil(0.035, 0.03, 0.12 * cheio, mundo(cor), x, y, z, 14); cil(0.04, 0.035, 0.12, mundo('#dfeaf0', { lift: 1.1 }), x, y, z, 14).material.transparent = false; };
  // vapor: bolinhas que sobem, crescem e somem (sem estado entre quadros)
  const vapor = (x, y, z, n = 6, alt = 0.7, cor = '#f2f2ee') => {
    const m = mundo(cor), bs = Array.from({ length: n }, () => { const e = new THREE.Mesh(new THREE.IcosahedronGeometry(0.05, 1), m); cena.add(e); return e; });
    return (t) => bs.forEach((e, k) => { const f = (t * 0.45 + k / n) % 1; e.position.set(x + 0.06 * Math.sin(f * 7 + k), y + f * alt, z + 0.04 * Math.cos(f * 5 + k)); e.scale.setScalar(0.4 + 1.6 * f * (1 - 0.5 * f)); e.visible = f < 0.9; });
  };
  return { add, caixa, cil, esfera, plano, sala, janela, planta, cadeira, prato, copo, vapor };
}

// ---------- cenários ----------
export function cozinha(ctx, { marca = _marca() } = {}) {
  const k = pecas(ctx), { mundo } = ctx, anim = [];
  k.sala({ L: 7, P: 3.6, parede: mundo('#efe4d2'), chao: mundo(rep(piso('#d9cdb9', '#c6b79f', 4), 6, 6)) });
  k.plano(4.6, 0.9, mundo(rep(azulejo('#e3ecee', '#c3cfd3', 8), 5, 1)), -0.4, 1.36, -3.51);             // faixa de azulejo
  k.janela(1.6, 1.15, -3.52, 1.3, 1.1);
  // bancada em L: armários, tampo, pia e fogão
  const arm = mundo('#9bb3a6'), tampo = mundo('#e9e4dc'), porta = mundo('#8aa395'), inox = mundo('#c3c9cc');
  k.caixa(4.0, 0.86, 0.62, arm, -0.9, 0, -3.18); k.caixa(4.1, 0.05, 0.68, tampo, -0.9, 0.86, -3.16);
  for (let i = 0; i < 6; i++) { k.caixa(0.6, 0.7, 0.02, porta, -2.6 + i * 0.66, 0.08, -2.86); k.caixa(0.12, 0.02, 0.03, inox, -2.6 + i * 0.66, 0.68, -2.84); }
  k.caixa(0.6, 0.04, 0.42, mundo('#8f979b'), 0.2, 0.9, -3.18);                                          // cuba
  k.cil(0.015, 0.015, 0.3, inox, 0.2, 0.9, -3.4, 10); k.caixa(0.03, 0.03, 0.18, inox, 0.2, 1.18, -3.32);   // torneira
  k.caixa(0.7, 0.03, 0.55, mundo('#2b2f33'), -2.2, 0.91, -3.17);                                      // cooktop
  for (const [x, z] of [[-2.38, -3.3], [-2.02, -3.3], [-2.38, -3.04], [-2.02, -3.04]]) k.cil(0.08, 0.08, 0.005, mundo('#4a4f55'), x, 0.94, z, 20);
  k.cil(0.13, 0.12, 0.16, mundo('#c94f3d'), -2.38, 0.945, -3.04, 24); k.caixa(0.22, 0.02, 0.03, mundo('#2b2f33'), -2.14, 1.08, -3.04); // panela
  anim.push(k.vapor(-2.38, 1.12, -3.04, 7, 0.8));
  k.caixa(0.85, 1.9, 0.7, mundo('#eef1f2'), 2.8, 0, -3.15); k.caixa(0.03, 0.5, 0.04, inox, 2.45, 1.1, -2.78); k.caixa(0.03, 0.4, 0.04, inox, 2.45, 0.5, -2.78); // geladeira
  k.caixa(0.84, 0.01, 0.02, mundo('#c8cfd2'), 2.8, 1.32, -2.79);
  // prateleira com potes, fruteira e pano de prato na cor da marca
  k.caixa(1.6, 0.04, 0.25, mundo(rep(planksHD(), 1, 1)), -1.2, 1.75, -3.45);
  for (let i = 0; i < 5; i++) k.cil(0.06, 0.06, 0.16 + 0.04 * (i % 2), mundo(['#f3e7c9', '#e8b04a', '#d9a25a', '#f3e7c9', '#c98d63'][i]), -1.8 + i * 0.3, 1.79, -3.45, 16);
  k.cil(0.18, 0.12, 0.08, mundo('#b98a5a'), -0.5, 0.91, -3.0, 24);
  for (const [x, z, c, r] of [[-0.55, -3.0, '#d94a3a', 0.055], [-0.43, -3.02, '#f2c94c', 0.06], [-0.5, -2.92, '#7fb04a', 0.05], [-0.6, -2.94, '#e8823a', 0.055]]) k.esfera(r, mundo(c), x, 1.0, z, 14);
  k.caixa(0.22, 0.32, 0.02, mundo(marca), -1.3, 0.5, -2.85);                                            // pano de prato
  anim.push(k.planta(2.0, -2.9, 0.6, 0.91));
  // mesinha de apoio no meio (ilha) para o personagem se apoiar
  k.caixa(1.4, 0.88, 0.7, mundo('#e9e4dc'), 0.2, 0, -1.4); k.caixa(1.5, 0.05, 0.8, mundo(rep(planksHD(), 1, 1)), 0.2, 0.88, -1.4);
  k.prato(0.0, 0.93, -1.45, 'equilibrado'); k.copo(0.45, 0.93, -1.3, '#f0a646');
  return {
    lugares: { ilha: [0.2, 0, -0.75], fogao: [-2.2, 0, -2.45], geladeira: [2.0, 0, -2.4], pia: [0.2, 0, -2.45] },
    olhares: { ilha: [0.2, 1.2, -1.2], fogao: [-2.2, 1.2, -3.0], geral: [0, 1.2, -2.6] },
    camera: { pos: [1.3, 1.6, 2.4], olhar: [0.1, 1.1, -1.2], fov: 44 }, animar: (t) => anim.forEach((f) => f(t)),
  };
}

export function mesaRefeicao(ctx, { comida = 'equilibrado', lugares = 4 } = {}) {
  const k = pecas(ctx), { mundo } = ctx, anim = [];
  k.sala({ L: 7, P: 4.2, parede: mundo('#e7dccb'), chao: mundo(rep(planksHD(), 3, 3)) });
  k.caixa(7, 0.9, 0.04, mundo('#d6c7ae'), 0, 0, -4.13);                                                   // lambri baixo
  k.janela(-1.9, 1.0, -4.15, 1.5, 1.3);
  k.plano(0.9, 0.68, mundo(quadroArte(1)), 1.4, 1.75, -4.12); k.caixa(0.98, 0.05, 0.03, mundo('#3b2f28'), 1.4, 1.38, -4.12);
  // aparador com jarra e livros
  k.caixa(1.6, 0.8, 0.45, mundo('#7a5a40'), 1.6, 0, -3.85); k.cil(0.08, 0.07, 0.28, mundo('#e8eef0'), 1.1, 0.8, -3.85, 18);
  anim.push(k.planta(2.15, -3.85, 0.7, 0.8));
  // mesa com toalha, cadeiras e comida
  const mesa = mundo('#8a5a3a'); k.caixa(1.8, 0.06, 0.95, mesa, 0, 0.72, -1.8);
  for (const [x, z] of [[-0.8, -2.2], [0.8, -2.2], [-0.8, -1.4], [0.8, -1.4]]) k.caixa(0.06, 0.72, 0.06, mesa, x, 0, z);
  k.caixa(1.0, 0.005, 1.0, mundo('#f3ede2'), 0, 0.78, -1.8);                                               // trilho de mesa
  const pos = [[-0.5, -2.05], [0.5, -2.05], [-0.5, -1.55], [0.5, -1.55]].slice(0, lugares);
  pos.forEach(([x, z]) => { k.prato(x, 0.785, z, comida); k.copo(x + 0.2, 0.785, z, '#e8eef0', 0.2); });
  k.cil(0.07, 0.06, 0.2, mundo('#f0a646'), 0, 0.785, -1.8, 18); k.cil(0.16, 0.12, 0.08, mundo('#f3ede2'), -0.15, 0.785, -2.0, 24); // jarra de suco e travessa
  k.esfera(0.09, mundo('#6fa84a'), -0.15, 0.88, -2.0, 14).scale.set(1, 0.5, 1);
  k.cadeira(-0.5, -2.6, 0); k.cadeira(0.5, -2.6, 0); k.cadeira(-1.25, -1.8, Math.PI / 2); k.cadeira(1.25, -1.8, -Math.PI / 2);
  // luminária pendente
  k.cil(0.005, 0.005, 1.0, mundo('#2b2f33'), 0, 1.9, -1.8, 6); k.cil(0.08, 0.25, 0.22, mundo('#2f3a36'), 0, 1.7, -1.8, 24);
  return {
    lugares: { cabeceira: [0, 0, -2.75], lado_esq: [-0.5, 0, -1.0], lado_dir: [0.5, 0, -1.0], fundo_esq: [-0.5, 0, -2.75], fundo_dir: [0.5, 0, -2.75] },
    olhares: { mesa: [0, 0.9, -1.8], geral: [0, 1.2, -2.6] },
    camera: { pos: [1.6, 1.7, 1.6], olhar: [0, 0.95, -2.0], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)),
  };
}

export function consultorio(ctx, { marca = _marca() } = {}) {
  const k = pecas(ctx), { mundo } = ctx, anim = [];
  k.sala({ L: 7, P: 4.2, parede: mundo('#e9ece6'), chao: mundo(rep(planksHD(), 3, 3)) });
  k.caixa(2.4, 2.9, 0.02, mundo('#dfe7e1'), -1.8, 0, -4.12);                                              // parede de destaque, verde bem claro
  k.janela(1.7, 1.0, -4.15, 1.5, 1.3);
  // estante com livros
  const est = mundo('#f3f1ec');
  k.caixa(1.6, 2.0, 0.35, est, -1.8, 0, -3.95);
  for (let i = 0; i < 4; i++) { k.caixa(1.5, 0.03, 0.3, mundo('#e2ded6'), -1.8, 0.25 + i * 0.45, -3.92); k.plano(1.45, 0.36, mundo(lombadas(i + 1)), -1.8, 0.46 + i * 0.45, -3.78); }
  // diploma e quadro
  k.caixa(0.5, 0.38, 0.03, mundo('#3b2f28'), 0.3, 1.55, -4.11); k.plano(0.42, 0.3, mundo('#f8f5ee'), 0.3, 1.74, -4.09);
  // mesa de trabalho com notebook, caneca da marca, planta e prancheta
  const mesa = mundo('#c9a77c'); k.caixa(1.6, 0.05, 0.8, mesa, 0.3, 0.73, -2.9);
  k.caixa(0.05, 0.73, 0.75, mundo('#2b2f33'), -0.45, 0, -2.9); k.caixa(0.05, 0.73, 0.75, mundo('#2b2f33'), 1.05, 0, -2.9);
  k.caixa(0.42, 0.02, 0.3, mundo('#2b2f33'), 0.3, 0.78, -2.85); const tela = k.caixa(0.42, 0.28, 0.015, mundo('#2b2f33'), 0.3, 0.8, -3.0); tela.rotation.x = -0.2;
  k.plano(0.38, 0.24, mundo('#dfeee5', { lift: 1.2 }), 0.3, 0.945, -2.985, -0.2);                        // tela acesa (neutra, sem logo)
  k.cil(0.04, 0.035, 0.1, mundo(marca), 0.85, 0.78, -2.75, 16);                                            // caneca na cor da marca
  k.caixa(0.22, 0.01, 0.3, mundo('#f7f4ee'), -0.15, 0.78, -2.75);
  anim.push(k.planta(-0.25, -3.15, 0.45, 0.78));
  // cadeira da nutricionista (atrás da mesa) e duas para o paciente (frente)
  k.cadeira(0.3, -3.55, Math.PI, '#33465c'); k.cadeira(-0.15, -2.1, Math.PI, '#9bb3a6'); k.cadeira(0.75, -2.1, Math.PI, '#9bb3a6');
  // balança no canto e planta grande
  k.caixa(0.35, 0.05, 0.35, mundo('#e8eef0'), 2.4, 0, -2.6); k.caixa(0.12, 0.012, 0.06, mundo('#2b2f33'), 2.4, 0.05, -2.52);
  anim.push(k.planta(2.8, -3.7, 1.4));
  return {
    lugares: { profissional: [0.3, 0, -3.45], paciente: [-0.15, 0, -1.75], acompanhante: [0.75, 0, -1.75], estante: [-1.8, 0, -3.3] },
    olhares: { mesa: [0.3, 1.0, -2.9], geral: [0.2, 1.3, -3.2] },
    camera: { pos: [1.6, 1.6, 1.4], olhar: [0.1, 1.0, -2.8], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)),
  };
}

export function quintal(ctx) {
  const k = pecas(ctx), { THREE, cena, mundo } = ctx, anim = [];
  const chao = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), mundo(rep(grassHD(), 40, 40))); chao.rotation.x = -Math.PI / 2; chao.receiveShadow = true; cena.add(chao);
  k.plano(9, 5, mundo(rep(stoneHD(), 4, 2)), 0.5, 0.01, -1.5, -Math.PI / 2);
  k.caixa(11, 3.2, 0.3, mundo('#ead7b0'), 0.5, 0, -4.2);
  k.janela(-2.6, 1.1, -4.03, 1.4, 1.2); k.janela(3.4, 1.1, -4.03, 1.4, 1.2);
  k.caixa(1.1, 2.2, 0.06, mundo('#6b4a32'), 0.6, 0, -4.03);
  const telhado = k.caixa(12, 0.25, 3.2, mundo(rep(roofHD('#b5583a'), 3, 1)), 0.5, 3.3, -3.6); telhado.rotation.x = 0.35;
  const folha = mundo('#5f8f3e'), tronco = mundo('#6b4a32'), copas = [];
  for (const [x, z, s] of [[-9, -10, 1.3], [8, -12, 1.6], [12, -6, 1.1], [-13, -4, 1.4], [3, -16, 1.8]]) {
    k.cil(0.18 * s, 0.18 * s, 2 * s, tronco, x, 0, z, 10);
    copas.push(k.esfera(1.4 * s, folha, x, 2.6 * s, z, 10));
  }
  anim.push((t) => copas.forEach((c, i) => { c.rotation.z = 0.03 * Math.sin(t * 0.8 + i); }));
  const tijolo = mundo('#a5543c'), escuro = mundo('#3a2f2a');
  k.caixa(1.2, 1.0, 0.7, tijolo, 2.8, 0, -2.2); k.caixa(1.3, 0.06, 0.8, escuro, 2.8, 1.0, -2.2); k.caixa(0.5, 1.6, 0.5, tijolo, 2.8, 1.06, -2.4);
  anim.push(k.vapor(2.8, 2.7, -2.4, 9, 2.2, '#ecebe6'));
  return {
    lugares: { mesa: [-0.55, 0, -1.55], churrasqueira: [1.85, 0, -2.25] },
    olhares: { geral: [0.6, 1.0, -1.8], churrasqueira: [2.8, 1.2, -2.2] },
    camera: { pos: [2.6, 1.8, 3.6], olhar: [0.2, 1.0, -1.8], fov: 44 }, animar: (t) => anim.forEach((f) => f(t)),
    pecas: k,
  };
}

// ---------- externos: rua, praça, parque ----------
// calçada + asfalto + prédios baixos (fachadas simples com janelas) + postes e árvores
function bairro(ctx, k, { asfalto = true, predios = true } = {}) {
  const { THREE, cena, mundo } = ctx;
  const chao = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), mundo(rep(grassHD(), 40, 40))); chao.rotation.x = -Math.PI / 2; chao.receiveShadow = true; cena.add(chao);
  if (asfalto) { k.plano(60, 6, mundo('#4a4f55'), 0, 0.005, 3.5, -Math.PI / 2); for (let x = -28; x < 30; x += 3) k.plano(1.4, 0.15, mundo('#f2f0e6'), x, 0.008, 3.5, -Math.PI / 2); k.caixa(60, 0.15, 0.2, mundo('#c9c4ba'), 0, 0, 0.4); }
  k.plano(60, 4.6, mundo(rep(stoneHD('calcada', ['#d9d3c7', '#cfc8ba', '#e0dacd', '#c7c0b2']), 20, 2)), 0, 0.01, -1.9, -Math.PI / 2);
  if (predios) {
    const cores = ['#e8c9a0', '#bcd3c8', '#e6dccb', '#d7a98c', '#c9d6e3', '#efe2bf'];
    for (let i = 0; i < 9; i++) {
      const x = -16 + i * 4, h = 3.2 + ((i * 37) % 5) * 0.9, c = mundo(cores[i % cores.length]);
      k.caixa(3.9, h, 4, c, x, 0, -6.3);
      for (let a = 1.2; a < h - 0.6; a += 1.3) for (const dx of [-1.1, 0, 1.1]) k.caixa(0.6, 0.75, 0.05, mundo('#6f8fa8', { lift: 1.15 }), x + dx, a, -4.27);
      if (i % 2) k.caixa(1.0, 2.1, 0.06, mundo('#6b4a32'), x, 0, -4.27);
      if (i % 3 === 0) { k.caixa(3.9, 0.08, 1.0, mundo(['#c94f3d', '#4f7a5a', '#33465c'][i % 3]), x, 2.4, -3.8).rotation.x = -0.25; }   // toldo
    }
  }
  const copas = [];
  for (let x = -12; x <= 12; x += 6) {
    k.cil(0.05, 0.06, 3.2, mundo('#33363a'), x + 3, 0, -0.2, 10); k.caixa(0.5, 0.06, 0.18, mundo('#33363a'), x + 2.8, 3.2, -0.2); // poste
    k.cil(0.1, 0.13, 1.8, mundo('#6b4a32'), x, 0, -0.5, 10); copas.push(k.esfera(0.9, mundo('#5f8f3e'), x, 2.4, -0.5, 10));
  }
  return (t) => copas.forEach((c, i) => { c.rotation.z = 0.03 * Math.sin(t * 0.9 + i); });
}

export function rua(ctx) {
  const k = pecas(ctx), anim = [bairro(ctx, k)];
  // carros estacionados (blocos simples com rodas) e uma lixeira, banca
  for (const [x, c] of [[-6, '#c94f3d'], [5, '#70B3F7']]) carroSimples(ctx, k, x, 2.0, c);
  k.cil(0.22, 0.2, 0.8, ctx.mundo('#4f7a5a'), -2.5, 0, -0.3, 16);
  return { lugares: { calcada: [1.5, 0, -1.4], faixa: [2, 0, 1.5] }, olhares: { geral: [0, 1.4, -2.5] }, camera: { pos: [3.2, 1.6, 5.5], olhar: [1.3, 1.2, -1.6], fov: 44 }, animar: (t) => anim.forEach((f) => f(t)) };
}

export function praca(ctx) {
  const k = pecas(ctx), { mundo } = ctx, anim = [bairro(ctx, k, { asfalto: false })];
  k.cil(2.2, 2.2, 0.02, mundo(rep(stoneHD(), 4, 4)), 0, 0, 2.5, 40);
  // chafariz
  k.cil(1.0, 1.1, 0.45, mundo('#cfc8ba'), 0, 0, 2.5, 32); k.cil(0.9, 0.9, 0.02, mundo('#7fb6d8', { lift: 1.2 }), 0, 0.4, 2.5, 32);
  k.cil(0.12, 0.16, 0.9, mundo('#cfc8ba'), 0, 0.4, 2.5, 16); k.cil(0.4, 0.3, 0.1, mundo('#cfc8ba'), 0, 1.3, 2.5, 24);
  anim.push(k.vapor(0, 1.4, 2.5, 8, 0.5, '#cfe8f7'));
  for (const [x, z, r] of [[-3, 1.2, 0.5], [3, 1.2, -0.5], [-3, 4, 2.6], [3, 4, -2.6]]) banco(ctx, k, x, z, r);
  anim.push(k.planta(-1.8, 0.6, 1.2), k.planta(1.8, 0.6, 1.2));
  return { lugares: { banco: [-3, 0, 1.75], chafariz: [1.4, 0, 2.6] }, olhares: { geral: [0, 1.1, 2.0] }, camera: { pos: [1.2, 1.7, 7.2], olhar: [-1.2, 1.0, 2.0], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)) };
}

export function parque(ctx) {
  const k = pecas(ctx), { THREE, cena, mundo } = ctx, anim = [];
  const chao = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), mundo(rep(grassHD(), 40, 40))); chao.rotation.x = -Math.PI / 2; chao.receiveShadow = true; cena.add(chao);
  // pista de caminhada curva
  { const pts = []; for (let i = 0; i <= 60; i++) { const a = i / 60; pts.push(new THREE.Vector3(-12 + a * 24, 0, -1 + 1.0 * Math.sin(a * 4))); }
    const curva = new THREE.CatmullRomCurve3(pts), geo = new THREE.BufferGeometry(), v = [], idx = [];
    for (let i = 0; i <= 120; i++) { const p = curva.getPoint(i / 120), tg = curva.getTangent(i / 120), n = new THREE.Vector3(-tg.z, 0, tg.x).multiplyScalar(0.8);
      v.push(p.x + n.x, 0.006, p.z + n.z, p.x - n.x, 0.006, p.z - n.z); if (i) idx.push(2 * i - 2, 2 * i - 1, 2 * i, 2 * i - 1, 2 * i + 1, 2 * i); }
    geo.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); geo.setIndex(idx); geo.computeVertexNormals();
    const pista = new THREE.Mesh(geo, mundo('#cdb592')); pista.receiveShadow = true; cena.add(pista); }
  const copas = [];
  for (const [x, z, s] of [[-6, -5, 1.4], [-2, -7, 1.8], [3, -5.5, 1.2], [7, -7, 1.6], [-9, -2, 1.1], [9, -3, 1.3], [0, -11, 2.2], [-5, -12, 2], [6, -12, 1.9]]) {
    k.cil(0.14 * s, 0.18 * s, 1.8 * s, mundo('#6b4a32'), x, 0, z, 10);
    copas.push(k.esfera(1.1 * s, mundo(s > 1.5 ? '#5f8f3e' : '#77a352'), x, 2.4 * s, z, 10)); copas.push(k.esfera(0.8 * s, mundo('#6b9a45'), x + 0.6 * s, 2.0 * s, z + 0.3, 10));
  }
  anim.push((t) => copas.forEach((c, i) => { c.rotation.z = 0.04 * Math.sin(t * 0.8 + i); }));
  banco(ctx, k, -3, -2.2, 0); banco(ctx, k, 4, -2.4, 0);
  for (let i = 0; i < 14; i++) k.esfera(0.05, mundo(['#f2c94c', '#ffffff', '#d97aa6'][i % 3]), -8 + (i * 1.37) % 16, 0.05, -3.5 + (i * 0.73) % 2.5, 8); // flores
  k.caixa(0.06, 1.2, 0.06, mundo('#33363a'), 1.2, 0, -2.6); k.caixa(0.5, 0.35, 0.04, mundo('#4f7a5a'), 1.2, 1.1, -2.58); // placa da pista
  return { lugares: { pista: [-1, 0, -0.5], banco: [-3, 0, -1.6] }, olhares: { geral: [0, 1.2, -2] }, camera: { pos: [1.4, 1.6, 4.2], olhar: [-0.8, 1.1, -0.8], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)) };
}

function banco(ctx, k, x, z, ry = 0) {
  const g = new ctx.THREE.Group(), m = ctx.mundo('#8a5a3a'), f = ctx.mundo('#33363a');
  const b = (w, h, d, px, py, pz, mat) => { const q = new ctx.THREE.Mesh(new ctx.THREE.BoxGeometry(w, h, d), mat); q.position.set(px, py, pz); q.castShadow = q.receiveShadow = true; g.add(q); };
  for (let i = 0; i < 3; i++) b(1.6, 0.04, 0.12, 0, 0.45, -0.15 + i * 0.14, m);
  for (let i = 0; i < 2; i++) b(1.6, 0.1, 0.03, 0, 0.62 + i * 0.16, -0.24, m);
  for (const px of [-0.7, 0.7]) { b(0.05, 0.45, 0.4, px, 0.22, 0, f); b(0.05, 0.4, 0.05, px, 0.65, -0.24, f); }
  g.position.set(x, 0, z); g.rotation.y = ry; ctx.cena.add(g); return g;
}

function carroSimples(ctx, k, x, z, cor) {
  const m = ctx.mundo(cor);
  k.caixa(3.8, 0.7, 1.7, m, x, 0.3, z); k.caixa(2.2, 0.6, 1.55, m, x - 0.2, 1.0, z);
  k.caixa(2.0, 0.45, 1.58, ctx.mundo('#6f8fa8', { lift: 1.15 }), x - 0.2, 1.05, z);
  for (const [dx, dz] of [[-1.2, 0.85], [1.2, 0.85], [-1.2, -0.85], [1.2, -0.85]]) { const r = k.cil(0.33, 0.33, 0.22, ctx.mundo('#25292E'), x + dx, 0, z + dz, 18); r.rotation.x = Math.PI / 2; r.position.y = 0.33; }
}

// ---------- internos: academia, escritório, mercado ----------
export function academia(ctx, { marca = _marca() } = {}) {
  const k = pecas(ctx), { mundo } = ctx, anim = [];
  k.sala({ L: 9, P: 5, A: 3.4, parede: mundo('#d9dde0'), chao: mundo(rep(piso('#3a3f44', '#33383d', 4), 8, 8)) });
  k.plano(9, 0.5, mundo(marca), 0, 2.4, -4.92);                                                        // faixa na cor da marca
  k.plano(5, 2.0, mundo('#b9cfd8', { lift: 1.2 }), -1.5, 1.4, -4.92);                                   // espelho
  k.janela(3.0, 1.2, -4.93, 1.8, 1.3);
  // esteira
  const pr = mundo('#2b2f33'), cinza = mundo('#8f979b');
  k.caixa(0.8, 0.18, 1.8, pr, 2.6, 0, -2.6); k.caixa(0.62, 0.02, 1.5, mundo('#1c1f22'), 2.6, 0.18, -2.6);
  k.caixa(0.06, 1.1, 0.06, cinza, 2.25, 0.18, -3.4); k.caixa(0.06, 1.1, 0.06, cinza, 2.95, 0.18, -3.4); k.caixa(0.8, 0.25, 0.18, pr, 2.6, 1.25, -3.42);
  // banco de supino com barra e anilhas
  k.caixa(0.35, 0.45, 1.2, pr, -0.8, 0, -2.4); k.caixa(0.05, 1.1, 0.05, cinza, -1.1, 0, -2.95); k.caixa(0.05, 1.1, 0.05, cinza, -0.5, 0, -2.95);
  k.cil(0.02, 0.02, 1.9, cinza, -0.8, 1.1, -2.95, 10).rotation.z = Math.PI / 2;
  for (const s of [-1, 1]) { const a = k.cil(0.23, 0.23, 0.06, mundo('#c94f3d'), -0.8 + s * 0.75, 1.1, -2.95, 24); a.rotation.z = Math.PI / 2; a.position.y = 1.1; }
  // rack de halteres e bola
  k.caixa(1.6, 0.6, 0.4, pr, -3.3, 0, -4.4);
  for (let i = 0; i < 6; i++) { const y = 0.65, x = -3.95 + i * 0.26; for (const dz of [-0.1, 0.1]) { const h = k.cil(0.06 + i * 0.006, 0.06 + i * 0.006, 0.05, mundo('#2b2f33'), x, y, -4.4 + dz, 14); h.rotation.z = Math.PI / 2; h.position.y = y; } }
  k.esfera(0.33, mundo('#F0A646'), -2.2, 0.33, -3.6, 20);
  k.caixa(1.8, 0.02, 0.8, mundo('#4f7a5a'), 0.9, 0, -1.2);                                              // colchonete
  k.cil(0.04, 0.035, 0.22, mundo(marca), 1.6, 0, -1.0, 14);                                             // garrafinha
  return { lugares: { colchonete: [0.9, 0, -1.2], esteira: [2.6, 0.18, -2.4], supino: [-0.8, 0, -1.6] }, olhares: { geral: [0.3, 1.2, -2.6] }, camera: { pos: [2.2, 1.6, 2.6], olhar: [0.5, 1.0, -2.0], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)) };
}

export function escritorio(ctx, { marca = _marca() } = {}) {
  const k = pecas(ctx), { THREE, mundo } = ctx, anim = [];
  k.sala({ L: 8, P: 4.5, parede: mundo('#ece6dc'), chao: mundo(rep(planksHD(), 3, 3)) });
  k.janela(-2.4, 1.0, -4.65, 1.8, 1.4);
  k.plano(1.0, 0.7, mundo(quadroArte(2)), 1.2, 1.8, -4.62);
  // escrivaninha com monitor, teclado, luminária, caneca e papéis
  const mesa = mundo('#b98a5a'); k.caixa(1.6, 0.05, 0.75, mesa, 0, 0.73, -3.6);
  k.caixa(0.05, 0.73, 0.7, mundo('#2b2f33'), -0.75, 0, -3.6); k.caixa(0.05, 0.73, 0.7, mundo('#2b2f33'), 0.75, 0, -3.6);
  k.caixa(0.04, 0.25, 0.04, mundo('#2b2f33'), 0, 0.78, -3.85); k.caixa(0.7, 0.42, 0.04, mundo('#2b2f33'), 0, 1.03, -3.86);
  k.plano(0.64, 0.36, mundo('#dfeee5', { lift: 1.2 }), 0, 1.24, -3.835);
  k.caixa(0.45, 0.02, 0.15, mundo('#d8d4cc'), 0, 0.78, -3.45); k.caixa(0.07, 0.02, 0.1, mundo('#d8d4cc'), 0.35, 0.78, -3.45);
  k.cil(0.04, 0.035, 0.1, mundo(marca), -0.5, 0.78, -3.4, 16);
  k.cil(0.08, 0.1, 0.03, mundo('#2b2f33'), 0.6, 0.78, -3.8, 16); k.cil(0.012, 0.012, 0.45, mundo('#2b2f33'), 0.6, 0.8, -3.8, 8); k.cil(0.04, 0.1, 0.12, mundo('#F0A646'), 0.48, 1.18, -3.75, 16);
  for (let i = 0; i < 3; i++) k.caixa(0.21, 0.004, 0.29, mundo('#f7f4ee'), -0.35 + i * 0.02, 0.78 + i * 0.005, -3.7).rotation.y = i * 0.15;
  // cadeira de escritório
  const pr = mundo('#2b2f33'); k.cil(0.3, 0.3, 0.05, pr, 0, 0.05, -2.9, 5); k.cil(0.03, 0.03, 0.38, pr, 0, 0.08, -2.9, 8);
  k.caixa(0.52, 0.08, 0.5, mundo('#33465c'), 0, 0.46, -2.9); k.caixa(0.5, 0.6, 0.07, mundo('#33465c'), 0, 0.6, -2.65);
  // sofá, mesinha, tapete, estante e planta
  const sofa = mundo('#9bb3a6'); k.caixa(2.0, 0.42, 0.85, sofa, 2.6, 0, -2.4); k.caixa(2.0, 0.5, 0.2, sofa, 2.6, 0.42, -2.75);
  for (const s of [-1, 1]) k.caixa(0.2, 0.6, 0.85, sofa, 2.6 + s * 0.95, 0, -2.4);
  k.caixa(0.6, 0.04, 0.4, mundo('#e8b04a'), 2.3, 0.44, -2.45).rotation.y = 0.2;                         // almofada
  k.plano(2.6, 1.6, mundo('#d9c9b0'), 2.4, 0.004, -1.4, -Math.PI / 2);
  k.caixa(0.9, 0.38, 0.5, mesa, 2.5, 0, -1.4);
  k.caixa(1.2, 1.9, 0.3, mundo('#f3f1ec'), -2.8, 0, -4.4);
  for (let i = 0; i < 3; i++) k.plano(1.1, 0.36, mundo(lombadas(i + 5)), -2.8, 0.55 + i * 0.5, -4.24);
  anim.push(k.planta(-1.4, -4.2, 1.2));
  // luz: pendente acesa
  k.cil(0.005, 0.005, 0.9, mundo('#2b2f33'), 1.2, 2.0, -2.0, 6); k.esfera(0.14, mundo('#fff1c9', { lift: 1.4 }), 1.2, 1.95, -2.0, 16);
  return { lugares: { mesa: [-1.0, 0, -3.0], sofa: [2.6, 0, -1.9], janela: [-2.4, 0, -3.6] }, assentos: { sofa: { x: 2.9, topo: 0.42, borda: -1.975, dir: 1 } }, olhares: { mesa: [0, 1.0, -3.5], geral: [0.6, 1.2, -3.0] }, camera: { pos: [1.6, 1.6, 1.6], olhar: [-0.2, 1.0, -3.2], fov: 48 }, animar: (t) => anim.forEach((f) => f(t)) };
}

export function mercado(ctx, { marca = _marca() } = {}) {
  const k = pecas(ctx), { mundo } = ctx, anim = [];
  k.sala({ L: 10, P: 7, A: 3.5, parede: mundo('#eef0ee'), chao: mundo(rep(piso('#e8e6e0', '#dcdad3', 4), 10, 10)) });
  k.plano(10, 0.6, mundo(marca), 0, 3.0, -6.92);
  // gôndolas em corredor, com produtos coloridos (caixinhas)
  const cores = ['#d94a3a', '#f2c94c', '#70B3F7', '#7fb04a', '#e8823a', '#f3e7c9', '#9b6bb0', '#33465c'];
  for (const gx of [-2.2, 2.2]) {
    k.caixa(0.8, 1.8, 6, mundo('#d8dcde'), gx, 0, -3.5);
    for (let p = 0; p < 4; p++) for (let i = 0; i < 18; i++) for (const lado of [-1, 1]) {
      const c = cores[(i * 3 + p * 5 + (lado > 0 ? 2 : 0)) % cores.length], h = 0.22 + ((i + p) % 3) * 0.05;
      k.caixa(0.14, h, 0.28, mundo(c), gx + lado * 0.45, 0.2 + p * 0.42, -6.2 + i * 0.32);
    }
  }
  // banca de frutas na frente e carrinho
  k.caixa(1.6, 0.7, 0.9, mundo('#8a5a3a'), 0, 0, -1.0);
  const fr = ['#d94a3a', '#f2c94c', '#7fb04a', '#e8823a'];
  for (let i = 0; i < 4; i++) for (let j = 0; j < 7; j++) k.esfera(0.07, mundo(fr[i]), -0.65 + j * 0.2, 0.76, -1.35 + i * 0.22, 12);
  const ar = mundo('#9aa3a8');
  k.caixa(0.55, 0.45, 0.85, ar, 1.0, 0.45, 0.2); k.caixa(0.04, 0.9, 0.04, ar, 0.75, 0, -0.2); k.caixa(0.04, 0.9, 0.04, ar, 1.25, 0, -0.2);
  k.caixa(0.6, 0.04, 0.04, mundo('#c94f3d'), 1.0, 1.05, 0.65);
  for (const [dx, dz] of [[-0.22, -0.35], [0.22, -0.35], [-0.22, 0.55], [0.22, 0.55]]) k.esfera(0.05, mundo('#25292E'), 1.0 + dx, 0.05, 0.2 + dz, 10);
  return { lugares: { corredor: [0, 0, -3.0], frutas: [0.2, 0, -0.1] }, olhares: { geral: [0, 1.2, -3.5] }, camera: { pos: [1.3, 1.6, 2.6], olhar: [0, 1.1, -2.6], fov: 46 }, animar: (t) => anim.forEach((f) => f(t)) };
}

// ---------- carro: personagem dirigindo (vista de dentro, pelo para-brisa, e rua passando) ----------
// O personagem fica no banco do motorista (lugares.motorista); a rua desliza para dar sensação de movimento.
export function carro(ctx, { cor = '#33465c', velocidade = 6 } = {}) {
  const k = pecas(ctx), { THREE, cena, mundo } = ctx, anim = [];
  // mundo lá fora (rua com prédios), dentro de um grupo que anda
  const fora = new THREE.Group(); cena.add(fora);
  const kf = pecas({ ...ctx, cena: fora }); bairro({ ...ctx, cena: fora }, kf);
  fora.rotation.y = Math.PI / 2; fora.position.set(0, 0, -3.5);
  anim.push((t) => { fora.position.x = -((t * velocidade) % 12); });
  // cabine: painel, volante, bancos, colunas e teto
  const int = mundo('#2b2f33'), banco2 = mundo(cor);
  k.caixa(1.8, 0.35, 0.6, int, 0, 0.75, -1.0);                                                          // painel
  k.caixa(1.8, 0.06, 0.4, int, 0, 1.1, -1.05).rotation.x = -0.25;
  const vol = new THREE.Mesh(new THREE.TorusGeometry(0.19, 0.025, 10, 28), int); vol.position.set(-0.4, 1.12, -0.6); vol.rotation.x = -0.45; vol.castShadow = true; cena.add(vol);
  k.cil(0.03, 0.03, 0.3, int, -0.4, 0.95, -0.75, 8).rotation.x = -1.0;
  anim.push((t) => { vol.rotation.z = 0.12 * Math.sin(t * 0.7); });
  for (const s of [-1, 1]) { k.caixa(0.55, 0.15, 0.5, banco2, s * 0.4, 0.45, 0.2); k.caixa(0.55, 0.75, 0.14, banco2, s * 0.4, 0.6, 0.48); k.caixa(0.3, 0.2, 0.1, banco2, s * 0.4, 1.38, 0.5); }
  for (const s of [-1, 1]) k.caixa(0.08, 0.9, 0.08, int, s * 0.88, 1.05, -1.1).rotation.z = s * 0.3;   // colunas do para-brisa
  k.caixa(1.9, 0.06, 1.8, int, 0, 1.75, -0.2);                                                          // teto
  k.caixa(0.22, 0.06, 0.04, int, 0, 1.6, -1.0);                                                        // retrovisor
  return { lugares: { motorista: [-0.4, 0.0, 0.3], carona: [0.4, 0.0, 0.3] }, pose: 'sentado', assentos: { motorista: { x: -0.4, topo: 0.6, borda: -0.05, dir: -1 }, carona: { x: 0.4, topo: 0.6, borda: -0.05, dir: -1 } }, olhares: { motorista: [-0.4, 1.3, 0.1], geral: [0, 1.2, -1.0] }, camera: { pos: [0.5, 1.3, -0.8], olhar: [-0.4, 1.2, 0.3], fov: 62 }, animar: (t) => anim.forEach((f) => f(t)) };
}
