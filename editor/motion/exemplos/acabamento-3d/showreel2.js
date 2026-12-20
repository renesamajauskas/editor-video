// Showreel 2: muito 3D, acabamento (grão, brilho, glitch, varridas, matte, paralaxe) e trilha composta.
// Dados de exemplo, todos fictícios. 128 BPM: tudo marcado em compassos (tc(compasso, batida)).
import {
  THREE, camadaFX, celular, distanciaTela, texto3d, ovoCortado, banana, brocolis, batataDoce, halter, prato, particulas, fontesProntas,
} from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/tres-objetos.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

window.PRONTO = (async () => {
  await window.PRONTO;
  await fontesProntas;
  construir();
})();

function construir() {
temperar('vivo');
const W = 1080, H = 1920;
const BAT = 60 / 128, COMP = 4 * BAT;
const tc = (c, b = 0) => c * COMP + b * BAT;
const tela = document.getElementById('tela');
const sons = [];
const som = (t, tipo, o = {}) => sons.push({ t, tipo, vol: 0.5, ...o });
const PENTA = [370, 440, 494, 554, 659, 740, 880, 988, 1109, 1319, 1480];   // F# menor pentatônica (a trilha é em F# menor)
const vis = (e, sim) => mostrar(e, sim);
const lerp = (a, b, u) => a + (b - a) * u;
const ent = (t, a, b) => c01((t - a) / (b - a));
const COR = { papel: '#F1EDE4', tinta: '#121212', limao: '#D9FF3D', azul: '#2F5BFF', laranja: '#FF4B2B', escuro: '#0d0d11' };

function linhaMascara(pai, palavras, { y, tam = 120, cls = 'disp', cor, x = null, gap = 0.26 } = {}) {
  const caixa = el('div', 'linha', pai);
  S(caixa, { gap: gap + 'em', fontSize: tam, y });
  const itens = palavras.map((p) => {
    const [txt, c2] = Array.isArray(p) ? p : [p, cls];
    const w = el('span', 'masc', caixa), i = el('span', c2, w, txt);
    if (cor) i.style.color = cor;
    if (c2 === 'serif') i.style.fontSize = '1.2em';
    return { w, i };
  });
  let larg = null;
  return {
    caixa, itens,
    // tempos: um instante por palavra (texto dividido no compasso) ou t0 + passo
    revelar(t, tempos, { sai = null, dy = 0 } = {}) {
      if (!larg) larg = caixa.offsetWidth;   // medido só quando visível
      S(caixa, { x: x ?? (W - larg) / 2, y: y + dy });
      itens.forEach((it, n) => {
        const ini = Array.isArray(tempos) ? tempos[n] : tempos + n * 0.07;
        const v = somar(t, { y: 118, r: 6, o: 0 }, [
          { p: 'y', d: -118, ini, dur: 0.55, c: 'saiExpo' },
          { p: 'r', d: -6, ini, dur: 0.65, c: 'saiQuart' },
          { p: 'o', d: 1, ini, dur: 0.12, c: 'saiQuad' },
          ...(sai != null ? [{ p: 'y', d: -125, ini: sai + n * 0.04, dur: 0.3, c: 'entCub' }] : []),
        ]);
        it.i.style.opacity = v.o; it.i.style.transformOrigin = '0 100%';
        it.i.style.transform = `translateY(${v.y}%) rotate(${v.r}deg)`;
      });
    },
  };
}
// queda com quique cujo 1º contato cai exatamente em tContato
function queda(tContato, altura, e = 0.35, n = 3, dur = null) {
  const Q = curva(`quique:${e}:${n}`), DQ = dur ?? 0.42 + 0.5 * e + altura * 0.012;
  const t0 = tContato - Q.contatos[0] * DQ;
  return {
    contatos: Q.contatos.map((c) => t0 + c * DQ),
    y: (t) => altura * (1 - Q.f(c01((t - t0) / DQ))),
    t0, fim: t0 + DQ,
  };
}

// ==========================================================================================
// Tela do app (desenhada em canvas 2D): a mesma função pinta a tela do celular 3D e a versão
// 2D depois do corte casado, por isso as duas são idênticas no quadro do corte.
// ==========================================================================================
const VIRADAS = [tc(2, 0), tc(2, 1), tc(2, 2)];
const anelProg = (t) => 0.82 * backSai(1.1)(ent(t, tc(1, 0), tc(2, 2)));
function chave(ctx, x, y, t, tv, w = 170, h = 96) {
  const prep = tv - 0.12;
  let u = CURVAS.entCub(ent(t, tv, tv + 0.16));
  if (t > prep && t < tv) u = -0.06 * Math.sin(Math.PI * ent(t, prep, tv));
  const pos = u + 0.08 * pancada(t, tv + 0.16, 0.45, 0.4);
  const est = t > tv && t < tv + 0.16 ? 0.28 * Math.sin(Math.PI * ent(t, tv, tv + 0.16)) : -0.18 * pancada(t, tv + 0.16, 0.3, 0.5);
  const cheio = CURVAS.saiCub(ent(t, tv + 0.05, tv + 0.35));
  ctx.fillStyle = 'rgba(18,18,18,.10)'; ctx.beginPath(); ctx.roundRect(x, y, w, h, h / 2); ctx.fill();
  if (cheio > 0) { ctx.fillStyle = COR.azul; ctx.globalAlpha = cheio; ctx.beginPath(); ctx.roundRect(x, y, w, h, h / 2); ctx.fill(); ctx.globalAlpha = 1; }
  const d = h - 16, kx = x + 8 + d / 2 + pos * (w - h);
  ctx.save(); ctx.translate(kx, y + h / 2); ctx.scale(1 + est, 1 / (1 + est));
  ctx.shadowColor = 'rgba(0,0,0,.25)'; ctx.shadowBlur = 10; ctx.shadowOffsetY = 4;
  ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(0, 0, d / 2, 0, Math.PI * 2); ctx.fill(); ctx.restore();
}
function desenharApp(ctx, t, w, h, { final = false } = {}) {
  const k = w / 1080; ctx.save(); ctx.scale(k, k);
  ctx.fillStyle = '#F6F3EC'; ctx.fillRect(0, 0, 1080, 1920);
  ctx.fillStyle = COR.tinta; ctx.font = "600 34px 'JetBrains Mono'"; ctx.fillText('07:30', 90, 110);
  ctx.fillText('● ● ●', 860, 110);
  ctx.fillStyle = COR.azul; ctx.font = "600 34px 'JetBrains Mono'"; ctx.fillText('HOJE · TERÇA', 90, 250);
  ctx.fillStyle = COR.tinta; ctx.font = '900 150px Archivo'; ctx.fontStretch = 'condensed'; ctx.fillText('SEU DIA', 84, 400);
  // anel de proteína
  const p = final ? 1 : anelProg(t), cx = 540, cy = 830, R = 290;
  ctx.lineWidth = 64; ctx.lineCap = 'round';
  ctx.strokeStyle = 'rgba(18,18,18,.08)'; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
  if (p > 0.002) {
    ctx.save(); ctx.shadowColor = 'rgba(47,91,255,.55)'; ctx.shadowBlur = 50;
    ctx.strokeStyle = final ? '#121212' : COR.azul; ctx.beginPath(); ctx.arc(cx, cy, R, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2); ctx.stroke(); ctx.restore();
    const a = -Math.PI / 2 + p * Math.PI * 2;
    ctx.fillStyle = final ? COR.limao : '#fff'; ctx.beginPath(); ctx.arc(cx + R * Math.cos(a), cy + R * Math.sin(a), 18, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = COR.tinta; ctx.textAlign = 'center';
  ctx.font = '900 190px Archivo'; ctx.fillText(`${Math.round(Math.min(p, 1) * 100)}%`, cx, cy + 60);
  ctx.font = "600 30px 'JetBrains Mono'"; ctx.fillStyle = 'rgba(18,18,18,.55)'; ctx.fillText('DA META DE PROTEÍNA', cx, cy + 130);
  ctx.textAlign = 'left';
  // lista com chaves
  ['café com ovos', 'treino 18h', 'água 2 L'].forEach((txt, i) => {
    const y = 1270 + i * 190;
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.roundRect(70, y, 940, 160, 40); ctx.fill();
    ctx.fillStyle = COR.tinta; ctx.font = '800 62px Archivo'; ctx.fontStretch = 'normal'; ctx.fillText(txt, 120, y + 100);
    chave(ctx, 800, y + 32, final ? 99 : t, VIRADAS[i]);
  });
  ctx.restore();
}

// ==========================================================================================
// 1. ABERTURA 3D (0 a 4 compassos): celular no escuro, poeira de luz, tela viva; a câmera
//    empurra até a tela cobrir o quadro e corta para a versão 2D (corte casado).
// ==========================================================================================
const FOV1 = 30, ALT_CEL = 6;
const DIST_CORTE = distanciaTela(ALT_CEL, FOV1);
const L1 = camadaFX({
  ini: 0, fim: tc(4), fov: FOV1, fundo: COR.escuro, tom: false, bloom: { forca: 0.6, raio: 0.5, limiar: 0.985 },
  montar: ({ cena, camera, bloom }) => {
    cena.add(new THREE.HemisphereLight('#ffffff', '#101018', 0.6));
    const chave1 = new THREE.DirectionalLight('#ffffff', 2.2); chave1.position.set(5, 6, 8); cena.add(chave1);
    const recorteAzul = new THREE.DirectionalLight(COR.azul, 3); recorteAzul.position.set(-7, 2, -4); cena.add(recorteAzul);
    const luzLimao = new THREE.PointLight(COR.limao, 30, 12); cena.add(luzLimao);
    // halo azul ao fundo
    const hc = document.createElement('canvas'); hc.width = hc.height = 256;
    const hx = hc.getContext('2d'), gr = hx.createRadialGradient(128, 128, 0, 128, 128, 128);
    gr.addColorStop(0, 'rgba(47,91,255,.22)'); gr.addColorStop(1, 'rgba(47,91,255,0)'); hx.fillStyle = gr; hx.fillRect(0, 0, 256, 256);
    const halo = new THREE.Mesh(new THREE.PlaneGeometry(26, 26), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(hc), transparent: true, depthWrite: false }));
    halo.position.z = -9; cena.add(halo);
    const cel = celular({ alt: ALT_CEL });
    cena.add(cel.grupo);
    const po = particulas(260, { cor: '#cfe0ff', tam: 0.07, semente: 4 });
    cena.add(po.pontos);
    return (t) => {
      // celular: sobe do escuro girando e assenta numa mola; flutua; no fim, encara a câmera
      const sobe = molaZ(0.62)(ent(t, 0.05, 1.5));
      const fimU = CURVAS.ioCub(ent(t, tc(3, 0), tc(4, 0) - 0.02));
      const flut = 1 - fimU;
      cel.grupo.position.set(0, lerp(-10, 0, sobe) + 0.12 * ruidoSuave(t * 0.6, 1) * flut, 0);
      cel.grupo.rotation.set((0.5 * (1 - sobe) + 0.08 * ruidoSuave(t * 0.5, 2)) * flut, (lerp(-1.4, 0.38, sobe) - 0.55 * CURVAS.ioSeno(ent(t, 1.5, tc(3)))) * flut, (-0.12 * (1 - sobe) + 0.04 * ruidoSuave(t * 0.4, 3)) * flut);
      // câmera: recua devagar e depois mergulha até a distância exata em que a tela cobre o quadro
      const zLonge = lerp(25, 22, ent(t, 0, tc(3)));
      const mergulho = CURVAS.entCub(ent(t, tc(3, 0), tc(4, 0)));
      camera.position.set(0, 0, lerp(zLonge, DIST_CORTE + ALT_CEL * 0.0302, mergulho));
      camera.lookAt(0, 0, 0);
      bloom.strength = 0.6 * (1 - mergulho);   // sem brilho no quadro do corte: a tela 3D fica idêntica à 2D
      luzLimao.position.set(4 * Math.cos(t * 1.3), 2.5 * Math.sin(t * 0.9), 4);
      cel.desenhar((c, tt, w, h) => desenharApp(c, tt, w, h), t);
      cel.tela.material.color.setScalar(lerp(0.9, 1, mergulho));   // tela abaixo do limiar do brilho; no corte, cor exata
      po.mover(t, ([a, b, c, d]) => [(a - 0.5) * 22, ((b + t * 0.015 * (0.5 + d)) % 1 - 0.5) * 26, -12 + c * 18]);
    };
  },
});
som(0.12, 'swoosh_curto', { vol: 0.35 }); som(1.3, 'contato', { peso: 0.35, f: 740, vol: 0.4 });
som(tc(1, 0), 'preenche', { f: 370, dur: 2.6, vol: 0.3 });
VIRADAS.forEach((tv, i) => { som(tv + 0.16, 'contato', { peso: 0.2, f: PENTA[5 + i], vol: 0.5 }); som(tv + 0.05, 'tecla', { vol: 0.25 }); });
som(tc(3, 1), 'whoosh', { vol: 0.35 });

// ==========================================================================================
// 2. A TELA VIRA PALCO (4 a 8): o celular 2D encolhe com o embalo do mergulho; três camadas
//    em profundidades diferentes (paralaxe) enquanto o título entra palavra a palavra, no tempo.
// ==========================================================================================
const s2 = el('div', 'abs', tela); S(s2, { width: W, height: H, background: COR.papel, overflow: 'hidden' });
const pontos2 = el('div', 'abs', s2); S(pontos2, { width: W, height: H * 2, backgroundImage: 'radial-gradient(rgba(18,18,18,.10) 2.2px, transparent 2.7px)', backgroundSize: '44px 44px' });
const longe = el('div', 'abs', s2), meio = el('div', 'abs', s2), perto = el('div', 'abs', s2);
const rb = rng(21);
const bolhas = Array.from({ length: 7 }, (_, i) => {
  const e = el('div', 'abs', longe), tam = 120 + rb() * 180;
  S(e, { width: tam, height: tam, borderRadius: '50%', background: [COR.limao, COR.azul, COR.laranja][i % 3], filter: 'blur(40px)', opacity: 0.22, x: rb() * 1000 - 100, y: rb() * 2600 - 200 });
  return e;
});
['ovo', 'arroz', 'feijão', 'frango', 'banana', 'aveia'].forEach((txt, i) => {
  const e = el('div', 'abs mono', longe, txt);
  S(e, { x: 60 + (i % 2) * 640 + rb() * 120, y: 180 + i * 380, fontSize: 30, padding: '14px 26px', borderRadius: '40px', background: '#fff', opacity: 0.6, filter: 'blur(2px)' });
});
const cel2 = el('div', 'abs', meio); S(cel2, { width: W, height: H, background: '#1a1a1e', borderRadius: '0px' });
const cv2 = el('canvas', null, cel2); cv2.width = W; cv2.height = H; S(cv2, { position: 'absolute', left: 0, top: 0 });
const ctx2 = cv2.getContext('2d');
// a ilha do celular 3D também existe na versão 2D (no quadro do corte as duas precisam ser iguais)
const ilha2 = el('div', 'abs', cel2); S(ilha2, { width: 324, height: 58, borderRadius: '29px', background: '#000' });
const tit2 = [
  linhaMascara(perto, ['comida'], { y: 1180, tam: 165, x: 70 }),
  linhaMascara(perto, [['de verdade', 'serif']], { y: 1340, tam: 140, x: 70 }),
  linhaMascara(perto, ['no seu', 'ritmo'], { y: 1530, tam: 165, x: 70, gap: 0.2 }),
];
const TEMPOS_TIT = [[tc(5, 0)], [tc(5, 1)], [tc(5, 2), tc(5, 3)]];
const circ = el('div', 'abs', perto); S(circ, { width: 150, height: 150, borderRadius: '50%', background: COR.limao });
const risco = el('div', 'abs', perto);
risco.innerHTML = `<svg width="420" height="120" viewBox="0 0 420 120"><path d="M10 80 C 70 10, 120 110, 180 60 S 300 10, 410 70" fill="none" stroke="${COR.azul}" stroke-width="16" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>`;
const riscoPath = risco.querySelector('path');
[tc(5, 0), tc(5, 1), tc(5, 2), tc(5, 3)].forEach((t, i) => som(t, 'pop_tom', { f: PENTA[5 + i], vol: 0.3 }));
som(tc(4, 1), 'estica', { f: 520, vol: 0.3 }); som(tc(7, 2) + 0.2, 'swoosh_curto', { vol: 0.4 });

function cena2(t) {
  if (!vis(s2, t >= tc(4) && t < tc(8))) return;
  // embalo do mergulho: continua ampliando um pouco e freia, depois encolhe numa mola e vira cartão
  const embalo = 1 + 0.06 * CURVAS.saiQuart(ent(t, tc(4), tc(4) + 0.4));
  const enc = molaZ(0.68)(ent(t, tc(4, 1), tc(4, 1) + 1.1));
  const sai = CURVAS.entCub(ent(t, tc(7, 2) + 0.15, tc(7, 3) + 0.2));
  const esc = lerp(embalo, 0.36, enc);
  const camY = 300 * CURVAS.ioSeno(ent(t, tc(4, 2), tc(7, 3)));
  paralaxe([{ el: longe, fator: 0.35 }, { el: pontos2, fator: 0.35 }, { el: perto, fator: 1.25 }], 0, camY);
  const cx = lerp(540, 720, enc), cy = lerp(960, 640, enc) - 0.7 * camY - 1500 * sai;
  pintar(cel2, { x: cx - W / 2, y: cy - H / 2, s: esc, r: lerp(0, -7, enc) + 10 * sai, ox: '50%', oy: '50%', vy: -velocidade((tt) => 1500 * CURVAS.entCub(ent(tt, tc(7, 2) + 0.15, tc(7, 3) + 0.2)), t),
    borderRadius: `${lerp(118, 150, enc)}px`, boxShadow: `0 ${60 * enc}px ${120 * enc}px rgba(0,0,0,${0.3 * enc})`, padding: `${lerp(0, 34, enc)}px` });
  cv2.style.borderRadius = `${lerp(118, 120, enc)}px`;
  cv2.style.left = cv2.style.top = `${lerp(0, 34, enc)}px`;
  cv2.style.width = `${W - 2 * lerp(0, 34, enc)}px`; cv2.style.height = `${H - 2 * lerp(0, 34, enc)}px`;
  ctx2.save(); desenharApp(ctx2, t, W, H, { final: false }); ctx2.restore();
  const pad = lerp(0, 34, enc); S(ilha2, { x: pad + 378 * (W - 2 * pad) / W, y: pad + 48 * (H - 2 * pad) / H, s: (W - 2 * pad) / W, transformOrigin: '0 0' });
  tit2.forEach((l, i) => l.revelar(t, TEMPOS_TIT[i], { sai: tc(7, 2) + i * 0.05 }));
  const pc = backSai(2)(ent(t, tc(6, 0), tc(6, 0) + 0.45));
  pintar(circ, { x: 820, y: 1150, s: Math.max(0, pc) * (1 + 0.04 * pulso(t)), o: 1 - ent(t, tc(7, 2), tc(7, 3)), ox: '50%', oy: '50%' });
  S(risco, { x: 60, y: 1745 });
  riscoPath.setAttribute('stroke-dashoffset', String(1 - CURVAS.ioCub(ent(t, tc(6, 1), tc(6, 3))) + CURVAS.entCub(ent(t, tc(7, 2), tc(7, 3)))));
}

// ==========================================================================================
// 3. OVO (8 a 12): track matte. As letras caem como objetos e quicam; por dentro delas, o mundo 3D
//    azul com ovos flutuando. A câmera atravessa o V e o mundo de dentro vira a tela inteira.
// 4. PRATO (12 a 16): os ingredientes caem no prato no tempo da música; o halter bate e tudo pula.
// 8. RECUO (26 a 30): do macro da gema até a mesa inteira vista de cima.
// ==========================================================================================
const s3 = el('div', 'abs', tela); S(s3, { width: W, height: H, background: COR.papel });
const janela = el('div', 'abs', s3); S(janela, { width: W, height: H });
const ITENS = [];
const OVO_CAI = tc(12, 0);
const DROPS = [
  { nome: 'ovo', criar: () => ovoCortado(1), x: -0.85, z: 0.55, ry: 0.3, t: tc(12, 0), alt: 9 },
  { nome: 'banana', criar: () => banana(0.72), x: 0.55, z: -0.75, ry: 0.9, t: tc(12, 2), alt: 7 },
  { nome: 'brócolis', criar: () => brocolis(0.9), x: 0.95, z: 0.75, ry: 0, t: tc(13, 0), alt: 7 },
  { nome: 'batata-doce', criar: () => batataDoce(0.9), x: -0.45, z: -0.6, ry: -0.5, t: tc(13, 2), alt: 7 },
  { nome: 'ovo', criar: () => ovoCortado(0.9), x: 0.05, z: 0.25, ry: 1.4, t: tc(14, 0), alt: 7 },
];
const T_HALTER = tc(15, 0);
const MESA = { halter: [-2.9, 2.5, 0.5], celular: [-1.5, -4.7, 0.22] };
let L2pos = null;
const L2 = camadaFX({
  pai: janela, fov: 32, fundo: '#2a4fe8', sombras: true, exposicao: 0.9, bloom: { forca: 0.35, raio: 0.5, limiar: 0.97 },
  montar: ({ cena, camera, projetar }) => {
    cena.add(new THREE.HemisphereLight('#ffffff', '#2a4fe8', 0.55));
    const sol = new THREE.DirectionalLight('#fff6e8', 2.0); sol.position.set(6, 14, 5); sol.castShadow = true;
    sol.shadow.mapSize.set(2048, 2048); Object.assign(sol.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 });
    sol.shadow.radius = 6; sol.shadow.bias = -0.0005; cena.add(sol);
    const mesa = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.MeshStandardMaterial({ color: '#3a63ff', roughness: 0.9 }));
    mesa.rotation.x = -Math.PI / 2; mesa.receiveShadow = true; cena.add(mesa);
    cena.fog = new THREE.Fog('#2a4fe8', 30, 70);
    const pr = prato(1); cena.add(pr.grupo);
    const itens = DROPS.map((d, i) => {
      const o = d.criar(); cena.add(o.grupo);
      const q = queda(d.t, d.alt, i === 0 ? 0.3 : 0.38);
      const puff = particulas(26, { cor: '#ffffff', tam: 0.09, semente: 30 + i, aditivo: false });
      cena.add(puff.pontos);
      const it = { ...d, o, q, puff };
      ITENS.push(it);
      return it;
    });
    // ovos flutuando (vistos por dentro do OVO)
    const soltos = Array.from({ length: 16 }, (_, i) => { const o = ovoCortado(1.1 + 0.35 * (i % 3)); cena.add(o.grupo); return o; });
    const rs = rng(77), posSoltos = soltos.map((_, i) => [((i % 4) - 1.5) * 1.35 + (rs() - 0.5) * 0.6, 8.6 + (Math.floor(i / 4) - 1.5) * 1.1 + (rs() - 0.5) * 0.5, (rs() - 0.5) * 1.6 - 0.5, rs() * 6, rs() * 6]);
    const hal = halter(1.05); cena.add(hal.grupo);
    const qh = queda(T_HALTER, 8, 0.12, 2);
    const poHal = particulas(40, { cor: '#ffffff', tam: 0.12, semente: 91, aditivo: false }); cena.add(poHal.pontos);
    const cel = celular({ alt: 3.4, resolucao: 540 }); cena.add(cel.grupo); cel.tela.material.color.setScalar(0.78);
    cel.grupo.rotation.set(-Math.PI / 2, 0, MESA.celular[2]); cel.grupo.position.set(MESA.celular[0], 0.11, MESA.celular[1]);
    cel.grupo.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    const alvo = new THREE.Vector3();
    L2pos = (it, sobe = 1.1) => projetar(null, alvo.set(it.x, pr.topo + sobe, it.z));
    return (t) => {
      // ---- itens caindo no prato, com achatamento no contato e pulinho quando o halter bate
      const pulo = (tt) => (tt > T_HALTER && tt < T_HALTER + 0.3 ? Math.sin(Math.PI * (tt - T_HALTER) / 0.3) : 0);
      itens.forEach((it, i) => {
        const y = t < it.q.t0 ? 1e3 : it.q.y(t), v = velocidade(it.q.y, t);
        let sy = 1 + Math.min(0.22, Math.abs(v) / 40) * (t < it.q.contatos[0] ? 1 : 0.4);
        it.q.contatos.forEach((c, k) => { sy -= 0.22 * 0.45 ** k * pancada(t, c, 0.32, 0.4); });
        sy -= 0.12 * pancada(t, T_HALTER + 0.3, 0.3, 0.4);
        const flut = i === 0 ? CURVAS.entQuad(1 - ent(t, it.q.t0, it.q.t0 + 0.4)) : 0;
        it.o.grupo.position.set(it.x, pr.topo + y + 0.35 * pulo(t - 0.02 * i), it.z);
        it.o.grupo.scale.set(1 / Math.sqrt(sy), sy, 1 / Math.sqrt(sy));
        it.o.grupo.rotation.set(0.6 * flut * Math.sin(t * 2), it.ry + 3 * flut * t * 0.3 + 0.3 * pulo(t), 0);
        // poeira do contato: pontos que saem rentes ao prato e freiam
        const u = t - it.q.contatos[0];
        it.puff.pontos.visible = u > 0 && u < 0.7;
        it.puff.material.opacity = 0.9 * (1 - ent(u, 0, 0.7));
        it.puff.mover(t, ([a, b, c]) => { const ang = a * Math.PI * 2, d = (1 - Math.exp(-6 * u)) / 6 * (2 + 3 * b); return [it.x + Math.cos(ang) * (0.4 + d), pr.topo + 0.05 + c * 0.4 * Math.sin(Math.PI * c01(u / 0.7)), it.z + Math.sin(ang) * (0.4 + d)]; });
      });
      pr.grupo.position.y = 0.15 * pulo(t);
      soltos.forEach((o, i) => {
        const [x, y, z, a, b] = posSoltos[i];
        o.grupo.position.set(x + 0.2 * ruidoSuave(t * 0.5, i), y + 0.3 * ruidoSuave(t * 0.4, i + 9) + 0.25 * (t - 15), z);
        o.grupo.rotation.set(a + t * 0.5, b + t * 0.7, a * 0.3);
        o.grupo.visible = t < tc(12);
      });
      // ---- halter: cai pesado, quase sem quique
      const yh = t < qh.t0 ? 1e3 : qh.y(t);
      hal.grupo.position.set(MESA.halter[0], yh, MESA.halter[1]);
      hal.grupo.rotation.y = MESA.halter[2];
      const sh = 1 - 0.1 * pancada(t, T_HALTER, 0.3, 0.45);
      hal.grupo.scale.set(1 / Math.sqrt(sh), sh, 1 / Math.sqrt(sh));
      const uh = t - T_HALTER;
      poHal.pontos.visible = uh > 0 && uh < 0.9;
      poHal.material.opacity = 0.8 * (1 - ent(uh, 0, 0.9));
      poHal.mover(t, ([a, b, c]) => { const ang = a * Math.PI * 2, d = (1 - Math.exp(-5 * uh)) / 5 * (3 + 4 * b); return [MESA.halter[0] + Math.cos(ang) * (0.9 + d), 0.05 + c * 0.7 * Math.sin(Math.PI * c01(uh / 0.9)), MESA.halter[1] + Math.sin(ang) * (0.9 + d)]; });
      // ---- tela do celular da mesa: chega a 100% no recuo
      cel.desenhar((c, tt, w, h) => desenharApp(c, tt, w, h, { final: t > tc(28) }), t > tc(28) ? 99 : 6);
      // ---- câmera
      if (t < tc(12)) {
        // dentro do OVO: olhando os ovos soltos; no fim do compasso 10, desce em grua até o prato
        const g = CURVAS.ioCub(ent(t, tc(10, 2), tc(12, 0)));
        const a0 = 0.2;
        camera.position.set(lerp(0.3 * Math.sin(t * 0.4), Math.sin(a0) * 12.5, g), lerp(9.2, 9.5, g), lerp(4.6 - 0.12 * (t - 15), Math.cos(a0) * 12.5, g));
        camera.up.set(0, 1, 0);
        camera.lookAt(0, lerp(8.6, 0.2, CURVAS.ioCub(ent(t, tc(10, 3), tc(12, 0)))), lerp(-1, -1.1, g));
      } else if (t < tc(16)) {
        const a = lerp(0.2, 0.95, ent(t, tc(12), tc(16)));
        const raio = lerp(12.5, 11, ent(t, tc(12), tc(16))), alt = lerp(9.5, 7.8, ent(t, tc(12), tc(16)));
        const tr = trauma(t, [{ t: T_HALTER, forca: 0.9 }], 2.2);
        camera.position.set(Math.sin(a) * raio + 0.25 * tr * ruidoSuave(t * 30, 1), alt + 0.25 * tr * ruidoSuave(t * 30, 2), Math.cos(a) * raio);
        camera.up.set(0, 1, 0);
        camera.lookAt(0, 0.2, -1.1);
      } else {
        // recuo: de cima, do macro da gema até a mesa inteira (zoom em escala logarítmica)
        const ovo = itens[0];
        const yGema = pr.topo + 0.386 + 0.17;
        const u = CURVAS.ioCub(ent(t, tc(26), tc(29, 2)));
        const h = Math.exp(lerp(Math.log(0.62), Math.log(25), u)) + 0.08 * (t - tc(29, 2)) * (t > tc(29, 2));
        const cx = lerp(ovo.x, 0, CURVAS.ioQuad(ent(t, tc(26, 2), tc(29, 2)))), cz = lerp(ovo.z, 0, CURVAS.ioQuad(ent(t, tc(26, 2), tc(29, 2))));
        camera.position.set(cx, yGema + h, cz);
        const giro = lerp(0.9, 0, CURVAS.saiCub(ent(t, tc(26), tc(30)))) + 0.02 * (t - tc(30)) * (t > tc(30));
        camera.up.set(Math.sin(giro), 0, -Math.cos(giro));
        camera.lookAt(cx, 0, cz);
      }
    };
  },
});
// as letras OVO caem como objetos pesados
const mOvo = matteLetras(janela, { texto: 'ovo', larg: 1010, base: 1240 });
const LETRA_T = [tc(8, 0), tc(8, 1), tc(8, 2)].map((t) => queda(t, 1500, 0.28, 3, 0.8));
const chaoOvo = el('div', 'abs', s3); S(chaoOvo, { height: 10, borderRadius: '5px', background: COR.tinta });
const poOvo = LETRA_T.map((_, i) => poeiraDOM(s3, 14, 50 + i));
const leg3a = linhaMascara(s3, [['≈ 6 g de proteína', 'serif']], { y: 1330, tam: 104 });
const leg3b = linhaMascara(s3, ['em cada ovo'], { y: 1470, tam: 96 });
const fonte3 = el('div', 'abs mono', s3, 'ovo grande, cozido'); S(fonte3, { y: 1600, fontSize: 26, color: 'rgba(18,18,18,.5)' });
LETRA_T.forEach((q, i) => { som(q.contatos[0], 'contato', { peso: 0.95, f: [220, 247, 277][i], vol: 0.85 }); som(q.contatos[0], 'poeira', { vol: 0.35 }); som(q.contatos[1], 'contato', { peso: 0.6, f: [220, 247, 277][i], vol: 0.3 }); });
som(tc(9, 0), 'tecla', { vol: 0.25 }); som(tc(10, 2), 'whoosh', { vol: 0.5 });
DROPS.forEach((d, i) => { som(d.t, 'contato', { peso: 0.5, f: PENTA[3 + i], vol: 0.55 }); som(d.t + 0.12, 'pop', { vol: 0.2 }); });
som(T_HALTER, 'boom', { vol: 0.55 }); som(T_HALTER, 'contato', { peso: 1, f: 140, vol: 0.9 });
som(tc(26), 'brilho_passa', { vol: 0.3 }); som(tc(28), 'plim', { vol: 0.35 });

function poeiraDOM(pai, n, semente, cor = 'rgba(18,18,18,.35)') {
  const r = rng(semente);
  const ps = Array.from({ length: n }, () => {
    const e = el('div', 'abs', pai), tam = 8 + r() * 16;
    S(e, { width: tam, height: tam, borderRadius: '50%', background: cor });
    const a = 0.12 + r() * 0.7, lado = r() < 0.5 ? -1 : 1, v = 500 + r() * 1000;
    return { e, vx: lado * v * Math.cos(a), vy: -v * Math.sin(a), vida: 0.45 + r() * 0.4, tam };
  });
  return (t, t0, ox, oy) => {
    for (const p of ps) {
      const u = t - t0;
      if (!vis(p.e, u >= 0 && u < p.vida)) continue;
      const arr = (1 - Math.exp(-5 * u)) / 5;
      pintar(p.e, { x: ox + p.vx * arr - p.tam / 2, y: oy + p.vy * arr + 1500 * u * u - p.tam / 2, s: 1 - 0.6 * (u / p.vida), o: 1 - CURVAS.entQuad(u / p.vida) });
    }
  };
}

// rótulos dos ingredientes (DOM sobre o 3D, presos à posição projetada de cada item)
const rotulos = el('div', 'abs', tela);
const pilulas = DROPS.map((d) => { const p = el('div', 'abs mono', rotulos, d.nome); S(p, { fontSize: 28, padding: '12px 22px', borderRadius: '30px', background: '#fff', color: COR.tinta, boxShadow: '0 10px 30px rgba(0,0,0,.25)', whiteSpace: 'nowrap' }); return p; });

const T_ZOOM = [tc(10, 2), tc(11, 0)];
function cena3(t) {
  const emOvo = t >= tc(8) && t < tc(16), emRecuo = t >= tc(26);
  if (!vis(s3, emOvo || emRecuo)) { L2.canvas.style.display = 'none'; vis(rotulos, false); return; }
  s3.style.background = t < T_ZOOM[1] && t < tc(16) ? COR.papel : 'transparent';
  L2.seek(t);
  // matte: letras caindo (pivô na base), achatando no contato
  const zoom = CURVAS.entQuint(ent(t, ...T_ZOOM));
  const vL = mOvo.letras[1];
  mOvo.seek({
    abre: t >= T_ZOOM[1] || emRecuo ? 1 : 0, escala: Math.exp(Math.log(46) * zoom),
    ox: vL.x - vL.w * 0.22, oy: mOvo.base - mOvo.capa * 0.62,
    letra: (i) => {
      const q = LETRA_T[i], dy = t < q.t0 ? -3000 : -q.y(t);
      let sy = 1 + Math.min(0.14, Math.abs(velocidade(q.y, t)) / 30000) * (t < q.contatos[0] ? 1 : 0.3);
      q.contatos.forEach((c, k) => { sy -= 0.2 * 0.5 ** k * pancada(t, c, 0.3, 0.42); });
      return { dy, sy, sx: 1 / sy, r: (t < q.contatos[0] ? 6 * (i - 1) * (1 - ent(t, q.t0, q.contatos[0])) : 0) };
    },
  });
  const linhaU = CURVAS.saiExpo(ent(t, tc(8, 0), tc(8, 0) + 0.6));
  vis(chaoOvo, t < T_ZOOM[0] + 0.3 && emOvo);
  S(chaoOvo, { x: 35, y: mOvo.base + 6, width: 1010 * linhaU, o: 1 - ent(t, T_ZOOM[0], T_ZOOM[0] + 0.2) });
  LETRA_T.forEach((q, i) => poOvo[i](t, q.contatos[0], mOvo.letras[i].x, mOvo.base));
  const saiLeg = T_ZOOM[0] - 0.3;
  leg3a.revelar(t, [tc(9, 0)], { sai: saiLeg }); leg3b.revelar(t, [tc(9, 1)], { sai: saiLeg + 0.05 });
  S(fonte3, { x: (W - fonte3.offsetWidth) / 2, y: 1600, o: ent(t, tc(9, 2), tc(9, 2) + 0.3) * (1 - ent(t, saiLeg, saiLeg + 0.2)) });
  // rótulos do prato
  vis(rotulos, t >= tc(12) && t < tc(15, 3));
  if (t >= tc(12) && t < tc(15, 3)) {
    ITENS.forEach((it, i) => {
      const p = L2pos(it, 1.2), tp = it.q.contatos[0] + 0.12;
      const sc = Math.max(0, backSai(2)(ent(t, tp, tp + 0.4))) * (1 - CURVAS.entCub(ent(t, tc(15, 2), tc(15, 3))));
      pintar(pilulas[i], { x: p.x - pilulas[i].offsetWidth / 2, y: p.y - 70, s: sc, ox: '50%', oy: '100%' });
    });
  }
}

// ==========================================================================================
// 5. VIRADA (16 a 18): glitch controlado. "dieta da moda" falha, troca para "dura pouco" no meio
//    de um glitch e se parte em faixas antes do drop.
// ==========================================================================================
const s5 = el('div', 'abs', tela); S(s5, { width: W, height: H, background: COR.escuro, overflow: 'hidden' });
const palco5 = el('div', 'abs', s5); S(palco5, { width: W, height: H });
const txtA = el('div', 'abs disp', palco5, 'dieta<br>da moda'); S(txtA, { width: W, textAlign: 'center', y: 640, fontSize: 250, color: '#fff', lineHeight: '0.86' });
const txtB = el('div', 'abs disp', palco5, 'dura<br>pouco'); S(txtB, { width: W, textAlign: 'center', y: 640, fontSize: 270, color: COR.limao, lineHeight: '0.86' });
const sub5 = linhaMascara(s5, ['promete rápido'], { y: 1290, tam: 70, cls: 'mono', cor: 'rgba(255,255,255,.7)' });
const GLITCHES = [{ t: tc(16, 0), dur: 0.2, forca: 1 }, { t: tc(17, 0) - 0.06, dur: 0.18, forca: 0.85 }, { t: tc(17, 2), dur: 0.1, forca: 0.5 }];
const gl5 = glitch(palco5, GLITCHES);
GLITCHES.forEach((g) => som(g.t, 'glitch', { vol: 0.45 }));
// faixas: cópias do texto final recortadas em tiras que escorregam para lados opostos
const FAIXAS = 7;
const faixas = Array.from({ length: FAIXAS }, (_, i) => {
  const f = el('div', 'abs', s5); S(f, { width: W, height: H });
  const c = el('div', 'abs disp', f, 'dura<br>pouco'); S(c, { width: W, textAlign: 'center', y: 640, fontSize: 270, color: COR.limao, lineHeight: '0.86' });
  const a = 640 + i * (480 / FAIXAS), b = a + 480 / FAIXAS;
  f.style.clipPath = `inset(${a}px 0 ${H - b}px 0)`;
  return f;
});
const T_PARTE = tc(17, 3);
som(T_PARTE, 'swoosh_curto', { vol: 0.45 });
function cena5(t) {
  if (!vis(s5, t >= tc(16) && t < tc(18) + 0.5)) return;
  const troca = tc(17, 0) + 0.03;
  const partido = t >= T_PARTE;
  vis(palco5, !partido);
  vis(txtA, t < troca); vis(txtB, t >= troca);
  // respiro: o texto se aproxima devagar (a câmera não para nem na pausa)
  S(palco5, { s: 1 + 0.03 * ent(t, tc(16), tc(18)), transformOrigin: '50% 45%' });
  gl5.seek(t);
  sub5.revelar(t, [tc(16, 2)], { sai: tc(17, 0) - 0.1 });
  faixas.forEach((f, i) => {
    vis(f, partido);
    if (!partido) return;
    const u = CURVAS.entCub(ent(t, T_PARTE + i * 0.018, T_PARTE + 0.36 + i * 0.018));
    pintar(f, { x: (i % 2 ? 1 : -1) * 1300 * u, y: 0, vx: (i % 2 ? 1 : -1) * 4000 * (u > 0 && u < 1) });
  });
}

// ==========================================================================================
// 6. DROP (18 a 22): uma cena por compasso, cada uma entrando com uma varrida diferente.
//    iris -> gráfico 3D; diagonal -> número rolando; persiana -> halter 3D; barra -> checklist.
// ==========================================================================================
const s6 = el('div', 'abs', tela); S(s6, { width: W, height: H });
const P = [0, 1, 2, 3].map(() => { const p = el('div', 'abs', s6); S(p, { width: W, height: H, overflow: 'hidden' }); return p; });
S(P[0], { background: COR.limao }); S(P[1], { background: COR.papel }); S(P[2], { background: COR.escuro }); S(P[3], { background: COR.azul });
const T6 = [tc(18), tc(19), tc(20), tc(21)];
const DIAS = [0.62, 0.84, 0.55, 1.0, 0.92, 0.71, 1.04];   // fração da meta (fictício)
const T_BARRAS = DIAS.map((_, i) => tc(18, 0.5) + i * BAT / 2);
const L3 = camadaFX({
  pai: P[0], fov: 30, fundo: COR.limao, ini: T6[0], fim: T6[3] + 0.5, tom: false, bloom: { forca: 0.8, raio: 0.55, limiar: 0.8 },
  montar: ({ cena, camera, bloom }) => {
    cena.add(new THREE.HemisphereLight('#ffffff', '#445500', 1.1));
    const luz = new THREE.DirectionalLight('#ffffff', 2.4); luz.position.set(4, 8, 6); cena.add(luz);
    const recorte = new THREE.DirectionalLight(COR.limao, 3); recorte.position.set(-5, 3, -6); cena.add(recorte);
    const grafico = new THREE.Group(); cena.add(grafico);
    const barras = DIAS.map((v, i) => {
      const g = new RoundedBoxGeometry(0.46, 1, 0.46, 4, 0.1); g.translate(0, 0.5, 0);
      const bate = v >= 1;
      const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: bate ? COR.azul : '#17171b', roughness: 0.35, emissive: bate ? COR.azul : '#000', emissiveIntensity: bate ? 0.6 : 0 }));
      m.position.x = (i - 3) * 0.6; grafico.add(m);
      return m;
    });
    const meta = new THREE.Mesh(new THREE.BoxGeometry(4.4, 0.035, 0.035), new THREE.MeshBasicMaterial({ color: new THREE.Color('#ffffff').multiplyScalar(2), toneMapped: false }));
    meta.position.set(0, 3, 0.3); grafico.add(meta);
    const base = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.08, 1.0), new THREE.MeshStandardMaterial({ color: '#b9db2f' })); base.position.y = -0.04; grafico.add(base);
    const hal = halter(1.6); cena.add(hal.grupo);
    const faisca = particulas(220, { cor: COR.limao, tam: 0.06, semente: 12 }); cena.add(faisca.pontos);
    return (t) => {
      const noGrafico = t < T6[2];
      grafico.visible = noGrafico; hal.grupo.visible = !noGrafico; faisca.pontos.visible = !noGrafico;
      cena.background.set(noGrafico ? COR.limao : COR.escuro);
      bloom.threshold = noGrafico ? 1.2 : 0.85; bloom.strength = noGrafico ? 0 : 0.5;   // no fundo limão o brilho lavaria tudo
      if (noGrafico) {
        barras.forEach((b, i) => {
          const u = ent(t, T_BARRAS[i], T_BARRAS[i] + 0.5);
          const h = 3 * DIAS[i] * Math.max(0.001, backSai(1.6)(u)) * (1 + 0.04 * pancada(t, T_BARRAS[i] + 0.5, 0.4, 0.4));
          b.scale.set(1, h, 1);
        });
        meta.scale.x = Math.max(0.001, CURVAS.saiExpo(ent(t, tc(18, 0.2), tc(18, 1))));
        const a = lerp(-0.22, 0.18, ent(t, T6[0], T6[1] + 0.4));
        camera.position.set(Math.sin(a) * 17, 2.4, Math.cos(a) * 17); camera.up.set(0, 1, 0); camera.lookAt(0, 1.45, 0);
      } else {
        const u = t - T6[2];
        hal.grupo.position.set(0, -0.45 * 1.6, 0);
        hal.corpo.rotation.set(0.5 + 0.3 * Math.sin(u * 1.4), u * 1.2 + 2.4 * CURVAS.saiExpo(ent(t, tc(20, 2), tc(20, 2) + 0.7)), 0.35);
        camera.position.set(0, 0.8, 12.5 - 0.6 * u); camera.up.set(0, 1, 0); camera.lookAt(0, 0, 0);
        faisca.mover(t, ([a, b, c, d]) => { const ang = a * 6.283 + u * (0.6 + d), r = 2.2 + b * 2.4; return [Math.cos(ang) * r, (c - 0.5) * 4 + 0.2 * Math.sin(u * 3 + d * 9), Math.sin(ang) * r - 1]; });
      }
    };
  },
});
// P1: rótulos
const p1t = linhaMascara(P[0], ['proteína', 'na semana'], { y: 210, tam: 96 });
const p1m = el('div', 'abs mono', P[0], 'meta'); S(p1m, { x: 80, y: 520, fontSize: 30, color: COR.tinta });
const p1d = el('div', 'abs mono', P[0], 'S&nbsp;&nbsp;&nbsp;T&nbsp;&nbsp;&nbsp;Q&nbsp;&nbsp;&nbsp;Q&nbsp;&nbsp;&nbsp;S&nbsp;&nbsp;&nbsp;S&nbsp;&nbsp;&nbsp;D'); S(p1d, { width: W, textAlign: 'center', y: 1500, fontSize: 34, color: COR.tinta });
T_BARRAS.forEach((t, i) => som(t + 0.05, 'pop_tom', { f: PENTA[2 + Math.round(DIAS[i] * 6)], vol: 0.3 }));
// P2: número que rola
const p2 = el('div', 'abs', P[1]); S(p2, { width: W, height: H });
const rolo = el('div', 'abs', p2); S(rolo, { x: 150, y: 480, width: 420, height: 720, overflow: 'hidden' });
const coluna = el('div', 'abs disp', rolo, [1, 2, 3, 4, 5, 6, 7].map((n) => `<div style="height:720px;line-height:720px">${n}</div>`).join(''));
S(coluna, { width: 420, textAlign: 'center', fontSize: 640 });
const barra7 = el('div', 'abs disp', p2, '/7'); S(barra7, { x: 560, y: 760, fontSize: 380, color: COR.azul });
const p2t = linhaMascara(p2, ['dias', ['no plano', 'serif']], { y: 1240, tam: 130, x: 160 });
const lider = el('div', 'abs', s6); S(lider, { width: 70, height: H * 1.3, background: COR.limao });
const T_ROLA = [1, 2, 3, 4, 5, 6].map((k) => tc(19, 0.4) + k * BAT / 3);
T_ROLA.forEach((t, i) => som(t, 'tecla', { vol: 0.22 + 0.03 * i }));
som(T6[1], 'chicote', { vol: 0.45 });
// P3: texto
const p3t = linhaMascara(P[2], ['treino'], { y: 1380, tam: 210, cor: '#fff' });
const p3s = linhaMascara(P[2], [['que rende', 'serif']], { y: 1590, tam: 150, cor: COR.limao });
som(T6[2], 'swoosh_curto', { vol: 0.4 }); som(tc(20, 2), 'brilho_passa', { vol: 0.35 });
// P4: checklist com brilho nos checks
const p4 = ['proteína', 'treino', 'sono'].map((txt, i) => {
  const lin = el('div', 'abs', P[3]); S(lin, { x: 110, y: 560 + i * 260, width: 860, height: 200 });
  const box = el('div', 'abs', lin); S(box, { width: 150, height: 150, y: 25, borderRadius: '40px', background: 'rgba(255,255,255,.16)' });
  const ok = el('div', 'abs', lin, icone('check', COR.tinta)); S(ok, { width: 150, height: 150, y: 25, borderRadius: '40px', background: COR.limao, display: 'flex', alignItems: 'center', justifyContent: 'center' });
  ok.firstChild.style.cssText = 'width:96px;height:96px';
  const tx = el('div', 'abs disp', lin, txt); S(tx, { x: 200, y: 40, fontSize: 130, color: '#fff' });
  return { lin, ok, tx, t: tc(21, 1 + i * 0.75) };
});
p4.forEach((c) => som(c.t, 'check', { vol: 0.45 }));
som(T6[3], 'whoosh', { vol: 0.35 });
function cena6(t) {
  if (!vis(s6, t >= T6[0] && t < tc(22))) { L3.canvas.style.display = 'none'; return; }
  // o canvas 3D mora no painel que está usando
  const dono = t < T6[2] ? P[0] : P[2];
  if (L3.canvas.parentNode !== dono) dono.insertBefore(L3.canvas, dono.firstChild);
  L3.seek(t);
  P.forEach((p, i) => vis(p, t >= T6[i] && t < (T6[i + 1] ?? tc(22)) + 0.5));
  cortina.iris(P[0], CURVAS.saiQuart(ent(t, T6[0], T6[0] + 0.42)));
  const xd = cortina.diagonal(P[1], CURVAS.ioCub(ent(t, T6[1], T6[1] + 0.4)), 16);
  vis(lider, t >= T6[1] && t < T6[1] + 0.42);
  S(lider, { x: xd - 35, y: -150, r: 16, transformOrigin: '50% 100%' });
  cortina.persiana(P[2], CURVAS.saiQuart(ent(t, T6[2], T6[2] + 0.45)), 9);
  cortina.barra(P[3], CURVAS.saiQuint(ent(t, T6[3], T6[3] + 0.38)), 'baixo');
  // P1
  p1t.revelar(t, [tc(18, 0.25), tc(18, 0.5)]);
  S(p1m, { x: 80, y: 560, o: ent(t, tc(18, 1), tc(18, 1.3)) });
  S(p1d, { y: 1430, o: ent(t, tc(18, 1), tc(18, 1.5)) });
  // P2: rolo de 1 a 7 com catraca (cada número para com um tranco)
  let k = 0; T_ROLA.forEach((tr) => { k += CURVAS.saiQuart(ent(t, tr, tr + BAT / 3)); });
  const tranco = T_ROLA.reduce((a, tr) => a + pancada(t, tr + BAT / 3 * 0.8, 0.25, 0.4), 0);
  S(coluna, { y: -720 * k + 18 * tranco });
  pintar(barra7, { x: 560, y: 760, o: ent(t, tc(19, 0.3), tc(19, 0.6)) });
  p2t.revelar(t, [tc(19, 2), tc(19, 2.5)]);
  // P3
  p3t.revelar(t, [tc(20, 1)]); p3s.revelar(t, [tc(20, 1.5)]);
  // P4: check pula com mola e acende
  p4.forEach((c) => {
    const s = Math.max(0, backSai(2.2)(ent(t, c.t, c.t + 0.4)));
    pintar(c.ok, { y: 25, s, r: -30 * (1 - molaZ(0.5)(ent(t, c.t, c.t + 0.8))), ox: '50%', oy: '50%' });
    c.ok.style.filter = brilho(COR.limao, 30, 1.4 * Math.exp(-3 * Math.max(0, t - c.t)) * (t >= c.t) + 0.3 * (t >= c.t));
    pintar(c.tx, { x: 200 + 30 * (1 - CURVAS.saiExpo(ent(t, c.t, c.t + 0.5))), y: 40, o: 0.45 + 0.55 * ent(t, c.t, c.t + 0.2) });
  });
}

// ==========================================================================================
// 7. CONSTÂNCIA (22 a 26): letras 3D (em camadas) saltam em semicolcheias; a câmera percorre a
//    palavra rente e, no fim, mergulha pelo miolo do O. Do outro lado, a gema (corte casado).
// ==========================================================================================
const PALAVRA = [...'CONSTÂNCIA'];
const T7 = tc(22);
const L4 = camadaFX({
  ini: T7, fim: tc(26), fov: 32, fundo: COR.escuro, tom: false, bloom: { forca: 0.4, raio: 0.35, limiar: 0.93 },
  montar: ({ cena, camera }) => {
    const tam = 1.5;
    const letras = PALAVRA.map((ch) => texto3d(ch, { tam, camadas: 30, profundidade: 0.42, brilhoFrente: 1.0 }));
    const total = letras.reduce((a, l) => a + l.avanco, 0) + 0.06 * (letras.length - 1);
    let x = -total / 2;
    letras.forEach((l, i) => { l.x = x + l.avanco / 2; x += l.avanco + 0.06; l.t = T7 + 0.03 + i * BAT / 4; cena.add(l.grupo); });
    const O = letras[1];
    const oX = O.x + O.centro.x, oY = O.centro.y;
    const gema = new THREE.Mesh(new THREE.CircleGeometry(1.1, 64), new THREE.MeshBasicMaterial({ color: new THREE.Color('#ffae1a').multiplyScalar(1.05) }));
    gema.position.set(oX, oY, -3.2); cena.add(gema);
    const faisca = particulas(300, { cor: '#fff3c4', tam: 0.05, semente: 5 }); cena.add(faisca.pontos);
    const piso = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: '#141418', roughness: 0.3, metalness: 0.6 }));
    piso.rotation.x = -Math.PI / 2; piso.position.y = -0.95; cena.add(piso);
    cena.add(new THREE.HemisphereLight('#ffffff', '#000', 0.5));
    return (t) => {
      letras.forEach((l, i) => {
        const u = ent(t, l.t, l.t + 0.5), m = molaZ(0.5)(u);
        l.grupo.position.set(l.x, lerp(-2.2, 0, m), 0);
        l.grupo.scale.set(1, Math.max(0.01, m), Math.max(0.02, CURVAS.saiExpo(u)));
        l.grupo.rotation.x = 0.9 * (1 - m);
        l.grupo.visible = t >= l.t;
      });
      // trilho da câmera: rente da esquerda para a direita, depois de frente para o O e através dele
      const passeio = CURVAS.ioSeno(ent(t, T7, tc(24, 2)));
      const vira = CURVAS.ioCub(ent(t, tc(24, 2), tc(25, 2)));
      const mergulho = CURVAS.entQuint(ent(t, tc(25, 2), tc(26)));
      const px = lerp(-total / 2 - 0.5, total / 2 - 0.3, passeio), alvoX = lerp(-total / 2 + 1.8, total / 2 - 1.6, passeio);
      const p1 = [px, -0.3 + 0.5 * passeio, 7.2 + 0.4 * passeio], a1 = [alvoX, 0.1, 0];
      const p2 = [oX, oY, 6.5], a2 = [oX, oY, 0];
      const cam = [0, 1, 2].map((k) => lerp(p1[k], p2[k], vira));
      cam[2] = lerp(cam[2], -2.85, mergulho);
      camera.position.set(...cam);
      const alvo = [0, 1, 2].map((k) => lerp(a1[k], a2[k], vira));
      alvo[2] = lerp(alvo[2], -3.2, mergulho);
      camera.up.set(Math.sin(0.12 * (1 - vira) * Math.sin(t)), 1, 0);
      camera.lookAt(...alvo);
      gema.visible = vira > 0.3;
      faisca.mover(t, ([a, b, c, d]) => [(a - 0.5) * 18, (b - 0.5) * 6 + 0.15 * Math.sin(t * (1 + d) + a * 9), (c - 0.5) * 10]);
    };
  },
});
const rot7 = linhaMascara(tela, ['o que dá resultado:'], { y: 260, tam: 40, cls: 'mono', cor: 'rgba(255,255,255,.75)' });
PALAVRA.forEach((_, i) => som(T7 + 0.03 + i * BAT / 4, 'tecla', { vol: 0.22, pan: (i / 9) * 1.2 - 0.6 }));
som(tc(25, 2), 'whoosh', { vol: 0.5 });

// ==========================================================================================
// 9. FECHO (30 a 32): título com brilho por cima da mesa vista de cima.
// ==========================================================================================
const s9 = el('div', 'abs', tela); S(s9, { width: W, height: H });
const veu = el('div', 'abs', s9); S(veu, { width: W, height: H, background: 'linear-gradient(180deg, rgba(13,13,17,0) 35%, rgba(13,13,17,.82) 78%)' });
const fec1 = linhaMascara(s9, ['movimento'], { y: 1240, tam: 180, cor: '#fff' });
const fec2 = linhaMascara(s9, [['com', 'serif'], ['intenção', 'serif']], { y: 1430, tam: 170, cor: COR.limao, gap: 0.2 });
const fec3 = el('div', 'abs mono', s9, 'feito em código · 60 quadros por segundo'); S(fec3, { y: 1700, fontSize: 28, color: 'rgba(255,255,255,.6)' });
const leg8a = linhaMascara(s9, ['tudo junto,'], { y: 1500, tam: 140, cor: '#fff' });
const leg8b = linhaMascara(s9, [['todo dia', 'serif']], { y: 1660, tam: 130, cor: COR.limao });
[tc(30, 0), tc(30, 2), tc(30, 3)].forEach((t, i) => som(t + 0.02, 'pop', { vol: 0.22 }));
som(tc(28, 2), 'tecla', { vol: 0.25 });
function cena9(t) {
  if (!vis(s9, t >= tc(28))) return;
  S(veu, { o: ent(t, tc(29, 2), tc(30)) });
  leg8a.revelar(t, [tc(28, 2)], { sai: tc(29, 3) }); leg8b.revelar(t, [tc(28, 3)], { sai: tc(29, 3) + 0.05 });
  leg8a.caixa.style.textShadow = leg8b.caixa.style.textShadow = '0 6px 30px rgba(0,0,0,.35)';
  fec1.revelar(t, [tc(30, 0)]);
  fec2.revelar(t, [tc(30, 2), tc(30, 3)]);
  fec2.caixa.style.filter = brilho(COR.limao, 26, 0.9 * ent(t, tc(30, 3), tc(31)) + 0.25 * Math.sin(t * 4) * (t > tc(31)));
  S(fec3, { x: (W - fec3.offsetWidth) / 2, y: 1700, o: ent(t, tc(31, 0), tc(31, 0.5)) });
}

// ==========================================================================================
// Camadas de acabamento: flash no drop, grão no vídeo inteiro, escurecimento no fim.
// ==========================================================================================
const flash = el('div', 'abs', tela); S(flash, { width: W, height: H, background: '#fff', pointerEvents: 'none' });
const gr = grao(tela, { forca: 0.07 });
const preto = el('div', 'abs', tela); S(preto, { width: W, height: H, background: '#000' });

function seek(t) {
  L1.seek(t);
  cena2(t);
  cena3(t);
  cena5(t);
  cena6(t);
  L4.seek(t);
  vis(rot7.caixa, t >= T7 && t < tc(25));
  rot7.revelar(t, [T7 + 0.6], { sai: tc(24, 2) });
  cena9(t);
  S(flash, { o: 0.9 * (1 - ent(t, tc(18), tc(18) + 0.18)) * (t >= tc(18)) });
  gr.seek(t, t >= tc(16) && t < tc(18) ? 0.12 : 0.07);
  S(preto, { o: ent(t, 59.55, 60) });
}

montar({ modelos: [{ seek, cues: sons }], legenda: false, musica: {} });
}
