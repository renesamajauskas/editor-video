// Camada "cartoon realista": personagem 2D (palito.js) dentro de cenário 3D com luz e materiais realistas. É o segundo
// visual do cartoon; o primeiro, de contorno em tudo, continua em camada.js. Cenários prontos: cenarios-realistas.js.
// Guia de uso: editor-video/editor/docs/motion/cartoon-realista.md.
//
//   camadaRealista({ ini, fim, luz: 'dia', montar: async (k) => { const C = await consultorio(k); ...; return (t) => ({ foco }) } })
//   k = { THREE, cena, camera, renderer, mundo, cartao, contato, luzMacia }: os mesmos nomes da camadaCartoon, então sentarPalito e
//   cameraPorChaves servem nas duas. atualizar(t) posiciona tudo e devolve o foco (distância em m ao ponto nítido)
//   e, se quiser, abertura: em plano muito próximo, usar 0.004 a 0.012.
//
// Cada quadro é a média de vários renders, com a luz, a lente e o pixel levemente deslocados. Isso dá sombra macia,
// escurecimento nos cantos e desfoque de lente de verdade. Tudo é função pura do tempo: sem relógio e sem sorteio.

import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export { THREE };

export const POLY = '/Operacao/marketing/ferramentas/editor-video/editor/motion/modelos/polyhaven/';
const esperar = (p) => { window.PRONTO = window.PRONTO ? Promise.all([window.PRONTO, p]) : p; return p; };
const lerGltf = new GLTFLoader();
export const abrirModelo = (nome) => lerGltf.loadAsync(`${POLY}${nome}/${nome}.gltf`).then((g) => g.scene);

// sequência de Halton: pontos bem espalhados e sempre iguais
const halton = (i, b) => { let f = 1, r = 0; for (i++; i > 0; i = Math.floor(i / b)) { f /= b; r += f * (i % b); } return r; };

// Personagem: cartão voltado para a câmera. A cor do desenho quase não muda (brilho próprio); o resto vem da sala.
// proprio: brilho próprio do desenho (0.5 de dia; à noite perto de 0.15, senão ele parece aceso no escuro). Pode ser função do tempo.
// contraluz: (t) => ({ cor, lado, forca }) acende a borda do lado de uma luz forte (lado: -1 esquerda, 1 direita).
export function cartaoRealista({ altura = 1.75, desenhar, proprio = 0.5, contraluz = null }) {
  const aux = contraluz && document.createElement('canvas'); if (aux) { aux.width = 1200; aux.height = 2000; }
  const cv = document.createElement('canvas'); cv.width = 1200; cv.height = 2000;
  const g = cv.getContext('2d'), tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const mat = new THREE.MeshPhysicalMaterial({ specularIntensity: contraluz ? 0 : 1, map: tex, emissiveMap: tex, emissive: '#ffffff', emissiveIntensity: typeof proprio === 'function' ? 0 : proprio, roughness: 1, envMapIntensity: 0.9, alphaTest: 0.5, side: THREE.DoubleSide });
  const geo = new THREE.PlaneGeometry(altura * 0.6, altura); geo.translate(0, altura * 0.475, 0);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.castShadow = true; mesh.receiveShadow = false; mesh.userData.boneco = true;
  let ultimo = null;
  mesh.userData.pintar = (t, camera) => {
    const fps = window.DADOS?.fps ?? 30;
    const k = Math.floor(t * fps + 1e-6);
    if (k !== ultimo) { ultimo = k; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, 1200, 2000); g.setTransform(2, 0, 0, 2, 0, 0); desenhar(g, t);
      const b = contraluz?.(t);
      if (b?.forca > 0.01) { // faixa logo por dentro do contorno: entre a silhueta deslocada 13 e 25 px; as de 36 e 60 px tiram braço e perna, que são finos
        const a = aux.getContext('2d'); a.globalCompositeOperation = 'copy'; a.drawImage(cv, -b.lado * 13, 6); a.globalCompositeOperation = 'destination-in'; a.drawImage(cv, 0, 0); for (const d of [36, 60]) a.drawImage(cv, b.lado * d, 0);
        a.globalCompositeOperation = 'destination-out'; a.drawImage(cv, -b.lado * 25, 11);
        a.globalCompositeOperation = 'source-in'; a.fillStyle = b.cor; a.fillRect(0, 0, 1200, 2000);
        g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = Math.min(1, b.forca); g.globalCompositeOperation = 'source-atop'; g.drawImage(aux, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
      }
      tex.needsUpdate = true; }
    if (typeof proprio === 'function') mat.emissiveIntensity = proprio(t);
    mesh.rotation.y = Math.atan2(camera.position.x - mesh.position.x, camera.position.z - mesh.position.z);
  };
  return mesh;
}

// Luzes prontas. 'dia': neutra e clara; 'quente': fim de tarde, aconchego; 'noite': luar azul.
export const LUZES = {
  dia: { hdri: { nome: 'lythwood_room', forca: 0.3, giro: 1.2 }, sol: { de: [-4.2, 7, 3.4], para: [0, 0.9, -2], cor: '#fff3e2', forca: 2.7, tamanho: 1.1 }, ar: { cor: '#e3ecff', forca: 1.95 }, exposicao: 1.2, branco: [0.965, 1.0, 1.085] },
  quente: { hdri: { nome: 'lythwood_room', forca: 0.38, giro: 1.2 }, sol: { de: [-4.2, 7, 3.4], para: [0, 0.9, -2], cor: '#ffe9cf', forca: 2.7, tamanho: 1.1 }, ar: { cor: '#e9efff', forca: 1.7 }, exposicao: 1.12, branco: [1, 1, 1] },
  // luar baixo entrando pela janela do fundo; a luz da cena vem de um objeto aceso (geladeira, abajur, celular)
  noite: { hdri: { nome: 'lythwood_room', forca: 0.015, giro: 1.2 }, fundo: { cor: '#6f8be0', forca: 0.16 }, sol: { de: [-4.2, 5.6, -10.5], para: [-0.7, 0.2, -1.4], cor: '#8fb0ff', forca: 3.6, tamanho: 0.5 }, ar: { cor: '#5f80e0', forca: 1.5 }, exposicao: 1.25, branco: [1, 1, 1.02] },
};

// Material simples no lugar do mundo(cor) da outra camada.
export const mundoRealista = (cor, o = {}) => new THREE.MeshStandardMaterial({ roughness: 0.9, ...(cor?.isTexture ? { map: cor } : { color: cor }), ...o });

// luz: nome de LUZES; hdri, sol, ar e exposicao trocam só uma parte dela.
// amostras: 40 no vídeo final, 8 no rascunho (quase duas vezes mais rápido: 125 s contra 223 s em 5 s de vídeo; sombra menos lisa).
// sol: { de: [x,y,z], cor, forca, tamanho (m, maciez da sombra) }; ar: { cor, forca } luz espalhada, com sombra;
// hdri: { nome, forca, giro } reflexos e preenchimento; abertura: raio da lente em metros (0 = tudo nítido)
export function camadaRealista({ ini = 0, fim = 1e9, luz: nomeDaLuz = 'dia', hdri, sol, ar, exposicao, abertura = 0.022, amostras = 40, alcance = 5, montar }) {
  const base = LUZES[nomeDaLuz];
  if (!base) throw new Error(`camadaRealista: luz "${nomeDaLuz}" não existe (${Object.keys(LUZES).join(', ')})`);
  hdri = { ...base.hdri, ...hdri }; sol = { ...base.sol, ...sol }; ar = { ...base.ar, ...ar }; exposicao ??= base.exposicao;
  const { w: W, h: H } = window.TELA;
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
  canvas.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px`;
  document.getElementById('tela').appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1); renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.NoToneMapping;

  const cena = new THREE.Scene(), camera = new THREE.PerspectiveCamera(46, W / H, 0.1, 100);
  const luz = (cor, forca, mapa) => {
    const l = new THREE.DirectionalLight(cor, forca); l.castShadow = true; l.shadow.mapSize.set(mapa, mapa);
    Object.assign(l.shadow.camera, { left: -alcance, right: alcance, top: alcance, bottom: -alcance, near: 0.5, far: 30 });
    l.shadow.bias = -0.0004; l.shadow.normalBias = 0.012; cena.add(l, l.target); return l;
  };
  const chave = luz(sol.cor, sol.forca, 2048), difusa = luz(ar.cor, ar.forca, 1024);

  if (base.fundo) cena.add(new THREE.AmbientLight(base.fundo.cor, base.fundo.forca));   // piso de luz: a sombra mais funda fica azul, não marrom

  const alvoDe = (tipo) => new THREE.WebGLRenderTarget(W, H, { type: tipo, depthBuffer: tipo === THREE.HalfFloatType });
  const um = alvoDe(THREE.HalfFloatType), soma = alvoDe(THREE.FloatType);
  const tela = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); tela.frustumCulled = false;
  const palco = new THREE.Scene().add(tela), olho = new THREE.Camera();
  const vert = 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
  // Luz real: com window.LUZ_REAL (render.mjs --luz-real pasta), o cenário vem pronto do Blender (luz-real/) e aqui só entra o boneco recortado
  const REAL = window.LUZ_REAL ?? null, real = { tex: null, pronto: false, quadro: -1 };
  if (REAL) window.ANTES_DO_QUADRO = async (t) => {
    if (t < ini - 1e-3 || t >= fim) return; const q = Math.round(t * window.DADOS.fps); if (q === real.quadro) return;
    const url = `${REAL}/q${String(q).padStart(5, '0')}.jpg`, img = new Image(); img.src = url;
    await img.decode().catch(() => { throw new Error(`luz real: falta o quadro ${q} (${url})`); });
    real.tex?.dispose(); real.tex = new THREE.Texture(img); real.tex.needsUpdate = true; real.quadro = q;
  };
  const recortar = () => { // o cenário continua tapando o boneco, mas sem pintar
    const tapa = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide }); real.pronto = true;
    cena.traverse((o) => { if (!o.isMesh || o.userData.boneco) return; if (o.material.transparent) o.visible = false; else { o.material = tapa; o.renderOrder = -5; } });
  };
  const colar = REAL && new THREE.ShaderMaterial({ vertexShader: vert, uniforms: { a: { value: soma.texture }, f: { value: null }, toneMappingExposure: { value: exposicao }, tom: { value: new THREE.Vector3(0.95, 0.925, 0.89) } }, depthTest: false, depthWrite: false, toneMapped: false,
    fragmentShader: `uniform sampler2D a, f; uniform vec3 tom; varying vec2 u;                         // tom: aproxima o boneco da luz da sala
      #include <tonemapping_pars_fragment>
      void main(){
        vec4 s = texture2D(a, u); vec3 c = NeutralToneMapping(s.rgb / max(s.a, 1e-4) * tom); gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
        gl_FragColor = vec4(mix(texture2D(f, u).rgb, gl_FragColor.rgb, clamp(s.a, 0.0, 1.0)) * (1.0 - 0.12 * smoothstep(0.45, 0.95, length(u - 0.5) * 1.25)), 1.0);
      }` });
  const juntar = new THREE.ShaderMaterial({ vertexShader: vert, uniforms: { a: { value: um.texture }, p: { value: 1 / amostras } }, depthTest: false, depthWrite: false,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true,
    fragmentShader: 'uniform sampler2D a; uniform float p; varying vec2 u; void main(){ vec4 s = texture2D(a, u); gl_FragColor = vec4(min(s.rgb, vec3(12.0)), s.a) * p; }' });
  const revelar = new THREE.ShaderMaterial({ vertexShader: vert, uniforms: { a: { value: soma.texture }, toneMappingExposure: { value: exposicao }, branco: { value: new THREE.Vector3(...base.branco) } }, depthTest: false, depthWrite: false, toneMapped: false,
    fragmentShader: `uniform sampler2D a; uniform vec3 branco; varying vec2 u;                                // branco: ajuste de temperatura
      #include <tonemapping_pars_fragment>
      void main(){
        vec3 c = texture2D(a, u).rgb, halo = vec3(0.0); float n = 0.0;                    // brilho leve só onde estoura
        for (int i = 0; i < 40; i++) { float r = sqrt(float(i) + 0.5) * 0.0085, g = float(i) * 2.39996;
          halo += max(texture2D(a, u + vec2(cos(g), sin(g) * ${(W / H).toFixed(4)}) * r).rgb - 1.1, 0.0); n += 1.0; }
        c = NeutralToneMapping((c + 0.10 * halo / n) * branco);
        c *= 1.0 - 0.16 * smoothstep(0.45, 0.95, length(u - 0.5) * 1.25);
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
      }` });

  // sombra de contato: escurece o chão bem junto de um pé ou de um móvel (x, z, largura; y = altura do piso ali)
  let mancha = null;
  const contato = (x, z, w = 0.3, y = 0.0145) => {
    if (!mancha) { const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'), r = g.createRadialGradient(128, 128, 4, 128, 128, 126);
      r.addColorStop(0, 'rgba(40,24,12,0.62)'); r.addColorStop(0.4, 'rgba(40,24,12,0.26)'); r.addColorStop(1, 'rgba(40,24,12,0)'); g.fillStyle = r; g.fillRect(0, 0, 256, 256);
      mancha = new THREE.CanvasTexture(c); mancha.colorSpace = THREE.SRGBColorSpace; }
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, w / 2), new THREE.MeshBasicMaterial({ map: mancha, transparent: true, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.set(x, y, z); cena.add(m); return m;
  };
  // luz de objeto com sombra macia: luzMacia(luz, raio) desloca a luz um pouco em cada amostra
  const macias = [], luzMacia = (l, raio = 0.08) => { macias.push([l, raio, new THREE.Vector3()]); return l; };
  let atualizar = null;
  const pmrem = new THREE.PMREMGenerator(renderer);
  esperar((async () => {
    const eq = await new HDRLoader().loadAsync(`${POLY}${hdri.nome}/${hdri.nome}.hdr`);
    cena.environment = pmrem.fromEquirectangular(eq).texture; eq.dispose();
    cena.environmentIntensity = hdri.forca; cena.environmentRotation.y = hdri.giro ?? 0;
    atualizar = await montar({ THREE, cena, camera, renderer, mundo: mundoRealista, cartao: cartaoRealista, contato, luzMacia });
    window.ATUALIZAR3D = atualizar;                                                  // só posiciona, sem pintar (luz-real/exportar.mjs)
  })());

  const dir = new THREE.Vector3(), de = new THREE.Vector3(...sol.de), px = new THREE.Vector3(), py = new THREE.Vector3(), pz = new THREE.Vector3();
  const pos0 = new THREE.Vector3(), centro = new THREE.Vector3(...(sol.para ?? [0, 0.8, -1.8]));
  return {
    seek(t) {
      const vis = atualizar && t >= ini - 1e-3 && t < fim;
      canvas.style.display = vis ? 'block' : 'none';
      if (!vis) return;
      const r = atualizar(t); if (REAL && !real.pronto) recortar();
      camera.updateMatrixWorld(); cena.traverse((o) => o.userData.pintar?.(t, camera));
      for (const m of macias) m[2].copy(m[0].position);
      pos0.copy(camera.position); camera.matrixWorld.extractBasis(px, py, pz);
      renderer.setRenderTarget(soma); renderer.setClearColor(0x000000, 0); renderer.clear();
      for (let i = 0; i < amostras; i++) {
        const a = halton(i, 2), b = halton(i, 3), c = halton(i, 5), d = halton(i, 7);
        // sol: um ponto dentro da área da luz
        chave.target.position.copy(centro);
        chave.position.copy(de).add(dir.set(0, (a - 0.5) * sol.tamanho, (b - 0.5) * sol.tamanho));
        // luz espalhada: uma direção do ambiente, de cima, dos lados e da frente (o fundo é parede)
        const y = 0.18 + 0.82 * Math.sqrt(a), raio = Math.sqrt(1 - y * y), az = (b * 1.3 - 0.15) * Math.PI;
        difusa.target.position.copy(centro); difusa.position.set(Math.cos(az) * raio, y, Math.sin(az) * raio).multiplyScalar(12).add(centro);
        for (const [l, raio, p0] of macias) l.position.set(p0.x + (a - 0.5) * 2 * raio, p0.y + (b - 0.5) * 2 * raio, p0.z + (c - 0.5) * 2 * raio);
        // lente: a câmera desliza dentro da abertura e o quadro é corrigido para o plano em foco ficar parado
        const ang = d * Math.PI * 2, ra = (r.abertura ?? abertura) * Math.sqrt(c), lx = Math.cos(ang) * ra, ly = Math.sin(ang) * ra;
        camera.position.copy(pos0).addScaledVector(px, lx).addScaledVector(py, ly); camera.updateMatrixWorld();
        camera.updateProjectionMatrix();
        const e = camera.projectionMatrix.elements;
        e[8] += -lx * e[0] / r.foco + (a - 0.5) * 2 / W; e[9] += -ly * e[5] / r.foco + (c - 0.5) * 2 / H;
        camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
        renderer.setRenderTarget(um); renderer.setClearColor(0x000000, REAL ? 0 : 1); renderer.clear(); renderer.render(cena, camera);
        tela.material = juntar; renderer.autoClear = false; renderer.setRenderTarget(soma); renderer.render(palco, olho); renderer.autoClear = true;
      }
      for (const m of macias) m[0].position.copy(m[2]);
      camera.position.copy(pos0); camera.updateMatrixWorld(); camera.updateProjectionMatrix();
      if (REAL) { if (!real.tex) throw new Error('luz real: quadro não carregado'); colar.uniforms.f.value = real.tex; }
      tela.material = REAL ? colar : revelar; renderer.setRenderTarget(null); renderer.render(palco, olho);
    },
  };
}
