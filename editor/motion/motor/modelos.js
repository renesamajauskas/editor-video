// Modelos de cena reaproveitáveis. Cada função recebe os tempos (em segundos, ou [palavra, perto do
// segundo] para achar na fala com P()) e devolve {seek(t), cues, ocultar, energia, camera}, que o
// montar() (motor.js) junta. Os textos ficam nas cores do estilo da cena (motor/estilos/).
//
//   etiqueta  pílula pequena no topo (assunto, contexto)
//   carimbo   palavra carimbada, com pancada
//   titulo    B-roll de título: linhas grandes que entram no tempo da fala (vídeo sai de cena)
//   lista     PIP + lista que se monta item a item, com destaque que desliza (morph) e colapso final
//   cartao    cartão no topo com itens que entram, e podem ser riscados ou marcados
//   contador  B-roll de um número que rola (ex.: "FASE 1 -> 2") com barra de progresso
//   fichas    fichas que entram na batida da música e se juntam numa pílula só
//   citacao   B-roll de frase em destaque, com o vídeo pequeno no canto
//   fecho     chamada final ("se liga no resultado") com seta

// Tempo: número, [palavra, perto] ou palavra de DADOS.
const T = (x) => (typeof x === 'number' ? x : Array.isArray(x) ? P(x[0], x[1]).i : x.i);

const ICONES = {
  tesoura: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.12 15.88M14.47 14.48 20 20M8.12 8.12 12 12"/>',
  legenda: '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M6 12h4M13 12h5M6 15.5h8M16 15.5h2"/>',
  pausa: '<path d="M8 5v14M16 5v14" stroke-width="3.4"/>',
  check: '<path d="M4.5 12.5l5 5L19.5 7" stroke-width="3.2"/>',
  x: '<path d="M6 6l12 12M18 6 6 18" stroke-width="3"/>',
  dinheiro: '<circle cx="12" cy="12" r="9.5"/><path d="M15 8.6c-.7-.8-1.8-1.1-3-1.1-1.7 0-3 .8-3 2.2 0 3.2 6.2 1.6 6.2 4.7 0 1.4-1.4 2.3-3.2 2.3-1.3 0-2.6-.4-3.4-1.3M12 5.5v13"/>',
  brilho: '<path d="M12 3l2 6.5L20.5 12 14 14.5 12 21l-2-6.5L3.5 12 10 9.5z"/>',
  seta: '<path d="M12 4v15M5.5 12.5 12 19l6.5-6.5" stroke-width="3"/>',
  casa: '<path d="M3 11 12 3.5 21 11"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5.5h4V20"/>',
  pessoas: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.3-5.5 6.5-5.5s5.9 1.9 6.5 5.5"/><circle cx="17" cy="9" r="2.6"/><path d="M17 14.5c2.5 0 4.2 1.6 4.6 4.5"/>',
  copo: '<path d="M7 3h10l-1.2 9.5a3.8 3.8 0 0 1-7.6 0z"/><path d="M12 16v5M8.5 21h7M7.5 7.5h9"/>',
  coracao: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.3a4.3 4.3 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z"/>',
  escudo: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8 7.5 9.5 4.3-1.5 7.5-4.9 7.5-9.5V6z"/>',
  livro: '<path d="M4 4.5h6a2.5 2.5 0 0 1 2 1v14a2.5 2.5 0 0 0-2-1H4zM20 4.5h-6a2.5 2.5 0 0 0-2 1v14a2.5 2.5 0 0 1 2-1h6z"/>',
  lupa: '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/>',
  medo: '<circle cx="12" cy="12" r="9.5"/><path d="M8.5 9.5h.01M15.5 9.5h.01"/><ellipse cx="12" cy="15.5" rx="2.2" ry="2.6"/>',
};
const icone = (nome, cor = '#fff') => `<svg viewBox="0 0 24 24" fill="none" stroke="${cor}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${ICONES[nome] ?? ICONES.brilho}</svg>`;

// Palavras que entram uma a uma no tempo da fala: [[texto, perto, classe?], ...] -> elementos <span>.
function palavrasFaladas(pai, lista, estilo = {}) {
  return lista.map(([txt, perto, cls]) => {
    const s = el('span', cls ?? null, pai, txt);
    if (cls === 'serif') S(s, { fontSize: '1.25em', textTransform: 'none', marginBottom: '-0.06em' });
    Object.assign(s.style, estilo);
    return { s, t: T([txt.replace(/[:.,!?]/g, ''), perto]) };
  });
}
function animarPalavras(t, ps, altura = 26) {
  for (const { s, t: tp } of ps) {
    const m = mola(t - tp + 0.04, 420, 28);
    S(s, { y: altura * (1 - clamp(m)), o: clamp(m * 2) });
  }
}

// ------------------------------------------------------------------------------------------

// Altura padrão do que fica no alto da tela: logo abaixo da faixa que a interface da rede cobre.
const abaixoDoTopo = () => (window.ZONA_SEGURA?.topo ?? 100) + 20;

function etiqueta({ ini, fim, texto, icone: ic = 'brilho', y = null }) {
  ini = T(ini); fim = T(fim);
  const c = camadaCena();
  const p = el('div', 'abs', c, `<span style="width:58px;height:58px;border-radius:50%;background:var(--tinta);display:flex;align-items:center;justify-content:center">${icone(ic)}</span><span class="mono" style="font-size:30px;color:var(--tinta)">${texto}</span>`);
  S(p, { display: 'flex', alignItems: 'center', gap: '18px', padding: '14px 32px 14px 14px', borderRadius: '50px', background: 'var(--cartao)', boxShadow: '0 14px 34px rgba(0,0,0,.2)' });
  p.querySelector('svg').style.cssText = 'width:32px;height:32px';
  let larg = null;
  return {
    cues: popsEmEscada([ini]),
    seek(t) {
      if (!mostrar(c, t > ini - 0.05 && t < fim + 0.5)) return;
      larg ??= p.offsetWidth;
      const e = entra(t, ini, [300, 18]) * sai(t, fim);
      S(p, { x: 540 - larg / 2, y: (y ?? abaixoDoTopo()) + 30 * (1 - clamp(e)), s: 0.8 + 0.2 * e, o: clamp(e * 2), transformOrigin: '50% 50%' });
    },
  };
}

function carimbo({ t: tc, texto, sub = '', y = null, giro = -6, dura = 0.85, tamanho = 190 }) {
  tc = T(tc);
  const c = camadaCena();
  const k = el('div', 'abs', c, `${sub ? `<div class="mono" style="font-size:${Math.max(28, tamanho * 0.3)}px;color:var(--tinta-destaque);opacity:.7;margin-bottom:6px">${sub}</div>` : ''}<div class="disp" style="font-size:${tamanho}px;color:var(--tinta-destaque)">${texto}</div>`);
  S(k, { background: 'var(--destaque)', padding: '26px 46px 20px', borderRadius: '22px', boxShadow: '0 20px 50px rgba(0,0,0,.3)' });
  let larg = null;
  return {
    cues: [{ t: tc, tipo: 'thump', vol: 0.8, forte: true }],
    seek(t) {
      if (!mostrar(c, t > tc - 0.05 && t < tc + dura + 0.5)) return;
      larg ??= k.offsetWidth;
      const m = clamp(mola(t - tc, 260, 15), 0, 1.4), s = mola(t - (tc + dura), 320, 30);
      S(k, { x: 540 - larg / 2, y: y ?? abaixoDoTopo(), s: (1.7 - 0.7 * m) * (1 - 0.6 * s), r: giro + 2 * s, o: clamp(1 - s) * clamp(m * 3), transformOrigin: '50% 50%' });
    },
  };
}

// linhas: [{texto, t, tipo: 'disp' | 'serif' | 'mono', tamanho}] -- centralizadas a partir de y.
function titulo({ ini, fim, linhas, y = 560, camera: enq = 'fora' }) {
  ini = T(ini); fim = T(fim);
  const c = camadaCena();
  const ls = linhas.map((l) => {
    const tipo = l.tipo ?? 'disp', tam = l.tamanho ?? { disp: 150, serif: 190, mono: 34 }[tipo];
    const e = el('div', 'abs ' + tipo, c, l.texto);
    S(e, { width: TELA.w, textAlign: 'center', fontSize: tam, color: tipo === 'mono' ? 'var(--tinta)' : undefined, opacity: tipo === 'mono' ? 0.65 : undefined });
    return { e, t: T(l.t), tipo, alt: tam * (tipo === 'mono' ? 1.6 : 1.0) };
  });
  let yy = y;
  for (const l of ls) { l.y = yy; yy += l.alt; }
  return {
    camera: enq ? [[ini - 0.3, 'cartao'], [ini - 0.08, enq], [fim, 'cheia']] : [],
    ocultar: [[ini - 0.3, fim]], energia: [[ini, fim, 2]],
    cues: popsEmEscada(ls.map((l) => l.t)),
    seek(t) {
      if (!mostrar(c, t > ini - 0.35 && t < fim + 0.4)) return;
      const s = mola(t - (fim - 0.15), 300, 30), oS = 1 - clamp(s);
      for (const l of ls) {
        const m = l.tipo === 'serif' ? mola(t - l.t, 240, 18) : mola(t - l.t, ...MOLA.pesada);
        S(l.e, { y: l.y + 80 * (1 - m) - 140 * s, s: 0.86 + 0.14 * m, r: l.tipo === 'serif' ? -4 * (1 - m) : 0, o: clamp(m * 2) * oS, transformOrigin: '50% 100%' });
      }
    },
  };
}

// cabecalho: [[texto, perto], ...] (linha pequena); chamada: [[texto, perto, 'serif'?], ...] (linha grande)
// itens: [{icone, palavras: [[texto, perto], ...], marca?: tempo}] -- a marca vira ✓ e risca o item
// colapso: {t, antes: 'muito mais', texto: 'fácil', tTexto} -- a lista vira uma pílula só
function lista({ ini, fim, cabecalho = [], chamada = [], itens, colapso, y = 1100 }) {
  ini = T(ini); fim = T(fim);
  const c = camadaCena();
  const cab1 = el('div', 'linha mono', c); S(cab1, { fontSize: 30, color: 'var(--tinta)', opacity: 0.6 });
  const cab2 = el('div', 'linha disp', c); S(cab2, { fontSize: 104 });
  const pCab = [...palavrasFaladas(cab1, cabecalho), ...palavrasFaladas(cab2, chamada)];
  const ALT = 140, PASSO = 166;
  const its = itens.map((it, n) => {
    const item = el('div', 'abs', c);
    S(item, { height: ALT, borderRadius: '36px', background: 'var(--cartao)', border: '2px solid rgba(0,0,0,.06)' });
    const ic = el('div', 'icone', item, icone(it.icone));
    const ok = el('div', 'icone', item, icone('check', 'var(--tinta-destaque)')); ok.style.background = 'var(--destaque)';
    const rot = el('div', 'abs', item);
    S(rot, { x: 150, y: 60, display: 'flex', gap: '.24em', fontFamily: "var(--fonte-display, 'Archivo')", fontWeight: 750, fontStretch: '85%', fontSize: 62, lineHeight: 1, color: 'var(--tinta)', whiteSpace: 'nowrap' });
    const ps = palavrasFaladas(rot, it.palavras, { display: 'inline-block' });
    const risco = el('div', 'abs', item); S(risco, { height: 7, borderRadius: '4px', background: 'var(--tinta)', transformOrigin: '0 50%' });
    return { n, item, ic, ok, rot, ps, risco, marca: it.marca != null ? T(it.marca) : null, entra: ps[0].t - 0.3, y: y + n * PASSO };
  });
  // Destaque depois dos itens, multiplicando: fica na cor de destaque sobre o cartão sem apagar o texto.
  const dest = el('div', 'abs', c); S(dest, { background: 'var(--destaque)', height: ALT, borderRadius: '36px', mixBlendMode: 'multiply' });
  let col = null;
  if (colapso) {
    col = { t: T(colapso.t), tTexto: T(colapso.tTexto ?? colapso.t) };
    col.el = el('div', 'abs', c);
    S(col.el, { background: 'var(--destaque)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' });
    col.a = el('div', 'mono', col.el, colapso.antes ?? ''); S(col.a, { fontSize: 40, color: 'var(--tinta-destaque)' });
    col.b = el('div', 'disp', col.el, colapso.texto); S(col.b, { fontSize: colapso.tamanho ?? 230, marginTop: '6px', color: 'var(--tinta-destaque)' });
  }
  const primeiraMarca = Math.min(...its.map((i) => i.marca ?? Infinity));
  let larg = null;
  return {
    camera: [[ini - 0.1, 'cartao'], [fim, 'cheia']],
    ocultar: [[ini - 0.1, fim + 0.2]], energia: [[ini, fim, 2]],
    cues: [...popsEmEscada(its.map((i) => i.entra + 0.05), 0.45), ...its.filter((i) => i.marca).map((i) => ({ t: i.marca, tipo: 'click', vol: 0.6 })),
           ...(col ? [{ t: col.tTexto, tipo: 'thump', vol: 0.8, forte: true }] : [])],
    seek(t) {
      if (!mostrar(c, t > ini - 0.2 && t < fim + 0.4)) return;
      larg ??= its.map((i) => i.rot.scrollWidth + 150 + 46);
      const oS = 1 - suave(faixa(t, fim - 0.05, fim + 0.12));
      S(cab1, { x: 90, y: y - 200, o: 0.6 * oS }); S(cab2, { x: 86, y: y - 150, o: oS });
      animarPalavras(t, pCab);
      const cl = col ? mola(t - col.t, 200, 24) : 0;
      for (const i of its) {
        const e = mola(t - i.entra, ...MOLA.rapida);
        const yc = i.y + (y + PASSO - i.y) * clamp(cl);
        S(i.item, { x: 90, y: yc + 40 * (1 - clamp(e)), width: 900, s: (0.92 + 0.08 * e) * (1 - 0.12 * cl), o: clamp(e * 2) * (1 - clamp(cl * 2.5)) * oS, transformOrigin: '50% 50%' });
        animarPalavras(t, i.ps, 22);
        const v = i.marca ? mola(t - i.marca, 380, 22) : 0;
        S(i.ok, { s: clamp(v, 0, 1.2), r: -90 * (1 - clamp(v)), o: clamp(v * 3) });
        S(i.ic, { s: 1 - clamp(v), o: 1 - clamp(v) });
        S(i.risco, { x: 146, y: 68, width: (larg[i.n] - 196) * (i.marca ? suave(faixa(t, i.marca + 0.05, i.marca + 0.3)) : 0), o: 0.85 });
        i.rot.style.opacity = i.marca ? 1 - 0.55 * faixa(t, i.marca, i.marca + 0.2) : 1;
      }
      // Destaque: um elemento só, que desliza e muda de largura de um item para o próximo.
      const d = trilha(t, its.map((i) => [i.entra, { y: i.y, w: larg[i.n] }]), MOLA.rapida);
      const fimDest = Math.min(primeiraMarca - 0.1, col ? col.t : Infinity, fim);
      S(dest, { x: 90, y: d.y, width: d.w, o: clamp(mola(t - its[0].entra, ...MOLA.rapida)) * (1 - suave(faixa(t, fimDest - 0.25, fimDest))) * oS });
      if (col) {
        const f = trilha(t, [[0, { x: 90, y, w: 900, h: PASSO * (its.length - 1) + ALT, r: 36 }], [col.t, { x: 120, y: y + 50, w: 840, h: 360, r: 180 }]], [190, 17]);
        S(col.el, { x: f.x, y: f.y, width: f.w, height: f.h, borderRadius: f.r + 'px', o: suave(faixa(t, col.t, col.t + 0.15)) * oS });
        const a = mola(t - col.t - 0.1, 420, 28), b = mola(t - col.tTexto + 0.03, 300, 14);
        S(col.a, { y: 20 * (1 - clamp(a)), o: clamp(a * 2) });
        S(col.b, { s: t < col.tTexto - 0.03 ? 0 : 1.5 - 0.5 * b, o: clamp(b * 3), transformOrigin: '50% 60%' });
      }
    },
  };
}

// itens: [{icone, texto, t, marca?: 'risco' | 'check', tMarca?}]; camera: enquadramento do vídeo enquanto o cartão está na tela
function cartao({ ini, fim, titulo: tit, itens, y = 130, camera: enq = null }) {
  ini = T(ini); fim = T(fim);
  const c = camadaCena();
  const k = el('div', 'cartao', c);
  const cab = el('div', 'abs mono', k, tit); S(cab, { x: 44, y: 44, fontSize: 30, color: 'var(--tinta)', opacity: 0.55 });
  const its = itens.map((it, n) => {
    const linha = el('div', 'abs', k);
    const ic = el('div', 'icone', linha, icone(it.icone)); S(ic, { left: 0, top: 0, width: 92, height: 92, borderRadius: '24px' });
    const ok = el('div', 'icone', linha, icone('check', 'var(--tinta-destaque)')); S(ok, { left: 0, top: 0, width: 92, height: 92, borderRadius: '24px', background: 'var(--destaque)' });
    const tx = el('div', 'abs', linha, it.texto);
    S(tx, { x: 120, y: 14, fontFamily: "var(--fonte-display, 'Archivo')", fontWeight: 800, fontStretch: '82%', fontSize: 66, color: 'var(--tinta)', whiteSpace: 'nowrap' });
    const rs = el('div', 'abs', linha); S(rs, { height: 8, borderRadius: '4px', background: 'var(--alerta)', transformOrigin: '0 50%' });
    return { n, linha, ic, ok, tx, rs, t: T(it.t), marca: it.marca, tm: it.marca ? T(it.tMarca ?? it.t) + (it.tMarca ? 0 : 0.6) : null };
  });
  return {
    camera: enq ? [[ini, enq], [fim, 'cheia']] : [],
    energia: [[ini, fim, 2]],
    cues: [...popsEmEscada([ini, ...its.map((i) => i.t)], 0.45),
           ...its.filter((i) => i.marca).map((i) => ({ t: i.tm, tipo: i.marca === 'risco' ? 'risco' : 'click', vol: 0.7 }))],
    seek(t) {
      if (!mostrar(c, t > ini - 0.1 && t < fim + 0.5)) return;
      const e = mola(t - ini, 260, 20), s = mola(t - fim, ...MOLA.rapida);
      const alt = trilha(t, [[0, 128], ...its.map((i) => [i.t - 0.05, 132 + (i.n + 1) * 120])], MOLA.rapida);
      S(k, { x: 90, y, width: 900, height: alt, s: (0.85 + 0.15 * clamp(e, 0, 1.1)) * (1 - 0.3 * clamp(s)), o: clamp(e * 2) * (1 - clamp(s * 1.5)), transformOrigin: '50% 0' });
      for (const i of its) {
        const m = mola(t - i.t, ...MOLA.rapida);
        S(i.linha, { x: 44, y: 112 + i.n * 120 + 30 * (1 - clamp(m)), o: clamp(m * 2) });
        const r = i.marca === 'risco' ? suave(faixa(t, i.tm, i.tm + 0.22)) : 0;
        S(i.rs, { x: 110, y: 52, width: (i.tx.scrollWidth + 30) * r });
        i.tx.style.opacity = 1 - 0.5 * r;
        i.ic.style.background = r > 0.5 ? 'var(--alerta)' : 'var(--tinta)';
        const v = i.marca === 'check' ? mola(t - i.tm, 380, 22) : 0;
        S(i.ok, { s: clamp(v, 0, 1.2), r: -90 * (1 - clamp(v)), o: clamp(v * 3) });
      }
    },
  };
}

// palavra grande + número que rola de `de` para `para` em tRola; barra [rótulo de, rótulo para].
function contador({ ini, fim, rotulo = '', palavra, de, para, tRola, barra }) {
  ini = T(ini); fim = T(fim); tRola = tRola != null ? T(tRola) : naBatida(ini + 1.0);
  const c = camadaCena();
  const rot = el('div', 'abs mono', c, rotulo); S(rot, { fontSize: 34, color: 'var(--tinta)', opacity: 0.6 });
  const pal = el('div', 'abs disp', c, palavra); pal.style.fontSize = '330px';
  const jan = el('div', 'abs', c); S(jan, { width: 260, height: 300, overflow: 'hidden' });
  const rolo = el('div', 'abs disp', jan, `<div style="height:300px">${de}</div><div style="height:300px;color:var(--acento)">${para}</div>`); rolo.style.fontSize = '330px';
  const sub = el('div', 'abs', c); S(sub, { height: 26, borderRadius: '13px', background: 'var(--destaque)', transformOrigin: '0 50%' });
  const br = el('div', 'abs', c); S(br, { width: 900, height: 22, borderRadius: '11px', background: 'rgba(0,0,0,.1)', overflow: 'hidden' });
  const enche = el('div', 'abs', br); S(enche, { height: 22, borderRadius: '11px' });
  const [ta, tb] = (barra ?? ['', '']).map((txt) => { const e = el('div', 'abs mono', c, txt); S(e, { fontSize: 26, color: 'var(--tinta)' }); return e; });
  return {
    camera: [[ini, 'canto'], [fim, 'cheia']],
    ocultar: [[ini - 0.1, fim]], energia: [[ini, fim, 2]],
    cues: [{ t: tRola, tipo: 'thump', vol: 0.8, forte: true },
           ...(Number(para) < Number(de) ? [{ t: tRola + 0.08, tipo: 'nota_desce', f: notaMusical(3), vol: 0.9 }]
             : Number(para) > Number(de) ? [{ t: tRola + 0.08, tipo: 'nota_sobe', f: notaMusical(10), vol: 0.9 }] : [])],
    seek(t) {
      if (!mostrar(c, t > ini - 0.05 && t < fim + 0.4)) return;
      const oS = 1 - suave(faixa(t, fim - 0.15, fim + 0.05));
      const a = mola(t - ini - 0.1, ...MOLA.rapida), b = mola(t - ini - 0.2, ...MOLA.pesada);
      S(rot, { x: 90, y: 330 + 20 * (1 - clamp(a)), o: 0.6 * clamp(a * 2) * oS });
      S(pal, { x: 80 - 120 * (1 - b), y: 400, o: clamp(b * 2) * oS });
      const xd = 80 + pal.offsetWidth + 28, r = clamp(mola(t - tRola, 240, 16), 0, 1.15);
      S(jan, { x: xd - 120 * (1 - b), y: 400, o: clamp(b * 2) * oS });
      S(rolo, { y: -300 * r });
      S(sub, { x: xd + 10, y: 728, width: 190, sx: suave(faixa(t, tRola + 0.15, tRola + 0.4)), o: oS });
      const p = saida(faixa(t, ini + 0.25, tRola));
      mostrar(br, !!barra); mostrar(ta, !!barra); mostrar(tb, !!barra);
      S(br, { x: 90, y: 880, o: clamp(a * 2) * oS, sy: 1 + 0.6 * Math.exp(-((t - tRola) ** 2) / 0.004) });
      S(enche, { width: 900 * p, background: p >= 1 ? 'var(--acento)' : 'var(--tinta)' });
      S(ta, { x: 90, y: 930, o: 0.5 * clamp(a * 2) * oS });
      S(tb, { x: 990 - tb.offsetWidth, y: 930, o: suave(faixa(t, tRola, tRola + 0.2)) * oS, color: 'var(--acento)' });
    },
  };
}

// fichas: textos (entram uma por colcheia da música a partir de ini) ou {texto, t} (entram na colcheia
// logo depois da palavra). Em `juntar` elas se juntam numa pílula só.
function fichas({ ini, juntar, fim, fichas: lista, pilula, tamanhoPilula = 150, y = 150, porLinha = 3 }) {
  ini = T(ini); juntar = T(juntar); fim = T(fim);
  const c = camadaCena();
  const textos = lista.map((f) => f.texto ?? f);
  const cores = cor('fichas').split(',').map((s) => s.trim());
  const fs = textos.map((txt, i) => {
    const e = el('div', 'abs', c, `<i style="width:20px;height:20px;border-radius:50%;display:block;background:${cores[i % cores.length]}"></i>${txt}`);
    S(e, { height: 92, padding: '0 34px 0 28px', borderRadius: '46px', background: 'var(--cartao)', display: 'flex', alignItems: 'center', gap: '16px',
           fontFamily: "var(--fonte-display, 'Archivo')", fontWeight: 750, fontStretch: '88%', fontSize: 46, color: 'var(--tinta)', whiteSpace: 'nowrap', boxShadow: '0 14px 30px rgba(0,0,0,.22)' });
    return e;
  });
  const seguidas = batidasDesde(ini, textos.length, 2);            // na grade da música
  const tempos = lista.map((f, i) => (f.t != null ? naBatida(T(f.t) - 0.06, 2) : seguidas[i]));
  const pil = el('div', 'abs', c, `<div class="disp" style="font-size:${tamanhoPilula}px;color:var(--tinta-destaque)">${pilula}</div>`);
  S(pil, { background: 'var(--destaque)', borderRadius: '999px', padding: '30px 80px 18px', boxShadow: '0 20px 50px rgba(0,0,0,.3)' });
  const r = rng(textos.length * 7 + 3), giro = textos.map(() => (r() - 0.5) * 7);
  const meio = y + 118 * (Math.ceil(textos.length / porLinha) - 1) / 2 + 46;
  let pos = null;
  return {
    energia: [[ini, fim, 2]],
    cues: [...popsEmEscada(tempos, 0.35), { t: juntar + 0.15, tipo: 'thump', vol: 0.6, forte: true }],
    seek(t) {
      if (!mostrar(c, t > ini - 0.1 && t < fim + 0.5)) return;
      if (!pos) {
        pos = [];
        for (let l = 0; l * porLinha < fs.length; l++) {
          const idx = fs.map((_, i) => i).slice(l * porLinha, (l + 1) * porLinha), ws = idx.map((i) => fs[i].offsetWidth);
          let x = 540 - (ws.reduce((a, b) => a + b, 0) + 22 * (idx.length - 1)) / 2;
          idx.forEach((i, k) => { pos[i] = { x, y: y + l * 118, w: ws[k] }; x += ws[k] + 22; });
        }
      }
      fs.forEach((e, i) => {
        const m = mola(t - tempos[i], 300, 17), j = mola(t - juntar - 0.025 * i, 200, 24), p = pos[i];
        S(e, { x: p.x + (540 - p.x - p.w / 2) * j, y: p.y + (meio - p.y - 46) * j + 40 * (1 - clamp(m)) - 6 * pulso(t) * (1 - clamp(j)),
               s: clamp(m, 0, 1.2) * (1 - 0.7 * clamp(j)), r: giro[i] * (1 - clamp(j)), o: clamp(m * 3) * (1 - suave(faixa(j, 0.6, 0.95))), transformOrigin: '50% 50%' });
      });
      const m = clamp(mola(t - juntar - 0.15, 260, 15), 0, 1.3), s = mola(t - fim, ...MOLA.rapida);
      S(pil, { x: 540 - pil.offsetWidth / 2, y: meio - pil.offsetHeight / 2, s: m * (1 - clamp(s)), o: clamp(m * 3) * (1 - clamp(s)), transformOrigin: '50% 50%' });
    },
  };
}

// linhas: [{texto, t}] em serifada itálica, com aspas; autor opcional. O vídeo fica no canto.
function citacao({ ini, fim, linhas, autor = '', y = 420, camera: enq = 'canto' }) {
  ini = T(ini); fim = T(fim);
  const c = camadaCena();
  const aspas = el('div', 'abs serif', c, '“'); S(aspas, { fontSize: 320, color: 'var(--acento)' });
  const ls = linhas.map((l) => { const e = el('div', 'abs serif', c, l.texto); S(e, { fontSize: l.tamanho ?? 120, color: l.cor ?? 'var(--tinta)', width: 960 }); return { e, t: T(l.t), alt: (l.tamanho ?? 120) * 1.08 }; });
  const au = el('div', 'abs mono', c, autor); S(au, { fontSize: 30, color: 'var(--tinta)' });
  return {
    camera: enq ? [[ini, enq], [fim, 'cheia']] : [],
    ocultar: [[ini - 0.1, fim]], energia: [[ini, fim, 2]],
    cues: popsEmEscada(ls.map((l) => l.t), 0.35),
    seek(t) {
      if (!mostrar(c, t > ini - 0.05 && t < fim + 0.4)) return;
      const oS = 1 - suave(faixa(t, fim - 0.15, fim + 0.05));
      const a = mola(t - ini - 0.05, 240, 16);
      S(aspas, { x: 70, y: y - 180, s: clamp(a, 0, 1.2), r: -10 * (1 - clamp(a)), o: clamp(a * 2) * oS, transformOrigin: '30% 60%' });
      let yy = y;
      for (const l of ls) {
        const m = mola(t - l.t + 0.05, 200, 22);
        S(l.e, { x: 90, y: yy + 50 * (1 - clamp(m)), o: clamp(m * 2) * oS });
        yy += l.alt;
      }
      S(au, { x: 94, y: yy + 30, o: 0.6 * suave(faixa(t, ls.at(-1).t + 0.3, ls.at(-1).t + 0.6)) * oS });
    },
  };
}

// linhas: [[texto, perto], ...] numa etiqueta branca; destaque: [texto, perto] grande; seta embaixo.
// legenda: true mantém a legenda (quando a fala continua depois do fecho).
function fecho({ ini, linhas, destaque: d, seta = true, y = 150, legenda = false }) {
  ini = T(ini);
  const c = camadaCena();
  const se = el('div', 'linha disp', c); S(se, { fontSize: 110, background: 'var(--cartao)', padding: '20px 30px 8px', borderRadius: '22px', boxShadow: '0 14px 30px rgba(0,0,0,.22)' });
  const ps = palavrasFaladas(se, linhas);
  const res = el('div', 'abs disp', c, d[0]); S(res, { fontSize: 170, background: 'var(--destaque)', color: 'var(--tinta-destaque)', padding: '22px 34px 8px', borderRadius: '24px' });
  const tRes = T(d);
  const st = el('div', 'abs', c, icone('seta', 'var(--tinta)')); S(st, { width: 120, height: 120, borderRadius: '60px', background: 'var(--cartao)', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 14px 30px rgba(0,0,0,.25)' });
  st.firstChild.style.cssText = 'width:64px;height:64px';
  return {
    camera: [[ini, 'perto']], ocultar: legenda ? [] : [[ini, 1e9]], energia: [[ini, 1e9, 2]],
    cues: [{ t: tRes, tipo: 'conclusao', vol: 1, forte: true }],
    seek(t) {
      if (!mostrar(c, t > ini - 0.05)) return;
      S(se, { x: 80, y, o: clamp(mola(t - ps[0].t + 0.08, 300, 22) * 3) });
      animarPalavras(t, ps, 34);
      const r = mola(t - tRes + 0.03, 260, 15);
      S(res, { x: 80, y: y + 140, s: t < tRes - 0.03 ? 0 : 0.6 + 0.4 * r, r: -3 * clamp(r), o: clamp(r * 3), transformOrigin: '0 50%' });
      const a = mola(t - tRes - 0.35, 260, 18);
      mostrar(st, seta);
      S(st, { x: 92, y: y + 370 + 16 * Math.sin((t - tRes) * 7), s: clamp(a, 0, 1.2), o: clamp(a * 3) });
    },
  };
}
