// Gestos vivos: a física dos movimentos do motor. Script clássico, carregado depois de motor.js.
// Adaptação de Renê Samajauskas, a partir de um guia de motion recebido de terceiro.
//
// Ideia central: um gesto é uma cadeia de movimentos pequenos, cada um com a sua curva, somados no
// mesmo elemento. O próximo começa enquanto o anterior ainda assenta (passagem de bastão), e quem
// termina acelerando (queda, saída) pousa primeiro e só então reage. Tudo é função pura de t.
//
//   CURVAS e curva('saiExpo' | 'back:1.4' | 'mola:0.6' | 'quique:0.5:3' ...)
//   cadeia(t0, passos)          monta os tempos de uma cadeia com passagem de bastão
//   somar(t, base, movimentos)  valor de cada propriedade no instante t (camadas que se somam)
//   velocidade(fn, t)           derivada numérica, para esticar e desfocar
//   definirObturador(graus)     regra do ângulo de obturador do motion blur (padrão 180°, cinema)
//   pintar(el, p)               aplica posição, escala, giro, esticamento na direção do movimento e desfoque
//   pancada(t, t0, ...)         resposta de mola a um impulso (vizinhos que reagem, botão que afunda)
//   carregarVelocidade(...)     passagem de velocidade através de um corte (desacelera de v0 até 0)
//   seguir(t, alvos, meiaVida)  troca de alvo no meio do voo sem salto nem overshoot (C1 contínuo)
//   caminhoSuave(t, chaves)     spline Hermite monótona (Fritsch-Carlson) passando por 3+ pontos sem parar
//   DEFASAGEM                   atrasos de grupo: linear, centro, ponto, diagonal, curva, com semente
//   cameraMundo(el, ...)        câmera em camadas: deriva, movimentos, tremor por impacto, zoom em log
//   cameraViva(el, ...)         atalho com deriva contínua ligada pelo temperamento (sem quadro morto)
//   TEMPERAMENTO e temperar()   personalidade do movimento (sóbrio, firme, vivo, brincalhão)
//   checarCadeia(...)           confere encadeamento e anti-padrões (mesma curva, linear, overshoot, lacunas)
//   checarCena(...)             suíte de QA automática (cadeia + câmera viva + quadros mortos)

// ------------------------------------------------------------------------------------------
// Curvas (t de 0 a 1 -> progresso). Saída rápida = "sai*": começa rápido e assenta devagar.
// Entrada = "ent*": começa parada e termina na velocidade máxima (queda, partida).
// ------------------------------------------------------------------------------------------

const c01 = (t) => Math.min(1, Math.max(0, t));
const CURVAS = {
  linear: (t) => t,
  saiQuad: (t) => 1 - (1 - t) ** 2,
  saiCub: (t) => 1 - (1 - t) ** 3,
  saiQuart: (t) => 1 - (1 - t) ** 4,
  saiQuint: (t) => 1 - (1 - t) ** 5,
  saiExpo: (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t)),
  entQuad: (t) => t * t,
  entCub: (t) => t ** 3,
  entQuint: (t) => t ** 5,
  entCirc: (t) => 1 - Math.sqrt(1 - t * t),
  ioQuad: (t) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2),
  ioCub: (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2),
  ioQuint: (t) => (t < 0.5 ? 16 * t ** 5 : 1 - (-2 * t + 2) ** 5 / 2),
  ioSeno: (t) => -(Math.cos(Math.PI * t) - 1) / 2,
  // corre, fica quase parado no meio (vitrine) e corre de novo
  saiEnt: (t) => (t < 0.5 ? (1 - (1 - 2 * t) ** 3) / 2 : 0.5 + (2 * t - 1) ** 3 / 2),
};
// Back: passa do ponto uma vez. s = 1,2 passa 5%; 1,7 passa 10%; 2,5 passa 19%.
const backSai = (s = 1.70158) => (t) => 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2;
// Preparação: recua antes de ir (o mesmo s recua 4% a 10%).
const backEnt = (s = 1.70158) => (t) => (s + 1) * t ** 3 - s * t ** 2;
// Mola normalizada: em t = 1 já assentou (sobra < 0,1%). zeta 1 = sem passar; 0,7 passa 4,6%; 0,5 passa 16%; 0,3 passa 37%.
function molaZ(zeta = 0.7) {
  if (zeta >= 1) { const w = 9.23; return (t) => (t >= 1 ? 1 : 1 - (1 + w * t) * Math.exp(-w * t)); }
  const w0 = 6.91 / zeta, wd = w0 * Math.sqrt(1 - zeta * zeta), k = zeta / Math.sqrt(1 - zeta * zeta);
  return (t) => (t >= 1 ? 1 : 1 - Math.exp(-zeta * w0 * t) * (Math.cos(wd * t) + k * Math.sin(wd * t)));
}
// Quique com chão: queda em gravidade, cada pulo perde energia (e = quanto da velocidade sobra).
// e 0,25 = pesado (livro); 0,5 = objeto comum; 0,7 = borracha.
function quique(e = 0.5, n = 3) {
  const seg = [1]; for (let i = 1; i <= n; i++) seg.push(2 * e ** i);
  const total = seg.reduce((a, b) => a + b, 0);
  return (t) => {
    let x = c01(t) * total;
    if (x <= 1) return x * x;
    x -= 1;
    for (let i = 1; i <= n; i++) {
      if (x <= seg[i]) { const u = (x / seg[i]) * 2 - 1; return 1 - e ** (2 * i) * (1 - u * u); }
      x -= seg[i];
    }
    return 1;
  };
}
// Instantes (0 a 1) de cada contato do quique: para som, achatamento, poeira e vizinhos.
function contatosQuique(e = 0.5, n = 3) {
  const seg = [1]; for (let i = 1; i <= n; i++) seg.push(2 * e ** i);
  const total = seg.reduce((a, b) => a + b, 0);
  let acc = 0; return seg.map((d) => (acc += d) / total);
}

// Família de cada curva e o ponto (fração da duração) em que o próximo movimento pode começar.
// Saídas rápidas passam o bastão cedo; entradas (que terminam rápidas) pousam antes: 1.
const PASSE = { saiExpo: 0.5, saiQuint: 0.55, saiQuart: 0.6, saiCub: 0.65, saiQuad: 0.7, ioQuint: 0.68, ioCub: 0.72, ioQuad: 0.75,
  ioSeno: 0.75, saiEnt: 0.85, linear: 1, entQuad: 1, entCub: 1, entQuint: 1, entCirc: 1 };

// 'saiExpo', 'back:1.4', 'preparo:1.2', 'mola:0.6', 'quique:0.5:3' ou uma função.
function curva(nome) {
  if (typeof nome === 'function') return { f: nome, familia: 'livre', passe: 0.7 };
  const [base, a, b] = String(nome).split(':');
  if (base === 'back') return { f: backSai(a ? +a : 1.70158), familia: 'sai', passe: 0.78, passa: true };
  if (base === 'preparo') return { f: backEnt(a ? +a : 1.70158), familia: 'ent', passe: 1 };
  if (base === 'mola') { const z = a ? +a : 0.7; return { f: molaZ(z), familia: 'sai', passe: z >= 0.7 ? 0.52 : z >= 0.4 ? 0.62 : 0.7, passa: z < 1 }; }
  if (base === 'quique') return { f: quique(a ? +a : 0.5, b ? +b : 3), familia: 'ent', passe: 1, contatos: contatosQuique(a ? +a : 0.5, b ? +b : 3) };
  if (!CURVAS[base]) throw new Error('curva desconhecida: ' + nome);
  return { f: CURVAS[base], familia: base.slice(0, 3) === 'sai' ? 'sai' : base.slice(0, 3) === 'ent' ? 'ent' : base === 'linear' ? 'linear' : 'io', passe: PASSE[base] };
}

// ------------------------------------------------------------------------------------------
// Movimentos que se somam. Um movimento: {p: 'x', d: delta, ini, dur, c: curva}.
// O valor final de cada propriedade = base + soma de todos os deltas, cada um na sua curva.
// Como cada parcela é contínua, a soma nunca salta, por mais que os movimentos se sobreponham.
// ------------------------------------------------------------------------------------------

const _cacheCurva = new Map();
const _curva = (c) => { if (typeof c === 'function') return curva(c); if (!_cacheCurva.has(c)) _cacheCurva.set(c, curva(c)); return _cacheCurva.get(c); };
const parcela = (t, m) => m.d * _curva(m.c).f(c01((t - m.ini) / m.dur));

const NAO_PASSA = new Set(['o', 'blur', 'luz', 'cor', 'valor']);   // opacidade, desfoque, cor e números nunca passam do alvo
function somar(t, base, movimentos) {
  const v = { ...base };
  for (const m of movimentos) v[m.p] = (v[m.p] ?? 0) + parcela(t, m);
  for (const p of NAO_PASSA) if (p in v) v[p] = p === 'o' ? c01(v[p]) : Math.max(0, v[p]);
  return v;
}

// Cadeia de passos de UM elemento, com passagem de bastão automática.
// passos: [{p, d, dur, c, em?, junto?, atraso?, nome?}]
//   em:     fração da duração do passo anterior em que este começa (padrão: o passe da curva anterior)
//   junto:  começa com o passo anterior (é um seguidor: outra propriedade do mesmo gesto) + atraso (s)
//   apos:   começa este tanto de segundos depois do FIM do anterior (pausa deliberada)
// Devolve os movimentos com ini calculado e os marcos: {nome: instante} (o fim de cada passo nomeado
// é o instante do contato, bom para som e reação).
const _cadeiasCena = [];

function cadeia(t0, passos, nome = null) {
  const out = [], marcos = {};
  let lider = null;
  for (const p of passos) {
    let ini;
    if (!lider) ini = t0 + (p.atraso ?? 0);
    else if (p.junto) ini = lider.ini + (p.atraso ?? 0);
    else if (p.apos != null) ini = lider.ini + lider.dur + p.apos;
    else {
      const cv = _curva(lider.c);
      const em = p.em ?? cv.passe;
      ini = lider.ini + lider.dur * (cv.familia === 'ent' ? Math.max(1, em) : em) + (p.atraso ?? 0);
    }
    const m = { ...p, ini };
    out.push(m);
    if (!p.junto) lider = m;
    if (p.nome) { marcos[p.nome] = ini + p.dur; marcos[p.nome + '_ini'] = ini; }
  }
  out.marcos = marcos;
  out.fim = Math.max(...out.map((m) => m.ini + m.dur));
  _cadeiasCena.push({ nome: nome ?? `cadeia#${_cadeiasCena.length + 1}`, movimentos: out });
  return out;
}

// Derivada numérica (unidades por segundo) de uma função de t.
const velocidade = (fn, t, h = 1 / 240) => (fn(t + h) - fn(t - h)) / (2 * h);

// Resposta a um impulso: sobe, passa, volta a zero (vizinho que leva um tranco, tecla que afunda).
// Pico 1 em ~1/4 do primeiro ciclo; dur = tempo até assentar.
function pancada(t, t0, dur = 0.5, zeta = 0.4) {
  const u = (t - t0) / dur;
  if (u <= 0 || u >= 1.2) return 0;
  const w0 = 6.91 / Math.max(0.12, zeta), wd = w0 * Math.sqrt(Math.max(0.01, 1 - zeta * zeta));
  const bruto = Math.exp(-zeta * w0 * u) * Math.sin(wd * u);
  const tp = Math.atan(wd / (zeta * w0)) / wd;                    // instante do pico
  return bruto / (Math.exp(-zeta * w0 * tp) * Math.sin(wd * tp));
}

// Achatar e esticar mantendo a área. k > 0 estica na direção do movimento.
const esticar = (k) => ({ ao: 1 + k, contra: 1 / (1 + k) });

// ------------------------------------------------------------------------------------------
// Pintar um elemento: {x, y, s, sx, sy, r, o, ang, est, vx, vy, blur, ox, oy, ...css}
//   est/ang: estica est (0,1 = 10%) na direção ang (graus), área constante; é o squash & stretch
//   vx/vy:   velocidade na tela (px/s): liga o desfoque de movimento só quando é rápido
//   ox/oy:   ponto de apoio (transform-origin), ex.: '50%', '100%' para achatar apoiado no chão
// ------------------------------------------------------------------------------------------

// Regra de obturador do motion blur:
//   90° = seco/ação | 180° = cinema (padrão) | 225-270° = mais fluido/premium | 360° = chicotada/transição
let ANGULO_OBTURADOR = 180;
function definirObturador(graus = 180) {
  ANGULO_OBTURADOR = Math.max(0, Math.min(360, Number(graus) || 0));
  return ANGULO_OBTURADOR;
}
let _defs = null, _nFiltro = 0;
function _filtroDe(el) {
  if (el._filtro) return el._filtro;
  if (!_defs) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
    _defs = document.createElementNS(svg.namespaceURI, 'defs'); svg.appendChild(_defs); document.body.appendChild(svg);
  }
  const f = document.createElementNS(_defs.namespaceURI, 'filter'), id = 'mb' + (_nFiltro++);
  f.setAttribute('id', id); f.setAttribute('x', '-50%'); f.setAttribute('y', '-50%'); f.setAttribute('width', '200%'); f.setAttribute('height', '200%');
  const g = document.createElementNS(_defs.namespaceURI, 'feGaussianBlur'); f.appendChild(g); _defs.appendChild(f);
  return (el._filtro = { id, g });
}
// Desfoque proporcional à velocidade e ao ângulo de obturador (px/quadro * angulo/360). Parado: nítido.
function desfoqueMovimento(el, vx = 0, vy = 0, extra = 0, angulo = ANGULO_OBTURADOR) {
  const fps = window.DADOS?.fps ?? 30;
  const exposicao = Math.max(0, Math.min(360, angulo)) / 360;
  const bx = Math.abs(vx) / fps * exposicao, by = Math.abs(vy) / fps * exposicao;
  if (bx < 1.5 && by < 1.5 && extra < 0.3) { if (el._comFiltro) { el.style.filter = ''; el._comFiltro = false; } return; }
  const f = _filtroDe(el);
  f.g.setAttribute('stdDeviation', `${(bx / 2.5 + extra).toFixed(2)} ${(by / 2.5 + extra).toFixed(2)}`);
  el.style.filter = `url(#${f.id})`; el._comFiltro = true;
}

function pintar(el, p) {
  const { x = 0, y = 0, s = 1, sx = 1, sy = 1, r = 0, o, ang = 0, est = 0, vx = 0, vy = 0, blur = 0, obturador = ANGULO_OBTURADOR, ox, oy, z, rx = 0, ry = 0, ...css } = p;
  const k = 1 + est;
  const giro3d = rx || ry ? ` rotateX(${rx}deg) rotateY(${ry}deg)` : '';
  el.style.transform = `translate(${x}px, ${y}px)${giro3d} rotate(${r}deg)` +
    (est ? ` rotate(${ang}deg) scale(${k}, ${1 / k}) rotate(${-ang}deg)` : '') + ` scale(${s * sx}, ${s * sy})`;
  if (ox !== undefined) el.style.transformOrigin = `${ox} ${oy ?? '50%'}`;
  if (o !== undefined) el.style.opacity = c01(o);
  if (z !== undefined) el.style.zIndex = z;
  desfoqueMovimento(el, vx, vy, blur, obturador);
  for (const c in css) el.style[c] = typeof css[c] === 'number' && !['zIndex', 'fontWeight', 'flex', 'opacity'].includes(c) ? css[c] + 'px' : css[c];
}

// Esticamento a partir da velocidade (px/s): devolve {est, ang} para pintar(). k = quanto estica no máximo.
function esticaPelaVelocidade(vx, vy, k = 0.12, vRef = 2500) {
  const v = Math.hypot(vx, vy);
  if (v < 30) return { est: 0, ang: 0 };
  return { est: k * Math.min(1, v / vRef), ang: Math.atan2(vy, vx) * 180 / Math.PI };
}

// ------------------------------------------------------------------------------------------
// Grupos: nada começa junto. Atrasos (em segundos) por padrão de disposição.
// ------------------------------------------------------------------------------------------

const _semente = (i, s = 1) => { const v = Math.sin(i * 12.9898 + s * 78.233) * 43758.5453; return v - Math.floor(v); };
const DEFASAGEM = {
  linear: (i, gap) => i * gap,
  centro: (i, n, gap) => Math.abs(i - (n - 1) / 2) * gap,
  ponto: (x, y, ox, oy, pxPorSeg = 3000) => Math.hypot(x - ox, y - oy) / pxPorSeg,      // onda de choque
  diagonal: (linha, coluna, gap) => (linha + coluna) * gap,
  curva: (i, n, total, c = 'saiQuad') => (n <= 1 ? 0 : total * _curva(c).f(i / (n - 1))),
  // espalha ±quanto do gap, sempre igual para o mesmo item (sem Math.random)
  semente: (atraso, gap, i, quanto = 0.25, s = 1) => atraso + (_semente(i, s) * 2 - 1) * gap * quanto,
  // gap que cabe: a fila inteira nunca demora mais que `teto` vezes um item
  caber: (n, gap, durItem, teto = 1) => (n <= 1 ? 0 : Math.min(gap, (durItem * teto) / (n - 1))),
};

// ------------------------------------------------------------------------------------------
// Ruído suave com semente (para tremor e respiração) e trauma: impactos somam, decaem, tremor = trauma².
// ------------------------------------------------------------------------------------------

const _h = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
function ruidoSuave(t, s) { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return (_h(i + s * 1000) * (1 - u) + _h(i + 1 + s * 1000) * u) * 2 - 1; }
const ruidoFbm = (t, s) => ruidoSuave(t, s) * 0.7 + ruidoSuave(t * 2.3, s + 7) * 0.3;
// impactos: [{t, forca 0..1}]; decai `porSeg` por segundo (padrão: some em ~0,25 s)
const trauma = (t, impactos, porSeg = 4) => Math.min(1, impactos.reduce((a, e) => (t < e.t ? a : a + Math.max(0, e.forca - (t - e.t) * porSeg)), 0));

// ------------------------------------------------------------------------------------------
// Câmera em camadas sobre um "mundo" (um div com todo o conteúdo, maior que a tela).
//   deriva:     {x, y, zoom, giro} por segundo (linear) e {respira: amplitude px, periodo s} (seno)
//   movimentos: [{ini, dur, x, y, zoom (em log: 0,2 ~ +22%), giro, c}] somados; use cadeia() para encadear
//   impactos:   [{t, forca}] tremor curto que some (raro: tremor forte e contínuo incomoda)
//   mao:        respiração de câmera na mão (0 = desligada)
// Devolve {seek(t) -> estado, estado(t), vel(t)}. O zoom gira em torno do centro da tela, que é o
// ponto do mundo (x, y) para onde a câmera olha: zoom e ponto andam juntos, o assunto não escorrega.
// ------------------------------------------------------------------------------------------

// Escala mínima para não expor borda ao inclinar a câmera.
function escalaOverscan(giroGraus, W = TELA.w, H = TELA.h) {
  const rad = Math.abs(giroGraus) * Math.PI / 180;
  if (rad < 1e-4) return 1;
  return Math.cos(rad) + (Math.max(W, H) / Math.min(W, H)) * Math.sin(rad);
}

// Registro automático das câmeras criadas na cena (usado pelo QA automático no --quadros).
const _camerasCena = [];

// Satura suavemente uma deriva linear num teto (assintótico em tanh: velocidade natural no início, nunca estoura em cenas longas).
const _limitarDeriva = (valor, teto) => (teto && teto > 0 ? teto * Math.tanh(valor / teto) : valor);

function cameraMundo(el, { inicio = { x: 0, y: 0, zoom: 0, giro: 0 }, deriva = {}, movimentos = [], impactos = [], mao = 0, tremor = 1, obturador = null, overscan = false } = {}) {
  const W = TELA.w, H = TELA.h;
  const tetoX = deriva.tetoX ?? 28;
  const tetoY = deriva.tetoY ?? 20;
  const tetoZoom = deriva.tetoZoom ?? 0.06;   // log: exp(0.06) ≈ +6,2% máximo
  const tetoGiro = deriva.tetoGiro ?? 0.8;    // graus máximos de inclinação por deriva
  const estado = (t) => {
    const v = { x: inicio.x, y: inicio.y, zoom: inicio.zoom ?? 0, giro: inicio.giro ?? 0 };
    v.x += _limitarDeriva((deriva.x ?? 0) * t, tetoX);
    v.y += _limitarDeriva((deriva.y ?? 0) * t, tetoY);
    v.zoom += _limitarDeriva((deriva.zoom ?? 0) * t, tetoZoom);
    v.giro += _limitarDeriva((deriva.giro ?? 0) * t, tetoGiro);
    if (deriva.respira) { const ph = (2 * Math.PI * t) / (deriva.periodo ?? 6); v.x += deriva.respira * Math.sin(ph); v.y += deriva.respira * 0.6 * Math.sin(ph * 0.73 + 1); }
    for (const m of movimentos) {
      const u = _curva(m.c ?? 'ioCub').f(c01((t - m.ini) / m.dur));
      v.x += (m.x ?? 0) * u; v.y += (m.y ?? 0) * u; v.zoom += (m.zoom ?? 0) * u; v.giro += (m.giro ?? 0) * u;
    }
    const k = trauma(t, impactos) ** 2 * tremor;
    const th = t * 12, tm = t * 0.8;
    v.x += ruidoFbm(th, 1) * k * 0.014 * W + ruidoFbm(tm, 11) * 0.004 * W * mao;
    v.y += ruidoFbm(th, 2) * k * 0.014 * W + ruidoFbm(tm, 12) * 0.004 * W * mao;
    v.giro += ruidoFbm(th, 3) * k * 1.4 + ruidoFbm(tm, 13) * 0.4 * mao;
    return v;
  };
  const vel = (t) => { const a = estado(t - 1 / 240), b = estado(t + 1 / 240); return { x: (b.x - a.x) * 120, y: (b.y - a.y) * 120, zoom: (b.zoom - a.zoom) * 120, giro: (b.giro - a.giro) * 120 }; };

  // QA automático da câmera: verifica quadros mortos, tamanho mínimo de movimento e quadro final vivo.
  const checar = (duracao = window.DADOS?.duracao ?? 6, fps = window.DADOS?.fps ?? 30) => {
    const avisos = [];
    const total = Math.max(2, Math.round(duracao * fps));
    let mortos = 0;
    for (let f = 1; f < total; f++) {
      const a = estado((f - 1) / fps), b = estado(f / fps);
      const dPos = Math.hypot(b.x - a.x, b.y - a.y);
      const dZoom = Math.abs(Math.exp(b.zoom) - Math.exp(a.zoom)) * Math.min(W, H);
      const dGiro = Math.abs(b.giro - a.giro) * 10;
      if (Math.max(dPos, dZoom, dGiro) < 0.15) mortos++;
    }
    if (mortos > 0) avisos.push(`Câmera: ${mortos} quadro(s) parado(s) sem deriva contínua (ative deriva/cameraViva)`);
    const vFim = vel(Math.max(0, duracao - 1 / fps));
    const movFim = Math.hypot(vFim.x, vFim.y) / fps + Math.abs(vFim.zoom) * Math.min(W, H) / fps + Math.abs(vFim.giro) * 10 / fps;
    if (movFim < 0.1) avisos.push('Câmera: o último quadro termina congelado (termine em deriva suave)');
    for (const [idx, m] of movimentos.entries()) {
      const dist = Math.hypot(m.x ?? 0, m.y ?? 0);
      const zoomPct = Math.abs(Math.exp(m.zoom ?? 0) - 1);
      const giroAbs = Math.abs(m.giro ?? 0);
      if (dist > 0 && dist < Math.min(W, H) * 0.08 && zoomPct < 0.10 && giroAbs < 1.5) {
        avisos.push(`Câmera movimento #${idx + 1}: deslocamento muito pequeno (${Math.round(dist)} px; ou faça um movimento assumido >= 15% ou use deriva)`);
      }
    }
    return avisos;
  };

  const api = {
    estado, vel, checar, movimentos, deriva,
    seek(t, { desfoque = true, obturador: obtSeek = obturador } = {}) {
      const c = estado(t);
      const zBase = Math.exp(c.zoom);
      const z = overscan ? Math.max(zBase, escalaOverscan(c.giro, W, H)) : zBase;
      el.style.transformOrigin = '0 0';
      el.style.transform = `translate(${W / 2}px, ${H / 2}px) rotate(${-c.giro}deg) scale(${z}) translate(${-c.x}px, ${-c.y}px)`;
      if (!desfoque) desfoqueMovimento(el, 0, 0);
      else {
        const v = vel(t);
        const zv = Math.abs(v.zoom) * W * 0.35;      // zoom rápido também borra (aproximado)
        desfoqueMovimento(el, v.x * z + zv, v.y * z + zv, 0, obtSeek ?? ANGULO_OBTURADOR);
      }
      return c;
    },
  };
  _camerasCena.push(api);
  return api;
}

// Presets de câmera viva por temperamento: mantém vida contínua com teto suave (não estoura em cenas longas).
// `fala`: movimento quase imperceptível (zoom leve + deslize horizontal, sem giro nem balanço) para momentos falados.
const PRESET_CAMERA_VIVA = {
  fala:       { deriva: { zoom: 0.0025, tetoZoom: 0.04, x: 1.2, tetoX: 22, respira: 0, giro: 0 }, mao: 0, overscan: true },
  sobrio:     { deriva: { zoom: 0.006, tetoZoom: 0.06, respira: 4,  periodo: 7.0, giro: 0.02, tetoGiro: 0.4 }, mao: 0,    overscan: true },
  firme:      { deriva: { zoom: 0.009, tetoZoom: 0.07, respira: 8,  periodo: 6.0, giro: 0.03, tetoGiro: 0.6 }, mao: 0,    overscan: true },
  vivo:       { deriva: { zoom: 0.012, tetoZoom: 0.09, respira: 12, periodo: 5.0, giro: 0.05, tetoGiro: 0.8 }, mao: 0.15, overscan: true },
  brincalhao: { deriva: { zoom: 0.015, tetoZoom: 0.10, respira: 14, periodo: 4.5, giro: 0.06, tetoGiro: 1.0 }, mao: 0.25, overscan: true },
};

// Atalho recomendado para toda cena: câmera viva já ligada com centro no meio da tela e overscan seguro.
function cameraViva(el, { estilo = _nomeTemperamento, inicio, deriva = {}, ...resto } = {}) {
  const base = PRESET_CAMERA_VIVA[estilo] ?? PRESET_CAMERA_VIVA.firme;
  return cameraMundo(el, {
    inicio: inicio ?? { x: TELA.w / 2, y: TELA.h / 2, zoom: 0, giro: 0 },
    deriva: { ...base.deriva, ...deriva },
    mao: resto.mao ?? base.mao,
    overscan: resto.overscan ?? base.overscan,
    ...resto,
  });
}

// ------------------------------------------------------------------------------------------
// Temperamento: a personalidade do movimento. Vem da marca (Contexto/design.md) e do contexto
// (Reels pede impacto, carrossel pede calma). Os gestos prontos leem TEMP.
//   passa:     quanto o "back" passa do ponto (s)        zeta:      mola (1 = nada passa)
//   achata:    achatamento no contato                    estica:    esticamento no voo
//   quique:    energia que sobra no quique (e)           preparo:   recuo antes de ir (s)
//   ritmo:     multiplica as durações                    gap:       multiplica as defasagens
//   camera:    tamanho dos movimentos de câmera          tremor:    força do tremor em impactos (0 = nunca)
//   obturador: ângulo de obturador do motion blur (graus)
// ------------------------------------------------------------------------------------------

const TEMPERAMENTO = {
  sobrio:     { passa: 0.9, zeta: 0.88, achata: 0.03, estica: 0.03, quique: 0.22, preparo: 0.7, ritmo: 1.3,  gap: 1.4,  camera: 0.5, tremor: 0,    obturador: 180 },
  firme:      { passa: 1.2, zeta: 0.72, achata: 0.07, estica: 0.06, quique: 0.35, preparo: 1.1, ritmo: 1.0,  gap: 1.0,  camera: 0.8, tremor: 0.35, obturador: 180 },
  vivo:       { passa: 1.7, zeta: 0.55, achata: 0.14, estica: 0.11, quique: 0.5,  preparo: 1.5, ritmo: 0.9,  gap: 0.85, camera: 1.0, tremor: 0.7,  obturador: 225 },
  brincalhao: { passa: 2.5, zeta: 0.35, achata: 0.24, estica: 0.17, quique: 0.65, preparo: 2.0, ritmo: 0.85, gap: 0.8,  camera: 1.1, tremor: 1,    obturador: 270 },
};
let _nomeTemperamento = 'firme';
let TEMP = { ...TEMPERAMENTO.firme };
// temperar('vivo') ou temperar('firme', {quique: 0.45}) para ajustar um ponto da personalidade.
function temperar(nome, ajuste = {}) {
  _nomeTemperamento = TEMPERAMENTO[nome] ? nome : 'firme';
  TEMP = { ...TEMPERAMENTO[_nomeTemperamento], ...ajuste };
  definirObturador(TEMP.obturador);
  return TEMP;
}

// ------------------------------------------------------------------------------------------
// Checagem das regras de encadeamento e anti-padrões (roda no --quadros e no console da prévia).
// elementos: [{nome, movimentos}] (movimentos = saída de cadeia ou lista própria)
// opcoes: { lacunaMax: 1.2, temCameraViva: false }
// ------------------------------------------------------------------------------------------

function checarCadeia(elementos, opcoes = {}) {
  const avisos = [];
  const curvasPrincipais = [];
  const intervalosAtivos = [];
  const lacunaMax = opcoes.lacunaMax ?? 1.2;

  for (const { nome, movimentos } of elementos) {
    const principais = movimentos.filter((m) => !m.junto).sort((a, b) => a.ini - b.ini);
    for (let i = 1; i < principais.length; i++) {
      const a = principais[i - 1], b = principais[i], cv = _curva(a.c), fimA = a.ini + a.dur;
      if (cv.familia === 'ent' && b.ini < fimA - 1e-3) avisos.push(`${nome}: "${b.p}" começa antes de "${a.p}" pousar (curva de entrada termina rápida: pouse e reaja)`);
      if ((cv.familia === 'sai' || cv.familia === 'io') && b.ini >= fimA - 1e-3 && !b.apos) avisos.push(`${nome}: "${a.p}" para por completo antes de "${b.p}" (passe o bastão em ~${Math.round(cv.passe * 100)}%)`);
    }
    const overshoots = [];
    for (const m of movimentos) {
      const cv = _curva(m.c);
      if (NAO_PASSA.has(m.p) && cv.passa) avisos.push(`${nome}: "${m.p}" usa curva que passa do alvo (opacidade, desfoque, cor e números não passam)`);
      if (!m.junto && !m.deriva && cv.familia === 'linear' && !NAO_PASSA.has(m.p)) {
        avisos.push(`${nome}: "${m.p}" usa curva linear em movimento principal (use curva física ou marque deriva: true)`);
      }
      if (!m.junto && typeof m.c === 'string' && !m.deriva) curvasPrincipais.push(m.c);
      if (!m.junto) intervalosAtivos.push([m.ini, m.ini + m.dur]);
      if (cv.passa) overshoots.push(m);
    }
    // Overshoot simultâneo em mais de uma propriedade do mesmo elemento
    for (let i = 0; i < overshoots.length; i++) {
      for (let j = i + 1; j < overshoots.length; j++) {
        const a = overshoots[i], b = overshoots[j];
        if (a.p !== b.p && a.ini < b.ini + b.dur && b.ini < a.ini + a.dur) {
          avisos.push(`${nome}: overshoot simultâneo em "${a.p}" e "${b.p}" (deixe o overshoot em uma propriedade só)`);
        }
      }
    }
  }

  // Anti-padrão: mesma curva em todos os movimentos principais
  if (curvasPrincipais.length >= 4 && new Set(curvasPrincipais).size === 1) {
    avisos.push(`Mesma curva em tudo: todos os ${curvasPrincipais.length} movimentos principais usam "${curvasPrincipais[0]}" (varie por função: entrada, painel, saída ou câmera)`);
  }

  // Anti-padrão: inícios idênticos do mesmo movimento em elementos diferentes (Axiom 5)
  const vistos = new Map();
  for (const { nome, movimentos } of elementos) for (const m of movimentos) {
    if (m.junto) continue;
    const chave = `${m.p}|${m.c}|${m.dur}|${m.ini.toFixed(3)}`;
    if (vistos.has(chave) && vistos.get(chave) !== nome) avisos.push(`${nome} e ${vistos.get(chave)} fazem "${m.p}" no mesmo instante (defase)`);
    vistos.set(chave, nome);
  }

  // Continuidade: verifica lacunas mortas sem nenhum movimento acontecendo
  const temCam = opcoes.temCameraViva ?? (_camerasCena.length > 0);
  if (intervalosAtivos.length >= 2) {
    intervalosAtivos.sort((a, b) => a[0] - b[0]);
    let fimAtual = intervalosAtivos[0][1];
    for (let i = 1; i < intervalosAtivos.length; i++) {
      const [ini, fim] = intervalosAtivos[i];
      const lacuna = ini - fimAtual;
      if (lacuna > lacunaMax) {
        avisos.push(`Continuidade: lacuna de ${lacuna.toFixed(2)} s sem movimento principal (${fimAtual.toFixed(2)} s a ${ini.toFixed(2)} s)${temCam ? ' (câmera viva cobre o fundo, mas avalie um evento intermediário)' : ' (quadros mortos)'}`);
      }
      if (fim > fimAtual) fimAtual = fim;
    }
  }

  return avisos;
}

// Suíte completa de QA da cena: junta checarCadeia, câmera(s) e GSAP (se carregado).
function checarCena({ elementos = _cadeiasCena, cameras = _camerasCena, duracao = window.DADOS?.duracao ?? 6, fps = window.DADOS?.fps ?? 30, lacunaMax = 1.2 } = {}) {
  const avisos = [];
  if (elementos.length) avisos.push(...checarCadeia(elementos, { lacunaMax, temCameraViva: cameras.length > 0 }));
  for (const cam of cameras) if (typeof cam?.checar === 'function') avisos.push(...cam.checar(duracao, fps));
  if (typeof window.checarGsap === 'function') avisos.push(...window.checarGsap({ duracao, lacunaMax, temCameraViva: cameras.length > 0 }));
  return avisos;
}

// Hook automático usado pelo render.mjs --quadros quando a cena não define window.CHECAR manual.
window._checarAutomatico = () => checarCena();

// Tempo mínimo de leitura (s) de um texto parado na tela.
function tempoDeLeitura(texto, { falado = false, numero = false } = {}) {
  const n = texto.replace(/\s+/g, ' ').trim().length, palavras = texto.trim().split(/\s+/).length;
  if (numero) return 1.7;
  if (falado && palavras <= 2) return 0.6;
  if (palavras <= 3) return 1.0;
  if (palavras <= 6) return Math.max(1.2, n / 14);
  return Math.max(1.8, n / 13);
}

// Loop sem emenda (carrossel): o tempo volta ao zero em `periodo`, e o que for periódico (deriva,
// respiração) deve ter período que divide o loop. respiraLoop dá um seno que fecha certinho.
const tempoLoop = (t, periodo) => ((t % periodo) + periodo) % periodo;
const respiraLoop = (t, periodo, voltas = 1, fase = 0) => Math.sin((2 * Math.PI * voltas * t) / periodo + fase);

// ------------------------------------------------------------------------------------------
// Primitivas de continuidade entre cortes e múltiplos pontos (adaptadas de Leonxlnx/cinetic, MIT).
// Todas são funções puras de t (em segundos).
// ------------------------------------------------------------------------------------------

// Passagem de velocidade através de um corte: em t = t0 a cena entra em -v0*(dur/4) com velocidade v0
// (unidades/s) e desacelera exponencialmente até chegar em 0 em t0 + dur. Some ao alvo final: alvo + carregarVelocidade(...).
function carregarVelocidade(t, t0, v0, dur = 0.6) {
  if (dur <= 0) return 0;
  const dt = t - t0;
  const tau = dur / 4;
  if (dt <= 0) return -v0 * tau;
  if (dt >= dur - 1e-9) return 0;
  return (-v0 * tau * (Math.exp(-dt / tau) - Math.exp(-4))) / (1 - Math.exp(-4));
}

// Curva criticamente amortecida a partir do repouso (velocidade inicial 0, zero overshoot, cauda exponencial).
// meiaVida: tempo (s) até percorrer metade do caminho (~99% em 4 meias-vidas).
function assentar(dt, meiaVida = 0.25) {
  if (dt <= 0) return 0;
  const x = (dt * 1.6783469900166608) / Math.max(1e-4, meiaVida);
  return 1 - (1 + x) * Math.exp(-x);
}

// Seguir alvos com continuidade de velocidade (C1) e zero overshoot, mesmo mudando de destino no meio do voo.
// alvos: [[t0, valor0], [t1, valor1], ...] (valor pode ser número ou objeto de números).
function seguir(t, alvos, meiaVida = 0.25) {
  if (!alvos?.length) return 0;
  if (typeof alvos[0][1] === 'number') {
    let v = alvos[0][1];
    for (let i = 1; i < alvos.length; i++) v += (alvos[i][1] - alvos[i - 1][1]) * assentar(t - alvos[i][0], meiaVida);
    return v;
  }
  const v = { ...alvos[0][1] };
  for (let i = 1; i < alvos.length; i++) {
    const a = assentar(t - alvos[i][0], meiaVida);
    for (const k in v) v[k] += (alvos[i][1][k] - alvos[i - 1][1][k]) * a;
  }
  return v;
}

// Spline Hermite cúbica monótona (tangentes de Fritsch-Carlson): passa por 3+ pontos sem parar nem dar overshoot.
// chaves: [[t0, v0], [t1, v1], ...] ordenadas por t (v pode ser número ou objeto de números).
function _hermiteEscalar(t, ts, vs) {
  const n = ts.length;
  if (t <= ts[0]) return vs[0];
  if (t >= ts[n - 1]) return vs[n - 1];
  const h = [], d = [];
  for (let i = 0; i < n - 1; i++) {
    h[i] = Math.max(1e-6, ts[i + 1] - ts[i]);
    d[i] = (vs[i + 1] - vs[i]) / h[i];
  }
  const m = new Array(n).fill(0);
  for (let i = 1; i < n - 1; i++) {
    if (d[i - 1] * d[i] > 0) {
      const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1];
      m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]);
    }
  }
  let idx = 0;
  while (idx < n - 2 && t > ts[idx + 1]) idx++;
  const u = (t - ts[idx]) / h[idx], u2 = u * u, u3 = u2 * u;
  return (2 * u3 - 3 * u2 + 1) * vs[idx] + (u3 - 2 * u2 + u) * h[idx] * m[idx]
    + (-2 * u3 + 3 * u2) * vs[idx + 1] + (u3 - u2) * h[idx] * m[idx + 1];
}

function caminhoSuave(t, chaves) {
  if (!chaves?.length) return 0;
  if (chaves.length === 1) return typeof chaves[0][1] === 'number' ? chaves[0][1] : { ...chaves[0][1] };
  const ts = chaves.map((c) => c[0]);
  if (typeof chaves[0][1] === 'number') return _hermiteEscalar(t, ts, chaves.map((c) => c[1]));
  const out = {};
  for (const k in chaves[0][1]) out[k] = _hermiteEscalar(t, ts, chaves.map((c) => c[1][k]));
  return out;
}
