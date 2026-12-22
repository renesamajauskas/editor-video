// Motor das cenas de motion graphics (versão 2). Tudo é função pura do tempo: window.seek(t) pinta
// qualquer quadro, em qualquer ordem, o que permite renderizar em paralelo. Script clássico (file://
// não carrega módulos), expõe globais.
//
// Uma cena (videos/<nome>/motion/cena.html) carrega dados.js (09-motion-graphics.py), grade.js (as
// batidas da música, se gerada), este arquivo, legenda.js e modelos.js, e chama montar({...}).

// Tamanho da tela: a cena pode definir window.TELA = {w, h} ANTES de carregar este arquivo (ex.: carrossel
// {w: 1080, h: 1440}); sem isso, 1080x1920 (Reels e story). Vale para #tela, o vídeo base e a camada 3D.
window.TELA = window.TELA ?? { w: 1080, h: 1920 };
document.documentElement.style.setProperty('--tela-w', TELA.w + 'px');
document.documentElement.style.setProperty('--tela-h', TELA.h + 'px');

// Espelho leve das zonas seguras para cenas que não carregam legenda.js (fonte principal: legenda.js).
const _ZONAS_BASE = {
  'reels-anuncio':       { topo: 0.14,  base: 0.35,  esq: 0.06,  dir: 0.13 },
  'reels-anuncio-aviso': { topo: 0.14,  base: 0.40,  esq: 0.06,  dir: 0.13 },
  'reels-organico':      { topo: 0.13,  base: 0.22,  esq: 0.06,  dir: 0.13 },
  'stories-anuncio':     { topo: 0.14,  base: 0.35,  esq: 0.06,  dir: 0.06 },
  'stories-organico':    { topo: 0.14,  base: 0.22,  esq: 0.06,  dir: 0.06 },
  'carrossel-3x4':       { topo: 0.056, base: 0.089, esq: 0.074, dir: 0.074 },
  'carrossel-4x5':       { topo: 0.06,  base: 0.095, esq: 0.074, dir: 0.074 },
  'feed-4x5':            { topo: 0.05,  base: 0.05,  esq: 0.06,  dir: 0.06 },
  'feed-1x1':            { topo: 0.05,  base: 0.05,  esq: 0.06,  dir: 0.06 },
  'capa-grade-3x4':      { topo: 0.125, base: 0.125, esq: 0.06,  dir: 0.06 },
};

function formatoPadraoDaTela() {
  const f = window.DADOS?.formato;
  if (f) return f;
  if (TELA.w === 1080 && TELA.h === 1440) return 'carrossel-3x4';
  if (TELA.w === 1080 && TELA.h === 1350) return 'carrossel-4x5';
  if (TELA.w === TELA.h) return 'feed-1x1';
  return 'reels-organico';
}

// Publica --zona-topo, --zona-base, --zona-esq e --zona-dir em px para toda a cena (e classe .area-segura).
function aplicarZonaSegura(formato = formatoPadraoDaTela()) {
  const tabela = window.ZONAS ?? _ZONAS_BASE;
  const z = tabela[formato] ?? _ZONAS_BASE[formato] ?? _ZONAS_BASE['reels-organico'];
  const px = {
    formato,
    topo: Math.round(TELA.h * z.topo),
    base: Math.round(TELA.h * z.base),
    esq: Math.round(TELA.w * (z.esq ?? z.lados ?? 0.06)),
    dir: Math.round(TELA.w * (z.dir ?? z.lados ?? 0.06)),
  };
  const r = document.documentElement.style;
  r.setProperty('--zona-topo', px.topo + 'px');
  r.setProperty('--zona-base', px.base + 'px');
  r.setProperty('--zona-esq', px.esq + 'px');
  r.setProperty('--zona-dir', px.dir + 'px');
  window.ZONA_SEGURA = px;
  aplicarSlotsFala(formato);
  return px;
}

// Anatomia de fala em tela cheia (separa orgânico de anúncio pago):
//   Orgânico (base livre 22%, ~422px): topo 13%..23%, olhos 33,5%, legenda 52%, base 58%..76%
//   Anúncio  (base Meta 35%, ~672px):  topo 14%..24%, olhos 33,5%, legenda 47%, base 52%..65% (60% com aviso)
// Largura de conteúdo centralizada em 13%..87% (800 px em 1080), livre da coluna de botões da direita.
const SLOTS_FALA_PERF = {
  organico: {
    x0: 0.13, x1: 0.87,
    cardTopo: { y0: 0.13, y1: 0.23 },
    olhos:    { y0: 0.31, y1: 0.36, centro: 0.335 },
    legenda:  { y0: 0.49, y1: 0.55, centro: 0.52 },
    cardBase: { y0: 0.58, y1: 0.76 },
  },
  anuncio: {
    x0: 0.13, x1: 0.87,
    cardTopo: { y0: 0.14, y1: 0.24 },
    olhos:    { y0: 0.31, y1: 0.36, centro: 0.335 },
    legenda:  { y0: 0.44, y1: 0.50, centro: 0.47 },
    cardBase: { y0: 0.52, y1: 0.65, y1Aviso: 0.60 },
  },
};

function slotsFala(formato = formatoPadraoDaTela()) {
  const W = TELA.w, H = TELA.h;
  const ehAnuncio = String(formato || '').includes('anuncio');
  const ehAviso = String(formato || '').includes('aviso');
  const p = ehAnuncio ? SLOTS_FALA_PERF.anuncio : SLOTS_FALA_PERF.organico;
  const x = Math.round(W * p.x0);
  const w = Math.round(W * (p.x1 - p.x0));
  const caixa = (y0f, y1f) => {
    const y = Math.round(H * y0f), h = Math.round(H * (y1f - y0f));
    return { x, y, w, h, y1: y + h, centro: Math.round(y + h / 2) };
  };
  return {
    formato,
    cardTopo: caixa(p.cardTopo.y0, p.cardTopo.y1),
    olhos:    caixa(p.olhos.y0, p.olhos.y1),
    legenda:  caixa(p.legenda.y0, p.legenda.y1),
    cardBase: caixa(p.cardBase.y0, ehAviso && p.cardBase.y1Aviso ? p.cardBase.y1Aviso : p.cardBase.y1),
  };
}

function aplicarSlotsFala(formato = formatoPadraoDaTela()) {
  const s = slotsFala(formato);
  const r = document.documentElement.style;
  r.setProperty('--fala-x', s.cardTopo.x + 'px');
  r.setProperty('--fala-w', s.cardTopo.w + 'px');
  r.setProperty('--fala-topo-y', s.cardTopo.y + 'px');
  r.setProperty('--fala-topo-h', s.cardTopo.h + 'px');
  r.setProperty('--fala-olhos-y', s.olhos.centro + 'px');
  r.setProperty('--fala-legenda-y', s.legenda.centro + 'px');
  r.setProperty('--fala-base-y', s.cardBase.y + 'px');
  r.setProperty('--fala-base-h', s.cardBase.h + 'px');
  window.SLOTS_FALA = s;
  return s;
}
aplicarZonaSegura();

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const suave = (u) => { u = clamp(u); return u * u * (3 - 2 * u); };          // smoothstep
const saida = (u) => 1 - (1 - clamp(u)) ** 3;                                 // ease-out cúbico
const faixa = (t, a, b) => clamp((t - a) / (b - a));                          // 0 -> 1 entre a e b

// Mola amortecida em forma fechada, de 0 a 1 a partir de t = 0. k = rigidez, d = amortecimento.
function mola(t, k = 170, d = 26) {
  if (t <= 0) return 0;
  const w0 = Math.sqrt(k), z = d / (2 * w0);
  if (z < 1) {
    const wd = w0 * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t));
  }
  return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
}

// Presets de mola: rapida (UI, pílulas), padrao (caixas, câmera), pesada (texto grande), viva (com sobra visível).
const MOLA = { rapida: [320, 30], padrao: [170, 26], pesada: [110, 24], viva: [260, 16] };

// Valor com várias mudanças de alvo: soma de uma mola por mudança, cada uma no seu tempo.
// chaves: [[t, valor], ...] em ordem; valor pode ser número ou objeto de números.
function trilha(t, chaves, [k, d] = MOLA.padrao) {
  if (typeof chaves[0][1] === 'number') {
    let v = chaves[0][1];
    for (let i = 1; i < chaves.length; i++) v += (chaves[i][1] - chaves[i - 1][1]) * mola(t - chaves[i][0], k, d);
    return v;
  }
  const v = { ...chaves[0][1] };
  for (let i = 1; i < chaves.length; i++) {
    const m = mola(t - chaves[i][0], k, d);
    for (const p in v) v[p] += (chaves[i][1][p] - chaves[i - 1][1][p]) * m;
  }
  return v;
}

// Entrada com mola em tIn e saída em tOut, de 0 a 1 (sem passar de 1 nem ficar negativa).
const entra = (t, tIn, [k, d] = MOLA.rapida) => clamp(mola(t - tIn, k, d), 0, 1.25);
const sai = (t, tOut, [k, d] = MOLA.rapida) => 1 - clamp(mola(t - tOut, k, d));

function rng(semente) {
  return () => {
    semente |= 0; semente = semente + 0x6D2B79F5 | 0;
    let t = Math.imul(semente ^ semente >>> 15, 1 | semente);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

// Aplica estilos a um elemento: {x, y, s, sx, sy, r (graus), o (opacidade), ...css}. Nunca mexe em
// visibility (um filho "visible" aparece mesmo com o pai "hidden"): para esconder, use mostrar().
function S(el, p) {
  const { x = 0, y = 0, s = 1, sx = 1, sy = 1, r = 0, o, ...css } = p;
  el.style.transform = `translate(${x}px, ${y}px) rotate(${r}deg) scale(${s * sx}, ${s * sy})`;
  if (o !== undefined) el.style.opacity = clamp(o);
  for (const k in css) el.style[k] = typeof css[k] === 'number' && !['zIndex', 'fontWeight', 'flex'].includes(k) ? css[k] + 'px' : css[k];
}
const mostrar = (el, sim) => { el.style.display = sim ? '' : 'none'; return sim; };

function el(tag, classe, pai, html) {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (html !== undefined) e.innerHTML = html;
  (pai ?? document.getElementById('tela')).appendChild(e);
  return e;
}
const camadaCena = () => el('div', 'cena');
const cor = (nome) => getComputedStyle(document.documentElement).getPropertyValue('--' + nome).trim();

// ------------------------------------------------------------------------------------------
// Palavras do vídeo (DADOS.palavras: {p, i, f}, tempos no vídeo final)
// ------------------------------------------------------------------------------------------

// Acha a palavra mais próxima de um instante: P('teste', 29) -> {p, i, f}. Compara sem acento e
// pontuação. Use .i (início): o fim (.f) de uma palavra antes de uma pausa costuma vir esticado.
const normal = (s) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^\w]/g, '').toLowerCase();
function P(texto, perto = 0) {
  const alvo = normal(texto);
  const achadas = DADOS.palavras.filter((w) => normal(w.p) === alvo);
  if (!achadas.length) throw new Error(`palavra não encontrada: ${texto}`);
  const w = achadas.reduce((a, b) => (Math.abs(b.i - perto) < Math.abs(a.i - perto) ? b : a));
  if (Math.abs(w.i - perto) > 3) throw new Error(`"${texto}" mais próxima de ${perto}s está em ${w.i}s`);
  return w;
}
const fimReal = (w) => Math.min(w.f, w.i + 0.9);   // fim da palavra sem a pausa esticada

// ------------------------------------------------------------------------------------------
// Grade de batidas (da música gerada, em grade.js; sem ela, window.BPM ou 90 BPM a partir do zero)
// ------------------------------------------------------------------------------------------

const BATIDAS = (() => {
  const g = window.GRADE;
  if (g?.batidas?.length) return g.batidas;
  const lista = [];
  for (let t = 0; t < (window.DADOS?.duracao ?? 600) + 5; t += 60 / (window.BPM ?? 90)) lista.push(+t.toFixed(4));
  return lista;
})();

function indiceBatida(t) {              // última batida <= t (busca binária)
  let a = 0, b = BATIDAS.length - 1;
  if (t < BATIDAS[0]) return -1;
  while (a < b) { const m = (a + b + 1) >> 1; if (BATIDAS[m] <= t) a = m; else b = m - 1; }
  return a;
}
// Primeira batida (ou subdivisão: sub = 2 colcheias, 4 semicolcheias) em ou depois de t.
function naBatida(t, sub = 1) {
  const k = Math.max(0, indiceBatida(t));
  for (let i = k; i < BATIDAS.length - 1; i++) {
    for (let j = 0; j < sub; j++) {
      const tb = BATIDAS[i] + (BATIDAS[i + 1] - BATIDAS[i]) * j / sub;
      if (tb >= t - 1e-4) return tb;
    }
  }
  return t;
}
// Batidas seguidas a partir de t: sequência de n tempos, um por batida (ou subdivisão).
function batidasDesde(t, n, sub = 1) {
  const r = [naBatida(t, sub)];
  while (r.length < n) r.push(naBatida(r.at(-1) + 0.01, sub));
  return r;
}
// Início do compasso n (4 batidas cada; o compasso 0 começa na primeira batida da grade). Num vídeo só
// de motion, as cenas marcam o tempo por compassos, e tudo cai na música.
const compasso = (n) => { const k = Math.round(n * 4); return BATIDAS[Math.min(k, BATIDAS.length - 1)] + (n * 4 - k) * (60 / (window.BPM ?? 90)); };

// Pulso que cai depois de cada batida (1 na batida, decai rápido); mais forte no 1º tempo do compasso.
function pulso(t, decaimento = 9) {
  const k = indiceBatida(t);
  if (k < 0) return 0;
  return Math.exp(-decaimento * (t - BATIDAS[k])) * (k % 4 === 0 ? 1 : 0.55);
}

// Reação determinística a uma faixa de frequência da música ('grave', 'medio' ou 'agudo'),
// lendo os envelopes gerados em window.GRADE.bandas por analisar-musica.py (adaptado de Leonxlnx/cinetic, MIT).
// Sem GRADE.bandas, cai de forma limpa no pulso(t) da grade de batidas.
function reagirBanda(t, banda = 'grave', { ganho = 1 } = {}) {
  const b = window.GRADE?.bandas;
  const serie = b?.[banda];
  if (!Array.isArray(serie) || !serie.length || !(b.passo > 0)) return pulso(t) * ganho;
  const pos = Math.max(0, t / b.passo);
  const i = Math.min(serie.length - 1, Math.floor(pos));
  const j = Math.min(serie.length - 1, i + 1);
  const u = pos - i;
  return ((1 - u) * serie[i] + u * serie[j]) * ganho;
}

// ------------------------------------------------------------------------------------------
// Vídeo base: um retângulo que nunca corta, só muda de forma (tela cheia <-> cartão)
// ------------------------------------------------------------------------------------------

const VIDEO = { img: new Image() };
window.quadro = async (url) => { if (VIDEO.img.src !== url) { VIDEO.img.src = url; await VIDEO.img.decode(); } };
// Prévia ao vivo (render.mjs --previa): o vídeo base vem de um <video> tocando, em vez dos quadros do FFmpeg.
window.fonteVideo = (el) => { VIDEO.img = el; };

const ENQUADRAMENTOS = {
  cheia: { x: 0, y: 0, w: 1080, h: 1920, raio: 0, zoom: 1, sombra: 0 },
  perto: { x: 0, y: 0, w: 1080, h: 1920, raio: 0, zoom: 1.14, sombra: 0 },
  cartao: { x: 170, y: 120, w: 740, h: 740, raio: 56, zoom: 1.3, sombra: 1 },       // quadrado no topo (para listas)
  fora: { x: 290, y: -820, w: 500, h: 500, raio: 56, zoom: 1.3, sombra: 1 },        // saiu pelo topo (B-roll)
  canto: { x: 600, y: 1250, w: 400, h: 560, raio: 46, zoom: 1.2, sombra: 1 },       // pequeno embaixo à direita
  janela: { x: 90, y: 760, w: 900, h: 1060, raio: 52, zoom: 1.05, sombra: 1 },      // grande embaixo (título em cima)
};

// r = {x, y, w, h, raio, zoom, sombra (0-1)}; foco = {fx, fy} em fração do quadro.
function desenharVideo(ctx, r, foco) {
  const img = VIDEO.img, iw = img.naturalWidth ?? img.videoWidth, ih = img.naturalHeight ?? img.videoHeight;
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  if (!iw || r.w < 2 || r.h < 2) return;
  const a = r.w / r.h;
  let sw = a > iw / ih ? iw : ih * a, sh = a > iw / ih ? iw / a : ih;
  sw /= Math.max(1, r.zoom ?? 1); sh /= Math.max(1, r.zoom ?? 1);
  const sx = clamp(foco.fx * iw - sw / 2, 0, iw - sw), sy = clamp(foco.fy * ih - sh / 2, 0, ih - sh);
  ctx.save();
  ctx.beginPath(); ctx.roundRect(r.x, r.y, r.w, r.h, Math.max(0, r.raio ?? 0));   // a mola passa um pouco do alvo
  if (r.sombra > 0.01) {
    ctx.shadowColor = `rgba(20, 20, 19, ${0.35 * r.sombra})`; ctx.shadowBlur = 60 * r.sombra; ctx.shadowOffsetY = 24 * r.sombra;
    ctx.fillStyle = '#000'; ctx.fill(); ctx.shadowColor = 'transparent';
  }
  ctx.clip();
  ctx.drawImage(img, sx, sy, sw, sh, r.x, r.y, r.w, r.h);
  ctx.restore();
}

// ------------------------------------------------------------------------------------------
// Som que segue a cena. Cada função devolve cues prontos: use em `cues` de um modelo próprio.
// ------------------------------------------------------------------------------------------

// Escala pentatônica: qualquer sequência de notas soa afinada. grau 0 = lá 220 Hz, 5 graus = uma oitava.
const notaMusical = (grau) => +(220 * 2 ** ((Math.floor(grau / 5) * 12 + [0, 2, 4, 7, 9][((grau % 5) + 5) % 5]) / 12)).toFixed(2);

// Sequência de itens que entram: o pop sobe uma nota a cada item. tempos: [segundos]
const popsEmEscada = (tempos, vol = 0.4, base = 5) => tempos.map((t, i) => ({ t, tipo: 'pop_tom', f: notaMusical(base + Math.min(i, 9)), vol }));

// Dados na tela (linha, barras, contagem): a nota fica mais aguda quando o valor sobe e abafada e mais
// grave quando cai; onde o rumo muda entra a virada. valores e tempos têm o mesmo tamanho.
// min e max fixam a escala (por padrão, de zero ao maior valor, para não exagerar diferença pequena).
function somDosDados(valores, tempos, { min = Math.min(0, ...valores), max = Math.max(...valores), vol = 1, pan = 0.35, virada = true } = {}) {
  const grau = (v) => Math.round(clamp((v - min) / (max - min || 1)) * 12);
  const n = valores.length, cues = [];
  valores.forEach((v, i) => {
    const d = i ? v - valores[i - 1] : (valores[1] ?? v) - v;
    cues.push({ t: tempos[i], tipo: d >= 0 ? 'nota_sobe' : 'nota_desce', f: notaMusical(grau(v)), vol: vol * (0.55 + 0.45 * clamp(Math.abs(d) / ((max - min || 1) / 8))), pan: n > 1 ? pan * (2 * i / (n - 1) - 1) : 0 });
    const depois = i < n - 1 ? valores[i + 1] - v : 0;
    if (virada && i > 0 && d * depois < 0) cues.push({ t: tempos[i] + 0.1, tipo: 'virada', f: notaMusical(grau(v) + 5), vol: 0.7 * vol });
  });
  return cues;
}

// Efeito avulso num momento da fala ou do vídeo: modelos: [somSolto('check', ['pronto', 12])]
const somSolto = (tipo, t, vol = 0.8) => ({ seek() {}, cues: [{ t: T(t), tipo, vol }] });

// Troca de enquadramento. 'notas': algo novo aparece. 'sopro': a tela só se reorganiza.
// i varia o timbre do sopro para não repetir igual.
const somDeTroca = (t, som, i = 0) => (som === 'notas'
  ? { t, tipo: 'troca_notas', vol: 0.7, forte: true }
  : { t, tipo: 'troca_sopro', f: [1600, 1850, 1400][i % 3], vol: 0.75, forte: true });

// chaves: [[t, 'cartao' | {x, y, w, h, raio, zoom, sombra}, som?], ...]. Cada mudança ganha um som de troca,
// escolhido pelo contexto; o terceiro item força 'notas', 'sopro' ou false (sem som).
function camera(chaves) {
  const ctx = document.getElementById('video').getContext('2d');
  const r = DADOS.rosto ?? { x0: 0.4, y0: 0.3, x1: 0.6, y1: 0.45 };
  const foco = { fx: (r.x0 + r.x1) / 2, fy: (r.y0 + r.y1) / 2 };
  ENQUADRAMENTOS.cheia = { ...ENQUADRAMENTOS.cheia, w: TELA.w, h: TELA.h };
  ENQUADRAMENTOS.perto = { ...ENQUADRAMENTOS.perto, w: TELA.w, h: TELA.h };
  const ks = [[0, 'cheia'], ...chaves].map(([t, q, som]) => [t, { ...ENQUADRAMENTOS.cheia, ...(typeof q === 'string' ? ENQUADRAMENTOS[q] : q) }, som]);
  const cheia = (q) => q.w >= TELA.w && q.h >= TELA.h;
  // Um som por movimento (mudanças a menos de 0,5 s da anterior fazem parte do mesmo movimento).
  // O vídeo saindo da tela cheia abre espaço para algo novo: duas notas, no máximo uma vez a cada 8 s.
  // Voltando para a pessoa, ou logo depois de outras notas: sopro.
  const sons = [];
  let ultimasNotas = -1e9;
  ks.slice(1).filter(([t], i) => t - ks[i][0] >= 0.5).forEach(([t, q, forcado], i) => {
    if (forcado === false) return;
    const som = forcado ?? (!cheia(q) && t - ultimasNotas >= 8 ? 'notas' : 'sopro');
    if (som === 'notas') ultimasNotas = t;
    sons.push(somDeTroca(t, som, i));
  });
  return {
    seek: (t) => desenharVideo(ctx, trilha(t, ks.map(([t0, q]) => [t0, q]), [150, 24]), foco),
    cues: sons,
    // intervalos fora da tela cheia (a música sobe de energia neles)
    fora: ks.flatMap(([t, q], i) => (cheia(q) ? [] : [[t, ks[i + 1]?.[0] ?? 1e9]])),
  };
}

// ------------------------------------------------------------------------------------------
// Montagem: junta câmera, modelos (modelos.js) e legenda; publica seek, CUES e MUSICA
// ------------------------------------------------------------------------------------------

// opcoes = {camera: [[t, enquadramento]], modelos: [...], legenda: {...} | false, musica: {bpm, tom, base, faixas: [[a, b, n]]}}
// Cada modelo é {seek(t), cues?, ocultar?: [[a, b]], energia?: [[a, b, n]], camera?: [[t, enquadramento, som?]]}.
// silencio: [[a, b]] tira os efeitos sonoros desses trechos (o que foi combinado no mapa de som).
function montar({ camera: chaves = [], modelos = [], legenda = {}, musica = {}, silencio = [], formato = null }) {
  aplicarZonaSegura(formato ?? legenda?.formato ?? formatoPadraoDaTela());
  const cv = document.getElementById('video');
  if (cv) { cv.width = TELA.w; cv.height = TELA.h; }
  const cam = camera([...chaves, ...modelos.flatMap((m) => m.camera ?? [])].sort((a, b) => a[0] - b[0]));
  const ocultar = [...(legenda?.ocultar ?? []), ...modelos.flatMap((m) => m.ocultar ?? [])];
  const leg = legenda === false ? null : criarLegenda({ ...legenda, ocultar });
  const papel = document.getElementById('papel');

  window.seek = (t) => {
    cam.seek(t);
    papel.style.backgroundSize = `${44 * (1 + 0.035 * pulso(t))}px ${44 * (1 + 0.035 * pulso(t))}px`;   // o papel respira na batida
    for (const m of modelos) m.seek(t);
    leg?.seek(t);
  };
  window.CUES = [...cam.cues, ...modelos.flatMap((m) => m.cues ?? [])]
    .filter((c) => !silencio.some(([a, b]) => c.t >= a && c.t < b)).sort((a, b) => a.t - b.t);

  // Energia da música ao longo do vídeo: 1 por padrão, 2 fora da tela cheia e nos intervalos dos
  // modelos/da cena. A música muda de seção no compasso mais próximo de cada mudança.
  const faixas = [...cam.fora.map(([a, b]) => [a, b, 2]), ...modelos.flatMap((m) => m.energia ?? []), ...(musica.faixas ?? [])];
  const energia = (t) => faixas.reduce((n, [a, b, e]) => (t >= a && t < b ? Math.max(n, e) : n), musica.base ?? 1);
  const pontos = [...new Set([0, ...faixas.flatMap(([a, b]) => [a, b])])].filter((t) => t < DADOS.duracao).sort((a, b) => a - b);
  const secoes = pontos.map((t) => [t, energia(t + 1e-3)]).filter((s, i, l) => !i || s[1] !== l[i - 1][1]);
  window.MUSICA = {
    bpm_fixo: musica.bpm ?? null, tom: musica.tom ?? null,     // null: os do estilo da música (musica.py)
    secoes, fortes: window.CUES.filter((c) => c.forte).map((c) => c.t),
  };
}

// Prévia ao vivo num navegador comum (sem o vídeo base): abra cena.html?t=12.5
window.addEventListener('load', () => {
  if (navigator.webdriver) return;
  const t = Number(new URLSearchParams(location.search).get('t') ?? 0);
  document.fonts.ready.then(() => window.seek?.(t));
});
