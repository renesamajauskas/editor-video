// Efeitos sonoros sintetizados em código (sem arquivos de áudio), para as marcas window.CUES das cenas.
// sintetizar(cues, duracao) devolve um WAV estéreo de 48 kHz, 16 bits; cada cue é {t, tipo, vol, pan, f}.
// O tipo é um nome de SONS (abaixo). Volumes baixos: ficam por baixo da fala.
// Em vez de tipo, um cue pode ter arquivo: um som baixado, com o caminho a partir da raiz do projeto
// (ex.: 'assets/sound-effects/kenney-impact-sounds/Audio/impactWood_heavy_000.ogg'; qualquer formato que o FFmpeg leia).
//
// Para ouvir todos: node editor/motion/sfx.mjs --exportar (grava em assets/sound-effects/codigo)
//   grava um .wav por som, um catalogo.wav com todos em sequência e o catalogo.md com os tempos.

import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');   // raiz do projeto

const SR = 48000;
const TAU = 2 * Math.PI;

function ruido(semente) {
  let s = semente >>> 0;
  return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 2147483648 - 1;
}

// Filtro biquad (RBJ): tipo 'lp' passa-baixa, 'hp' passa-alta, 'bp' passa-faixa. Processa no lugar.
function biquad(x, tipo, f, q = 0.7) {
  const w = TAU * f / SR, cw = Math.cos(w), al = Math.sin(w) / (2 * q);
  let [b0, b1, b2] = tipo === 'lp' ? [(1 - cw) / 2, 1 - cw, (1 - cw) / 2] : tipo === 'hp' ? [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2] : [al, 0, -al];
  const a0 = 1 + al, a1 = -2 * cw, a2 = 1 - al;
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < x.length; i++) {
    const y = (b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0;
    x2 = x1; x1 = x[i]; y2 = y1; y1 = y; x[i] = y;
  }
  return x;
}

// Cria um som de `seg` segundos a partir de f(t, i) -> amostra.
const gerar = (seg, f) => { const a = new Float32Array(Math.ceil(seg * SR)); for (let i = 0; i < a.length; i++) a[i] = f(i / SR, i); return a; };
const somar = (dest, src, t0, g = 1) => { const o = Math.round(t0 * SR); for (let i = 0; i < src.length && o + i < dest.length; i++) if (o + i >= 0) dest[o + i] += src[i] * g; return dest; };
const u = (r) => (r() + 1) / 2;                      // sorteio de 0 a 1 (r() dá ruído de -1 a 1)
const ruidoFiltrado = (r, seg, tipo, f, q) => biquad(gerar(seg, () => r()), tipo, f, q);
const env = (t, ataque, decai) => Math.min(1, t / ataque) * Math.exp(-t / decai);
// Sino: parciais inarmônicas (como metal), cada uma com seu decaimento.
const sino = (f, seg, parciais = [[1, 1, 1], [2.76, 0.5, 0.6], [5.4, 0.25, 0.35], [8.9, 0.12, 0.2]]) =>
  gerar(seg, (t) => parciais.reduce((s, [m, a, d]) => s + Math.sin(TAU * f * m * t) * a * Math.exp(-t / (seg * d * 0.5)), 0) * Math.min(1, t / 0.002));

// Cada som: {desc, gerar(r) -> Float32Array mono}. Os cinco primeiros são os originais das cenas.
export const SONS = {
  // --- ambiente e comida ---
  brasa: { desc: 'chiado de carne na brasa com estalos (dur s, padrão 8)', gerar: (r, c = {}) => { const d = c.dur ?? 8, a = biquad(biquad(gerar(d, () => r()), 'hp', 2500), 'lp', 9000);
    for (let i = 0; i < a.length; i++) { const t = i / SR; a[i] *= 0.07 * (0.75 + 0.25 * Math.sin(t * 1.3) * Math.sin(t * 0.7 + 1)) * Math.min(1, t / 0.5, (d - t) / 0.5); }
    for (let k = 0; k < d * 9; k++) { const t = u(r) * d, s2 = gerar(0.012, (x) => r() * Math.exp(-x * 500)); somar(a, s2, t, 0.25 * u(r)); } return a; } },
  mordida: { desc: 'mordida em carne tostada (estalo crocante curto)', gerar: (r) => { const a = biquad(gerar(0.16, () => r()), 'bp', 1800, 0.9);
    for (let i = 0; i < a.length; i++) { const t = i / SR; a[i] *= env(t, 0.002, 0.04) * 0.9 + (r() > 0.93 ? 0.5 * Math.exp(-t * 30) : 0); } return a; } },
  mastigar: { desc: 'mastigando de boca fechada (dur s): batidas abafadas a ~3 por segundo', gerar: (r, c = {}) => { const d = c.dur ?? 1.5, a = new Float32Array(Math.ceil(d * SR));
    for (let t = 0.05; t < d - 0.1; t += 0.3 + 0.06 * u(r)) { const g = biquad(gerar(0.14, () => r()), 'lp', 700); for (let i = 0; i < g.length; i++) g[i] *= env(i / SR, 0.015, 0.035) * 1.2; somar(a, g, t);
      const m = biquad(gerar(0.05, () => r()), 'bp', 2600, 2); for (let i = 0; i < m.length; i++) m[i] *= Math.exp(-i / SR * 80) * 0.15; somar(a, m, t + 0.04); }
    return a; } },
  passarinho: { desc: 'passarinho distante (2 ou 3 piados)', gerar: (r) => { const a = new Float32Array(Math.ceil(1.0 * SR)), n = 2 + (u(r) > 0.5 ? 1 : 0), f0 = 3200 + 900 * u(r);
    for (let k = 0; k < n; k++) { let fase = 0; const p = gerar(0.09, (t) => { fase += TAU * (f0 + 1600 * Math.sin(Math.PI * t / 0.09)) / SR; return Math.sin(fase) * Math.sin(Math.PI * t / 0.09) * 0.12; }); somar(a, p, k * 0.14); }
    return a; } },
  vento: { desc: 'ar de quintal ao fundo (dur s)', gerar: (r, c = {}) => { const d = c.dur ?? 8, a = biquad(biquad(gerar(d, () => r()), 'lp', 500), 'hp', 80);
    for (let i = 0; i < a.length; i++) { const t = i / SR; a[i] *= 0.18 * (0.6 + 0.4 * Math.sin(t * 0.8) ** 2) * Math.min(1, t / 0.8, (d - t) / 0.8); } return a; } },
  risadinha: { desc: 'risada abafada ao fundo, "ha-ha-ha" (sintética, usar baixo)', gerar: (r) => { const a = new Float32Array(Math.ceil(1.2 * SR));
    for (let k = 0; k < 4; k++) { let fase = 0; const f0 = 210 - k * 12, dur = 0.16;
      const h = gerar(dur, (t) => { fase += TAU * f0 * (1 + 0.08 * Math.sin(Math.PI * t / dur)) / SR; const v = Math.sin(fase) + 0.5 * Math.sin(2 * fase) + 0.3 * Math.sin(3 * fase) + 0.4 * r(); return v * Math.sin(Math.PI * t / dur) ** 2 * 0.12; });
      somar(a, biquad(biquad(h, 'bp', 800, 0.8), 'lp', 3000), k * 0.22, 2.2); }
    return a; } },
  click: { desc: 'estalo curto e agudo (item que entra, check)', gerar: () => gerar(0.06, (t) => Math.sin(TAU * 2200 * t) * Math.exp(-t * 110) * 0.35) },
  pop: { desc: 'pop com o tom subindo (palavra que salta)', gerar: () => gerar(0.14, (t) => Math.sin(TAU * (500 + 1400 * t) * t) * Math.exp(-t * 28) * 0.30) },
  whoosh: { desc: 'ar passando (transição de cena)', gerar: (r) => { let b = 0; return gerar(0.45, (t) => { b += 0.18 * (r() - b); return b * Math.sin(Math.PI * Math.min(1, t / 0.45)) ** 2 * 1.4; }); } },
  thump: { desc: 'pancada grave (impacto, carimbo)', gerar: () => gerar(0.40, (t) => Math.sin(TAU * (110 - 70 * t) * t) * Math.exp(-t * 11) * 0.55) },
  risco: { desc: 'risco de caneta (riscar um item)', gerar: (r) => gerar(0.22, (t) => r() * Math.exp(-((t - 0.09) ** 2) / 0.003) * 0.18) },

  dinheiro: { desc: 'caixa registradora "ka-ching": mecanismo, sino e moedas', gerar: (r) => {
    const s = new Float32Array(Math.ceil(1.4 * SR));
    somar(s, biquad(gerar(0.08, (t) => r() * Math.exp(-t * 60)), 'bp', 900, 1.2), 0, 0.6);           // "ka": a gaveta
    somar(s, gerar(0.12, (t) => Math.sin(TAU * (160 - 300 * t) * t) * Math.exp(-t * 35)), 0, 0.35);
    somar(s, sino(2093, 1.2), 0.07, 0.22); somar(s, sino(3136, 1.0), 0.075, 0.14);                    // "ching"
    for (let k = 0; k < 7; k++) somar(s, sino(4200 + u(r) * 3000, 0.25, [[1, 1, 1], [2.3, 0.4, 0.5]]), 0.1 + k * 0.035 + u(r) * 0.02, 0.05);
    return s; } },
  moedas: { desc: 'moedas tilintando', gerar: (r) => { const s = new Float32Array(Math.ceil(0.9 * SR));
    for (let k = 0; k < 12; k++) somar(s, sino(3800 + u(r) * 3500, 0.3, [[1, 1, 1], [2.3, 0.5, 0.5], [3.9, 0.2, 0.3]]), k * 0.045 + u(r) * 0.03, 0.09 * (1 - k / 14));
    return s; } },
  coracao: { desc: 'batida de coração (tum-tum)', gerar: (r) => { const s = new Float32Array(Math.ceil(0.7 * SR));
    const bat = (f, g) => biquad(gerar(0.25, (t) => (Math.sin(TAU * (f + 40 * Math.exp(-t * 30)) * t) + 0.3 * r()) * env(t, 0.006, 0.07)), 'lp', 180, 0.8);
    somar(s, bat(55, 1), 0, 0.9); somar(s, bat(48, 0.7), 0.19, 0.6); return s; } },
  bater_porta: { desc: 'batidas na porta (toc-toc-toc)', gerar: (r) => { const s = new Float32Array(Math.ceil(0.8 * SR));
    const toc = () => { const a = gerar(0.12, (t) => (Math.sin(TAU * 190 * t) * 0.8 + r() * 0.6) * env(t, 0.001, 0.025)); return biquad(biquad(a, 'bp', 520, 1.4), 'lp', 2500); };
    [0, 0.17, 0.34].forEach((t0, k) => somar(s, toc(), t0, k === 2 ? 1.1 : 0.9)); return s; } },
  porta_batendo: { desc: 'porta batendo forte', gerar: (r) => { const s = new Float32Array(Math.ceil(1.0 * SR));
    somar(s, gerar(0.5, (t) => Math.sin(TAU * (70 + 60 * Math.exp(-t * 25)) * t) * env(t, 0.002, 0.12)), 0, 0.9);
    somar(s, biquad(gerar(0.15, (t) => r() * env(t, 0.001, 0.03)), 'bp', 900, 0.8), 0, 0.8);
    for (let k = 0; k < 6; k++) somar(s, biquad(gerar(0.04, (t) => r() * Math.exp(-t * 120)), 'bp', 2500 + u(r) * 2000, 2), 0.06 + k * 0.05 + u(r) * 0.02, 0.18 * (1 - k / 7));
    return s; } },
  passos: { desc: 'quatro passos (calcanhar e ponta)', gerar: (r) => { const s = new Float32Array(Math.ceil(2.0 * SR));
    const pisada = () => biquad(gerar(0.18, (t) => (Math.sin(TAU * 95 * t) * 0.7 + r() * 0.8) * env(t, 0.002, 0.03)), 'lp', 1400);
    for (let k = 0; k < 4; k++) { const t0 = k * 0.46 + u(r) * 0.03; somar(s, pisada(), t0, 0.8); somar(s, pisada(), t0 + 0.07, 0.4); }
    return s; } },
  estatica_tv: { desc: 'TV fora do ar / sintonizando (chiado, assobios e zumbido)', gerar: (r) => {
    const seg = 1.4, s = biquad(gerar(seg, () => r()), 'bp', 3000, 0.4);
    let fase = 0;
    for (let i = 0; i < s.length; i++) {
      const t = i / SR, porta = Math.floor(t / 0.035), corte = (Math.sin(porta * 12.9898) * 43758.5453) % 1;
      fase += TAU * (500 + 2300 * (0.5 + 0.5 * Math.sin(t * 5.3)) ) / SR;               // assobio de sintonia
      s[i] = (s[i] * (Math.abs(corte) > 0.25 ? 0.5 : 0.15) + 0.12 * Math.sin(fase) * (Math.sin(t * 9) > 0.2) + 0.08 * Math.sin(TAU * 60 * t))
        * Math.min(1, t / 0.02, (seg - t) / 0.05);
    }
    return s; } },
  glitch: { desc: 'falha digital (gagueira eletrônica)', gerar: (r) => { const s = new Float32Array(Math.ceil(0.5 * SR));
    for (let k = 0; k < 9; k++) { const f = 200 + u(r) * 2200, d = 0.02 + u(r) * 0.04;
      somar(s, gerar(d, (t) => (Math.sin(TAU * f * t) > 0 ? 1 : -1) * 0.3 + (Math.floor(t * 4000) % 2 ? r() * 0.3 : 0)), k * 0.05 + u(r) * 0.01, 0.5); }
    return biquad(s, 'lp', 5500); } },
  ding: { desc: 'notificação (ding)', gerar: () => { const s = sino(1318, 0.9, [[1, 1, 1], [1.5, 0.35, 0.7], [2.0, 0.2, 0.5]]); for (let i = 0; i < s.length; i++) s[i] *= 0.35; return s; } },
  sucesso: { desc: 'acerto / conquista (arpejo brilhante)', gerar: () => { const s = new Float32Array(Math.ceil(1.2 * SR));
    [1047, 1319, 1568, 2093].forEach((f, k) => somar(s, sino(f, 0.8, [[1, 1, 1], [2, 0.3, 0.6], [3, 0.12, 0.4]]), k * 0.075, 0.16)); return s; } },
  festa: { desc: 'língua-de-sogra de festa (comemoração, "yay")', gerar: (r) => { let fase = 0; const s = gerar(0.75, (t) => {
      const f = 470 * (1 + 0.12 * Math.min(1, t / 0.15)) * (1 + 0.012 * Math.sin(TAU * 7 * t)); fase += TAU * f / SR;
      return ((fase / TAU) % 1 * 2 - 1) * 0.25 * Math.min(1, t / 0.03, (0.75 - t) / 0.08) + r() * 0.03; });
    return biquad(biquad(s, 'lp', 3200), 'hp', 250); } },
  erro: { desc: 'erro / resposta errada (buzzer)', gerar: () => gerar(0.45, (t) => ((Math.sin(TAU * 140 * t) > 0 ? 1 : -1) + (Math.sin(TAU * 147 * t) > 0 ? 1 : -1)) * 0.09 * Math.min(1, t / 0.01, (0.45 - t) / 0.04)) },
  tictac: { desc: 'relógio (tic-tac)', gerar: () => { const s = new Float32Array(Math.ceil(1.1 * SR));
    const tic = (f) => biquad(gerar(0.03, (t) => Math.sin(TAU * f * t) * Math.exp(-t * 250)), 'hp', 800);
    somar(s, tic(3200), 0, 0.4); somar(s, tic(2300), 0.5, 0.4); return s; } },
  obturador: { desc: 'câmera fotográfica (clique do obturador)', gerar: (r) => { const s = new Float32Array(Math.ceil(0.35 * SR));
    const cl = () => biquad(gerar(0.03, (t) => r() * Math.exp(-t * 200)), 'bp', 3000, 1);
    somar(s, cl(), 0, 0.7); somar(s, biquad(gerar(0.09, (t) => r() * 0.2), 'bp', 1800, 2), 0.02, 0.4); somar(s, cl(), 0.11, 0.55); return s; } },
  digitacao: { desc: 'teclado digitando', gerar: (r) => { const s = new Float32Array(Math.ceil(1.0 * SR)); let t0 = 0;
    for (let k = 0; k < 9; k++) { somar(s, biquad(gerar(0.035, (t) => r() * Math.exp(-t * 160)), 'bp', 2400 + u(r) * 1500, 1.5), t0, 0.35 + u(r) * 0.15); t0 += 0.07 + u(r) * 0.06; }
    return s; } },
  sino: { desc: 'sino grande (marco, revelação)', gerar: () => { const s = sino(660, 2.4); for (let i = 0; i < s.length; i++) s[i] *= 0.3; return s; } },
  boom: { desc: 'explosão grave cinematográfica (drop)', gerar: (r) => { const s = gerar(2.0, (t) => Math.sin(TAU * (30 + 50 * Math.exp(-t * 6)) * t) * env(t, 0.005, 0.6) * 0.8);
    somar(s, biquad(gerar(1.2, (t) => r() * env(t, 0.003, 0.25)), 'lp', 900), 0, 0.5); return s; } },
  riser: { desc: 'subida de tensão (antes de uma revelação)', gerar: (r) => { const seg = 1.6, a = gerar(seg, () => r()); const b = biquad(biquad(Float32Array.from(a), 'hp', 1800), 'lp', 6000);
    biquad(a, 'lp', 900); let fase = 0;
    return gerar(seg, (t, i) => { const u = t / seg; fase += TAU * (200 + 1400 * u * u) / SR; return ((a[i] * (1 - u) + b[i] * u) * 0.5 + Math.sin(fase) * 0.12) * u ** 2.2; }); } },
  prato_reverso: { desc: 'prato de bateria tocado ao contrário: cresce e corta seco no fim (dur s, padrão 1,6; o corte cai em t + dur)', gerar: (r, c = {}) => {
    const seg = c.dur ?? 1.6, ruido = biquad(biquad(gerar(seg, () => r()), 'hp', 5200), 'hp', 5200);
    const metal = gerar(seg, (t) => [3150, 4730, 6210, 7940].reduce((s, f, k) => s + Math.sin(TAU * f * t + k) * 0.08, 0));
    const prato = gerar(seg, (t, i) => (ruido[i] * 0.8 + metal[i] * 0.5) * Math.exp(-t / (seg * 0.32)));
    return Float32Array.from(prato).reverse().map((v, i, a) => v * 0.55 * Math.min(1, (a.length - i) / (SR * 0.004))); } },
  bolha: { desc: 'bolha estourando (pop agudo e curto)', gerar: () => gerar(0.07, (t) => Math.sin(TAU * (300 + 9000 * t) * t) * Math.exp(-t * 60) * 0.35) },
  swoosh_curto: { desc: 'passada rápida (troca de texto)', gerar: (r) => biquad(gerar(0.22, (t) => r() * Math.sin(Math.PI * t / 0.22) ** 3 * 0.5), 'bp', 2200, 0.6) },
  tambor: { desc: 'rufar curto de tambor (antes de anunciar)', gerar: (r) => { const s = new Float32Array(Math.ceil(1.4 * SR));
    for (let k = 0; k < 24; k++) somar(s, biquad(gerar(0.08, (t) => (r() * 0.7 + Math.sin(TAU * 200 * t) * 0.3) * Math.exp(-t * 40)), 'bp', 1500, 0.8), k * 0.045, 0.12 + 0.2 * k / 24);
    somar(s, gerar(0.5, (t) => Math.sin(TAU * (90 - 40 * t) * t) * Math.exp(-t * 8)), 1.08, 0.7); return s; } },
  // Sons que seguem a cena. `f` é a frequência em Hz (as funções de motor.js escolhem as notas).
  pop_tom: { desc: 'pop afinado: sobe de nota a cada item de uma sequência', gerar: (r, c = {}) => gerar(0.14, (t) => Math.sin(TAU * (c.f ?? 523) * (t + 1.1 * t * t)) * env(t, 0.003, 0.035) * 0.28) },
  nota_sobe: { desc: 'nota clara, tipo marimba (valor subindo)', gerar: (r, c = {}) => { const f = c.f ?? 523; return gerar(0.55, (t) =>
    (Math.sin(TAU * f * t) + 0.28 * Math.sin(TAU * f * 2 * t) * Math.exp(-t * 14) + 0.16 * Math.sin(TAU * f * 3.98 * t) * Math.exp(-t * 40)) * env(t, 0.004, 0.13) * 0.24); } },
  nota_desce: { desc: 'nota abafada que escorrega para baixo (valor caindo)', gerar: (r, c = {}) => { const f = c.f ?? 330; let fase = 0; return biquad(gerar(0.6, (t) => {
    fase += TAU * f * (1 - 0.07 * Math.min(1, t / 0.25)) / SR; return (Math.sin(fase) + 0.22 * Math.sin(3 * fase)) * env(t, 0.012, 0.17) * 0.26; }), 'lp', 1100); } },
  virada: { desc: 'toque duplo discreto (o rumo mudou)', gerar: (r, c = {}) => { const f = c.f ?? 880, s = new Float32Array(Math.ceil(0.9 * SR));
    somar(s, sino(f, 0.7, [[1, 1, 1], [2, 0.2, 0.4]]), 0, 0.11); somar(s, sino(f * 0.75, 0.7, [[1, 1, 1], [2, 0.2, 0.4]]), 0.11, 0.11); return s; } },
  conclusao: { desc: 'acorde que resolve (fecho da ideia)', gerar: () => { const s = new Float32Array(Math.ceil(2.6 * SR));
    [261.63, 392.0, 523.25, 659.25, 1046.5].forEach((f, k) => somar(s, gerar(2.2, (t) => (Math.sin(TAU * f * t) + 0.15 * Math.sin(TAU * 2.003 * f * t)) * env(t, 0.015, 0.62)), k * 0.065, 0.085 - k * 0.008));
    return s; } },
  troca_sopro: { desc: 'sopro curto e baixo (a tela se reorganiza, sem informação nova)', gerar: (r, c = {}) => biquad(biquad(gerar(0.2, (t) => r() * Math.sin(Math.PI * t / 0.2) ** 2 * 0.22), 'lp', c.f ?? 1600), 'hp', 300) },
  troca_notas: { desc: 'duas notas suaves subindo (algo novo aparece)', gerar: () => { const s = new Float32Array(Math.ceil(0.6 * SR));
    [523.25, 783.99].forEach((f, k) => somar(s, gerar(0.4, (t) => Math.sin(TAU * f * t) * env(t, 0.008, 0.09)), k * 0.09, 0.14)); return s; } },
  // Efeitos de situação, comuns em vídeo. Entram só onde a cena ou o mapa de som pedem.
  check: { desc: 'check (feito, confirmado)', gerar: () => { const s = new Float32Array(Math.ceil(0.5 * SR));
    somar(s, gerar(0.05, (t) => Math.sin(TAU * 1800 * t) * Math.exp(-t * 120) * 0.25), 0, 1);
    somar(s, sino(1318.5, 0.35, [[1, 1, 1], [2, 0.25, 0.5]]), 0.04, 0.2); somar(s, sino(1975.5, 0.4, [[1, 1, 1], [2, 0.2, 0.5]]), 0.12, 0.24); return s; } },
  errou: { desc: 'buzina de programa de auditório (pã-pãã)', gerar: () => { const s = new Float32Array(Math.ceil(0.85 * SR));
    const pa = (seg, f) => biquad(gerar(seg, (t) => ([1, 1.008, 0.5].reduce((a, m) => a + ((f * m * t) % 1 * 2 - 1), 0) / 3) * Math.min(1, t / 0.008, (seg - t) / 0.03) * 0.34), 'lp', 1700, 0.9);
    somar(s, pa(0.17, 155), 0, 1); somar(s, pa(0.55, 146), 0.24, 1); return s; } },
  laser: { desc: 'disparo de laser de ficção', gerar: () => { let fase = 0; return gerar(0.28, (t) => { fase += TAU * (180 + 2400 * Math.exp(-t * 16)) / SR;
    return (Math.sin(fase) + 0.35 * Math.sign(Math.sin(fase * 1.5))) * env(t, 0.002, 0.075) * 0.28; }); } },
  tiro: { desc: 'tiro (estalo seco com eco curto)', gerar: (r) => { const s = new Float32Array(Math.ceil(1.0 * SR));
    somar(s, biquad(gerar(0.12, (t) => r() * Math.exp(-t * 55)), 'hp', 700), 0, 0.75);
    somar(s, biquad(gerar(0.35, (t) => r() * env(t, 0.001, 0.06)), 'lp', 1500), 0, 0.8);
    somar(s, gerar(0.25, (t) => Math.sin(TAU * (130 - 220 * t) * t) * env(t, 0.001, 0.05)), 0, 0.55);
    [[0.11, 0.16], [0.23, 0.09], [0.39, 0.05]].forEach(([t0, g]) => somar(s, biquad(gerar(0.3, (t) => r() * env(t, 0.004, 0.07)), 'lp', 900), t0, g * 2));
    for (let k = 0; k < s.length; k++) s[k] *= 0.65;
    return s; } },
  explosao: { desc: 'explosão com estilhaços', gerar: (r) => { const s = new Float32Array(Math.ceil(2.4 * SR));
    somar(s, gerar(2.0, (t) => Math.sin(TAU * (28 + 55 * Math.exp(-t * 5)) * t) * env(t, 0.004, 0.55)), 0, 0.55);
    somar(s, biquad(gerar(2.2, (t) => r() * env(t, 0.006, 0.4)), 'lp', 700), 0, 0.9);
    somar(s, biquad(gerar(0.3, (t) => r() * Math.exp(-t * 20)), 'bp', 1800, 0.5), 0, 0.5);
    for (let k = 0; k < 40; k++) { const t0 = 0.08 + u(r) ** 1.6 * 1.5; somar(s, biquad(gerar(0.03, (t) => r() * Math.exp(-t * 180)), 'bp', 700 + u(r) * 3500, 2), t0, 0.45 * Math.exp(-t0 * 1.5)); }
    for (let k = 0; k < s.length; k++) s[k] *= 0.6;
    return s; } },
  queda_desenho: { desc: 'assobio de queda de desenho animado, sumindo ao longe', gerar: (r) => { const seg = 2.0; let fase = 0;
    return gerar(seg, (t) => { const x = t / seg; fase += TAU * 1750 * 2 ** (-2.1 * x) * (1 + 0.012 * Math.sin(TAU * 6.5 * t)) / SR;
      return (Math.sin(fase) + 0.05 * r()) * Math.min(1, t / 0.03) * (1 - x) ** 1.4 * 0.34; }); } },
  boing: { desc: 'mola (boing)', gerar: () => { let fase = 0; return gerar(0.7, (t) => { fase += TAU * (140 + 260 * t + 110 * Math.exp(-t * 4) * Math.sin(TAU * 13 * t)) / SR;
    return (Math.sin(fase) + 0.3 * Math.sin(2 * fase)) * env(t, 0.004, 0.22) * 0.34; }); } },
  trombone_triste: { desc: 'trombone da decepção (uá uá uá uáááá)', gerar: () => { const s = new Float32Array(Math.ceil(2.3 * SR));
    const ua = (f, seg, treme) => { let fase = 0; const a = gerar(seg, (t) => { fase += f * (1 - 0.03 * t / seg + (treme ? 0.022 * Math.min(1, t * 3) * Math.sin(TAU * 5.5 * t) : 0)) / SR;
      return ((fase % 1) * 2 - 1) * Math.min(1, t / 0.04, (seg - t) / 0.07) * (0.45 + 0.55 * Math.sin(Math.PI * Math.min(1, t / 0.3))); }); return biquad(biquad(a, 'lp', 950, 1.6), 'lp', 1600); };
    [[233.1, 0, 0.36], [220, 0.42, 0.36], [207.7, 0.84, 0.36]].forEach(([f, t0, d]) => somar(s, ua(f, d), t0, 0.27)); somar(s, ua(196, 1.0, true), 1.26, 0.27); return s; } },
  suspense: { desc: 'tan tan taaan (revelação dramática)', gerar: () => { const s = new Float32Array(Math.ceil(2.4 * SR));
    const golpe = (fs, seg) => biquad(gerar(seg, (t) => fs.reduce((a, f) => a + ((f * t) % 1 * 2 - 1) + (((f * 1.006) * t) % 1 * 2 - 1), 0) / (fs.length * 2) * env(t, 0.012, seg * 0.45) * Math.min(1, (seg - t) / 0.05)), 'lp', 1500);
    somar(s, golpe([196, 293.7, 392], 0.22), 0, 0.4); somar(s, golpe([196, 293.7, 392], 0.22), 0.28, 0.4); somar(s, golpe([155.6, 220, 311.1, 370], 1.7), 0.6, 0.55); return s; } },
  plim: { desc: 'plim (ideia, estalo de entendimento)', gerar: () => { const s = new Float32Array(Math.ceil(1.0 * SR));
    somar(s, sino(1568, 0.5), 0, 0.08); somar(s, sino(2637, 0.9, [[1, 1, 1], [2, 0.3, 0.6], [3.01, 0.15, 0.4]]), 0.07, 0.25); return s; } },
  grilos: { desc: 'grilos (silêncio constrangedor)', gerar: () => { const s = new Float32Array(Math.ceil(2.2 * SR));
    [0.05, 0.6, 1.15, 1.7].forEach((t0, k) => { for (let p = 0; p < 4; p++) somar(s, gerar(0.028, (t) => Math.sin(TAU * (4300 + (k % 2) * 120) * t) * Math.sin(Math.PI * t / 0.028)), t0 + p * 0.043, 0.14); });
    return s; } },
  rebobinar: { desc: 'fita voltando (relembrar, voltar no tempo)', gerar: (r) => { const seg = 1.1; let fase = 0; const a = biquad(gerar(seg, () => r()), 'bp', 2600, 0.8);
    return gerar(seg, (t, i) => { const x = t / seg; fase += TAU * (350 + 1500 * x * x) * (1 + 0.28 * Math.sin(TAU * (14 + 22 * x) * t)) / SR;
      return (Math.sin(fase) * 0.2 + a[i] * 0.35 * (0.5 + 0.5 * Math.sin(TAU * 21 * t))) * Math.min(1, t / 0.03, (seg - t) / 0.06); }); } },
  // Sons dos gestos (gestos.js): saem do próprio movimento, no contato, no pico ou no preenchimento.
  contato: { desc: 'contato de objeto pousando (peso 0 leve, 1 pesado; f afina o estalo)', gerar: (r, c = {}) => { const p = c.peso ?? 0.5, f = c.f ?? 900, s = new Float32Array(Math.ceil(0.35 * SR));
    somar(s, gerar(0.3, (t) => Math.sin(TAU * (60 + 90 * (1 - p) + 120 * Math.exp(-t * 40)) * t) * env(t, 0.002, 0.04 + 0.06 * p)), 0, 0.35 + 0.4 * p);
    somar(s, gerar(0.05, (t) => Math.sin(TAU * f * t) * Math.exp(-t * 90)), 0, 0.22 * (1.2 - p));
    somar(s, biquad(gerar(0.04, (t) => r() * Math.exp(-t * 140)), 'bp', 1800 + 1500 * (1 - p), 1), 0, 0.12); return s; } },
  chicote: { desc: 'chicote de câmera: ar que cresce e corta (o pico fica 0,25 s depois do início)', gerar: (r) => {
    const a = gerar(0.42, (t) => r() * (t < 0.25 ? (t / 0.25) ** 3 : Math.exp(-(t - 0.25) * 30)) * 0.9);
    let fase = 0; const b = biquad(a, 'bp', 1500, 0.7);
    return b.map((v, i) => { const t = i / SR; fase += TAU * (400 + 2600 * Math.min(1, t / 0.25)) / SR; return v * (0.7 + 0.3 * Math.sin(fase)); }); } },
  tecla: { desc: 'botão afundando (clique grave e macio)', gerar: (r) => { const s = gerar(0.09, (t) => (Math.sin(TAU * 320 * t) * 0.6 + r() * 0.4) * env(t, 0.0008, 0.012));
    return biquad(s, 'lp', 2600, 0.8).map((v) => v * 0.55); } },
  tecla_solta: { desc: 'botão voltando (clique mais agudo e leve)', gerar: (r) => { const s = gerar(0.06, (t) => (Math.sin(TAU * 1250 * t) * 0.7 + r() * 0.3) * env(t, 0.0006, 0.008));
    return biquad(s, 'hp', 600).map((v) => v * 0.4); } },
  preenche: { desc: 'cor preenchendo (subida tonal curta)', gerar: (r, c = {}) => { let fase = 0; const d = c.dur ?? 0.32, f = c.f ?? 440;
    return gerar(d + 0.1, (t) => { fase += TAU * f * (1 + 1.2 * Math.min(1, t / d) ** 0.7) / SR; return (Math.sin(fase) * 0.6 + Math.sin(fase * 2) * 0.2) * Math.min(1, t / 0.01) * Math.exp(-Math.max(0, t - d) * 30) * 0.14; }); } },
  poeira: { desc: 'sopro de poeira no impacto', gerar: (r) => biquad(gerar(0.5, (t) => r() * env(t, 0.004, 0.12) * 0.5), 'lp', 900, 0.6) },
  estica: { desc: 'elástico esticando (fwip que sobe)', gerar: (r, c = {}) => { let fase = 0; const f = c.f ?? 300;
    return gerar(0.18, (t) => { fase += TAU * f * (1 + 2.5 * (t / 0.18) ** 2) / SR; return Math.sin(fase) * Math.sin(Math.PI * t / 0.18) * 0.16; }); } },
  brilho_passa: { desc: 'brilho passando em vidro (cintilado agudo)', gerar: (r) => { const s = new Float32Array(Math.ceil(0.6 * SR));
    for (let k = 0; k < 9; k++) somar(s, sino(2600 + k * 260, 0.22, [[1, 1, 1], [2.1, 0.3, 0.5]]), k * 0.03, 0.05 * Math.sin(Math.PI * (k + 0.5) / 9)); return s; } },
  aplausos: { desc: 'palmas de um grupo', gerar: (r) => { const seg = 2.6, s = new Float32Array(Math.ceil(seg * SR));
    const palmas = Array.from({ length: 5 }, (_, k) => biquad(gerar(0.045, (t) => r() * env(t, 0.001, 0.007)), 'bp', 900 + k * 320, 1.1));
    for (let k = 0; k < 230; k++) { const t0 = u(r) * (seg - 0.1), g = Math.min(1, t0 / 0.35, (seg - t0) / 0.9); somar(s, palmas[k % 5], t0, g * (0.18 + u(r) * 0.28)); }
    return s; } },
};

// Lê um arquivo de som (mono, 48 kHz) pelo FFmpeg.
function carregar(arquivo) {
  const r = spawnSync('ffmpeg', ['-v', 'error', '-i', resolve(RAIZ, arquivo), '-f', 'f32le', '-ac', '1', '-ar', String(SR), '-'], { maxBuffer: 1 << 30 });
  if (r.status !== 0) throw new Error(`não consegui ler o som ${arquivo}`);
  return new Float32Array(r.stdout.buffer, r.stdout.byteOffset, r.stdout.length / 4);
}

// Sons gravados chamados pelo nome: cada pasta de assets/sound-effects pode ter um nomes.json,
// {"nome": "arquivo.mp3"}, {"nome": ["um.mp3", "dois.mp3"]} ou {"nome": {"arquivo": "um.wav", "lead_ms": 35}}
// (variações são usadas em rodízio). Um nome igual ao de um som de código toma o lugar dele.
function normalizarItemGravado(basePasta, item) {
  if (typeof item === 'string') return { caminho: join(basePasta, item), lead_ms: null };
  if (item && typeof item === 'object' && typeof item.arquivo === 'string') {
    const lead = Number.isFinite(Number(item.lead_ms)) ? Number(item.lead_ms) : null;
    return { caminho: join(basePasta, item.arquivo), lead_ms: lead };
  }
  return null;
}

function sonsGravados() {
  const base = join(RAIZ, 'assets', 'sound-effects'), mapa = {};
  if (!existsSync(base)) return mapa;
  for (const pasta of readdirSync(base)) {
    const dirPasta = join(base, pasta);
    const indice = join(dirPasta, 'nomes.json');
    if (!existsSync(indice)) continue;
    for (const [nome, arqs] of Object.entries(JSON.parse(readFileSync(indice, 'utf8').replace(/^\uFEFF/, '')))) {
      mapa[nome] = [arqs].flat()
        .map((a) => normalizarItemGravado(dirPasta, a))
        .filter((x) => x && existsSync(x.caminho));
    }
    for (const nome in mapa) if (!mapa[nome].length) delete mapa[nome];
  }
  return mapa;
}

// Mede o instante do ataque audível (ms) de um efeito gravado, para alinhar o transiente ao quadro visual
// em vez do início do arquivo (adaptado de Leonxlnx/cinetic, licença MIT).
// Usa janelas de 1 ms de RMS, média móvel de 5 ms contra base atrasada de 20 ms, e recua até -20 dB do pico local.
export function medirAtaqueMs(amostras, sr = SR) {
  const passo = Math.max(1, Math.round(sr / 1000));
  const nMs = Math.floor(amostras.length / passo);
  if (nMs < 3) return 0;
  const rms = new Float32Array(nMs);
  let picoGlobal = 0;
  for (let k = 0; k < nMs; k++) {
    let soma = 0;
    const base = k * passo;
    for (let i = 0; i < passo; i++) {
      const v = amostras[base + i];
      soma += v * v;
      if (Math.abs(v) > picoGlobal) picoGlobal = Math.abs(v);
    }
    rms[k] = Math.sqrt(soma / passo);
  }
  if (picoGlobal < 1e-6) return 0;

  // Média móvel de 5 ms e linha de base anterior de 20 ms (defasada 4 ms) para detectar subida real.
  const sm = new Float32Array(nMs);
  for (let k = 0; k < nMs; k++) {
    let s = 0;
    for (let d = -2; d <= 2; d++) s += rms[Math.max(0, Math.min(nMs - 1, k + d))];
    sm[k] = s / 5;
  }
  const ataque = new Float32Array(nMs);
  let maxAtaque = 0;
  for (let k = 0; k < nMs; k++) {
    let s = 0;
    for (let d = 5; d <= 24; d++) s += k - d >= 0 ? sm[k - d] : 0;
    const a = Math.max(0, sm[k] - s / 20);
    ataque[k] = a;
    if (a > maxAtaque) maxAtaque = a;
  }
  if (maxAtaque < 1e-6) return 0;

  // Escolhe o primeiro ataque forte (>= 35% do máximo) para não pular batidas iniciais em sons repetidos.
  let idx = 0;
  const limiar = maxAtaque * 0.35;
  for (let k = 0; k < nMs; k++) {
    if (ataque[k] >= limiar) {
      let best = k;
      const fimJanela = Math.min(nMs, k + 25);
      for (let m = k + 1; m < fimJanela; m++) if (ataque[m] > ataque[best]) best = m;
      idx = best;
      break;
    }
  }

  // Encontra o pico local de RMS nos próximos 10 ms e recua até 9,5% dele (-20,4 dB).
  let j = idx;
  const limPico = Math.min(nMs, idx + 10);
  for (let m = idx + 1; m < limPico; m++) if (rms[m] > rms[j]) j = m;
  const porta = 0.095 * rms[j];
  const minRecuo = Math.max(0, idx - 26);
  while (j > minRecuo && rms[j - 1] >= porta) j--;

  let amostra = j * passo;
  const fimBloco = Math.min(amostras.length, (j + 1) * passo);
  for (let i = j * passo; i < fimBloco; i++) {
    if (Math.abs(amostras[i]) >= porta) { amostra = i; break; }
  }
  return +(amostra * 1000 / sr).toFixed(2);
}

// Arquivos de fontes diferentes chegam com volumes muito diferentes: iguala o volume da parte que soa,
// sem deixar o pico passar do limite dos sons de código.
function nivelar(a) {
  let pico = 1e-6;
  for (const v of a) pico = Math.max(pico, Math.abs(v));
  let soma = 0, n = 0;
  for (const v of a) if (Math.abs(v) > pico * 0.05) { soma += v * v; n++; }
  const ganho = Math.min(0.09 / Math.max(1e-6, Math.sqrt(soma / Math.max(1, n))), 0.45 / pico);
  return a.map((v) => v * ganho);
}

function resolverLeadMs(som, cue, leadConfig = null) {
  if (cue.alinharAtaque === false) return 0;
  const explicito = cue.lead_ms ?? cue.ataque_ms ?? leadConfig;
  if (Number.isFinite(Number(explicito))) return Math.max(0, Number(explicito));
  // Auto-alinhamento só em efeitos curtos (<= 3 s) com ataque inicial até 350 ms; ambientes longos ficam no t original.
  if (som.length / SR > 3.0) return 0;
  const medido = medirAtaqueMs(som);
  return medido >= 3 && medido <= 350 ? medido : 0;
}

export function sintetizar(cues, duracao) {
  const gravados = sonsGravados(), vez = {};
  const cache = {};
  const n = Math.ceil((duracao + 1) * SR);
  const L = new Float32Array(n), R = new Float32Array(n);
  for (let idx = 0; idx < cues.length; idx++) {
    const c = cues[idx];
    let som, leadMs = 0;
    if (c.arquivo) {
      const entrada = cache['@' + c.arquivo] ??= (() => {
        const s = carregar(c.arquivo);
        return { som: s, autoLead: s.length / SR <= 3.0 ? medirAtaqueMs(s) : 0 };
      })();
      som = entrada.som;
      leadMs = resolverLeadMs(som, c, entrada.autoLead >= 3 && entrada.autoLead <= 350 ? entrada.autoLead : 0);
    } else if (gravados[c.tipo]) {
      const lista = gravados[c.tipo], item = lista[(vez[c.tipo] = (vez[c.tipo] ?? -1) + 1) % lista.length];
      const entrada = cache['#' + item.caminho] ??= (() => {
        const s = nivelar(carregar(item.caminho));
        const autoLead = item.lead_ms ?? (s.length / SR <= 3.0 ? medirAtaqueMs(s) : 0);
        return { som: s, lead: item.lead_ms ?? (autoLead >= 3 && autoLead <= 350 ? autoLead : 0) };
      })();
      som = entrada.som;
      leadMs = resolverLeadMs(som, c, entrada.lead);
    } else {
      if (!SONS[c.tipo]) console.warn(`  [aviso de som] "${c.tipo}" não existe: usei um clique`);
      // Semente determinística por evento: repetições do mesmo efeito (ex.: whoosh) soam orgânicas em vez de cópias idênticas.
      const semente = c.semente ?? (42 + idx * 9973);
      som = (SONS[c.tipo] ?? SONS.click).gerar(ruido(semente), c);
      if (Number.isFinite(Number(c.lead_ms ?? c.ataque_ms))) leadMs = Math.max(0, Number(c.lead_ms ?? c.ataque_ms));
    }
    const inicio = Math.floor((c.t - leadMs / 1000) * SR), vol = c.vol ?? 1, pan = c.pan ?? 0;
    const gl = vol * Math.sqrt((1 - pan) / 2) * Math.SQRT2, gr = vol * Math.sqrt((1 + pan) / 2) * Math.SQRT2;
    for (let i = 0; i < som.length && inicio + i < n; i++) if (inicio + i >= 0) { L[inicio + i] += som[i] * gl; R[inicio + i] += som[i] * gr; }
  }
  // Limitador suave na soma: evita clipping digital quando vários efeitos coincidem.
  let pico = 0;
  for (let i = 0; i < n; i++) {
    const m = Math.max(Math.abs(L[i]), Math.abs(R[i]));
    if (m > pico) pico = m;
  }
  if (pico > 0.92) {
    for (let i = 0; i < n; i++) {
      L[i] = Math.tanh(L[i] * 0.95) * 0.92;
      R[i] = Math.tanh(R[i] * 0.95) * 0.92;
    }
  }
  return wav(L, R);
}

function wav(L, R) {
  const n = L.length, b = Buffer.alloc(44 + n * 4);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n * 4, 4); b.write('WAVEfmt ', 8);
  b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(2, 22);
  b.writeUInt32LE(SR, 24); b.writeUInt32LE(SR * 4, 28); b.writeUInt16LE(4, 32); b.writeUInt16LE(16, 34);
  b.write('data', 36); b.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, L[i])) * 32767), 44 + i * 4);
    b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, R[i])) * 32767), 46 + i * 4);
  }
  return b;
}

// node editor/motion/sfx.mjs --exportar [pasta]: um .wav por som (normalizado para ouvir) e o catálogo.
if (process.argv[2] === '--exportar') {
  const pasta = process.argv[3] ? resolve(process.argv[3]) : join(RAIZ, 'assets', 'sound-effects', 'codigo');
  mkdirSync(pasta, { recursive: true });
  const linhas = [], partes = [];
  let t = 0.5;
  for (const [nome, som] of Object.entries(SONS)) {
    const a = som.gerar(ruido(42)), pico = a.reduce((m, v) => Math.max(m, Math.abs(v)), 1e-6);
    const norm = a.map((v) => (v / pico) * 0.7);
    writeFileSync(join(pasta, `${nome}.wav`), wav(norm, norm));
    linhas.push(`| ${t.toFixed(1).replace('.', ',')} s | \`${nome}\` | ${som.desc} |`);
    partes.push([t, norm]); t += a.length / SR + 1.0;
  }
  const total = new Float32Array(Math.ceil((t + 0.5) * SR));
  for (const [t0, a] of partes) somar(total, a, t0);
  writeFileSync(join(pasta, 'catalogo.wav'), wav(total, total));
  writeFileSync(join(pasta, 'catalogo.md'), `# Sons sintetizados em código\n\nGerados por \`editor/motion/sfx.mjs\` (sem arquivos, sem licença a respeitar).\n` +
    `Nas cenas: \`{ t, tipo: '<nome>', vol }\` em window.CUES (ou nos cues de um modelo). Para ouvir todos de uma vez: \`catalogo.wav\`.\n\n` +
    `| No catálogo | Nome | Som |\n|---|---|---|\n${linhas.join('\n')}\n`);
  console.log(`  ${linhas.length} sons -> ${pasta}`);
}
