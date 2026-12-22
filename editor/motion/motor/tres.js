// Camada 3D (Three.js) para as cenas: módulo ES, carregado pela cena com um importmap para "three".
// A camada é um modelo como os de modelos.js ({seek(t), ...}) e entra em montar({modelos: [...]}).
// Como o resto do motor, tudo é função pura do tempo: nada de relógio, física ou AnimationMixer
// rodando sozinho (use mixer.setTime(t) se precisar de animação de um modelo .glb).
//
//   import { THREE, camada3d, carregarGLB } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/tres.js';
//
// importmap na cena (antes do <script type="module">):
//   <script type="importmap">{"imports": {"three": "/Operacao/marketing/ferramentas/editor-video/editor/node_modules/three/build/three.module.js",
//     "three/addons/": "/Operacao/marketing/ferramentas/editor-video/editor/node_modules/three/examples/jsm/"}}</script>
//   camada3d({ ini, fim, montar: ({ THREE, cena, camera }) => (t) => { ...posiciona tudo para o instante t... } })
//
// Modelos .glb ficam em videos/<nome>/motion/modelos/ (licença conferida antes de baixar).
// carregarGLB(url) devolve uma promessa; o render espera window.PRONTO antes do primeiro quadro.

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export { THREE };

const pendentes = window.PRONTO ? [window.PRONTO] : [];
window.PRONTO = pendentes.length ? Promise.all(pendentes) : Promise.resolve();
const esperar = (p) => { pendentes.push(p); window.PRONTO = Promise.all(pendentes); return p; };

export function carregarGLB(url) {
  return esperar(new Promise((ok, erro) => new GLTFLoader().load(url, ok, undefined, erro)));
}

// fundo: cor (string) ou null (transparente, por cima do vídeo/papel). entrada/saida: segundos de fade.
// tom: 'neutral' (fiel à cor), 'aces' (fílmico) ou false/'nenhum' (sem tone mapping).
// montar devolve atualizar(t); o modelo também expõe projetar(obj) -> {x, y} na tela (para rótulos em DOM).
export function camada3d({ ini = 0, fim = 1e9, montar, fundo = null, fov = 32, entrada = 0.25, saida = 0.25, tom = 'neutral' }) {
  const { w: W, h: H } = window.TELA ?? { w: 1080, h: 1920 };
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  canvas.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px`;
  document.getElementById('tela').appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: fundo === null, preserveDrawingBuffer: true });
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = tom === false || tom === 'nenhum' ? THREE.NoToneMapping
    : tom === 'aces' || tom === true ? THREE.ACESFilmicToneMapping
    : THREE.NeutralToneMapping;
  const cena = new THREE.Scene();
  if (fundo) cena.background = new THREE.Color(fundo);
  const camera = new THREE.PerspectiveCamera(fov, W / H, 0.1, 200);
  camera.position.set(0, 0, 10);
  const v = new THREE.Vector3();
  const projetar = (obj) => { obj.getWorldPosition(v).project(camera); return { x: (v.x + 1) / 2 * W, y: (1 - v.y) / 2 * H }; };
  const atualizar = montar({ THREE, cena, camera, renderer, projetar });
  return {
    seek(t) {
      const vis = t >= ini - 0.05 && t < fim + saida;
      canvas.style.display = vis ? 'block' : 'none';
      if (!vis) return;
      const c = (x) => Math.min(1, Math.max(0, x));
      canvas.style.opacity = Math.min(c((t - ini) / entrada + 1e-3), 1 - c((t - fim) / saida));
      camera.updateMatrixWorld();
      atualizar(t);
      camera.updateMatrixWorld();
      renderer.render(cena, camera);
    },
  };
}

// Luz de estúdio simples: céu/chão suave, uma luz principal e uma de recorte.
export function luzEstudio(cena, { principal = 2.4, recorte = 1.6, ambiente = 0.9, corRecorte = '#9fd8ff' } = {}) {
  cena.add(new THREE.HemisphereLight('#ffffff', '#202030', ambiente));
  const a = new THREE.DirectionalLight('#ffffff', principal); a.position.set(4, 6, 8); cena.add(a);
  const b = new THREE.DirectionalLight(corRecorte, recorte); b.position.set(-6, -2, -4); cena.add(b);
}
