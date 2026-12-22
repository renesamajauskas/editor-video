// Camada 3D "cartoon de cinema" (personagem 2D em mundo 3D): luz em 2 tons, céu em degradê, neblina,
// contorno de tinta, desfoque de lente com foco, bloom só em luz forte e correção de cor no fim.
// Peças visuais adaptadas de github.com/mromidev/claude-animated-shorts (MIT, ver ./ink.js e
// referencias/cartoon-3d/LEIA-ANTES.md). A ligação com o motor (seek(t), sem estado entre quadros) é nossa.
//
// importmap da cena (além de "three" e "three/addons/"):
//   "postprocessing": "/Operacao/marketing/ferramentas/editor-video/editor/node_modules/postprocessing/build/index.js"
//
//   import { camadaCartoon } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/cartoon/camada.js';
//   camadaCartoon({ luz: 'day', montar: (k) => (t) => ({ foco: 6, cInf: 12 }) })
//   k = { THREE, cena, camera, sol, mundo, cartao, ceu } (ver abaixo). atualizar(t) posiciona tudo e devolve
//   solAz: ângulo do sol a partir da frente da câmera (0 = contraluz, 180 = atrás da câmera); padrão da predefinição.
//   o foco (distância em m ao ponto em foco) e cInf (tamanho do desfoque no infinito, px a 1080; 0 = nítido).

import * as THREE from 'three';
import { EffectComposer, RenderPass, EffectPass, BloomEffect, ToneMappingEffect, ToneMappingMode, BlendFunction } from 'postprocessing';
import { InkPass, NOINK, noInkFallback } from './ink.js';
import { LensBlur } from './lensblur.js';
import { GradeEffect, gradeFor } from './grade.js';
import { TONE, CHAR, twoTone, untone } from './shade.js';
import { cardShade } from './cardshade.js';
import { LIGHTS, LOOK } from './lights.js';

export { THREE, NOINK };

const pendentes = window.PRONTO ? [window.PRONTO] : [];
window.PRONTO = pendentes.length ? Promise.all(pendentes) : Promise.resolve();

// material do mundo (2 tons). cor: '#hex' ou textura (CanvasTexture de paint.js).
export function mundo(cor, { lift = 1 } = {}) {
  const m = typeof cor === 'string' ? new THREE.MeshLambertMaterial({ color: cor }) : new THREE.MeshLambertMaterial({ map: cor });
  return twoTone(m, lift);
}

// céu: esfera grande com degradê por elevação (cores-alvo de LOOK, já com o tone map invertido). Fica em NOINK.
export function ceu(luz = 'day') {
  const s = LOOK[luz].sky;
  const cores = s.c.map((c) => untone(c));
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { c: { value: cores }, e: { value: s.e.map((x) => Math.sin(x * Math.PI / 180)) } },
    vertexShader: 'varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position.z = gl_Position.w; }',
    fragmentShader: `uniform vec3 c[5]; uniform float e[5]; varying vec3 vP;
      void main(){ float y = max(vP.y, 0.0); vec3 k = c[0];
        for (int i = 1; i < 5; i++) k = mix(k, c[i], smoothstep(e[i-1], e[i], y));
        gl_FragColor = vec4(k, 1.0); }`,
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(900, 32, 16), mat);
  m.layers.set(NOINK); m.frustumCulled = false; m.renderOrder = -10;
  return m;
}

// cartão de personagem: plano voltado para a câmera (só gira em y), desenhado num canvas 600x1000
// (pés em y = 975). desenhar(g, t) pinta o quadro do instante t; a textura só é refeita quando chave(t) muda.
export function cartao({ altura = 2.0, desenhar, chave = null }) {
  const chaveEfetiva = chave ?? ((t) => Math.round(t * (window.DADOS?.fps ?? 30)));
  const cv = document.createElement('canvas'); cv.width = 1200; cv.height = 2000;
  const g = cv.getContext('2d');
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  const mat = cardShade(new THREE.MeshLambertMaterial({ map: tex, alphaTest: 0.5, side: THREE.DoubleSide }));
  const dmat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: tex, alphaTest: 0.5, side: THREE.DoubleSide });
  const lado = altura * 0.6;
  const geo = new THREE.PlaneGeometry(lado, altura); geo.translate(0, altura / 2 - altura * 0.025, 0); // pés (y=975/1000) no chão
  const mesh = new THREE.Mesh(geo, mat);
  mesh.customDepthMaterial = dmat; mesh.castShadow = true; mesh.receiveShadow = true;
  mesh.layers.set(NOINK);
  let ultima = null;
  mesh.userData.pintar = (t, camera) => {
    const k = chaveEfetiva(t);
    if (k !== ultima) { ultima = k; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, 1200, 2000); g.setTransform(2, 0, 0, 2, 0, 0); desenhar(g, t); tex.needsUpdate = true; }
    const p = mesh.getWorldPosition(new THREE.Vector3());
    mesh.rotation.y = Math.atan2(camera.position.x - p.x, camera.position.z - p.z);
  };
  return mesh;
}

// luz do sol pela predefinição (az: graus a partir da frente da câmera inicial, 0 = contraluz; el: elevação)
function aplicarLuz(luz, sol, frente, solAz) {
  const L = LIGHTS[luz];
  TONE.uLitCol.value.set(...L.lit); TONE.uShadeCol.value.set(...L.shade); TONE.uShadeLift.value.set(...L.lift);
  TONE.uLambert.value = L.lambert; TONE.uSideK.value = L.sideK; TONE.uTerm.value = L.term;
  TONE.uSat.value = LOOK[luz].sat; TONE.uBounce.value.set(...LOOK[luz].bounce);
  CHAR.uCharTint.value.set(...L.charTint); CHAR.uCharShade.value = L.charShade; CHAR.uGrad.value = L.charGrad;
  CHAR.uBodyGrad.value = L.bodyGrad; CHAR.uSideTint.value.set(...L.sideTint);
  const base = Math.atan2(frente.x, frente.z), az = base + (solAz ?? L.az) * Math.PI / 180, el = L.el * Math.PI / 180; // Adaptação: az 0 = sol à frente da câmera (contraluz)
  sol.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(60);
  sol.color.set(L.sunCol); sol.intensity = L.sunI;
  sol.shadow.bias = L.bias; sol.shadow.normalBias = L.normalBias;
}

export function camadaCartoon({ ini = 0, fim = 1e9, luz = 'day', fov = 40, montar, sombra = 24, solAz = null }) {
  const { w: W, h: H } = window.TELA ?? { w: 1080, h: 1920 };
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  canvas.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px`;
  document.getElementById('tela').appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, stencil: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping;

  const cena = new THREE.Scene();
  const L = LIGHTS[luz];
  cena.fog = new THREE.Fog(untone(L.fog), L.fogNear, L.fogFar);
  const camera = new THREE.PerspectiveCamera(fov, W / H, 0.2, 1500);
  const sol = new THREE.DirectionalLight('#ffffff', 3);
  sol.castShadow = true; sol.shadow.mapSize.set(4096, 4096);
  Object.assign(sol.shadow.camera, { left: -sombra, right: sombra, top: sombra, bottom: -sombra, near: 1, far: 200 });
  cena.add(sol, sol.target);
  cena.add(new THREE.HemisphereLight(L.sky, L.ground, L.hemiI));
  cena.add(ceu(luz));

  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: 4 });
  const tinta = new InkPass(cena, camera);
  const lente = new LensBlur({ maxCoC: 24, nearScale: 1.2 });
  const bloom = new BloomEffect({ blendFunction: BlendFunction.ADD, intensity: 0.5, luminanceThreshold: 1.0, luminanceSmoothing: 0.2, mipmapBlur: true, levels: 6, radius: 0.6 });
  const cor = new GradeEffect({ ky: [0, 0.1, 0.28, 0.6, 0.835, 0.945, 1], sat: [1, 1, 1], tintS: [0, 0], tintM: [0, 0], tintH: [0, 0], vig: [0, 0.5] });
  gradeFor(cor, luz);
  composer.addPass(new RenderPass(cena, camera));
  composer.addPass(tinta);
  composer.addPass(new EffectPass(camera, lente.pre));
  composer.addPass(new EffectPass(camera, lente.main));
  composer.addPass(new EffectPass(camera, bloom));
  composer.addPass(new EffectPass(camera, new ToneMappingEffect({ mode: ToneMappingMode.NEUTRAL }), cor));
  composer.setSize(W, H, false);

  const k = { THREE, cena, camera, sol, mundo, cartao, ceu, renderer, tinta };
  const atualizar = montar(k);
  const fwd = new THREE.Vector3();
  // Fixa a direção do sol no instante inicial da cena (ini): garante iluminação idêntica entre processos paralelos.
  atualizar(ini);
  camera.updateMatrixWorld();
  camera.getWorldDirection(fwd);
  const frente = fwd.clone();
  aplicarLuz(luz, sol, frente, solAz);
  return {
    seek(t) {
      const vis = t >= ini - 0.05 && t < fim;
      canvas.style.display = vis ? 'block' : 'none';
      if (!vis) return;
      const r = atualizar(t) ?? {};
      camera.updateMatrixWorld();
      camera.getWorldDirection(fwd);
      // sombra centrada na ação: o alvo do sol acompanha o ponto em foco
      const alvo = r.alvo ?? camera.position.clone().addScaledVector(fwd, r.foco ?? 8);
      const off = sol.position.clone().sub(sol.target.position);
      sol.target.position.copy(alvo); sol.position.copy(alvo).add(off); sol.target.updateMatrixWorld();
      cena.traverse((o) => o.userData.pintar?.(t, camera));
      noInkFallback(cena);
      lente.focus = Math.max(0.3, r.foco ?? 8);
      lente.cInf = r.cInf ?? 0;
      composer.render();
    },
  };
}

// câmera: passa pelas chaves {t, pos:[x,y,z], olhar:[x,y,z], fov?, giro?} SEM parar nelas.
// Adaptação: antes cada trecho tinha smootherstep próprio e a câmera freava a zero em cada chave (anda-para-anda).
// Agora o caminho é um Catmull-Rom contínuo: o tempo só acelera no começo e freia no fim do plano inteiro
// (opcoes.entrada / opcoes.saida, em s), e a velocidade entre chaves passa de um trecho ao outro sem tranco.
// Por chave: ritmo (velocidade do trecho que começa nela, relativa; padrão 1) e respiro (s): a câmera desacelera
// perto da chave (fundo: quanto cai, padrão 0.45 = vai a 55%; nunca a zero), uma pausa proposital. Os tempos das chaves ficam aproximados.
// opcoes.mao (0 a 1, padrão 0.6): câmera na mão, deriva lenta e orgânica (soma de senos, sem tremor).
export const smootherstep = (x) => { x = Math.min(1, Math.max(0, x)); return x * x * x * (x * (x * 6 - 15) + 10); };
export function cameraPorChaves(chaves, { entrada = 0.8, saida = 1.2, mao = 0.6 } = {}) {
  const cr = (p0, p1, p2, p3, u) => p1.map((_, i) => 0.5 * ((2 * p1[i]) + (-p0[i] + p2[i]) * u + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * u * u + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * u * u * u));
  const t0 = chaves[0].t, t1 = chaves[chaves.length - 1].t, D = t1 - t0 || 1;
  // tempo "efetivo": velocidade sobe em `entrada` s e cai em `saida` s, constante no meio (integral do trapézio suave)
  const ritmo = (x) => { let v = chaves[0].ritmo ?? 1; for (let k = 1; k < chaves.length - 1; k++) v += ((chaves[k].ritmo ?? 1) - v) * smootherstep((x + t0 - chaves[k].t + 1.0) / 2.0); return v; };
  const respiro = (x) => chaves.reduce((f, k) => k.respiro ? f * (1 - (k.fundo ?? 0.45) * Math.exp(-(((x + t0 - k.t) / (k.respiro / 2)) ** 2))) : f, 1);
  const vel = (x) => Math.min(1, smootherstep(x / Math.max(1e-3, entrada)), smootherstep((D - x) / Math.max(1e-3, saida)) * 0.75 + 0.25) * ritmo(x) * respiro(x);
  const N = 400, acum = [0]; for (let k = 1; k <= N; k++) acum[k] = acum[k - 1] + vel((k - 0.5) * D / N);
  const efetivo = (t) => { const x = Math.min(N, Math.max(0, (t - t0) / D * N)), k = Math.floor(x); const v = acum[k] + (k < N ? (acum[k + 1] - acum[k]) * (x - k) : 0); return t0 + v / acum[N] * D; };
  // tabela de comprimento de arco do caminho inteiro (AM amostras por trecho)
  const AM = 60, arco = [0]; { let prev = null;
    for (let k = 0; k < chaves.length - 1; k++) for (let q = (k ? 1 : 0); q <= AM; q++) {
      const A = chaves[k - 1] ?? chaves[k], B = chaves[k + 2] ?? chaves[k + 1], p = cr(A.pos, chaves[k].pos, chaves[k + 1].pos, B.pos, q / AM);
      if (prev) arco.push(arco[arco.length - 1] + Math.hypot(p[0] - prev[0], p[1] - prev[1], p[2] - prev[2])); prev = p; } }
  const L = arco[arco.length - 1] || 1;
  const onda = (t, f, fase) => Math.sin(t * f + fase) * 0.6 + Math.sin(t * f * 2.3 + fase * 1.7) * 0.3 + Math.sin(t * f * 4.1 + fase * 0.6) * 0.1;
  let fovPadrao = null;
  return (camera, tReal) => {
    if (fovPadrao === null) fovPadrao = camera.fov;
    const t = efetivo(Math.min(t1, Math.max(t0, tReal))) + Math.max(0, tReal - t1) * 0.05; // depois da última chave ainda desliza devagar
    // Adaptação: anda pela DISTÂNCIA do caminho (não pelo tempo de cada chave): a velocidade vem só de vel() (entrada,
    // saída, ritmo, respiro). Chaves com distâncias desiguais não criam mais acelera-freia escondido.
    const sAlvo = (t - t0) / D * L; let j = 1; while (j < arco.length - 1 && arco[j] < sAlvo) j++;
    const g = (j - 1 + (arco[j] > arco[j - 1] ? (sAlvo - arco[j - 1]) / (arco[j] - arco[j - 1]) : 0)) / AM;   // posição global 0..n-1
    const i = Math.min(chaves.length - 2, Math.max(0, Math.floor(g)));
    const a = chaves[i], b = chaves[i + 1] ?? a, A = chaves[i - 1] ?? a, B = chaves[i + 2] ?? b;
    const u = b === a ? 0 : Math.min(1, Math.max(0, g - i));
    const pos = cr(A.pos, a.pos, b.pos, B.pos, u), olhar = cr(A.olhar, a.olhar, b.olhar, B.olhar, u);
    const m = mao * 0.02;
    pos[0] += onda(tReal, 0.9, 0.3) * m; pos[1] += onda(tReal, 0.7, 2.1) * m * 0.7; pos[2] += onda(tReal, 0.5, 4.2) * m * 0.6;
    olhar[0] += onda(tReal, 0.6, 1.3) * m * 0.8; olhar[1] += onda(tReal, 0.8, 5.0) * m * 0.6;
    camera.position.set(...pos); camera.lookAt(...olhar);
    camera.rotateZ((cr([A.giro ?? 0], [a.giro ?? 0], [b.giro ?? 0], [B.giro ?? 0], u)[0] + onda(tReal, 0.55, 3.3) * mao * 0.35) * Math.PI / 180);
    const F = (k) => k.fov ?? fovPadrao; camera.fov = cr([F(A)], [F(a)], [F(b)], [F(B)], u)[0];
    camera.updateProjectionMatrix();
    return { olhar: new THREE.Vector3(...olhar) };
  };
}
