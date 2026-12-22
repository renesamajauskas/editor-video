// Suíte de testes do motor de motion (Node nativo: node --test editor/motion/testes/motor.test.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { sintetizar } from '../sfx.mjs';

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
