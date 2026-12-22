// Efeitos de acabamento para as cenas (DOM). Tudo é função pura do tempo, como o resto do motor.
// Carregar depois de motor.js e gestos.js.
//
//   grao(pai, {forca})                         grão de filme por cima de tudo (tira o "plástico")
//   glitch(alvo, impulsos)                     ruptura controlada: canais separados + faixas deslocadas
//   brilho(cor, raio, forca)                   string de filtro CSS de brilho (glow) para guiar o olho
//   cortina.iris / diagonal / persiana / barra / fenda / pixel  varridas e cortes de resolução
//   transferirTinta(canvas, mascA, mascB, ...)  transferência de tinta por curva de Morton (Z-order)
//   matte(caixa, {texto, ...})                 track matte: a tipografia vira janela para o que está dentro de caixa
//   paralaxe(camadas, x, y)                    camadas em profundidades diferentes (fator 0.35, 0.7, 1, 1.25...)
//
// Critério: cada efeito tem um motivo na edição. Glitch marca uma virada (curto e raro), grão é
// constante e fraco, brilho só no que o olho deve seguir, varrida com direção e sem pausa morta.

// ------------------------------------------------------------------ grão
// Seis ladrilhos de ruído pré-gerados; acompanha o fps do render por padrão (sem cadência irregular).
// Mistura overlay: some no branco puro e no preto puro, aparece nos meios-tons.
function grao(pai, { forca = 0.07, tam = 220, fps = null, semente = 11 } = {}) {
  const fpsEfetivo = fps ?? (window.DADOS?.fps ?? 30);
  const r = rng(semente);
  const urls = Array.from({ length: 6 }, () => {
    const c = document.createElement('canvas'); c.width = c.height = tam;
    const ctx = c.getContext('2d'), img = ctx.createImageData(tam, tam);
    for (let i = 0; i < img.data.length; i += 4) {
      const v = 128 + (r() + r() + r() - 1.5) * 150;
      img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    return c.toDataURL();
  });
  const camada = el('div', 'abs', pai);
  const { w, h } = window.TELA ?? { w: 1080, h: 1920 };
  S(camada, { width: w, height: h, pointerEvents: 'none', mixBlendMode: 'overlay', zIndex: 50 });
  return {
    camada,
    seek(t, f = forca) {
      const q = Math.floor(t * fpsEfetivo), rr = rng(q * 7 + semente);
      camada.style.backgroundImage = `url(${urls[q % urls.length]})`;
      camada.style.backgroundPosition = `${Math.floor(rr() * tam)}px ${Math.floor(rr() * tam)}px`;
      camada.style.opacity = f;
    },
  };
}

// ------------------------------------------------------------------ glitch
// impulsos: [{t, dur, forca}] (forca 0..1). Fora dos impulsos o filtro sai (custo zero, imagem limpa).
// O desenho do glitch muda em degraus (30 por segundo), não liso: falha digital não tem easing.
let _nGlitch = 0;
function glitch(alvo, impulsos) {
  const id = `glitch${_nGlitch++}`;
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
  svg.innerHTML = `<filter id="${id}" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
    <feTurbulence type="fractalNoise" baseFrequency="0 0.06" numOctaves="1" seed="1" result="faixas"/>
    <feDisplacementMap in="SourceGraphic" in2="faixas" scale="0" xChannelSelector="R" yChannelSelector="A" result="desl"/>
    <feColorMatrix in="desl" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r"/>
    <feOffset in="r" dx="0" dy="0" result="r2"/>
    <feColorMatrix in="desl" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" result="gb"/>
    <feOffset in="gb" dx="0" dy="0" result="gb2"/>
    <feBlend in="r2" in2="gb2" mode="screen"/>
  </filter>`;
  document.body.appendChild(svg);
  const f = svg.querySelector('filter');
  const [turb, desl, , offR, , offGB] = f.children;
  return {
    seek(t) {
      let k = 0;
      for (const i of impulsos) {
        if (t >= i.t && t < i.t + i.dur) k = Math.max(k, i.forca * (1 - 0.5 * (t - i.t) / i.dur));
      }
      if (k <= 0.001) { alvo.style.filter = ''; return; }
      const q = Math.floor(t * 30), r = rng(q * 13 + 5);
      turb.setAttribute('seed', String(q % 97));
      turb.setAttribute('baseFrequency', `0 ${0.02 + r() * 0.08}`);
      desl.setAttribute('scale', String(k * (18 + r() * 60)));
      const d = k * (6 + r() * 16);
      offR.setAttribute('dx', String(d)); offGB.setAttribute('dx', String(-d * 0.7));
      offR.setAttribute('dy', String((r() - 0.5) * k * 10));
      alvo.style.filter = `url(#${id})`;
    },
  };
}

// ------------------------------------------------------------------ brilho
// Luz em volta do que o olho deve seguir: dois halos (perto e longe) da mesma cor.
const brilho = (cor = 'var(--destaque)', raio = 18, forca = 1) =>
  forca <= 0.01 ? '' : `drop-shadow(0 0 ${raio * 0.4 * forca}px ${cor}) drop-shadow(0 0 ${raio * forca}px ${cor})`;

// ------------------------------------------------------------------ varridas (wipes)
// p de 0 a 1 (já com a curva aplicada). A cena que ENTRA recebe o recorte; a que sai fica embaixo.
const cortina = {
  // círculo que abre a partir de (cx, cy)
  iris(el, p, cx = 540, cy = 960) {
    const { w, h } = window.TELA ?? { w: 1080, h: 1920 };
    const rmax = Math.hypot(Math.max(cx, w - cx), Math.max(cy, h - cy));
    el.style.clipPath = p >= 1 ? '' : `circle(${p * rmax}px at ${cx}px ${cy}px)`;
  },
  // borda reta inclinada varrendo da esquerda para a direita (angulo em graus em relação à vertical)
  diagonal(el, p, angulo = 18) {
    const { w, h } = window.TELA ?? { w: 1080, h: 1920 };
    const inc = Math.tan(angulo * Math.PI / 180) * h, x = -inc + p * (w + inc);
    el.style.clipPath = p >= 1 ? '' : `polygon(0 0, ${x + inc}px 0, ${x}px ${h}px, 0 ${h}px)`;
    return x;   // posição da borda (embaixo), para colar uma barra de cor que lidera a varrida
  },
  // persiana: n tiras que crescem juntas, com defasagem leve de uma para a outra
  persiana(el, p, n = 8, horizontal = true) {
    if (p >= 1) { el.style.maskImage = el.style.webkitMaskImage = ''; return; }
    const { w, h } = window.TELA ?? { w: 1080, h: 1920 };
    const lado = (horizontal ? h : w) / n, partes = [];
    for (let i = 0; i < n; i++) {
      const pi = c01(p * 1.6 - (i / n) * 0.6), a = i * lado, b = a + lado * pi;
      partes.push(`#000 ${a}px ${b}px`, `transparent ${b}px ${(i + 1) * lado}px`);
    }
    const m = `linear-gradient(${horizontal ? '180deg' : '90deg'}, ${partes.join(', ')})`;
    el.style.maskImage = el.style.webkitMaskImage = m;
  },
  // barra: a cena nova entra empurrando de um lado (de: 'baixo', 'cima', 'esq', 'dir')
  barra(el, p, de = 'baixo') {
    const q = (1 - p) * 100;
    const ins = { baixo: `${q}% 0 0 0`, cima: `0 0 ${q}% 0`, esq: `0 ${q}% 0 0`, dir: `0 0 0 ${q}%` }[de];
    el.style.clipPath = p >= 1 ? '' : `inset(${ins})`;
  },
  // fenda: abre uma fenda a partir de `pivo` (0..1) revelando a cena nova em escala 1:1 no meio
  // (adaptado de Leonxlnx/cinetic fx.py split, licença MIT).
  fenda(elNova, p, { eixo = 'x', pivo = 0.5 } = {}) {
    if (p <= 0) { elNova.style.clipPath = 'inset(50% 50% 50% 50%)'; return; }
    if (p >= 1) { elNova.style.clipPath = ''; return; }
    const s = p * p * (3 - 2 * p);
    const antes = (pivo * (1 - s)) * 100;
    const depois = ((1 - pivo) * (1 - s)) * 100;
    elNova.style.clipPath = eixo === 'y' ? `inset(${antes}% 0 ${depois}% 0)` : `inset(0 ${depois}% 0 ${antes}%)`;
  },
  // pixel: corte por resolução em potências de 2 (pixeliza A até `pico`, troca seco para B e resolve sem dissolve;
  // adaptado de Leonxlnx/cinetic fx.py coarse_cut, licença MIT).
  pixel: (() => {
    let _svg = null, _flood = null, _tile = null, _morph = null, _id = 'cortinaPixel0';
    function garantirFiltro() {
      if (_svg) return;
      const ns = 'http://www.w3.org/2000/svg';
      _svg = document.createElementNS(ns, 'svg');
      _svg.setAttribute('width', 0); _svg.setAttribute('height', 0); _svg.style.position = 'absolute';
      _svg.innerHTML = `<filter id="${_id}" x="0" y="0" width="100%" height="100%">
        <feFlood x="0" y="0" width="2" height="2"/>
        <feComposite width="8" height="8"/>
        <feTile result="grade"/>
        <feComposite in="SourceGraphic" in2="grade" operator="in"/>
        <feMorphology operator="dilate" radius="4"/>
      </filter>`;
      document.body.appendChild(_svg);
      [_flood, _tile, , , _morph] = _svg.querySelector('filter').children;
    }
    return (elSai, elEntra, p, { celula = 32, pico = 0.42 } = {}) => {
      if (p <= 0) { elSai.style.display = ''; elSai.style.filter = ''; elEntra.style.display = 'none'; elEntra.style.filter = ''; return; }
      if (p >= 1) { elSai.style.display = 'none'; elSai.style.filter = ''; elEntra.style.display = ''; elEntra.style.filter = ''; return; }
      garantirFiltro();
      const emA = p < pico;
      const u = emA ? p / pico : (1 - p) / (1 - pico);
      const nivel = Math.max(1, 1 << Math.round(u * Math.log2(Math.max(2, celula))));
      const ativo = emA ? elSai : elEntra;
      const outro = emA ? elEntra : elSai;
      outro.style.display = 'none'; outro.style.filter = '';
      ativo.style.display = '';
      if (nivel <= 1) { ativo.style.filter = ''; return; }
      const amostra = Math.max(1, Math.round(nivel * 0.34));
      _flood.setAttribute('width', String(amostra));
      _flood.setAttribute('height', String(amostra));
      _tile.setAttribute('width', String(nivel));
      _tile.setAttribute('height', String(nivel));
      _morph.setAttribute('radius', String(Math.ceil(nivel / 2)));
      ativo.style.filter = `url(#${_id})`;
    };
  })(),
};

// ------------------------------------------------------------------ transferência de tinta (Morton Z-order)
// Quebra a silhueta mascA em pontos ordenados por curva de Morton (mantendo vizinhança espacial) e pousa em mascB
// sobre um <canvas> 2D. mascA e mascB: { w, h, dados: Uint8Array|Float32Array (opacidade > 0) }.
// Adaptado de Leonxlnx/cinetic fx.py Transfer (licença MIT). Função pura de p (0..1).
function _espalharBits(n) {
  n = (n | (n << 8)) & 0x00ff00ff;
  n = (n | (n << 4)) & 0x0f0f0f0f;
  n = (n | (n << 2)) & 0x33333333;
  return (n | (n << 1)) & 0x55555555;
}
function _amostrarMorton(masc, qtd, r) {
  const { w, h, dados } = masc;
  const pts = [];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const v = dados[y * w + x];
      if (v > 0) {
        const codigo = _espalharBits(Math.floor(x * 65535 / Math.max(1, w))) | (_espalharBits(Math.floor(y * 65535 / Math.max(1, h))) << 1);
        pts.push([codigo, x, y, v]);
      }
    }
  }
  if (!pts.length) return [];
  pts.sort((a, b) => a[0] - b[0]);
  const out = new Float32Array(qtd * 2);
  const passo = pts.length / qtd;
  for (let i = 0; i < qtd; i++) {
    const idx = Math.min(pts.length - 1, Math.floor((i + r()) * passo));
    out[i * 2] = pts[idx][1] + (r() - 0.5) * 0.9;
    out[i * 2 + 1] = pts[idx][2] + (r() - 0.5) * 0.9;
  }
  return out;
}

function transferirTinta(canvas, mascA, mascB, { pontos = 1800, semente = 7, atraso = 0.25, curva = [0, -24], dispersao = 6, cor = '#111', raio = 1.6 } = {}) {
  const r = rng(semente);
  const ini = _amostrarMorton(mascA, pontos, r);
  const fim = _amostrarMorton(mascB, pontos, r);
  const n = Math.min(ini.length, fim.length) / 2;
  const arcos = new Float32Array(n * 2);
  const atrasos = new Float32Array(n);
  let xMin = Infinity, xMax = -Infinity;
  for (let i = 0; i < n; i++) { if (ini[i * 2] < xMin) xMin = ini[i * 2]; if (ini[i * 2] > xMax) xMax = ini[i * 2]; }
  const spanX = Math.max(1, xMax - xMin);
  for (let i = 0; i < n; i++) {
    arcos[i * 2] = curva[0] + (r() + r() - 1) * dispersao;
    arcos[i * 2 + 1] = curva[1] + (r() + r() - 1) * dispersao;
    atrasos[i] = atraso * (0.7 * ((ini[i * 2] - xMin) / spanX) + 0.3 * r());
  }
  const ctx = canvas.getContext('2d');
  return {
    pontos(p) {
      const out = new Float32Array(n * 2);
      for (let i = 0; i < n; i++) {
        const u0 = c01((p - atrasos[i]) / Math.max(1e-4, 1 - atraso));
        const u = u0 * u0 * (3 - 2 * u0);
        const arco = 4 * u * (1 - u);
        out[i * 2] = ini[i * 2] + (fim[i * 2] - ini[i * 2]) * u + arcos[i * 2] * arco;
        out[i * 2 + 1] = ini[i * 2 + 1] + (fim[i * 2 + 1] - ini[i * 2 + 1]) * u + arcos[i * 2 + 1] * arco;
      }
      return out;
    },
    seek(p) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const pts = this.pontos(p);
      ctx.fillStyle = cor;
      for (let i = 0; i < n; i++) {
        ctx.beginPath();
        ctx.arc(pts[i * 2], pts[i * 2 + 1], raio, 0, Math.PI * 2);
        ctx.fill();
      }
    },
  };
}

// ------------------------------------------------------------------ track matte
// A tipografia recorta caixa (que contém a cena de dentro: DOM, vídeo ou canvas 3D).
// seek({escala, ox, oy, abre}) amplia o texto em torno de (ox, oy); abre = 0..1 tira o recorte
// (quando a câmera já atravessou a letra, a cena de dentro vira a tela inteira).
let _nMatte = 0;
function matte(caixa, { texto, tam = 600, peso = 900, largura = '70%', x = 540, y = 960, espaco = 0, linhas = null } = {}) {
  const id = `matte${_nMatte++}`;
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
  const ls = linhas ?? [texto];
  const tspans = ls.map((l, i) => `<tspan x="${x}" dy="${i ? tam * 0.86 : 0}">${l}</tspan>`).join('');
  svg.innerHTML = `<clipPath id="${id}" clipPathUnits="userSpaceOnUse"><text x="${x}" y="${y}" text-anchor="middle"
    dominant-baseline="central" style="font-family:var(--fonte-display);font-weight:${peso};font-stretch:${largura};font-size:${tam}px;letter-spacing:${espaco}em;text-transform:uppercase">${tspans}</text></clipPath>`;
  document.body.appendChild(svg);
  const txt = svg.querySelector('text');
  caixa.style.clipPath = `url(#${id})`;
  return {
    texto: txt,
    seek({ escala = 1, ox = x, oy = y, abre = 0 } = {}) {
      if (abre >= 1) { caixa.style.clipPath = ''; return; }
      caixa.style.clipPath = `url(#${id})`;
      txt.setAttribute('transform', `translate(${ox} ${oy}) scale(${escala}) translate(${-ox} ${-oy})`);
    },
  };
}

// Matte letra a letra: cada letra é uma janela própria e pode cair, quicar e achatar sozinha.
// Mede as letras com a fonte da página e centraliza a palavra em x, com largura máxima larg.
// seek({escala, ox, oy, abre, letra: (i) => ({dx, dy, sx, sy, r})}); pivô de cada letra: base, no meio.
function matteLetras(caixa, { texto, larg = 1000, x = 540, base = 1300, peso = 900, estica = '75%', espaco = -0.02 } = {}) {
  const id = `matte${_nMatte++}`;
  const ns = 'http://www.w3.org/2000/svg';
  const med = document.createElement('canvas').getContext('2d');
  med.font = `${peso} 100px ${getComputedStyle(document.documentElement).getPropertyValue('--fonte-display').trim() || 'sans-serif'}`; med.fontStretch = 'condensed';
  const chars = [...texto.toUpperCase()];
  const ws = chars.map((ch) => med.measureText(ch).width);
  const total100 = ws.reduce((a, b) => a + b, 0) + espaco * 100 * (chars.length - 1);
  const tam = 100 * larg / total100;
  const capa = med.measureText('O').actualBoundingBoxAscent / 100 * tam;
  let cx = x - larg / 2;
  const letras = chars.map((ch, i) => { const w = ws[i] / 100 * tam, l = { ch, x: cx + w / 2, w }; cx += w + espaco * tam; return l; });
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', 0); svg.setAttribute('height', 0); svg.style.position = 'absolute';
  svg.innerHTML = `<clipPath id="${id}" clipPathUnits="userSpaceOnUse">${letras.map((l) =>
    `<text x="${l.x}" y="${base}" text-anchor="middle" style="font-family:var(--fonte-display);font-weight:${peso};font-stretch:${estica};font-size:${tam}px">${l.ch}</text>`).join('')}</clipPath>`;
  document.body.appendChild(svg);
  const nos = [...svg.querySelectorAll('text')];
  caixa.style.clipPath = `url(#${id})`;
  return {
    letras, tam, capa, base,
    seek({ escala = 1, ox = x, oy = base, abre = 0, letra = () => ({}) } = {}) {
      if (abre >= 1) { caixa.style.clipPath = ''; return; }
      caixa.style.clipPath = `url(#${id})`;
      nos.forEach((n, i) => {
        const { dx = 0, dy = 0, sx = 1, sy = 1, r = 0 } = letra(i);
        const l = letras[i];
        // primeiro a letra (pivô na base), depois o zoom da palavra inteira em volta de (ox, oy)
        n.setAttribute('transform', `translate(${ox} ${oy}) scale(${escala}) translate(${-ox} ${-oy}) ` +
          `translate(${l.x + dx} ${base + dy}) rotate(${r}) scale(${sx} ${sy}) translate(${-l.x} ${-base})`);
      });
    },
  };
}

// ------------------------------------------------------------------ paralaxe
// camadas: [{el, fator}]: 0.35 = longe (anda pouco), 1 = plano da câmera, 1.25 = perto (passa rápido).
function paralaxe(camadas, x, y, base = {}) {
  for (const c of camadas) S(c.el, { x: (base.x ?? 0) - x * c.fator, y: (base.y ?? 0) - y * c.fator, ...(c.extra ?? {}) });
}
