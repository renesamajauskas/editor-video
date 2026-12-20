// Cenários do cartoon realista. Mesma ideia do kit de cenarios.js: cada função monta o ambiente dentro da camadaRealista
// e devolve lugares, olhares, câmera sugerida e animar(t). São assíncronas: use await dentro de montar.
// Modelos, texturas e luz: Poly Haven, licença CC0 (modelos/polyhaven/LICENCAS.md). Unidade: metro; chão em y = 0.
// A frente e o teto são abertos; a parede do fundo fica em z = FUNDO.
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { abrirModelo } from './camada-realista.js';
const _marca = () => getComputedStyle(document.documentElement).getPropertyValue('--destaque').trim() || '#2f8f6a';   // cor da marca, do estilo da cena

const FUNDO = -4.2;

// Peças comuns. nomes: pastas de modelos/polyhaven usadas pelo cenário.
async function kitRealista({ THREE, cena, renderer }, nomes) {
  const M = Object.fromEntries(await Promise.all(nomes.map(async (n) => [n, await abrirModelo(n)])));
  const nitidez = renderer.capabilities.getMaxAnisotropy();
  const std = (o) => new THREE.MeshStandardMaterial({ roughness: 0.6, ...o });
  const add = (geo, mat, x, y, z, sombra = true) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = sombra; m.receiveShadow = true; cena.add(m); return m; };
  const caixa = (w, h, d, mat, x, y, z, r = 0.008) => add(new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.1, h / 2.1, d / 2.1)), mat, x, y + h / 2, z);
  const cil = (a, b, h, mat, x, y, z, seg = 48) => add(new THREE.CylinderGeometry(a, b, h, seg), mat, x, y + h / 2, z);
  const modelo = (n, x, y, z, { ry = 0, s = 1 } = {}) => {
    const o = (typeof n === 'string' ? M[n] : n).clone(true); o.position.set(x, y, z); o.rotation.y = ry;
    if (Array.isArray(s)) o.scale.set(...s); else o.scale.setScalar(s);
    o.traverse((m) => { if (m.isMesh) { m.castShadow = m.receiveShadow = true; for (const k of ['map', 'normalMap', 'roughnessMap']) if (m.material[k]) m.material[k].anisotropy = nitidez; } });
    cena.add(o); return o;
  };
  // material de superfície tirado da esfera de amostra, repetido rx por ry
  const superficie = (n, rx, ry, o = {}) => {
    let mat; M[n].traverse((m) => { if (m.isMesh) mat = m.material.clone(); });
    for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap']) if (mat[k]) {
      const t = mat[k].clone(); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = nitidez; t.needsUpdate = true; mat[k] = t; }
    return Object.assign(mat, { side: THREE.FrontSide }, o);
  };
  const tela = (w, h, f) => { const c = document.createElement('canvas'); c.width = w; c.height = h; f(c.getContext('2d'), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = nitidez; return t; };

  const piso = (mat) => { const m = add(new THREE.PlaneGeometry(12, 12), mat, 0, 0, -0.5, false); m.rotation.x = -Math.PI / 2; return m; };
  // parede do fundo com o vão da janela J, e as duas laterais. Da amostra fica só o relevo do reboco; a cor é livre.
  const parede = (cor, J, { sombra = false } = {}) => {
    const mat = superficie('beige_wall_001', 3.5, 1.6); mat.map = null; mat.color = new THREE.Color(cor);
    const forma = new THREE.Shape().moveTo(-5, 0).lineTo(5, 0).lineTo(5, 4.2).lineTo(-5, 4.2).closePath();
    forma.holes.push(new THREE.Path().moveTo(J.x - J.w / 2, J.y).lineTo(J.x - J.w / 2, J.y + J.h).lineTo(J.x + J.w / 2, J.y + J.h).lineTo(J.x + J.w / 2, J.y).closePath());
    const geo = new THREE.ExtrudeGeometry(forma, { depth: 0.18, bevelEnabled: false }), uv = geo.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 7, uv.getY(i) / 4);
    add(geo, mat, 0, 0, FUNDO - 0.18, sombra);
    for (const l of [-1, 1]) { const p = add(new THREE.PlaneGeometry(9, 4.2), mat, 3.9 * l, 2.1, 0, false); p.rotation.y = -l * Math.PI / 2; }
    return mat;
  };
  // janela: vista desfocada e clara, esquadria e cortina de linho
  // noite: céu azul com lua; cortina: false quando há móvel embaixo da janela
  const janela = (J, { noite = false, cortina = true } = {}) => {
    const vista = noite ? tela(512, 512, (g) => { const c = g.createLinearGradient(0, 0, 0, 512); c.addColorStop(0, '#16265c'); c.addColorStop(0.7, '#3a55a0'); c.addColorStop(1, '#22356f'); g.fillStyle = c; g.fillRect(0, 0, 512, 512);
      for (let i = 0; i < 46; i++) { g.fillStyle = `rgba(255,255,255,${0.35 + (i * 37 % 60) / 100})`; g.beginPath(); g.arc((i * 197) % 512, (i * 131) % 330, 0.8 + (i % 3) * 0.5, 0, 7); g.fill(); }
      const h = g.createRadialGradient(205, 190, 20, 205, 190, 110); h.addColorStop(0, 'rgba(220,232,255,0.55)'); h.addColorStop(1, 'rgba(220,232,255,0)'); g.fillStyle = h; g.fillRect(0, 0, 512, 512);
      g.fillStyle = '#f7f6ea'; g.beginPath(); g.arc(205, 190, 30, 0, 7); g.fill(); g.fillStyle = '#14214b'; g.filter = 'blur(3px)'; for (const [x, y, r] of [[40, 470, 90], [170, 500, 80], [330, 480, 100], [480, 490, 80]]) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); } }) : tela(512, 512, (g) => { const c = g.createLinearGradient(0, 0, 0, 512); c.addColorStop(0, '#bfe0fb'); c.addColorStop(0.55, '#f2f8fb'); c.addColorStop(0.62, '#cfdcc0'); c.addColorStop(1, '#a9bf98');
      g.fillStyle = c; g.fillRect(0, 0, 512, 512); g.filter = 'blur(16px)'; for (const [x, y, r, k] of [[60, 300, 95, '#b3c9a2'], [190, 330, 70, '#c3d5b4'], [330, 290, 105, '#a6bf94'], [470, 320, 85, '#bccfac']]) { g.fillStyle = k; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); } });
    add(new THREE.PlaneGeometry(3.4, 2.8), new THREE.MeshBasicMaterial({ map: vista, color: noite ? new THREE.Color(1.1, 1.1, 1.1) : new THREE.Color(1.75, 1.75, 1.7) }), J.x, J.y + J.h / 2, FUNDO - 0.9, false);
    // céu largo atrás da vista: só aparece quando a janela é filmada de lado
    add(new THREE.PlaneGeometry(16, 9), new THREE.MeshBasicMaterial({ color: noite ? '#22356f' : new THREE.Color(1.35, 1.5, 1.45) }), J.x, 2, FUNDO - 1.6, false);
    const esq = std({ color: '#f8f5ee', roughness: 0.35 });
    for (const s of [-1, 1]) { caixa(0.09, J.h + 0.18, 0.06, esq, J.x + s * (J.w / 2 + 0.045), J.y - 0.09, FUNDO + 0.02); caixa(0.045, J.h, 0.05, esq, J.x + s * (J.w / 2 - 0.02), J.y, FUNDO - 0.09); }
    caixa(J.w + 0.22, 0.1, 0.07, esq, J.x, J.y + J.h, FUNDO + 0.025); caixa(J.w + 0.3, 0.045, 0.2, esq, J.x, J.y - 0.045, FUNDO + 0.06, 0.015);
    caixa(0.05, J.h, 0.05, esq, J.x, J.y, FUNDO - 0.09); caixa(J.w, 0.035, 0.04, esq, J.x, J.y + J.h * 0.62, FUNDO - 0.09);
    if (!cortina) return;
    const linho = new THREE.MeshPhysicalMaterial({ color: '#f1e6d3', roughness: 0.95, sheen: 0.6, sheenColor: '#fff6e6', side: THREE.DoubleSide });
    for (const s of [-1, 1]) {
      const L = 0.5, g = new THREE.PlaneGeometry(L, 2.35, 120, 30), p = g.attributes.position;
      for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), k = 0.75 + 0.25 * (0.5 - y / 2.35); p.setZ(i, (0.04 * Math.sin(x * 62 + s) + 0.015 * Math.sin(x * 27 + y * 0.8)) * k); p.setX(i, x * (0.92 + 0.1 * (0.5 - y / 2.35))); }
      g.computeVertexNormals(); add(g, linho, J.x + s * (J.w / 2 + 0.2), 1.42, FUNDO + 0.17);
    }
    const latao = std({ color: '#b89257', metalness: 1, roughness: 0.28 });
    const varao = cil(0.013, 0.013, 2.6, latao, J.x, 0, 0, 24); varao.rotation.z = Math.PI / 2; varao.position.set(J.x, 2.6, FUNDO + 0.17);
  };
  return { std, add, caixa, cil, modelo, superficie, tela, piso, parede, janela, M };
}

// Sala de jantar em festa: mesa posta, bolo com velas, balões, janela à esquerda e aparador.
export async function salaDeJantar(ctx) {
  const nomes = ['laminate_floor_02', 'beige_wall_001', 'wooden_table_02', 'dining_chair_02', 'modern_wooden_cabinet', 'modern_ceiling_lamp_01',
    'strawberry_chocolate_cake', 'croissant', 'potted_plant_02', 'hanging_picture_frame_01', 'ceramic_vase_01', 'tea_set_01'];
  const k = await kitRealista(ctx, nomes), { THREE, cena } = ctx;
  const { std, add, caixa, cil, modelo, superficie, tela, parede, piso, janela, M } = k;
  piso(superficie('laminate_floor_02', 5, 5, { color: new THREE.Color(1.15, 1.08, 1.0) }));
  const J = { x: -1.75, y: 1.05, w: 1.5, h: 1.35 };
  parede('#e9dfcc', J); janela(J);
  // lambri com almofadas, régua e rodapé
  const tinta = std({ color: '#ece5d6', roughness: 0.42 });
  caixa(7.8, 0.86, 0.03, tinta, 0, 0, FUNDO + 0.015, 0.004); caixa(7.8, 0.05, 0.07, tinta, 0, 0.86, FUNDO + 0.035, 0.015); caixa(7.8, 0.13, 0.055, tinta, 0, 0, FUNDO + 0.0275, 0.012);
  for (let i = 0; i < 10; i++) { const x = -3.5 + i * 0.78; for (const [w, h, dx, dy] of [[0.6, 0.028, 0, 0.2], [0.6, 0.028, 0, 0.74], [0.028, 0.568, -0.3, 0.2], [0.028, 0.568, 0.3, 0.2]]) caixa(w, h, 0.025, tinta, x + dx, dy, FUNDO + 0.036, 0.01); }

  // aparador, quadro, planta e vaso
  modelo('modern_wooden_cabinet', 1.65, 0, FUNDO + 0.36, { s: [0.85, 1.1, 1] });
  modelo('potted_plant_02', 2.3, 0.748, FUNDO + 0.34, { s: 0.85 }); modelo('ceramic_vase_01', 0.95, 0.748, FUNDO + 0.34, { s: 0.9 });
  const arte = tela(600, 900, (g) => { g.fillStyle = '#f3ebdc'; g.fillRect(0, 0, 600, 900); g.fillStyle = '#d58a5e'; g.beginPath(); g.arc(250, 360, 150, 0, 7); g.fill(); g.fillStyle = '#6f9a83'; g.beginPath(); g.roundRect(300, 420, 190, 300, 95); g.fill(); g.strokeStyle = '#3b4a57'; g.lineWidth = 9; g.beginPath(); g.moveTo(90, 740); g.quadraticCurveTo(280, 260, 520, 660); g.stroke(); });
  arte.flipY = false;
  M.hanging_picture_frame_01.traverse((m) => { if (m.isMesh && m.material.name.endsWith('artwork')) m.material = std({ map: arte, roughness: 0.8 }); if (m.isMesh && m.material.name.endsWith('glass')) m.visible = false; });
  modelo('hanging_picture_frame_01', 1.5, 1.72, FUNDO + 0.002, { s: 1.15 });

  // tapete de trama grossa, com borda
  const trama = tela(1024, 800, (g, w, h) => { g.fillStyle = '#e6dcc8'; g.fillRect(0, 0, w, h); g.strokeStyle = '#7f9c8a'; g.lineWidth = 16; g.strokeRect(46, 46, w - 92, h - 92); g.lineWidth = 5; g.strokeRect(74, 74, w - 148, h - 148);
    for (let y = 0; y < h; y += 5) for (let x = 0; x < w; x += 7) { const k = (x * 7 + y * 13) % 11; g.fillStyle = `rgba(${k > 5 ? '255,250,238' : '96,80,58'},${0.05 + 0.02 * (k % 4)})`; g.fillRect(x + (y / 5 % 2) * 3.5, y, 5, 3); } });
  caixa(3.3, 0.012, 2.5, new THREE.MeshPhysicalMaterial({ map: trama, bumpMap: trama, bumpScale: 1.5, roughness: 1, sheen: 0.4 }), 0.1, 0, -1.75, 0.005);

  // mesa, cadeiras e luminária
  M.dining_chair_02.traverse((m) => { if (m.isMesh) m.material.color.setRGB(3.4, 2.5, 1.75); });                 // couro escuro vira caramelo
  const T = 0.75; modelo('wooden_table_02', 0, 0, -1.8, { s: [1.6, T / 0.7994, 1.35] });
  for (const [x, z, ry] of [[-0.5, -2.55, 0], [0.5, -2.55, 0], [-1.22, -1.8, Math.PI / 2], [1.22, -1.8, -Math.PI / 2]]) modelo('dining_chair_02', x, 0, z, { ry });
  const lum = modelo('modern_ceiling_lamp_01', 0.25, 1.62, -1.8, { s: 1.1 });
  lum.traverse((m) => { if (m.isMesh && /glass|globe/.test(m.material.name)) { m.material = std({ color: '#fffaf0', emissive: '#ffe2b0', emissiveIntensity: 0.55, roughness: 0.25 }); m.castShadow = false; } });
  const pano = add(new RoundedBoxGeometry(0.42, 0.006, 0.97, 2, 0.003), new THREE.MeshPhysicalMaterial({ color: '#f4eee2', roughness: 0.95, sheen: 0.5 }), 0.15, T + 0.003, -1.8);

  // comida
  const louca = new THREE.MeshPhysicalMaterial({ color: '#fbf8f2', roughness: 0.18, clearcoat: 1, clearcoatRoughness: 0.08 });
  const perfil = [[0, 0.004], [0.06, 0.004], [0.075, 0.007], [0.115, 0.017], [0.13, 0.021], [0.131, 0.018], [0.08, 0], [0, 0]].map((p) => new THREE.Vector2(...p));
  const prato = (x, z, s = 1) => { const m = add(new THREE.LatheGeometry(perfil, 72), louca, x, T, z); m.scale.setScalar(s); return m; };
  const pe = new THREE.LatheGeometry([[0, 0.1], [0.16, 0.1], [0.165, 0.106], [0.16, 0.094], [0.02, 0.088], [0.018, 0.02], [0.07, 0], [0, 0]].map((p) => new THREE.Vector2(...p)), 72); pe.computeVertexNormals();
  add(pe, Object.assign(louca.clone(), { side: THREE.DoubleSide }), 0.17, T + 0.006, -1.9);
  modelo('strawberry_chocolate_cake', 0.17, T + 0.112, -1.9, { s: 1.15 });
  const chama = new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 1.9, 0.7) }), fogos = [];
  for (let i = 0; i < 3; i++) { const x = 0.1 + i * 0.07, z = -1.9 + (i % 2 ? 0.035 : -0.02), y = T + 0.18; cil(0.0055, 0.0055, 0.1, std({ color: ['#70B3F7', '#fbfbf7', '#f0c24a'][i], roughness: 0.4 }), x, y, z, 16); const f = add(new THREE.SphereGeometry(0.009, 16, 12), chama, x, y + 0.118, z, false); fogos.push(f); }
  prato(0.52, -1.58, 1.15); modelo('croissant', 0.49, T + 0.018, -1.6, { ry: 0.5, s: 0.85 }); modelo('croissant', 0.56, T + 0.02, -1.53, { ry: -0.7, s: 0.85 }); modelo('croissant', 0.52, T + 0.065, -1.575, { ry: 1.4, s: 0.85 });
  prato(-0.25, -2.05); prato(0.55, -2.08); 
  let bule; M.tea_set_01.traverse((m) => { if (m.name === 'tea_set_01_teapot_01') bule = m; }); bule = bule.clone(); modelo(bule, 0.78, T, -1.85, { ry: -0.8 });
  // suco em copos de vidro
  const vidro = new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: 0.03, transparent: true, opacity: 0.22, envMapIntensity: 2.2, side: THREE.DoubleSide, depthWrite: false });
  const suco = new THREE.MeshPhysicalMaterial({ color: '#f39a1e', roughness: 0.1, clearcoat: 1, emissive: '#d96a00', emissiveIntensity: 0.18 });
  for (const [x, z, h] of [[0.02, -1.62, 0.13], [0.32, -1.6, 0.13], [-0.05, -2.12, 0.13]]) { cil(0.033, 0.027, h * 0.72, suco, x, T + 0.006, z); cil(0.036, 0.03, h, vidro, x, T, z).castShadow = false; }

  // balões de látex
  const baloes = [['#e4574f', -1.35, 1.98, -3.4], ['#f2bd3a', -1.0, 2.3, -3.5], ['#62a9f2', 1.15, 2.16, -3.5], ['#46b87a', 1.5, 1.95, -3.3]].map(([cor, x, y, z], i) => {
    const g = new THREE.Group(), mat = new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.3, emissive: cor, emissiveIntensity: 0.07 });
    const p = []; for (let k = 0; k <= 48; k++) { const a = k / 48 * Math.PI, e = 1 + 0.1 * Math.cos(a); p.push(new THREE.Vector2(0.2 * Math.sin(a) * e ** 0.9, -0.245 * Math.cos(a) - (a < 0.5 ? (0.5 - a) * 0.05 : 0))); }
    const corpo = new THREE.Mesh(new THREE.LatheGeometry(p, 64), mat), no = new THREE.Mesh(new THREE.ConeGeometry(0.018, 0.03, 20), mat); no.position.y = -0.283;
    const fio = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([0, 0.35, 0.75, 1.2].map((d, k) => new THREE.Vector3(0.03 * Math.sin(k * 2 + i), -0.29 - d, 0.02 * Math.cos(k * 2)))), 40, 0.0016, 6), std({ color: '#f4f0e6' }));
    for (const m of [corpo, no, fio]) { m.castShadow = m.receiveShadow = true; g.add(m); } g.position.set(x, y, z); cena.add(g); return [g, y, i];
  });
  const animar = (t) => {
    for (const [g, y, i] of baloes) { g.position.y = y + 0.05 * Math.sin(t * 1.4 + i * 1.7); g.rotation.z = 0.05 * Math.sin(t * 1.1 + i * 2.1); }
    fogos.forEach((f, i) => f.scale.set(1 - 0.1 * Math.sin(t * 17 + i * 2), 2 + 0.25 * Math.sin(t * 13 + i * 3), 1));
  };
  return {
    lugares: { frente_esq: [-0.5, 0.022, -1.05], frente_dir: [0.5, 0.022, -1.05] },
    olhares: { mesa: [0, 0.9, -1.8], geral: [0, 1.2, -2.6] },
    camera: { pos: [0.55, 1.5, 2.7], olhar: [-0.15, 0.85, -1.4], fov: 46 }, animar,
  };
}

// Consultório: mesa de carvalho com a profissional atrás, poltrona do paciente à frente, painel ripado e estante.
// assentos.*: direto para sentarPalito(k, { ...C.assentos.profissional, desenhar }).
// frente: true põe a poltrona do paciente de frente para a mesa (conversa de verdade, para o palito com volume), tira o notebook
// fixo e devolve assentos no formato de palitoVolume.sentar e mesa (para notebook e mouse3d de objetos-mesa.js).
export async function consultorio(ctx, { marca = _marca(), frente = false } = {}) {
  const k = await kitRealista(ctx, ['laminate_floor_02', 'beige_wall_001', 'oak_veneer_01', 'modern_arm_chair_01', 'mid_century_lounge_chair', 'wooden_display_shelves_01',
    'potted_plant_01', 'potted_plant_02', 'ceramic_vase_01', 'ceramic_vase_02', 'food_apple_01', 'food_avocado_01', 'wooden_bowl_02', 'hanging_picture_frame_01', 'modern_ceiling_lamp_01']);
  const { THREE } = ctx, { std, add, caixa, cil, modelo, superficie, tela, piso, parede, janela, M } = k;
  piso(superficie('laminate_floor_02', 5, 5, { color: new THREE.Color(1.25, 1.2, 1.15) }));
  const J = { x: -2.15, y: 1.0, w: 1.4, h: 1.45 };
  parede('#e8ede6', J); janela(J);
  caixa(7.8, 0.12, 0.03, std({ color: '#f4f2ec', roughness: 0.4 }), 0, 0, FUNDO + 0.015, 0.01);
  const carvalho = (rx, ry, giro = 0) => { const m = superficie('oak_veneer_01', rx, ry); for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.rotation = giro; return m; };

  // painel ripado atrás da mesa
  const ripa = Object.assign(carvalho(0.06, 1.1), { color: new THREE.Color(1.5, 1.42, 1.3) }), fundoRipa = std({ color: '#5d4a38', roughness: 0.9 });
  caixa(1.96, 2.75, 0.012, fundoRipa, -0.28, 0.12, FUNDO + 0.006, 0.002);
  for (let i = 0; i < 33; i++) caixa(0.036, 2.75, 0.03, ripa, -0.28 - 0.96 + i * 0.06, 0.12, FUNDO + 0.026, 0.004);

  // mesa: tampo, laterais e painel da frente recuado
  const X = -0.45, Z = -2.55, T = 0.75, pano = carvalho(1.2, 0.6, Math.PI / 2), lado = carvalho(0.5, 0.5);
  caixa(1.7, 0.04, 0.8, pano, X, T - 0.04, Z, 0.008); for (const s of [-1, 1]) caixa(0.04, T - 0.04, 0.74, lado, X + s * 0.8, 0, Z, 0.006);
  caixa(1.56, 0.5, 0.02, std({ color: '#f1efe8', roughness: 0.45 }), X, 0.2, Z + 0.26, 0.004);
  // notebook aberto, com a tampa virada para quem assiste
  const aluminio = std({ color: '#c9ccd0', metalness: 0.9, roughness: 0.32 });
  const base = caixa(0.32, 0.014, 0.22, aluminio, X - 0.33, T, Z - 0.1, 0.006);
  const tampa = add(new RoundedBoxGeometry(0.32, 0.215, 0.008, 3, 0.004), aluminio, X - 0.33, T + 0.115, Z + 0.035); tampa.rotation.x = 0.22; base.visible = tampa.visible = !frente;
  // prancheta, folhas e caneta
  const folha = tela(420, 594, (g) => { g.fillStyle = '#fdfcf8'; g.fillRect(0, 0, 420, 594); g.fillStyle = marca; g.fillRect(40, 44, 150, 16); g.fillStyle = '#c9ccc8'; for (let i = 0; i < 13; i++) g.fillRect(40, 100 + i * 34, 340 - (i * 53) % 130, 9); });
  const papel = new THREE.MeshStandardMaterial({ map: folha, roughness: 0.9 });
  for (const [dx, dz, r, y] of [[0.16, 0.13, -0.12, 0.002], [0.19, 0.12, 0.08, 0.004]]) { const m = add(new THREE.PlaneGeometry(0.21, 0.297), papel, X + dx, T + y, Z + dz); m.rotation.set(-Math.PI / 2, 0, r); }
  const caneta = cil(0.0045, 0.0045, 0.14, std({ color: '#22303c', roughness: 0.3 }), 0, 0, 0, 16); caneta.rotation.set(0, 0.6, Math.PI / 2); caneta.position.set(X + 0.2, T + 0.01, Z + 0.17);
  // caneca na cor da marca
  const esmalte = new THREE.MeshPhysicalMaterial({ color: marca, roughness: 0.25, clearcoat: 0.8, side: THREE.DoubleSide });
  add(new THREE.LatheGeometry([[0, 0], [0.034, 0], [0.039, 0.006], [0.04, 0.095], [0.037, 0.097], [0.035, 0.09], [0.034, 0.01], [0, 0.008]].map((p) => new THREE.Vector2(...p)), 48), esmalte, X - 0.04, T, Z + 0.12);
  const asa = add(new THREE.TorusGeometry(0.026, 0.006, 12, 28), esmalte, X - 0.083, T + 0.05, Z + 0.12); asa.scale.y = 1.15;
  // tigela de frutas
  modelo('wooden_bowl_02', X + 0.56, T, Z + 0.02, { s: 2.3, ry: 0.4 });
  for (const [n, dx, dy, dz, r] of [['food_apple_01', -0.05, 0.045, 0.03, 0.3], ['food_apple_01', 0.05, 0.045, 0.04, 1.7], ['food_avocado_01', 0.0, 0.06, -0.05, 0.9], ['food_apple_01', 0.005, 0.1, 0.0, 2.4]]) {
    const o = modelo(n, X + 0.56 + dx, T + dy, Z + 0.02 + dz, { ry: r, s: 0.9 }); if (n.includes('avocado')) o.rotation.z = 1.3; }

  // cadeira da profissional e poltrona do paciente
  modelo('mid_century_lounge_chair', X, 0, Z - 0.85, { s: 0.95 });
  const PX = frente ? X : 0.7, PZ = frente ? -1.32 : -1.15;
  // o couro é preto na origem: clareado para um verde escuro
  M.modern_arm_chair_01.traverse((m) => { if (m.isMesh && m.material.name.endsWith('pillow')) m.material.color.setRGB(5.2, 8.6, 6.6); });
  modelo('modern_arm_chair_01', PX, 0, PZ, { ry: frente ? Math.PI : 0 });

  // estante com livros, vasos e plantas
  const EX = 1.42, EZ = FUNDO + 0.21; modelo('wooden_display_shelves_01', EX, 0, EZ, { ry: -Math.PI / 2, s: [1, 1.22, 1] });
  const cores = ['#4e7f63', '#d9c7a3', '#c9785a', '#37495a', '#e9e3d6', '#8aa795', '#e0b24f', '#6d7f8f'];
  const livros = (x0, y, n, s) => { let x = x0; for (let i = 0; i < n; i++) { const q = (i * 37 + s * 17) % 23, w = 0.018 + (q % 5) * 0.005, h = 0.2 + (q % 7) * 0.012; caixa(w, h, 0.16 + (q % 3) * 0.01, std({ color: cores[(q + s) % 8], roughness: 0.75 }), x + w / 2, y, EZ + 0.03, 0.003); x += w + 0.001; } };
  const N = [0.513, 0.974, 1.436], COL = [EX - 0.35, EX, EX + 0.35];
  livros(COL[0] - 0.14, N[0], 8, 1); livros(COL[1] - 0.14, N[1], 9, 4); livros(COL[2] - 0.14, N[0], 7, 2); livros(COL[0] - 0.14, N[2], 6, 6); livros(COL[2] - 0.14, N[2], 8, 3);
  modelo('ceramic_vase_02', COL[1], N[0], EZ, { s: 0.85 }); modelo('ceramic_vase_01', COL[0] + 0.02, N[1], EZ, { s: 0.72 });
  modelo('potted_plant_02', COL[2], N[1], EZ + 0.02, { s: 0.36 }); modelo('potted_plant_02', COL[1], 1.905, EZ, { s: 0.62, ry: 1.1 });
  modelo('potted_plant_01', 2.55, 0, FUNDO + 0.55, { s: 1.25 });

  // quadro com a lua e as folhas, sem texto
  const arte = tela(600, 900, (g) => { g.fillStyle = '#f5f1e6'; g.fillRect(0, 0, 600, 900); g.fillStyle = '#e8b878'; g.beginPath(); g.arc(380, 300, 120, 0, 7); g.fill(); g.lineCap = 'round'; g.strokeStyle = marca; g.lineWidth = 10; g.beginPath(); g.moveTo(290, 820); g.quadraticCurveTo(270, 520, 310, 260); g.stroke();
    g.fillStyle = marca; for (let i = 0; i < 6; i++) for (const s of [-1, 1]) { g.save(); g.translate(288 + i * 3, 720 - i * 84); g.rotate(s * 0.95); g.beginPath(); g.ellipse(0, -72, 26, 70, 0, 0, 7); g.fill(); g.restore(); } });
  arte.flipY = false;
  M.hanging_picture_frame_01.traverse((m) => { if (m.isMesh && m.material.name.endsWith('artwork')) m.material = std({ map: arte, roughness: 0.8 }); if (m.isMesh && m.material.name.endsWith('glass')) m.visible = false; });
  modelo('hanging_picture_frame_01', 2.45, 1.85, FUNDO + 0.002, { s: 1.15 });
  // luminária
  const lum = modelo('modern_ceiling_lamp_01', X + 0.1, 1.95, Z - 0.1, { s: 1 });
  lum.traverse((m) => { if (m.isMesh && /glass|globe/.test(m.material.name)) { m.material = std({ color: '#fffaf0', emissive: '#ffe9c8', emissiveIntensity: 0.5, roughness: 0.25 }); m.castShadow = false; } });
  // tapete redondo
  const trama = tela(1024, 1024, (g) => { g.fillStyle = '#eef0e8'; g.fillRect(0, 0, 1024, 1024); g.strokeStyle = '#93ab9b'; g.lineWidth = 12; g.beginPath(); g.arc(512, 512, 455, 0, 7); g.stroke();
    for (let r = 8; r < 512; r += 8) { g.strokeStyle = `rgba(${r % 16 ? '255,255,250' : '96,96,80'},0.10)`; g.lineWidth = 4; g.beginPath(); g.arc(512, 512, r, 0, 7); g.stroke(); } });
  const tapete = add(new THREE.CircleGeometry(1.45, 96), new THREE.MeshStandardMaterial({ map: trama, bumpMap: trama, bumpScale: 1, roughness: 1 }), 0.35, 0.008, -1.1, false); tapete.rotation.x = -Math.PI / 2;

  return {
    lugares: { paciente: [0.7, 0.016, -0.6], em_pe: [-0.5, 0.016, -1.5], estante: [1.1, 0.01, -3.4] },
    luminaria: lum, mesa: { x: X, y: T, z: Z }, frente: { profissional: { x: X, topo: 0.64, z: -3.2, giro: 0 }, paciente: { x: X, topo: 0.545, z: -1.36, giro: Math.PI } },
    assentos: { profissional: { x: X, topo: 0.64, borda: Z - 0.42 }, paciente: { x: PX, topo: 0.545, borda: PZ + 0.38 } },
    olhares: { mesa: [X, 1.0, Z], paciente: [PX, 1.0, PZ], geral: [0.15, 1.05, -2.2] },
    camera: { pos: [0.5, 1.45, 3.1], olhar: [0.12, 0.95, -2.2], fov: 42 }, animar() {},
  };
}

// Cozinha à noite: luar pela janela e uma geladeira que abre e ilumina. Feita para luz: 'noite'.
// abrir(x): porta de 0 (fechada, escuro) a 1 (aberta, acesa). bolo e frutas: posição no mundo, para planos de detalhe.
// dentro(x, y, z): converte um ponto da geladeira (x para o lado, y da altura, z para fora) em posição no mundo.
export async function cozinhaNoite(ctx, { marca = _marca() } = {}) {
  const k = await kitRealista(ctx, ['laminate_floor_02', 'beige_wall_001', 'oak_veneer_01', 'strawberry_chocolate_cake', 'food_apple_01', 'food_avocado_01', 'wooden_bowl_02', 'potted_plant_02', 'ceramic_vase_02', 'tea_set_01', 'croissant']);
  const { THREE, cena, luzMacia } = ctx, { std, add, caixa, cil, modelo, superficie, tela, piso, parede, janela, M } = k;
  piso(superficie('laminate_floor_02', 5, 5));
  const J = { x: -1.25, y: 1.2, w: 1.35, h: 1.2 };
  parede('#d5dcd6', J, { sombra: true }); janela(J, { noite: true, cortina: false });

  // bancada: armários, tampo, azulejo, pia
  const armario = std({ color: '#41685a', roughness: 0.5 }), metal = std({ color: '#c8b48a', metalness: 1, roughness: 0.3 }), inox = std({ color: '#cfd4d8', metalness: 1, roughness: 0.25 });
  const Z = FUNDO + 0.31, X0 = -3.7, X1 = 0.5, L = (X1 - X0) / 6, T = 0.92;
  caixa(X1 - X0, 0.1, 0.5, std({ color: '#26332e' }), (X0 + X1) / 2, 0, Z - 0.03);
  caixa(X1 - X0, 0.78, 0.56, armario, (X0 + X1) / 2, 0.1, Z - 0.01, 0.004);
  for (let i = 0; i < 6; i++) { const x = X0 + L * (i + 0.5); caixa(L - 0.015, 0.56, 0.022, armario, x, 0.115, Z + 0.28, 0.006); caixa(L - 0.015, 0.175, 0.022, armario, x, 0.69, Z + 0.28, 0.006);
    for (const y of [0.63, 0.775]) { const p = cil(0.006, 0.006, 0.16, metal, 0, 0, 0, 12); p.rotation.z = Math.PI / 2; p.position.set(x, y, Z + 0.315); } }
  caixa(X1 - X0 + 0.03, 0.04, 0.64, superficie('oak_veneer_01', 3, 0.6), (X0 + X1) / 2, T - 0.04, Z + 0.01, 0.006);
  const azul = tela(1024, 256, (g) => { g.fillStyle = '#b9c2bb'; g.fillRect(0, 0, 1024, 256); for (let i = 0; i < 16; i++) for (let j = 0; j < 4; j++) { const v = 236 + (i * 7 + j * 13) % 12; g.fillStyle = `rgb(${v - 4},${v},${v - 6})`; g.fillRect(i * 64 + 2 + (j % 2) * 32 - 32, j * 64 + 2, 60, 60); g.fillRect(i * 64 + 2 + (j % 2) * 32 + 32, j * 64 + 2, 60, 60); } });
  azul.wrapS = THREE.RepeatWrapping; azul.repeat.set(4.2 / 1.12, 1); azul.needsUpdate = true;
  caixa(X1 - X0, 0.24, 0.012, new THREE.MeshPhysicalMaterial({ map: azul, roughness: 0.25, clearcoat: 0.6 }), (X0 + X1) / 2, T, FUNDO + 0.008, 0.001);
  caixa(0.56, 0.006, 0.38, inox, J.x, T, Z, 0.002); caixa(0.48, 0.004, 0.3, std({ color: '#59626a', metalness: 0.8, roughness: 0.4 }), J.x, T + 0.004, Z, 0.001);
  cil(0.016, 0.02, 0.05, inox, J.x, T, Z - 0.22, 24);
  add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[0, 0, 0], [0, 0.24, 0], [0, 0.31, 0.05], [0, 0.3, 0.13], [0, 0.23, 0.15]].map((p) => new THREE.Vector3(...p))), 50, 0.011, 14), inox, J.x, T, Z - 0.22);
  // micro-ondas com o relógio aceso
  const MX = 0.02; caixa(0.5, 0.29, 0.36, std({ color: '#2a3036', roughness: 0.35, metalness: 0.4 }), MX, T, Z - 0.05, 0.012);
  caixa(0.35, 0.22, 0.008, new THREE.MeshPhysicalMaterial({ color: '#0b0e11', roughness: 0.12, clearcoat: 1 }), MX - 0.06, T + 0.035, Z + 0.133, 0.004);
  const hora = tela(256, 96, (g) => { g.fillStyle = '#05090b'; g.fillRect(0, 0, 256, 96); g.fillStyle = '#7dffb8'; g.font = '700 74px "JetBrains Mono", monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('23:47', 128, 52); });
  add(new THREE.PlaneGeometry(0.1, 0.0375), new THREE.MeshBasicMaterial({ map: hora, color: new THREE.Color(1.7, 1.7, 1.7) }), MX + 0.185, T + 0.22, Z + 0.1385, false);
  for (let i = 0; i < 3; i++) cil(0.012, 0.012, 0.01, inox, MX + 0.185, T + 0.05 + i * 0.045, Z + 0.135, 20).rotation.x = Math.PI / 2;
  // em cima da bancada e prateleira
  let bule; M.tea_set_01.traverse((m) => { if (m.name === 'tea_set_01_teapot_01') bule = m; }); modelo(bule.clone(), -0.42, T, Z, { ry: 0.6 });
  modelo('potted_plant_02', -1.78, T, Z - 0.1, { s: 0.45, ry: 0.5 });
  caixa(0.26, 0.36, 0.022, superficie('oak_veneer_01', 0.4, 0.5), -0.36, T + 0.005, FUNDO + 0.05, 0.02).rotation.x = -0.1;
  caixa(1.0, 0.035, 0.24, superficie('oak_veneer_01', 1.4, 0.3), 0.0, 1.72, FUNDO + 0.12, 0.006);
  const louca = new THREE.MeshPhysicalMaterial({ color: '#f3f0e8', roughness: 0.25, clearcoat: 0.8 });
  for (let i = 0; i < 5; i++) cil(0.095, 0.06, 0.014, louca, -0.3, 1.757 + i * 0.015, FUNDO + 0.12);
  for (let i = 0; i < 3; i++) { const m = cil(0.036, 0.03, 0.085, std({ color: [marca, '#e9b45a', '#d7734f'][i], roughness: 0.3 }), -0.08 + i * 0.12, 1.757, FUNDO + 0.12); m.name = 'caneca'; }
  modelo('ceramic_vase_02', 0.36, 1.757, FUNDO + 0.12, { s: 0.6 });

  // ---- geladeira: origem no chão, frente para +z local
  const G = new THREE.Group(); G.position.set(1.12, 0, -3.05); G.rotation.y = -0.62; cena.add(G); G.updateMatrixWorld(true);
  const la = (o, pai = G) => { pai.add(o); return o; };                      // as peças do kit nascem na cena; passam para o grupo
  const W = 0.84, H = 1.92, D = 0.7, e = 0.05, B = 0.66, frente = D / 2;
  const casco = new THREE.MeshPhysicalMaterial({ color: '#d9e0dc', roughness: 0.32, clearcoat: 0.5 }), dentro = std({ color: '#f4f8fa', roughness: 0.5, emissive: '#fff3da', emissiveIntensity: 0 });
  for (const s of [-1, 1]) la(caixa(e, H, D, casco, s * (W / 2 - e / 2), 0, 0, 0.015));
  la(caixa(W, e, D, casco, 0, H - e, 0, 0.015)); la(caixa(W, H, 0.04, casco, 0, 0, -D / 2 + 0.02, 0.01)); la(caixa(W - 0.02, B, D - 0.02, casco, 0, 0.02, 0, 0.01));
  la(caixa(W - 0.01, B - 0.06, 0.05, casco, 0, 0.05, frente + 0.027, 0.02)); la(caixa(0.4, 0.02, 0.03, metal, 0, B - 0.09, frente + 0.065, 0.008));
  const iw = W - 2 * e, ih = H - B - e; la(caixa(iw, ih, 0.01, dentro, 0, B, -D / 2 + 0.047, 0.002)); for (const s of [-1, 1]) la(caixa(0.008, ih, D - 0.08, dentro, s * (iw / 2 - 0.004), B, 0.02, 0.002));
  la(caixa(iw, 0.008, D - 0.08, dentro, 0, B + 0.001, 0.02, 0.002)); la(caixa(iw, 0.008, D - 0.08, dentro, 0, H - e - 0.01, 0.02, 0.002));
  const vidro = new THREE.MeshPhysicalMaterial({ color: '#dff0f2', roughness: 0.05, transparent: true, opacity: 0.28, depthWrite: false, side: THREE.DoubleSide });
  const P = [B + 0.01, 0.98, 1.27, 1.56];
  for (const y of P.slice(1)) { la(caixa(iw - 0.01, 0.01, 0.5, vidro, 0, y - 0.012, 0, 0.003)).castShadow = false; la(caixa(iw - 0.01, 0.016, 0.012, std({ color: '#ffffff', roughness: 0.3 }), 0, y - 0.015, 0.25, 0.004)).castShadow = false; }
  const por = (n, x, y, z, o) => la(modelo(n, x, y, z, o));
  // bolo em destaque, frutas, sobras, leite, suco, ovos
  const prato = la(cil(0.15, 0.1, 0.014, louca, 0.12, P[2], 0.06)); prato.castShadow = false; por('strawberry_chocolate_cake', 0.12, P[2] + 0.014, 0.06, { s: 0.98, ry: 0.4 });
  const FX = 0.1, FY = P[1]; por('wooden_bowl_02', FX, FY, 0.06, { s: 2.2 });
  for (const [n, dx, dy, dz, r] of [['food_apple_01', -0.05, 0.05, 0.03, 0.3], ['food_apple_01', 0.055, 0.05, 0.03, 1.7], ['food_avocado_01', 0, 0.06, -0.05, 0.9], ['food_apple_01', 0, 0.105, 0.005, 2.4]]) { const o = por(n, FX + dx, FY + dy, 0.06 + dz, { ry: r, s: 0.9 }); if (n.includes('avocado')) o.rotation.z = 1.3; }
  const pote = (x, y, z, w, h, d, cor, tampa) => { la(caixa(w, h * 0.72, d, std({ color: cor, roughness: 0.7 }), x, y + 0.006, z, 0.012)); la(caixa(w + 0.014, h, d + 0.014, vidro, x, y, z, 0.016)).castShadow = false; la(caixa(w + 0.02, 0.018, d + 0.02, std({ color: tampa, roughness: 0.45 }), x, y + h, z, 0.008)); };
  pote(-0.21, P[1], 0.04, 0.2, 0.1, 0.18, '#d98b3a', marca); pote(-0.21, P[1] + 0.12, 0.04, 0.2, 0.08, 0.18, '#7da453', '#70B3F7');
  pote(-0.24, P[0], 0.06, 0.18, 0.12, 0.2, '#b9503c', '#f0c24a'); pote(0.2, P[3], 0.05, 0.22, 0.09, 0.18, '#e6ddc4', '#d7734f');
  const caixinha = (x, y, z, cor, faixa) => { la(caixa(0.085, 0.2, 0.085, std({ color: cor, roughness: 0.6 }), x, y, z, 0.006)); la(caixa(0.087, 0.07, 0.087, std({ color: faixa, roughness: 0.6 }), x, y + 0.05, z, 0.004)); const c = la(cil(0.001, 0.06, 0.05, std({ color: cor, roughness: 0.6 }), x, y + 0.2, z, 4)); c.rotation.y = Math.PI / 4; la(cil(0.014, 0.014, 0.016, std({ color: faixa }), x, y + 0.222, z + 0.028, 20)).rotation.x = 0.7; };
  caixinha(-0.26, P[2], 0.05, '#fbfbf8', '#70B3F7'); caixinha(-0.15, P[2], 0.0, '#fbfbf8', '#f0a646');
  la(caixa(0.26, 0.05, 0.11, std({ color: '#b7a68c', roughness: 0.95 }), -0.17, P[3], 0.07, 0.01)); for (let i = 0; i < 10; i++) { const o = la(add(new THREE.SphereGeometry(0.021, 24, 16), std({ color: i % 3 ? '#f0d9bf' : '#e3bd98', roughness: 0.6 }), -0.27 + (i % 5) * 0.05, P[3] + 0.058, 0.045 + (i > 4 ? 0.05 : 0))); o.scale.y = 1.25; }
  for (let i = 0; i < 6; i++) { const o = la(add(new THREE.SphereGeometry(0.036, 32, 24), new THREE.MeshPhysicalMaterial({ color: i % 4 ? '#8db543' : '#e8c33a', roughness: 0.45, clearcoat: 0.3 }), 0.0 + (i % 3) * 0.085 + (i > 2 ? 0.03 : 0), P[0] + 0.036, 0.03 + (i > 2 ? 0.09 : 0))); o.scale.x = 1.12; }
  // porta com dobradiça à direita e garrafas nas prateleiras
  const porta = new THREE.Group(); porta.position.set(W / 2, B + 0.005, frente + 0.004); G.add(porta); const pp = (o) => la(o, porta), hp = H - B - 0.01;
  pp(caixa(W, hp, 0.055, casco, -W / 2, 0, 0.03, 0.02)); pp(caixa(W - 0.09, hp - 0.07, 0.01, dentro, -W / 2, 0.035, 0, 0.004)); pp(caixa(0.022, 0.5, 0.035, metal, -W + 0.07, 0.2, 0.085, 0.008));
  for (const y of [0.08, 0.5, 0.86]) { pp(caixa(W - 0.16, 0.012, 0.1, dentro, -W / 2, y, -0.05, 0.004)); pp(caixa(W - 0.16, 0.07, 0.008, vidro, -W / 2, y, -0.1, 0.003)).castShadow = false; }
  const garrafa = (x, y, r, h, cor, tampa) => { const m = new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.15, clearcoat: 1 }); pp(add(new THREE.LatheGeometry([[0, 0], [r, 0], [r, h * 0.6], [r * 0.4, h * 0.82], [r * 0.4, h], [0, h]].map((p) => new THREE.Vector2(...p)), 32), m, x, y, -0.05)); pp(cil(r * 0.46, r * 0.46, 0.022, std({ color: tampa }), x, y + h, -0.05, 24)); };
  garrafa(-0.2, 0.092, 0.036, 0.29, '#2f6b46', '#e9e3d6'); garrafa(-0.31, 0.092, 0.036, 0.26, '#f0a13a', '#ffffff'); garrafa(-0.43, 0.092, 0.034, 0.3, '#e8eef0', '#70B3F7'); garrafa(-0.56, 0.092, 0.03, 0.2, '#b8352c', '#ffffff');
  garrafa(-0.22, 0.512, 0.026, 0.16, '#e0b53c', '#c0392b'); garrafa(-0.3, 0.512, 0.03, 0.12, '#7b3b2a', '#e9e3d6'); garrafa(-0.4, 0.512, 0.03, 0.12, '#8aa05a', '#e9e3d6'); garrafa(-0.52, 0.512, 0.026, 0.17, '#d7734f', '#ffffff');

  // luz da geladeira: uma que sai pela porta, com sombra, e uma fraca que acende o que está dentro
  const aberta = new THREE.SpotLight('#ffe9c6', 0, 9, 1.2, 0.5, 1.6); aberta.castShadow = true; aberta.shadow.mapSize.set(1024, 1024); aberta.shadow.camera.near = 0.06; aberta.shadow.camera.far = 9; aberta.shadow.bias = -0.0006; aberta.shadow.normalBias = 0.01;
  const mundo = (x, y, z) => G.localToWorld(new THREE.Vector3(x, y, z));
  aberta.position.copy(mundo(0, H - 0.14, 0.2)); aberta.target.position.copy(mundo(0, 0.75, 1.5)); cena.add(aberta, aberta.target); luzMacia(aberta, 0.07);
  const interna = [1.75, 1.15].map((y) => { const l = new THREE.PointLight('#fff0d8', 0, 0.95, 1.6); l.position.copy(mundo(0, y, 0.2)); cena.add(l); return l; });
  // parede de trás, para os planos que olham para fora da geladeira; de frente ela não aparece
  const tras = superficie('beige_wall_001', 3.5, 1.6); tras.map = null; tras.color = new THREE.Color('#d5dcd6');
  add(new THREE.PlaneGeometry(10, 4.2), tras, 0, 2.1, 3.4, false).rotation.y = Math.PI;
  caixa(0.96, 2.15, 0.04, std({ color: '#eef0ea', roughness: 0.4 }), -2.3, 0, 3.38, 0.006).castShadow = false; caixa(0.82, 2.06, 0.05, std({ color: '#b98a5c', roughness: 0.5 }), -2.3, 0, 3.36, 0.006).castShadow = false;
  // só para a sombra: o luar entra pela janela, não por cima da parede
  add(new THREE.BoxGeometry(16, 6, 0.1), std({ color: '#000000' }), 0, 7.2, FUNDO - 0.1);
  // feixe de luar com a forma da janela
  const alvo = new THREE.Vector3(-0.7, 0.2, -1.4).sub(new THREE.Vector3(-4.2, 5.6, -10.5)).normalize().multiplyScalar(3.6), feixe = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, vertexColors: true });
  for (let i = 0; i < 9; i++) { const x = J.x - J.w / 2 + J.w * (i + 0.5) / 9, g = new THREE.BufferGeometry(), a = new THREE.Vector3(x, J.y, FUNDO), b = new THREE.Vector3(x, J.y + J.h, FUNDO), c = a.clone().add(alvo), d = b.clone().add(alvo);
    g.setAttribute('position', new THREE.Float32BufferAttribute([a, b, c, d].flatMap((p) => p.toArray()), 3)); g.setAttribute('color', new THREE.Float32BufferAttribute([0.011, 0.016, 0.03, 0.011, 0.016, 0.03, 0, 0, 0, 0, 0, 0], 3)); g.setIndex([0, 1, 2, 1, 3, 2]); cena.add(new THREE.Mesh(g, feixe)); }

  const abrir = (x) => { porta.rotation.y = 1.95 * x; const f = Math.min(1, x * 4); aberta.intensity = 15 * f; interna[0].intensity = 0.36 * f; interna[1].intensity = 0.3 * f; dentro.emissiveIntensity = 0.3 * f; };
  abrir(0);
  return {
    lugares: { geladeira: [-0.05, 0.008, -1.95], janela: [-1.25, 0.008, -2.9] }, olhares: { geladeira: [1.12, 1.2, -3.05], geral: [0.2, 1.15, -2.6] },
    camera: { pos: [0.1, 1.45, 2.0], olhar: [0.25, 1.1, -2.6], fov: 42 }, dentro: (...p) => mundo(...p).toArray(), bolo: mundo(0.12, P[2] + 0.06, 0.06).toArray(), frutas: mundo(FX, FY + 0.09, 0.06).toArray(), abrir, animar() {},
  };
}
