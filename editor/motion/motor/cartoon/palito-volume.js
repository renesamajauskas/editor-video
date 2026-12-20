// Palito com volume: o boneco de palito.js com corpo 3D e cara de desenho.
// Cor chapada em 2 tons e contorno de tinta; rosto, barba e roupa são o MESMO desenho 2D, projetado de frente no corpo.
// Existe de verdade no espaço: pode ser visto de lado, de costas e de cima, sentar de frente para outro e pegar objetos.
//
//   const p = palitoVolume(k, { pessoa: 'profissional' });          // k: contexto da camadaRealista. pessoa: nome do ELENCO ou objeto
//   p.sentar({ x, topo, z, giro });                          // topo: altura do assento; z: onde fica o quadril; giro em rad (0 = olha para +z)
//   p.emPe({ x, z, giro, piso });   p.andar({ de: [x, z], ate: [x, z], ini, fim, piso }, t)  // o pé não escorrega
//   p.segurar(objeto, { mao: 0, desloca: [x, y, z] })        // o objeto acompanha a mão (0 = direita dele, 1 = esquerda)
//   p.pose({ t, expr, boca, piscar, olhar, gira, tronco, mao: [dir, esq], cotovelo })   // chamar a cada quadro, DEPOIS da câmera
//     mao: pontos no mundo, ou null para o braço solto. Prontos: digitar, usarMouse, conversar, p.local(x, y, z)
//     gira: cabeça [desce, vira, inclina] em rad; tronco: inclina o corpo para a frente
//     troca: vem de estadoNoTempo; dá a piscada e o impulso da cabeça na mudança de expressão
// Regras do palito continuam: braço e perna só em traço, mão de bolinha, sem orelha; sentado não tem coxa nem pé.

import { ELENCO, TINTA, rosto, roupaFrente, barbaNoRosto } from './palito.js';
const _marca = () => getComputedStyle(document.documentElement).getPropertyValue('--destaque').trim() || '#2f8f6a';   // cor da marca, do estilo da cena

export function palitoVolume({ THREE, cena, camera }, { pessoa, altura = 1.6, brilho = 0.86, sol = [-0.55, 0.55, 0.62] }) {
  const P = typeof pessoa === 'string' ? ELENCO[pessoa] : pessoa, e = altura / 1000, R = 122 * e, w2 = P.forte ? 240 : 186, w = w2 * e;
  const wo = P.forte ? 1.1 : 1, wq = P.forte ? 0.86 : 1, grossura = (P.forte ? 7 : 5) * e, PERNA = 172 * e;
  const V = (a) => new THREE.Vector3(...a), uL = { value: V(sol).normalize() }, uB = { value: brilho }, uT = { value: new THREE.Color(TINTA) };
  const tinta = new THREE.MeshBasicMaterial({ color: TINTA });
  const vert = 'varying vec3 n, p; varying vec2 u; void main(){ u = uv; p = position; n = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';
  // 2 tons. corte: trecho GLSL que calcula d (negativo some, perto de zero vira linha). mapa: desenho com transparência
  const chapado = (cor, { corte = '', mapa = null } = {}) => new THREE.ShaderMaterial({ side: corte ? THREE.DoubleSide : THREE.FrontSide, transparent: !!mapa, depthWrite: !mapa,
    uniforms: { cor: { value: new THREE.Color(cor) }, tin: uT, L: uL, b: uB, mapa: { value: mapa } }, vertexShader: vert,
    fragmentShader: `uniform vec3 cor, tin, L; uniform float b; uniform sampler2D mapa; varying vec3 n, p; varying vec2 u; void main(){
      vec4 f = ${mapa ? 'texture2D(mapa, u)' : 'vec4(cor, 1.0)'}; vec3 c = f.rgb * mix(0.66, 1.0, smoothstep(-0.14, -0.10, dot(normalize(n), L)));
      ${corte ? `vec3 q = p / ${R.toFixed(5)}; float d; ${corte} if (d < 0.0) discard; if (d < 0.065) c = tin;` : ''} gl_FragColor = vec4(c * b, f.a); }` });
  const contorno = (x) => new THREE.ShaderMaterial({ side: THREE.BackSide, uniforms: { tin: uT },
    vertexShader: `void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position + normalize(normal) * ${x.toFixed(5)}, 1.0); }`, fragmentShader: 'uniform vec3 tin; void main(){ gl_FragColor = vec4(tin, 1.0); }' });
  const peca = (pai, geo, cor, { corte, linha = 6.5 } = {}) => { const m = new THREE.Mesh(geo, chapado(cor, { corte })); m.castShadow = true; pai.add(m); if (linha) m.add(new THREE.Mesh(geo, contorno(linha * e))); return m; };
  const perfil = (pts, folga = 0) => new THREE.SplineCurve(pts.map(([x, y]) => new THREE.Vector2(x * w, y * e))).getPoints(48).map((v) => v.set(Math.max(0, v.x) + folga, v.y));
  const torno = (pts, folga = 0, frente = false) => { const g = new THREE.LatheGeometry(perfil(pts, folga), 64, frente ? -Math.PI / 2 : 0, frente ? Math.PI : Math.PI * 2); g.scale(1, 1, 0.8); g.computeVertexNormals(); return g; };
  const bola = (x, y, z) => { const g = new THREE.SphereGeometry(1, 64, 48); g.scale(x, y, z); return g; };
  const desenho = (lw, lh) => { const c = document.createElement('canvas'); c.width = lw; c.height = lh; const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return [c.getContext('2d'), t]; };

  const grupo = new THREE.Group(), corpo = new THREE.Group(), cabeca = new THREE.Group(); cena.add(grupo); grupo.add(corpo); corpo.add(cabeca);
  // tronco: y = 0 na barra da bermuda (628 do desenho)
  const PB = [[0, -2], [0.3 * wq, -2], [0.45 * wq, 8], [0.49 * wq, 30], [0.46 * wq, 66], [0, 70]], PC = [[0, 44], [0.3 * wq, 45], [0.49 * wq, 54], [0.55 * wq, 100], [0.54 * wo, 165], [0.45 * wo, 222], [0.3 * wo, 252], [0, 262]];
  peca(corpo, torno(PB), P.bermuda); peca(corpo, torno(PC), P.camiseta);
  // roupa da frente: o desenho 2D inteiro (gola, lapelas, avental), na mesma escala do cartão de 600 x 1000
  { const [g, tex] = desenho(1200, 1000); g.scale(2, 2); g.translate(0, -300); roupaFrente(g, { ...P, roupa: P.roupa }, { cx: 300, ombro: 370, quadril: 575, cintura: 628, w: w2, wo, wq });
    const saia = P.avental ? [[0.44, -36], [0.47, -10], [0.5, 20]] : [[0.3 * wq, -2], [0.45 * wq, 8]];
    const geo = torno([...saia, [0.5 * wq, 54], [0.55 * wq, 100], [0.54 * wo, 165], [0.45 * wo, 222], [0.3 * wo, 252], [0.1, 261]], 3.5 * e, true), p = geo.attributes.position, uv = geo.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) / e + 300) / 600, 1 - (628 - p.getY(i) / e - 300) / 500);
    const m = new THREE.Mesh(geo, chapado('#ffffff', { mapa: tex })); m.renderOrder = 1; corpo.add(m); }
  if (P.roupa === 'kimono') peca(corpo, torno([[0.47 * wq, 52], [0.555 * wq, 54], [0.565 * wq, 82], [0.47 * wq, 85]]), '#1c1f22', { linha: 4 });     // faixa dá a volta
  cabeca.position.y = 255 * e;                                                                             // gira pelo pescoço
  const alto = new THREE.Group(); alto.position.y = 103 * e; cabeca.add(alto);
  peca(alto, bola(R, R, R * 0.97), P.pele);
  const FRANJA = 'float ax = abs(q.x); float borda = 0.50 - 0.42 * smoothstep(0.55, 1.0, ax) - 0.07 * abs(sin(q.x * 5.4 + 0.5)); d = max(q.y - borda, -0.02 - q.z);';
  if (P.penteado !== 'careca') peca(alto, bola(R * 1.05, R * 1.06, R * 1.04), P.cabelo, { corte: FRANJA + (P.penteado === 'longo' ? '' : ' d = min(d, q.y + 0.48);'), linha: 0 });
  if (P.penteado === 'longo') peca(alto, bola(R * 1.13, R * 1.42, R * 0.62), P.cabelo).position.set(0, -R * 0.42, -R * 0.5);
  if (P.penteado === 'coque') peca(alto, bola(R * 0.4, R * 0.38, R * 0.4), P.cabelo).position.set(0, R * 1.16, -R * 0.28);
  if (P.bone) { // um tom acima da tinta, com gomos e botão: de cima continua lendo como boné
    const cor = new THREE.Color(P.bone); const luma = cor.r + cor.g + cor.b; if (luma < 0.2) cor.lerp(new THREE.Color('#8fa0b2'), 0.2); const c = `#${cor.getHexString()}`;
    peca(alto, bola(R * 1.1, R * 1.14, R * 1.1), c, { corte: 'd = q.y - 0.26 + 0.08 * q.z; float gomo = abs(sin(atan(q.x, q.z) * 3.0)) * length(q.xz); d = min(d, 0.035 + gomo * 0.6);', linha: 0 });
    peca(alto, bola(R * 0.1, R * 0.06, R * 0.1), c, { linha: 3 }).position.y = R * 1.15;
    const aba = peca(alto, bola(R * 0.8, R * 0.05, R * 0.75), c); aba.position.set(0, R * 0.27, R * 0.95); aba.rotation.x = 0.1;
    const selo = new THREE.Mesh(bola(R * 0.17, R * 0.11, R * 0.04), new THREE.MeshBasicMaterial({ color: new THREE.Color(_marca()).multiplyScalar(brilho) })); selo.position.set(0, R * 0.74, R * 0.86); selo.rotation.x = -0.7; alto.add(selo); // detalhe na cor da marca, como no 2D
  }
  // rosto: desliza um pouco na direção da câmera, para olho e boca não sumirem de perfil
  const face = new THREE.Group(); alto.add(face);
  const [g, tex] = desenho(1024, 1024), fg = new THREE.SphereGeometry(1, 64, 48, 0, Math.PI); fg.scale(R * 1.006, R * 1.006, R * 0.98);
  { const p = fg.attributes.position, uv = fg.attributes.uv; for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / R * 0.4 + 0.5, p.getY(i) / R * 0.4 + 0.5); }
  const pele = new THREE.Mesh(fg, new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, color: new THREE.Color(brilho, brilho, brilho) })); face.add(pele);
  if (P.oculos) for (const s of [-1, 1]) {
    const a = new THREE.Mesh(new THREE.TorusGeometry(R * 0.21, R * 0.026, 12, 48), tinta); a.position.set(s * R * 0.33, -R * 0.06, R * 0.96); a.rotation.y = s * 0.3; face.add(a);
    face.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[0.53, -0.04, 0.88], [0.86, 0, 0.62], [1.04, 0.02, 0.18]].map(([x, y, z]) => V([s * x * R, y * R, z * R]))), 20, R * 0.024, 8), tinta));
    if (s > 0) { const q = new THREE.Mesh(new THREE.CylinderGeometry(R * 0.024, R * 0.024, R * 0.24, 8), tinta); q.rotation.z = Math.PI / 2; q.position.set(0, -R * 0.04, R * 1.02); face.add(q); }
  }
  // braços e pernas: só o palito, curvo
  const solto = (geo, mat = tinta) => { const m = new THREE.Mesh(geo, mat); m.castShadow = true; cena.add(m); return m; };
  const fios = [0, 1, 2, 3].map(() => solto(new THREE.BufferGeometry())), maos = [0, 1].map(() => solto(new THREE.SphereGeometry(grossura + 8.5 * e, 32, 24)));
  const pes = [0, 1].map(() => { const o = new THREE.Group(); const p = new THREE.Mesh(bola(14 * e, 11 * e, 25 * e), tinta); p.castShadow = true; o.add(p);
    if (P.tenis) { const s = new THREE.Mesh(bola(9 * e, 4 * e, 14 * e), new THREE.MeshBasicMaterial({ color: new THREE.Color(P.tenis).multiplyScalar(brilho) })); s.position.set(0, 9 * e, 5 * e); o.add(s); } cena.add(o); return o; });
  const fio = (m, pts, r = 5 * e) => { m.geometry.dispose(); m.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, 'centripetal'), 40, r, 12); };
  for (const raiz of [grupo, ...fios, ...maos, ...pes]) raiz.traverse((o) => { o.userData.boneco = true; });   // recorte do modo luz real
  let modo = 'em_pe', passo = null; const presos = [], olho = new THREE.Vector3(), QUADRIL = 347 * e, LARGO = 0.2 * w;
  const naoFica = (x) => Math.max(0, x);

  const p = {
    grupo, corpo, cabeca, maos, e, pessoa: P, soltas: [...fios, ...maos, ...pes], fios,   // soltas: peças fora do grupo
    local: (x, y, z) => { grupo.updateMatrixWorld(true); return grupo.localToWorld(V([x, y, z])).toArray(); },   // x: esquerda dele, y: do quadril, z: frente
    sentar({ x, topo, z, giro = 0 }) { modo = 'sentado'; grupo.position.set(x, topo + 0.012, z); grupo.rotation.y = giro; return p; },
    emPe({ x, z, giro = 0, piso = 0 }) { modo = 'em_pe'; passo = null; grupo.position.set(x, piso + QUADRIL, z); grupo.rotation.y = giro; return p; },
    andar({ de, ate, ini, fim, piso = 0, pisada = 0.36 }, t) {
      const x = Math.max(0, Math.min(1, (t - ini) / (fim - ini))), dx = ate[0] - de[0], dz = ate[1] - de[1], L = Math.hypot(dx, dz), n = Math.max(1, Math.round(L / pisada)), D = L / n;
      const s = L * x; modo = 'em_pe'; passo = x > 0 && x < 1 ? { f: s / (2 * D), D } : null;
      grupo.position.set(de[0] + dx * x, piso + QUADRIL - (passo ? 0.012 * Math.abs(Math.cos(s / D * Math.PI)) : 0), de[1] + dz * x); grupo.rotation.y = Math.atan2(dx, dz); return p;
    },
    segurar(objeto, { mao = 0, desloca = [0, 0.03, 0] } = {}) { presos.push({ objeto, mao, d: V(desloca) }); return p; },
    largar(objeto) { const i = presos.findIndex((q) => q.objeto === objeto); if (i >= 0) presos.splice(i, 1); },
    visivel(x) { for (const o of [grupo, ...fios, ...maos, ...pes]) o.visible = x; },
    pose({ expr = 'neutro', boca = null, piscar = false, olhar = 0, t = 0, mao = [null, null], cotovelo = 0.1, gira = [0, 0, 0], tronco = 0, troca = 99 } = {}) {
      const imp = troca < 0.35 ? Math.sin(Math.min(1, troca / 0.35) * Math.PI) * (1 - troca / 0.35) : 0; if (troca < 0.07) piscar = true;
      corpo.rotation.x = tronco + 0.008 * Math.sin(t * 2.2); corpo.scale.y = 1 + 0.006 * Math.sin(t * 2.2);
      cabeca.position.y = (255 + 14 * imp) * e; cabeca.rotation.set(gira[0], gira[1], gira[2] + 0.012 * Math.sin(t * 1.1) + 0.04 * imp);
      g.clearRect(0, 0, 1024, 1024); if (P.barba) barbaNoRosto(g, P, 512, 512, 409.6);
      if (P.penteado === 'careca') { g.fillStyle = 'rgba(255,255,255,0.22)'; g.beginPath(); g.ellipse(512 - 156, 512 - 254, 74, 37, -0.6, 0, Math.PI * 2); g.fill(); }
      rosto(g, P, 512, 512, 409.6, expr, piscar, olhar, t, boca); tex.needsUpdate = true;
      face.rotation.set(0, 0, 0); grupo.updateMatrixWorld(true);
      alto.worldToLocal(olho.copy(camera.position)); const yaw = Math.atan2(olho.x, olho.z), alt = Math.atan2(olho.y, Math.hypot(olho.x, olho.z)), vale = Math.cos(alt);
      face.rotation.set(-0.14 * Math.sin(alt) * naoFica(Math.cos(yaw)), 0.42 * Math.sin(yaw) * vale, 0); face.updateMatrixWorld(true);
      for (const i of [0, 1]) {
        const s = i ? 1 : -1, omb = corpo.localToWorld(V([s * w * 0.49 * wo, 222 * e, 0])), balanco = passo ? 0.13 * Math.sin(passo.f * Math.PI * 2 + (i ? 0 : Math.PI)) : 0;
        const m = mao[i] ? V(mao[i]) : corpo.localToWorld(V([s * (w * 0.66 + 0.012), 56 * e, 0.03 + balanco]));
        const c = omb.clone().lerp(m, 0.5).add(corpo.localToWorld(V([s * cotovelo * (mao[i] ? 1 : 0.35), -cotovelo * (mao[i] ? 0.9 : 0), mao[i] ? 0 : -0.02])).sub(corpo.localToWorld(V([0, 0, 0]))));
        fio(fios[i], [omb, c, m], grossura); maos[i].position.copy(m);
        const q = (z, y) => grupo.localToWorld(V([s * LARGO, y, z])); pes[i].visible = modo === 'em_pe' && grupo.visible;
        if (modo === 'sentado') fio(fios[2 + i], [q(0, 6 * e), q(PERNA * 0.55, 6 * e), q(PERNA * 0.93, 4 * e), q(PERNA, -14 * e), q(PERNA, -PERNA * 0.5), q(PERNA, -PERNA)]);
        else { // passo: metade do ciclo no chão (o pé recua na mesma velocidade em que o corpo avança), metade no ar
          let z = 0, y = 0, giro = 0; if (passo) { const f = (passo.f + i * 0.5) % 1; if (f < 0.5) z = passo.D * (0.5 - 2 * f); else { const a = (f - 0.5) * 2, b = a * a * (3 - 2 * a); z = passo.D * (b - 0.5); y = 0.055 * Math.sin(a * Math.PI); giro = 0.5 * Math.sin(a * Math.PI * 2); } }
          const chao = -grupo.position.y + (grupo.userData.piso ?? grupo.position.y - QUADRIL), py = chao + 10 * e + y + (passo ? 0.012 * Math.abs(Math.cos(passo.f * 2 * Math.PI)) : 0), pe = q(z, py + 4 * e);
          fio(fios[2 + i], [q(0, 4 * e), q(z * 0.5 + 0.012 + y * 1.3, py * 0.5), pe]);
          pes[i].position.copy(grupo.localToWorld(V([s * (LARGO + 8 * e), py, z + 12 * e]))); pes[i].rotation.set(giro, grupo.rotation.y + s * 0.18, 0, 'YXZ');
        }
      }
      for (const o of presos) { const r = grupo.rotation.y; o.objeto.position.copy(maos[o.mao].position).add(olho.copy(o.d).applyAxisAngle(new THREE.Vector3(0, 1, 0), r)); }
    },
  };
  return p;
}

// Mãos prontas: devolvem [direita, esquerda] para pose({ mao }). Alvo é a peça de objetos-mesa.js; dir: 1 se ele olha para +z, -1 para -z.
export const digitar = (nb, t, dir = 1) => [0, 1].map((i) => { const s = (i ? 1 : -1) * dir;
  return [nb.x + s * 0.072 + 0.026 * Math.sin(t * 3.1 + i * 2), nb.y + 0.045 + Math.max(0, Math.sin(t * 17 + i * 2.4)) * 0.026, nb.z + dir * (0.03 + 0.008 * Math.sin(t * 5.3 + i))]; });
export const usarMouse = (mouse, dir = 1) => [mouse.position.x, mouse.position.y + 0.049, mouse.position.z - dir * 0.014];
// gesto de quem explica: a mão sobe e desce em frente ao corpo. lado: 1 esquerda dele, -1 direita
export const conversar = (p, t, lado = 1) => p.local(lado * (0.2 + 0.03 * Math.sin(t * 2.3)), 0.27 + 0.05 * Math.sin(t * 4.1) + 0.02 * Math.sin(t * 7.3), 0.2 + 0.03 * Math.sin(t * 3.1));
