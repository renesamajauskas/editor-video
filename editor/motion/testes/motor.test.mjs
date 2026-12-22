// Suíte de testes do motor de motion (Node nativo: node --test editor/motion/testes/motor.test.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { sintetizar, medirAtaqueMs } from '../sfx.mjs';

const AQUI = dirname(fileURLToPath(import.meta.url));
const MOTOR = join(AQUI, '..', 'motor');

function carregarGestos() {
  const ctx = {
    window: { DADOS: { duracao: 60, fps: 30 } },
    TELA: { w: 1080, h: 1920 },
    Math,
    Map,
    Set,
    Array,
    Object,
    Number,
    String,
    Error,
    console,
    c01: (x) => Math.min(1, Math.max(0, x)),
  };
  ctx.window.TELA = ctx.TELA;
  vm.createContext(ctx);
  vm.runInContext(readFileSync(join(MOTOR, 'gestos.js'), 'utf8'), ctx);
  return ctx;
}

test('cameraMundo limita deriva em cenas longas e preset fala não gira nem respira', () => {
  const g = carregarGestos();
  const fakeEl = { style: {} };

  const camFala = g.cameraViva(fakeEl, { estilo: 'fala' });
  const est0 = camFala.estado(0);
  const est60 = camFala.estado(60);
  const est120 = camFala.estado(120);

  assert.equal(est60.giro, 0);
  assert.equal(est120.giro, 0);
  assert.equal(est60.y, est0.y);
  assert.ok(est60.x - est0.x > 5 && est60.x - est0.x <= 22.1, `deslocamento horizontal inesperado: ${est60.x - est0.x}`);
  assert.ok(Math.exp(est120.zoom) <= 1.045, `zoom em 120s estourou teto do preset fala: ${Math.exp(est120.zoom)}`);

  const camSobrio = g.cameraViva(fakeEl, { estilo: 'sobrio' });
  assert.ok(Math.exp(camSobrio.estado(120).zoom) <= 1.065, 'zoom sobrio estourou teto');
  assert.ok(Math.abs(camSobrio.estado(120).giro) <= 0.45, 'giro sobrio estourou teto');
});

test('cadeia() se auto-registra no QA automático de movimento', () => {
  const g = carregarGestos();
  // Movimento linear principal deve disparar aviso automaticamente sem window.CHECAR manual.
  g.cadeia(0.5, [{ p: 'x', d: 200, dur: 0.4, c: 'linear' }], 'titulo');
  const avisos = g.window._checarAutomatico();
  assert.ok(avisos.some((a) => a.includes('curva linear')), `esperava aviso de curva linear, veio: ${avisos}`);
});

test('sfx.mjs varia efeitos repetidos (whoosh) de forma determinística e não clipa na soma', () => {
  const bufA = sintetizar([{ t: 0.0, tipo: 'whoosh' }, { t: 0.8, tipo: 'whoosh' }], 2.0);
  const bufB = sintetizar([{ t: 0.0, tipo: 'whoosh' }, { t: 0.8, tipo: 'whoosh' }], 2.0);
  assert.equal(Buffer.compare(bufA, bufB), 0, 'síntese deve ser determinística entre execuções');

  // Compara a janela do primeiro whoosh com a do segundo: precisam ser diferentes.
  const sr = 48000;
  const w1 = bufA.subarray(44, 44 + Math.floor(0.25 * sr) * 4);
  const w2 = bufA.subarray(44 + Math.floor(0.8 * sr) * 4, 44 + Math.floor(1.05 * sr) * 4);
  assert.notEqual(Buffer.compare(w1, w2), 0, 'whoosh repetido ficou idêntico ao primeiro');

  // 6 impactos simultâneos não podem bater em hard clip (32767).
  const soma = sintetizar(Array.from({ length: 6 }, () => ({ t: 0.1, tipo: 'boom', vol: 1.5 })), 1.5);
  let maxAbs = 0;
  for (let off = 44; off < soma.length; off += 2) {
    const v = Math.abs(soma.readInt16LE(off));
    if (v > maxAbs) maxAbs = v;
  }
  assert.ok(maxAbs < 32000, `limitador falhou na soma de SFX: pico int16 = ${maxAbs}`);
});

test('ZONAS em legenda.js separa anúncios oficiais de orgânico empírico', () => {
  const src = readFileSync(join(MOTOR, 'legenda.js'), 'utf8');
  const bloco = src.split('// ZONAS-INICIO')[1].split('// ZONAS-FIM')[0];
  const zonas = JSON.parse(bloco.slice(bloco.indexOf('{'), bloco.lastIndexOf('}') + 1));
  assert.equal(zonas['reels-anuncio'].confirmado, true);
  assert.equal(zonas['reels-organico'].confirmado, false);
  assert.equal(zonas['carrossel-3x4'].confirmado, true);
});

test('medirAtaqueMs detecta silêncio inicial e alinha transiente no sfx.mjs', () => {
  const sr = 48000;
  const sinal = new Float32Array(Math.round(0.3 * sr));
  // 60 ms de silêncio antes de um estalo forte
  const ini = Math.round(0.06 * sr);
  for (let i = ini; i < ini + Math.round(0.04 * sr); i++) {
    const dt = (i - ini) / sr;
    sinal[i] = Math.sin(2 * Math.PI * 1000 * dt) * Math.exp(-dt * 60);
  }
  const ataque = medirAtaqueMs(sinal, sr);
  assert.ok(ataque >= 55 && ataque <= 64, `esperava ataque perto de 60 ms, mediu ${ataque} ms`);

  // Com lead_ms explícito em sintetizar, o som começa recuado em 50 ms
  const wav = sintetizar([{ t: 0.5, tipo: 'click', lead_ms: 50 }], 1.0);
  const pos450 = 44 + Math.floor(0.45 * sr) * 4;
  let picoEm450 = 0;
  for (let k = 0; k < 200; k++) picoEm450 = Math.max(picoEm450, Math.abs(wav.readInt16LE(pos450 + k * 4)));
  assert.ok(picoEm450 > 500, `esperava sinal recuado em 0,45 s com lead_ms=50, pico = ${picoEm450}`);
});

test('gestos.js: carregarVelocidade, seguir e caminhoSuave mantêm continuidade e sem overshoot', () => {
  const g = carregarGestos();
  // carregarVelocidade: contínuo em t0, chega em 0 em t0 + dur
  const c0 = g.carregarVelocidade(2.0, 2.0, 400, 0.8);
  const cAntes = g.carregarVelocidade(1.9, 2.0, 400, 0.8);
  const cMeio = g.carregarVelocidade(2.2, 2.0, 400, 0.8);
  const cFim = g.carregarVelocidade(2.8, 2.0, 400, 0.8);
  assert.equal(c0, cAntes, 'não deve dar salto no instante do corte');
  assert.ok(c0 < 0 && cMeio > c0 && cMeio < 0, `desaceleração inesperada: ${c0}, ${cMeio}`);
  assert.equal(cFim, 0);

  // seguir: muda de destino no meio do voo sem ultrapassar o novo alvo
  const alvos = [[0, 0], [0.2, 100], [0.35, 200]];
  let maxVal = -Infinity;
  for (let t = 0; t <= 2.0; t += 0.01) maxVal = Math.max(maxVal, g.seguir(t, alvos, 0.15));
  assert.ok(maxVal <= 200.001, `seguir passou do alvo: ${maxVal}`);
  assert.ok(g.seguir(2.0, alvos, 0.15) > 199.5, 'seguir não assentou no alvo final');

  // caminhoSuave: passa exatamente pelos pontos intermediários sem overshoot
  const chaves = [[0, { x: 0, y: 0 }], [1, { x: 100, y: 50 }], [2, { x: 200, y: 50 }]];
  assert.equal(g.caminhoSuave(1, chaves).x, 100);
  assert.equal(g.caminhoSuave(1, chaves).y, 50);
  // Entre t=1 e t=2, y permanece constante em 50 (monotonicidade Fritsch-Carlson)
  assert.ok(Math.abs(g.caminhoSuave(1.5, chaves).y - 50) < 1e-6, 'spline monótona oscilou em patamar plano');
});

test('efeitos.js: cortina.fenda e transferirTinta (Morton Z-order) são puros e determinísticos', () => {
  const ctx = {
    window: { TELA: { w: 1080, h: 1920 }, DADOS: { fps: 30 } },
    c01: (x) => Math.min(1, Math.max(0, x)),
    rng: (s) => () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296),
    Math, Array, Float32Array, Object, Number, String,
  };
  vm.createContext(ctx);
  const exp = vm.runInContext(readFileSync(join(MOTOR, 'efeitos.js'), 'utf8') + '\n({ cortina, transferirTinta });', ctx);

  const el = { style: {} };
  exp.cortina.fenda(el, 0);
  assert.equal(el.style.clipPath, 'inset(50% 50% 50% 50%)');
  exp.cortina.fenda(el, 0.5, { eixo: 'x', pivo: 0.5 });
  assert.ok(el.style.clipPath.startsWith('inset(0 '), `clipPath inesperado: ${el.style.clipPath}`);
  exp.cortina.fenda(el, 1);
  assert.equal(el.style.clipPath, '');

  const w = 20, h = 20;
  const a = new Uint8Array(w * h), b = new Uint8Array(w * h);
  for (let y = 2; y < 8; y++) for (let x = 2; x < 8; x++) a[y * w + x] = 255;
  for (let y = 12; y < 18; y++) for (let x = 12; x < 18; x++) b[y * w + x] = 255;
  const fakeCanvas = { width: w, height: h, getContext: () => ({ clearRect() {}, beginPath() {}, arc() {}, fill() {} }) };
  const t1 = exp.transferirTinta(fakeCanvas, { w, h, dados: a }, { w, h, dados: b }, { pontos: 64, semente: 9 });
  const t2 = exp.transferirTinta(fakeCanvas, { w, h, dados: a }, { w, h, dados: b }, { pontos: 64, semente: 9 });
  assert.deepEqual([...t1.pontos(0.5)], [...t2.pontos(0.5)], 'transferirTinta deve ser determinístico');
  const p0 = t1.pontos(0), p1 = t1.pontos(1);
  assert.ok(p0[0] < 9 && p1[0] > 11, `pontos não saíram de A para B: x0=${p0[0]}, x1=${p1[0]}`);
});

test('motor.js: reagirBanda interpola envelopes de GRADE.bandas e faz fallback no pulso', () => {
  const ctx = {
    window: { TELA: { w: 1080, h: 1920 }, DADOS: { duracao: 10, fps: 30 }, GRADE: { bpm: 120, batidas: [0, 0.5, 1.0], bandas: { passo: 0.1, grave: [0, 0.5, 1.0] } } },
    document: { documentElement: { style: { setProperty() {} } } },
    Image: class {},
    Math, Array, Object, Number, String, Set,
  };
  ctx.TELA = ctx.window.TELA;
  ctx.window.addEventListener = () => {};
  vm.createContext(ctx);
  vm.runInContext(readFileSync(join(MOTOR, 'motor.js'), 'utf8'), ctx);
  assert.ok(Math.abs(ctx.reagirBanda(0.05, 'grave') - 0.25) < 1e-6);
  assert.ok(Math.abs(ctx.reagirBanda(0.15, 'grave', { ganho: 2 }) - 1.5) < 1e-6);
});
