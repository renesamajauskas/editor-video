// Showreel de gestos vivos. Dados de exemplo, todos fictícios.
import { THREE, camada3d, luzEstudio } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/tres.js';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

temperar('vivo');
const W = 1080, H = 1920;
const tela = document.getElementById('tela');
const mundo = el('div', null, tela); mundo.id = 'mundo';
const sons = [];
const som = (t, tipo, o = {}) => sons.push({ t, tipo, vol: 0.6, ...o });
const nota = notaMusical;
const vis = (e, sim) => mostrar(e, sim);

// Chão de papel do mundo inteiro (a câmera anda sobre ele).
const chao = el('div', 'chao', mundo); S(chao, { x: -4000, y: -4000, width: 13000, height: 16000 });

// Estações (origem do canto de cima de cada tela de 1080x1920, em coordenadas do mundo).
const EST = { A: [0, 0], B: [1500, 0], C: [3000, 0], D: [3000, 2400], E: [1500, 2400], F: [0, 2400], G: [0, 4800], H: [1500, 4800] };
const centro = (k) => ({ x: EST[k][0] + 540, y: EST[k][1] + 960 });
function estacao(k) { const d = el('div', 'abs', mundo); S(d, { x: EST[k][0], y: EST[k][1], width: W, height: H }); return d; }

// Poeira: partículas que saem do contato, freiam no ar e caem.
function poeira(pai, n, semente, cor = 'rgba(18,18,18,.30)') {
  const r = rng(semente);
  const ps = Array.from({ length: n }, () => {
    const e = el('div', 'abs', pai), tam = 8 + r() * 18;
    S(e, { width: tam, height: tam, borderRadius: '50%', background: cor });
    const a = (0.12 + r() * 0.75), lado = r() < 0.5 ? -1 : 1, v = 500 + r() * 1100;
    return { e, vx: lado * v * Math.cos(a), vy: -v * Math.sin(a), vida: 0.45 + r() * 0.45, tam, dx: (r() - 0.5) * 60 };
  });
  return (t, t0, ox, oy) => {
    for (const p of ps) {
      const u = t - t0;
      if (!vis(p.e, u >= 0 && u < p.vida)) continue;
      const k = 5, arr = (1 - Math.exp(-k * u)) / k;
      pintar(p.e, { x: ox + p.dx + p.vx * arr - p.tam / 2, y: oy + p.vy * arr + 1600 * u * u - p.tam / 2, s: 1 - 0.6 * (u / p.vida), o: 1 - CURVAS.entQuad(u / p.vida) });
    }
  };
}

// Linha de palavras com máscara (revelação de baixo para cima). Devolve {caixa, itens, revelar(t, t0)}.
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
  const pos = { x: 0 };
  return {
    caixa, itens, pos,
    revelar(t, t0, { passo = 0.07, sai = null } = {}) {
      larg ??= caixa.offsetWidth;
      pos.x = x ?? (W - larg) / 2;
      S(caixa, { x: pos.x, y });
      itens.forEach((it, n) => {
        const ini = t0 + n * passo * TEMP.gap;
        const v = somar(t, { y: 115, r: 7, o: 0 }, [
          { p: 'y', d: -115, ini, dur: 0.6 * TEMP.ritmo, c: 'saiExpo' },
          { p: 'r', d: -7, ini, dur: 0.7 * TEMP.ritmo, c: 'saiQuart' },
          { p: 'o', d: 1, ini, dur: 0.18, c: 'saiQuad' },
          ...(sai != null ? [{ p: 'y', d: -125, ini: sai + n * 0.04, dur: 0.28, c: 'entCub' }] : []),
        ]);
        it.i.style.opacity = v.o; it.i.style.transformOrigin = '0 100%';
        it.i.style.transform = `translateY(${v.y}%) rotate(${v.r}deg)`;
      });
    },
  };
}

// ==========================================================================================
// A: GANCHO. Letras pesadas despencam, achatam no chão, quicam pouco; vizinhas levam o tranco.
// ==========================================================================================
function estacaoA() {
  const st = estacao('A');
  const PISO = 1180, LETRAS = ['V', 'I', 'V', 'O'];
  const ls = LETRAS.map((l) => { const e = el('div', 'abs disp', st, l); S(e, { fontSize: 400, lineHeight: '0.78' }); return e; });
  const linhaChao = el('div', 'abs', st); S(linhaChao, { x: 150, y: PISO, width: 780, height: 10, borderRadius: '5px', background: 'var(--tinta)' });
  const e = 0.32, n = 2, curvaQ = curva(`quique:${e}:${n}`);
  const t0s = [-0.44, -0.26, -0.1, 0.04], QUEDA = 1500, dur = 0.92;
  const contatos = t0s.map((t0) => curvaQ.contatos.map((c) => t0 + c * dur));
  const pos = []; let alt = 0;
  const p = poeira(st, 22, 3), p2 = poeira(st, 14, 9);
  contatos.forEach((cs, i) => {
    som(cs[0], 'contato', { peso: 0.95, f: nota(2 + i), vol: 0.9, forte: i === 0 });
    if (i === 0 || i === 3) som(cs[0], 'poeira', { vol: 0.5 });
    cs.slice(1).forEach((c, k) => som(c, 'contato', { peso: 0.6, f: nota(4 + i), vol: 0.35 / (k + 1) }));
  });
  const legenda = linhaMascara(st, ['cada', 'gesto', 'tem', ['física', 'serif']], { y: 1290, tam: 86 });
  const marca = el('div', 'abs', st); S(marca, { background: 'var(--destaque)', height: 110, borderRadius: '14px', ox: '0%' });
  st.insertBefore(marca, legenda.caixa);
  som(2.0, 'pop_tom', { f: nota(7), vol: 0.35 }); som(3.05, 'preenche', { f: 330, vol: 0.7 });
  const impactos = [{ t: contatos[0][0], forca: 0.55 * TEMP.tremor }, { t: contatos[3][0], forca: 0.32 * TEMP.tremor }];
  return {
    impactos,
    seek(t, cam) {
      if (!vis(st, t < 6 || t > 53)) return;
      if (!pos.length) { let x = 0; const ws = ls.map((l) => l.offsetWidth); const tot = ws.reduce((a, b) => a + b, 0) + 6 * 3; x = (W - tot) / 2;
        ws.forEach((w) => { pos.push({ x, w }); x += w + 6; }); alt = ls[0].offsetHeight; }
      // A linha do chão se estica para fora quando a primeira letra bate.
      S(linhaChao, { x: 150, y: PISO, sx: 0.2 + 0.8 * CURVAS.saiExpo(c01((t - contatos[0][0] + 0.05) / 0.5)), sy: 1 + 1.2 * pancada(t, contatos[0][0], 0.3, 0.5), transformOrigin: '50% 50%' });
      ls.forEach((l, i) => {
        const t0 = t0s[i];
        const yq = (tt) => PISO - alt - QUEDA * (1 - curvaQ.f(c01((tt - t0) / dur)));
        const y = yq(t), vy = velocidade(yq, t);
        // achata no contato (força cai a cada quique), estica na queda
        let sy = 1 + Math.min(TEMP.estica * 1.6, Math.abs(vy) / 9000 * TEMP.estica * 2.2);
        contatos[i].forEach((c, k) => { sy -= TEMP.achata * 1.6 * e ** k * pancada(t, c, 0.34, 0.42); });
        // tranco: cada contato forte das outras letras empurra esta (onda que anda pela linha)
        let dy = 0, r = 0;
        contatos.forEach((cs, j) => { if (j === i || t0s[j] < t0s[i] - 0.01 && false) return; const d = Math.abs(i - j);
          if (cs[0] < contatos[i][0]) return; const atr = d * 0.035; dy -= 22 / d * pancada(t, cs[0] + atr, 0.4, 0.38); r += (j > i ? -1 : 1) * 3 / d * pancada(t, cs[0] + atr, 0.45, 0.35); });
        // na saída (chicote para a direita), as letras ficam para trás e voltam (arrasto)
        r += -6 * pancada(t, 4.32 + i * 0.03, 0.7, 0.45);
        pintar(l, { x: pos[i].x, y: y + dy, sy, sx: 1 / sy, r, vy, ox: '50%', oy: '100%' });
      });
      p(t, contatos[0][0], pos[0].x + pos[0].w / 2, PISO); p2(t, contatos[3][0], pos[3].x + pos[3].w / 2, PISO);
      legenda.revelar(t, 1.95);
      const fis = legenda.itens[3];
      const lf = fis.w.offsetLeft, wf = fis.w.offsetWidth, cx = legenda.caixa;
      const m = CURVAS.saiExpo(c01((t - 3.0) / 0.5));
      S(marca, { x: legenda.pos.x + lf - 10, y: 1290 + 18, width: wf + 20, height: 96, sx: m, transformOrigin: '0 50%' });
    },
  };
}

// ==========================================================================================
// B: TOGGLES. Prepara, estica e afina na viagem, achata na chegada, passa e volta como mola, a cor
// preenche atrás, o cartão e os vizinhos levam o tranco. Os pequenos viram em dominó.
// ==========================================================================================
function toggle(pai, { x, y, larg, alt, viradas }) {
  const trilho = el('div', 'abs', pai); S(trilho, { x, y, width: larg, height: alt, borderRadius: alt / 2 + 'px', background: 'rgba(18,18,18,.12)', overflow: 'hidden' });
  const fill = el('div', 'abs', trilho); S(fill, { height: alt, borderRadius: alt / 2 + 'px', background: 'var(--acento)' });
  const pad = alt * 0.1, d = alt - 2 * pad, curso = larg - alt;
  const bola = el('div', 'abs', pai); S(bola, { width: d, height: d, borderRadius: '50%', background: '#fff', boxShadow: `0 ${alt * 0.06}px ${alt * 0.14}px rgba(0,0,0,.25)` });
  // cada virada: cadeia de preparo -> viagem (termina rápida: bate no fim) -> reação no contato
  const cad = viradas.map(({ t, para }) => {
    const sentido = para ? 1 : -1, prep = 0.04 * larg * TEMP.preparo;
    const c = cadeia(t, [
      { p: 'x', d: -sentido * prep, dur: 0.16 * TEMP.ritmo, c: 'ioQuad', nome: 'prep' },
      { p: 'x', d: sentido * (curso + prep), dur: 0.2 * TEMP.ritmo, c: 'entCub', nome: 'chega' },
    ]);
    return { ...c.marcos, sentido, movs: c };
  });
  const xBola = (tt) => somar(tt, { x: 0 }, cad.flatMap((c) => c.movs)).x;
  return {
    contatos: cad.map((c) => c.chega), prep: cad.map((c) => c.prep_ini),
    seek(t) {
      let bx = xBola(t), vx = velocidade(xBola, t), achata = 0, passa = 0;
      for (const c of cad) {
        achata += TEMP.achata * 1.8 * pancada(t, c.chega, 0.32, 0.42);
        passa += c.sentido * alt * 0.09 * pancada(t, c.chega + 0.01, 0.5, TEMP.zeta * 0.6);
        // no preparo, a bola se encolhe no sentido da ida (junta força)
        achata += 0.12 * TEMP.preparo * Math.sin(Math.PI * c01((t - c.prep_ini) / (0.16 * TEMP.ritmo)));
      }
      const est = Math.min(0.45, Math.abs(vx) / 4000 * TEMP.estica * 3) - achata;
      // a cor vem atrás da bola, um pouco atrasada (arrasto)
      const fx = xBola(t - 0.05);
      S(fill, { width: Math.max(0, fx + passa) + alt * c01(fx / (alt * 0.35)), o: c01(fx / (alt * 0.2)) });
      pintar(bola, { x: x + pad + bx + passa, y: y + pad, est, ang: 0, vx });
      return { bx };
    },
  };
}

function estacaoB() {
  const st = estacao('B');
  st.style.perspective = '1800px';
  const card = el('div', 'card', st); S(card, { x: 90, y: 470, width: 900, height: 1010, boxShadow: '0 30px 70px rgba(0,0,0,.18)' });
  const tit = el('div', 'abs mono', card, 'lembretes do dia'); S(tit, { x: 60, y: 60, fontSize: 30, opacity: 0.55 });
  const nome = el('div', 'abs disp', card, 'beber água'); S(nome, { x: 60, y: 130, fontSize: 104 });
  const janela = el('div', 'abs', card); S(janela, { x: 62, y: 250, width: 500, height: 54, overflow: 'hidden' });
  const rolo = el('div', 'abs mono', janela, '<div style="height:54px">desligado</div><div style="height:54px;color:var(--acento)">ligado · a cada 2 h</div>');
  S(rolo, { fontSize: 36 });
  const T1 = 5.3;
  const hero = toggle(card, { x: 60, y: 340, larg: 460, alt: 230, viradas: [{ t: T1, para: 1 }] });
  const linhas = [['dormir 8 h', 590], ['treinar', 780]].map(([txt, yy], i) => {
    const g = el('div', 'abs', card); S(g, { x: 0, y: yy, width: 900, height: 160 });
    const sep = el('div', 'abs', g); S(sep, { x: 60, y: 0, width: 780, height: 3, background: 'rgba(0,0,0,.07)' });
    const tx = el('div', 'abs disp', g, txt); S(tx, { x: 60, y: 52, fontSize: 70 });
    const tg = toggle(g, { x: 640, y: 42, larg: 200, alt: 100, viradas: [{ t: T1 + 0.42 + i * 0.3, para: 1 }] });
    return { g, tx, tg };
  });
  const tc = hero.contatos[0];
  som(hero.prep[0] + 0.12, 'estica', { f: 260, vol: 0.5 }); som(tc, 'contato', { peso: 0.25, f: 1400, vol: 0.8, forte: true }); som(tc - 0.02, 'preenche', { f: 392, vol: 0.6 });
  linhas.forEach((l, i) => { som(l.tg.contatos[0], 'contato', { peso: 0.15, f: 1760 + 300 * i, vol: 0.5 }); som(l.tg.contatos[0] - 0.02, 'preenche', { f: 440 * (1 + 0.25 * (i + 1)), dur: 0.2, vol: 0.4 }); });
  return {
    seek(t) {
      if (!vis(st, (t > 3.5 && t < 10.5) || t > 53)) return;
      // o cartão leva o tranco da bola grande; antes da troca, se inclina para trás (arrasto do empurrão)
      const tranco = pancada(t, tc, 0.45, 0.45);
      const incl = 9 * pancada(t, 8.75, 0.9, 0.5);
      const ergue = CURVAS.saiQuart(c01((t - 7.6) / 0.5)) - CURVAS.ioCub(c01((t - 8.4) / 0.4));
      pintar(card, { x: 90, y: 470 - 18 * ergue, s: 1 + 0.018 * tranco + 0.02 * ergue, ry: -incl, rx: 4 * ergue, ox: '20%', oy: '30%',
        boxShadow: `0 ${30 + 40 * ergue}px ${70 + 50 * ergue}px rgba(0,0,0,${0.18 - 0.05 * ergue})` });
      hero.seek(t);
      S(rolo, { y: -54 * molaZ(TEMP.zeta)(c01((t - tc + 0.04) / 0.55)) });
      linhas.forEach((l, i) => {
        // vizinhos: a onda do contato chega atrasada pela distância e mais fraca
        const atr = (i + 1) * 0.06;
        S(l.g, { y: [590, 780][i] + 10 / (i + 1) * pancada(t, tc + atr, 0.4, 0.4), r: (i ? -1 : 1) * 0.6 * pancada(t, tc + atr, 0.4, 0.4) });
        l.tg.seek(t);
      });
    },
  };
}

// ==========================================================================================
// C: BOTÃO E LISTA. Cursor em arco, botão que sobe ao ser mirado e afunda no clique, onda que sai
// do clique e marca os itens de baixo para cima.
// ==========================================================================================
function estacaoC() {
  const st = estacao('C');
  const card = el('div', 'card', st); S(card, { x: 90, y: 420, width: 900, height: 640, boxShadow: '0 24px 60px rgba(0,0,0,.14)' });
  const tit = el('div', 'abs mono', card, 'checklist de hoje'); S(tit, { x: 60, y: 54, fontSize: 30, opacity: 0.55 });
  const itens = ['proteína no almoço', '2 L de água', 'treino de jiu-jitsu'].map((txt, i) => {
    const row = el('div', 'abs', card); S(row, { x: 0, y: 140 + i * 160, width: 900, height: 140 });
    const caixa = el('div', 'abs', row); S(caixa, { x: 60, y: 28, width: 86, height: 86, borderRadius: '24px', border: '5px solid rgba(18,18,18,.2)' });
    const cheio = el('div', 'abs', row, icone('check', 'var(--tinta-destaque)')); S(cheio, { x: 60, y: 28, width: 86, height: 86, borderRadius: '24px', background: 'var(--destaque)', display: 'flex', alignItems: 'center', justifyContent: 'center' });
    cheio.firstChild.style.cssText = 'width:56px;height:56px';
    const tx = el('div', 'abs', row, txt); S(tx, { x: 186, y: 38, fontFamily: "var(--fonte-display,'Archivo')", fontWeight: 800, fontStretch: '80%', fontSize: 60, whiteSpace: 'nowrap' });
    const risco = el('div', 'abs', row); S(risco, { x: 180, y: 72, height: 8, borderRadius: '4px', background: 'var(--tinta)' });
    return { row, caixa, cheio, tx, risco, larg: null };
  });
  const bt = el('div', 'abs', st); S(bt, { x: 190, y: 1240, width: 700, height: 180, borderRadius: '90px', background: 'var(--tinta)', overflow: 'hidden' });
  const btVerde = el('div', 'abs', bt); S(btVerde, { width: 700, height: 180, background: 'var(--destaque)' });
  const btTx = el('div', 'abs disp', bt, 'concluir'); S(btTx, { width: 700, top: 0, textAlign: 'center', fontSize: 96, lineHeight: '180px', color: 'var(--papel)' });
  const btOk = el('div', 'abs', bt, icone('check', 'var(--tinta)')); S(btOk, { x: 290, y: 30, width: 120, height: 120 });
  const sombra = el('div', 'abs', st); S(sombra, { x: 230, y: 1400, width: 620, height: 60, borderRadius: '50%', background: 'rgba(0,0,0,.35)', filter: 'blur(22px)' });
  st.insertBefore(sombra, bt);
  const anel = el('div', 'abs', st); S(anel, { width: 200, height: 200, borderRadius: '50%', border: '10px solid var(--acento)' });
  const cursor = el('div', 'abs', st, '<svg viewBox="0 0 24 24" width="100%" height="100%"><path d="M4.037 4.688a.495.495 0 0 1 .651-.651l16 6.5a.5.5 0 0 1-.063.947l-6.124 1.58a2 2 0 0 0-1.438 1.435l-1.579 6.126a.5.5 0 0 1-.947.063z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>');
  S(cursor, { width: 110, height: 110 });
  // cursor: x e y com curvas diferentes desenham um arco; clique em TC
  const TA = 9.6, TC = 10.5, CX = 560, CY = 1320;
  const curX = cadeia(TA, [{ p: 'x', d: CX - 1150, dur: 0.8, c: 'saiQuart' }, { p: 'y', d: CY - 1950, dur: 0.8, c: 'saiQuad', junto: true }, { p: 'r', d: 18, dur: 0.9, c: 'saiQuart', junto: true }]);
  const tPress = TC, tSolta = TC + 0.1;
  const ordem = [2, 1, 0], tItem = ordem.map((idx, k) => TC + 0.22 + DEFASAGEM.ponto(0, 140 + idx * 160 + 420, 0, 1240, 1100) * 0.6 + 0 * k);
  som(tPress, 'tecla', { vol: 0.9, forte: true }); som(tSolta + 0.03, 'tecla_solta', { vol: 0.7 }); som(TC + 0.16, 'pop_tom', { f: nota(9), vol: 0.45 });
  const tItens = []; ordem.forEach((idx, k) => { tItens[idx] = tItem[k]; });
  popsEmEscada(tItem, 0.45, 6).forEach((c) => sons.push(c)); som(tItem.at(-1) + 0.35, 'check', { vol: 0.5 });
  return {
    seek(t) {
      if (!vis(st, (t > 8.6 && t < 15.2) || t > 53)) return;
      const c = somar(t, { x: 1150, y: 1950, r: -18 }, curX.movs ?? curX);
      const vc = { vx: velocidade((tt) => somar(tt, { x: 1150 }, curX).x, t), vy: velocidade((tt) => somar(tt, { y: 1950 }, curX).y, t) };
      const clique = 1 - 0.16 * Math.sin(Math.PI * c01((t - tPress + 0.05) / 0.2));
      pintar(cursor, { x: c.x, y: c.y, r: c.r, s: clique, ox: '15%', oy: '15%', ...vc });
      // botão: sobe ao ser mirado (antecipa o clique), afunda no clique (termina rápido), volta como mola
      const mira = CURVAS.saiQuart(c01((t - 10.0) / 0.4));
      const afunda = CURVAS.entQuad(c01((t - (tPress - 0.07)) / 0.07)) * (1 - molaZ(TEMP.zeta)(c01((t - tSolta) / 0.6)));
      const yb = 1240 - 14 * mira + 26 * afunda;
      pintar(bt, { x: 190, y: yb, s: 1 + 0.025 * mira - 0.04 * afunda, ox: '50%', oy: '50%' });
      S(sombra, { x: 230, y: 1400 + 20 * afunda, sx: 1 + 0.1 * mira - 0.12 * afunda, o: 0.7 + 0.3 * mira - 0.4 * afunda, transformOrigin: '50% 50%' });
      // o botão vira "feito": texto sai por cima (termina rápido), check entra passando do ponto, cor enche da esquerda
      const sai = CURVAS.entCub(c01((t - (TC + 0.06)) / 0.16));
      S(btTx, { y: -120 * sai, o: 1 - sai });
      const ok = backSai(TEMP.passa)(c01((t - (TC + 0.16)) / 0.45));
      S(btOk, { x: 290, y: 30, s: Math.max(0, ok), r: -40 * (1 - ok), transformOrigin: '50% 50%' });
      S(btVerde, { sx: CURVAS.saiExpo(c01((t - (TC + 0.04)) / 0.5)), transformOrigin: `${(CX - 190) / 7}% 50%` });
      // anel do clique
      const a = c01((t - tPress) / 0.7);
      vis(anel, a > 0 && a < 1);
      S(anel, { x: CX - 100, y: CY - 100, s: 0.2 + 3.2 * CURVAS.saiExpo(a), o: 0.8 * (1 - CURVAS.saiQuad(a)), transformOrigin: '50% 50%' });
      itens.forEach((it, i) => {
        it.larg ??= it.tx.offsetWidth;
        const ti = tItens[i];
        const v = backSai(TEMP.passa)(c01((t - ti) / 0.42));
        S(it.cheio, { x: 60, y: 28, s: Math.max(0, v), r: -90 * (1 - Math.min(1, v)), transformOrigin: '50% 50%' });
        S(it.risco, { x: 180, y: 72, width: (it.larg + 14) * CURVAS.saiExpo(c01((t - ti - 0.1) / 0.45)) });
        it.tx.style.opacity = 1 - 0.5 * CURVAS.saiQuad(c01((t - ti - 0.1) / 0.3));
        S(it.row, { x: 16 * pancada(t, ti, 0.5, 0.4), y: 140 + i * 160 });
      });
    },
  };
}

// ==========================================================================================
// D: TORRE. Peças caem e quicam sobre a peça de baixo; cada pancada desce pela torre. Depois uma peça
// sai em arco, as de cima caem no buraco, e ela volta dando uma cambalhota até o topo.
// ==========================================================================================
function estacaoD() {
  const st = estacao('D');
  const PISO = 1480, ALT = 140, GAP = 8, LARG = 640;
  const base = el('div', 'abs', st); S(base, { x: 160, y: PISO, width: 760, height: 12, borderRadius: '6px', background: 'var(--tinta)' });
  const cores = cor('fichas').split(',').map((s) => s.trim());
  const nomes = ['ovo', 'arroz', 'feijão', 'frango', 'banana'];
  const pecas = nomes.map((nm, i) => {
    const e = el('div', 'abs', st, `<i style="width:64px;height:64px;border-radius:50%;background:${cores[(i * 3 + 1) % cores.length]};display:block"></i><span>${nm}</span>`);
    S(e, { width: LARG, height: ALT, borderRadius: '40px', background: 'var(--cartao)', display: 'flex', alignItems: 'center', gap: '30px', padding: '0 40px',
      fontFamily: "var(--fonte-display,'Archivo')", fontWeight: 850, fontStretch: '80%', fontSize: 74, textTransform: 'uppercase', boxShadow: '0 12px 26px rgba(0,0,0,.16)' });
    return e;
  });
  const e = Math.max(0.22, TEMP.quique * 0.6), Q = curva(`quique:${e}:2`), QUEDA = 1700;
  const tQ = [14.95, 15.42, 15.84, 16.2, 16.52];       // o intervalo encurta: a torre acelera
  const r = rng(11), jit = nomes.map(() => (r() - 0.5) * 120), giro0 = nomes.map(() => (r() - 0.5) * 16);
  const durQ = 0.9;
  const cont = tQ.map((t0) => Q.contatos.map((c) => t0 + c * durQ));
  // troca: a peça 2 (feijão) sai, 3 e 4 caem uma casa, ela volta no topo
  const TS = 17.9, TV = 18.75, DV = 0.75;
  const slotY = (k) => PISO - (k + 1) * (ALT + GAP);
  const cai3 = TS + 0.32, cai4 = TS + 0.4, D2 = 0.34;
  const ganhos = [];
  cont.forEach((cs, i) => { som(cs[0], 'contato', { peso: 0.6, f: nota(5 + i * 2), vol: 0.75, forte: i === 4 }); som(cs[1], 'contato', { peso: 0.4, f: nota(5 + i * 2), vol: 0.25 }); });
  som(TS, 'estica', { f: 220, vol: 0.5 }); som(cai3 + D2, 'contato', { peso: 0.5, f: nota(8), vol: 0.45 }); som(cai4 + D2, 'contato', { peso: 0.5, f: nota(10), vol: 0.45 });
  som(TV + 0.1, 'estica', { f: 330, vol: 0.45 }); som(TV + DV, 'contato', { peso: 0.7, f: nota(15), vol: 0.85, forte: true }); som(TV + DV, 'poeira', { vol: 0.35 });
  const legenda = linhaMascara(st, ['monta', ['o prato', 'serif']], { y: 1560, tam: 96 });
  som(19.75, 'pop_tom', { f: nota(10), vol: 0.35 });
  // impactos que descem pela torre: [instante, de qual peça, força]
  const pancadas = [...cont.map((cs, i) => [cs[0], i, 1]), [cai3 + D2, 3, 0.5], [cai4 + D2, 4, 0.5], [TV + DV, 4, 1.1]];
  return {
    impactos: [{ t: cont[4][0], forca: 0.25 * TEMP.tremor }],
    seek(t) {
      if (!vis(st, (t > 13.8 && t < 21.4) || t > 53)) return;
      pecas.forEach((pc, i) => {
        let slot = i;
        if (i === 3 || i === 4) slot = i - CURVAS.entQuad(c01((t - (i === 3 ? cai3 : cai4)) / D2));
        if (i === 2 && t >= TV + DV) slot = 4;
        const yq = (tt) => { const u = c01((tt - tQ[i]) / durQ); return slotY(i) - QUEDA * (1 - Q.f(u)); };
        let x = 220 + jit[i] * (1 - CURVAS.saiQuad(c01((t - tQ[i]) / 0.9))), y = i === 3 || i === 4 ? (t < cai3 ? yq(t) : slotY(slot)) : yq(t);
        let rr = giro0[i] * (1 - molaZ(TEMP.zeta)(c01((t - cont[i][0]) / 0.6)));
        let vx = 0, vy = velocidade(yq, t);
        if (i === 2 && t >= TS) {
          // sai: preparo (afunda) -> arco para a direita
          const caminho = (tt) => {
            const v = somar(tt, { x: 220, y: slotY(2), r: 0 }, [
              { p: 'y', d: 10, ini: TS, dur: 0.12, c: 'ioQuad' },
              { p: 'x', d: 560, ini: TS + 0.12, dur: 0.5, c: 'ioCub' },
              { p: 'y', d: -260, ini: TS + 0.12, dur: 0.5, c: (u) => Math.sin(Math.PI * u) },
              { p: 'r', d: 14, ini: TS + 0.12, dur: 0.5, c: 'ioCub' },
              // volta ao topo com cambalhota; termina descendo (pouso)
              { p: 'x', d: -560, ini: TV, dur: DV, c: 'ioCub' },
              { p: 'y', d: slotY(4) - slotY(2), ini: TV, dur: DV, c: 'ioQuad' },
              { p: 'y', d: -360, ini: TV, dur: DV, c: (u) => Math.sin(Math.PI * u) },
              { p: 'r', d: -14 - 360, ini: TV, dur: DV, c: 'ioCub' },
            ]);
            return v;
          };
          const v = caminho(t); x = v.x; y = v.y; rr = v.r;
          vx = velocidade((tt) => caminho(tt).x, t); vy = velocidade((tt) => caminho(tt).y, t);
        }
        // pancadas que vêm de cima descem pela torre, atrasadas e mais fracas
        let sy = 1 + Math.min(0.08, Math.abs(vy) / 9000 * TEMP.estica * 2);
        for (const [tp, de, f] of pancadas) {
          const meuSlot = i === 2 && t >= TV + DV ? 4 : slot;
          if (Math.round(meuSlot) > de || tp > t + 0.01) continue;
          const dist = de - Math.round(meuSlot);
          sy -= TEMP.achata * f * (dist === 0 ? 1.4 : 0.6 / (dist + 0.4)) * pancada(t, tp + dist * 0.03, 0.34, 0.42);
        }
        pintar(pc, { x, y, r: rr, sy, sx: 1 / sy, ox: '50%', oy: '100%', vx, vy: Math.abs(vy) > 50 ? vy : 0, z: i === 2 ? 5 : 1 });
      });
      S(base, { x: 160, y: PISO, sy: 1 + 1.5 * pancada(t, cont[0][0], 0.3, 0.5), transformOrigin: '50% 50%' });
      legenda.revelar(t, 19.7);
    },
  };
}

// ==========================================================================================
// E: DADOS. Número que rola sem passar do valor (som de catraca que desacelera junto), barras que
// crescem em onda, linha que se desenha com um ponto na frente, destaque no maior valor.
// ==========================================================================================
function estacaoE() {
  const st = estacao('E');
  st.style.perspective = '2200px';
  const quadro = el('div', 'abs', st); S(quadro, { width: W, height: H });
  const rot = el('div', 'abs mono', quadro, 'água por dia · exemplo'); S(rot, { x: 120, y: 250, fontSize: 32, opacity: 0.6 });
  const ALTD = 330;
  const digs = [2, 4].map((alvo, i) => {
    const jan = el('div', 'abs', quadro); S(jan, { x: 120 + i * 270, y: 300, width: 230, height: ALTD, overflow: 'hidden' });
    const col = el('div', 'dig disp', jan, Array.from({ length: 30 }, (_, k) => `<div style="height:${ALTD}px;line-height:${ALTD}px">${k % 10}</div>`).join(''));
    S(col, { fontSize: 340 });
    return { jan, col, alvo: alvo + 20, ini: 20.9 + (1 - i) * 0.12 };
  });
  const virg = el('div', 'abs disp', quadro, ','); S(virg, { x: 318, y: 330, fontSize: 340 });
  const unid = el('div', 'abs serif', quadro, 'litros'); S(unid, { x: 680, y: 500, fontSize: 150 });
  const DUR = 1.25;
  // catraca: um clique cada vez que um dígito passa por um número (fica mais espaçado ao frear)
  digs.forEach((d, i) => {
    for (let k = 1; k <= d.alvo; k += 2) {
      let a = 0, b = 1; for (let it = 0; it < 30; it++) { const m = (a + b) / 2; if (CURVAS.saiExpo(m) * d.alvo < k) a = m; else b = m; }
      if (a * DUR > 0.04) som(d.ini + a * DUR, 'click', { vol: 0.12 + 0.18 * (k / d.alvo), pan: i ? 0.3 : -0.3 });
    }
  });
  const tFimNum = digs[0].ini + DUR * 0.55;
  som(tFimNum, 'nota_sobe', { f: nota(12), vol: 0.8, forte: true });
  // barras
  const VAL = [1.6, 2.0, 1.4, 2.4, 2.2, 1.8, 2.6], DIAS = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'];
  const X0 = 120, BL = 96, BG = 30, YB = 1580, ESC = 560 / 3;
  const TB = 22.7, gapB = 0.08 * TEMP.gap;
  const barras = VAL.map((v, i) => {
    const b = el('div', 'abs', quadro); S(b, { x: X0 + i * (BL + BG), y: YB - v * ESC, width: BL, height: v * ESC, borderRadius: '22px 22px 6px 6px', background: 'var(--tinta)', transformOrigin: '50% 100%' });
    const lab = el('div', 'abs mono', quadro, '0,0'); S(lab, { fontSize: 30, width: BL + 40, textAlign: 'center' });
    const dia = el('div', 'abs mono', quadro, DIAS[i]); S(dia, { x: X0 + i * (BL + BG) - 10, y: YB + 24, width: BL + 20, textAlign: 'center', fontSize: 28, opacity: 0.55 });
    return { b, lab, dia, v, t0: TB + i * gapB };
  });
  somDosDados(VAL, barras.map((b) => b.t0 + 0.05), { vol: 0.55 }).forEach((c) => sons.push(c));
  // meta e linha
  const meta = el('div', 'abs', quadro); S(meta, { x: X0 - 20, y: YB - 2.0 * ESC, width: 7 * (BL + BG) + 10, height: 6, background: 'var(--alerta)', borderRadius: '3px' });
  const metaTx = el('div', 'abs mono', quadro, 'meta 2 L'); S(metaTx, { x: X0 - 20, y: YB - 2.0 * ESC + 16, fontSize: 28, color: 'var(--alerta)' });
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('width', W); svg.setAttribute('height', H); svg.style.cssText = 'position:absolute;left:0;top:0;overflow:visible';
  quadro.appendChild(svg);
  const pts = VAL.map((v, i) => [X0 + i * (BL + BG) + BL / 2, YB - v * ESC - 120]);
  const path = document.createElementNS(NS, 'path');
  path.setAttribute('d', 'M' + pts.map((p) => p.join(' ')).join(' L')); path.setAttribute('fill', 'none'); path.setAttribute('stroke', 'var(--acento)');
  path.setAttribute('stroke-width', 10); path.setAttribute('stroke-linecap', 'round'); path.setAttribute('stroke-linejoin', 'round');
  svg.appendChild(path);
  const bolas = pts.map(() => { const c = document.createElementNS(NS, 'circle'); c.setAttribute('r', 15); c.setAttribute('fill', 'var(--acento)'); svg.appendChild(c); return c; });
  const ponta = document.createElementNS(NS, 'circle'); ponta.setAttribute('r', 22); ponta.setAttribute('fill', 'var(--acento)'); ponta.setAttribute('stroke', '#fff'); ponta.setAttribute('stroke-width', 7); svg.appendChild(ponta);
  let comp = null;
  const TL = 24.45, DL = 1.3, TM = 24.15;
  // instante em que a ponta passa por cada ponto (pelo comprimento da linha), com uma nota por ponto
  const acum = pts.map((_, i) => pts.slice(1, i + 1).reduce((a, p, k) => a + Math.hypot(p[0] - pts[k][0], p[1] - pts[k][1]), 0));
  const cortes = acum.map((c) => { let a = 0, b = 1; for (let k = 0; k < 30; k++) { const m = (a + b) / 2; if (CURVAS.ioCub(m) < c / acum.at(-1)) a = m; else b = m; } return TL + a * DL; });
  cortes.forEach((tc, i) => som(tc, 'pop_tom', { f: nota(4 + Math.round(VAL[i] * 3)), vol: 0.3 }));
  // quando a ponta passa por cada ponto
  const TETO = 25.95;
  const tag = el('div', 'abs', quadro, '<span class="mono" style="font-size:30px;color:var(--tinta-destaque)">recorde da semana</span>');
  S(tag, { padding: '18px 30px', borderRadius: '40px', background: 'var(--destaque)', boxShadow: '0 12px 30px rgba(0,0,0,.2)' });
  som(TETO, 'plim', { vol: 0.6 }); som(TETO, 'contato', { peso: 0.2, f: 1760, vol: 0.4 });
  return {
    seek(t) {
      if (!vis(st, (t > 19.9 && t < 28.6) || t > 53)) return;
      comp ??= path.getTotalLength();
      // o quadro inteiro gira devagar em 3D enquanto os dados entram (e volta)
      const giro = -10 * CURVAS.ioSeno(c01((t - 22.4) / 2.2)) + 10 * CURVAS.ioSeno(c01((t - 25.4) / 1.8));
      pintar(quadro, { ry: giro, ox: '50%', oy: '60%' });
      const ent = CURVAS.saiExpo(c01((t - 20.75) / 0.6));
      S(rot, { x: 120, y: 250 + 30 * (1 - ent), o: 0.6 * ent });
      digs.forEach((d, i) => {
        const fn = (tt) => -ALTD * CURVAS.saiExpo(c01((tt - d.ini) / DUR)) * d.alvo;
        const yv = fn(t);
        pintar(d.col, { y: yv, vy: velocidade(fn, t) });
        const ap = CURVAS.saiExpo(c01((t - d.ini + 0.1) / 0.5));
        pintar(d.jan, { x: 120 + i * 270, y: 300 + 80 * (1 - ap), o: ap });
      });
      const a2 = CURVAS.saiExpo(c01((t - tFimNum + 0.1) / 0.6));
      S(virg, { x: 318, o: a2, y: 330 + 40 * (1 - a2) });
      pintar(unid, { x: 680 + 60 * (1 - a2), y: 500, o: a2, r: -6 * (1 - CURVAS.saiQuart(c01((t - tFimNum + 0.1) / 0.7))) });
      barras.forEach((b, i) => {
        // altura exata (nunca passa do valor); o rótulo pode pular um pouco
        const u = CURVAS.saiExpo(c01((t - b.t0) / (0.75 * TEMP.ritmo)));
        let sy = u;
        if (i === 6) sy *= 1 + 0.0 * pancada(t, TETO, 0.4, 0.5);
        const destaque = CURVAS.saiQuart(c01((t - TETO) / 0.4));
        S(b.b, { x: X0 + i * (BL + BG), sy: Math.max(0.001, sy), y: YB - b.v * ESC - (i === 6 ? 20 * destaque : 0), o: i === 6 ? 1 : 1 - 0.55 * destaque, background: i === 6 && destaque > 0.5 ? 'var(--acento)' : 'var(--tinta)' });
        const lu = CURVAS.saiExpo(c01((t - b.t0 - 0.12) / 0.6));
        b.lab.textContent = (b.v * CURVAS.saiExpo(c01((t - b.t0) / 0.75))).toFixed(1).replace('.', ',');
        S(b.lab, { x: X0 + i * (BL + BG) - 20, y: YB - b.v * ESC * u - 50 - 16 * pancada(t, b.t0 + 0.4, 0.4, 0.4) - (i === 6 ? 20 * destaque : 0), o: lu * (i === 6 ? 1 : 1 - 0.5 * destaque) });
        b.dia.style.opacity = 0.55 * CURVAS.saiQuad(c01((t - b.t0) / 0.3));
      });
      S(meta, { x: X0 - 20, y: YB - 2.0 * ESC, sx: CURVAS.saiExpo(c01((t - TM) / 0.6)), transformOrigin: '0 50%' });
      metaTx.style.opacity = CURVAS.saiQuad(c01((t - TM - 0.2) / 0.3));
      const L = CURVAS.ioCub(c01((t - TL) / DL));
      path.setAttribute('stroke-dasharray', `${comp} ${comp}`); path.setAttribute('stroke-dashoffset', comp * (1 - L));
      const pp = path.getPointAtLength(comp * L);
      ponta.setAttribute('cx', pp.x); ponta.setAttribute('cy', pp.y); ponta.style.display = L > 0 && L < 1 ? '' : 'none';
      bolas.forEach((c, i) => { c.setAttribute('cx', pts[i][0]); c.setAttribute('cy', pts[i][1]); const v = t >= cortes[i] ? 1 + 0.9 * pancada(t, cortes[i], 0.4, 0.35) : 0; c.setAttribute('r', 15 * Math.max(0, v)); });
      const tg = backSai(TEMP.passa)(c01((t - TETO - 0.05) / 0.45));
      S(tag, { x: X0 + 6 * (BL + BG) - 250, y: YB - 2.6 * ESC - 220, s: Math.max(0, tg), r: -6 + 6 * Math.min(1, tg), transformOrigin: '80% 100%' });
    },
  };
}

// ==========================================================================================
// F: CARTÕES. Jogados em arco, giram como mola, a sombra encolhe no pouso. O "não" balança,
// fica vermelho, se prepara e despenca. Os outros fecham o buraco, e o resultado salta.
// ==========================================================================================
function estacaoF() {
  const st = estacao('F');
  const dados = [
    { txt: 'comida<br>de verdade', ic: 'coracao', fim: [120, 560, -5], t: 28.75 },
    { txt: 'constância', ic: 'livro', fim: [580, 600, 6], t: 29.05 },
    { txt: 'dieta<br>da moda', ic: 'x', fim: [350, 1000, -3], t: 29.35 },
  ];
  const cards = dados.map((d, i) => {
    const sombra = el('div', 'abs', st); S(sombra, { width: 380, height: 440, borderRadius: '40px', background: 'rgba(0,0,0,.4)', filter: 'blur(26px)' });
    const c = el('div', 'card', st); S(c, { width: 380, height: 440, padding: '44px' });
    const ic = el('div', 'abs', c, icone(d.ic, '#fff')); S(ic, { x: 40, y: 40, width: 110, height: 110, borderRadius: '30px', background: i === 2 ? 'var(--alerta)' : 'var(--tinta)', display: 'flex', alignItems: 'center', justifyContent: 'center' });
    ic.firstChild.style.cssText = 'width:62px;height:62px';
    const tx = el('div', 'abs disp', c, d.txt); S(tx, { x: 40, y: 230, fontSize: 70, lineHeight: '0.95', whiteSpace: 'normal' });
    const verm = el('div', 'abs', c); S(verm, { width: 380, height: 440, borderRadius: '44px', background: 'var(--alerta)', o: 0 });
    return { ...d, c, sombra, verm };
  });
  dados.forEach((d) => { som(d.t + 0.05, 'swoosh_curto', { vol: 0.35 }); som(d.t + 0.5, 'contato', { peso: 0.2, f: 1100, vol: 0.45 }); });
  const TN = 30.8, TQ = 31.75, TJ = 32.15, TMAIS = 32.6, TRES = 33.0;
  som(TN, 'erro', { vol: 0.25 }); som(TQ + 0.18, 'queda_desenho', { vol: 0.25 });
  som(TJ, 'troca_sopro', { f: 1600, vol: 0.5 }); som(TMAIS, 'pop_tom', { f: nota(9), vol: 0.45 }); som(TRES, 'contato', { peso: 0.35, f: nota(12), vol: 0.8, forte: true });
  const mais = el('div', 'abs disp', st, '+'); S(mais, { fontSize: 200, color: 'var(--acento)' });
  const pil = el('div', 'abs', st); S(pil, { x: 160, y: 1380, width: 760, height: 200, borderRadius: '100px', background: 'var(--tinta)' });
  const pilTx = el('div', 'abs disp', pil, 'resultado'); S(pilTx, { x: 60, y: 0, fontSize: 104, lineHeight: '200px', color: 'var(--papel)' });
  return {
    pilula: { x: EST.F[0] + 160 + 760 - 100, y: EST.F[1] + 1380 + 100 },     // onde fica o "olho" (centro do ponto)
    seek(t) {
      if (!vis(st, (t > 27.5 && t < 35.8) || t > 43)) return;
      cards.forEach((d, i) => {
        const [fx, fy, fr] = d.fim;
        const arc = (tt) => somar(tt, { x: -520, y: 2150, r: (i % 2 ? 1 : -1) * 38, s: 1.12 }, [
          { p: 'x', d: fx + 520, ini: d.t, dur: 0.62 * TEMP.ritmo, c: 'saiQuart' },
          { p: 'y', d: fy - 2150, ini: d.t, dur: 0.62 * TEMP.ritmo, c: 'saiQuad' },
          { p: 'r', d: fr - (i % 2 ? 1 : -1) * 38, ini: d.t, dur: 0.95, c: `mola:${TEMP.zeta}` },
          { p: 's', d: -0.12, ini: d.t, dur: 0.55, c: 'entQuad' },
        ]);
        let v = arc(t);
        const vx = velocidade((tt) => arc(tt).x, t), vy = velocidade((tt) => arc(tt).y, t);
        const pouso = d.t + 0.55;
        let s = v.s - 0.03 * pancada(t, pouso, 0.3, 0.45);
        let x = v.x, y = v.y, r = v.r;
        if (i < 2) {
          // fecham o buraco depois que o "não" cai (com inclinação de arrasto)
          const alvo = [[140, 820], [560, 820]][i];
          const u = CURVAS.ioCub(c01((t - TJ - i * 0.06) / 0.55));
          x += (alvo[0] - fx) * u; y += (alvo[1] - fy) * u;
          r += (i ? 1 : -1) * 6 * pancada(t, TJ + 0.15 + i * 0.06, 0.6, 0.45) - fr * u;
        } else {
          // não: balança (seno que some), fica vermelho, se prepara (sobe) e despenca girando
          const nao = TN < t ? Math.sin(2 * Math.PI * 7 * (t - TN)) * Math.exp(-6 * (t - TN)) * 30 * (t < TN + 0.7 ? 1 : 0) : 0;
          x += nao;
          const quedaY = (tt) => somar(tt, { y: 0 }, [{ p: 'y', d: -36, ini: TQ, dur: 0.18, c: 'ioQuad' }, { p: 'y', d: 1600, ini: TQ + 0.18, dur: 0.75, c: 'entQuad' }]).y;
          y += quedaY(t);
          r += t > TQ + 0.18 ? 55 * CURVAS.entQuad(c01((t - TQ - 0.18) / 0.75)) : 0;
          S(d.verm, { o: 0.35 * Math.sin(Math.PI * c01((t - TN) / 0.6)) });
          s *= 1 + 0.04 * Math.sin(Math.PI * c01((t - TQ) / 0.18));
        }
        const alto = 1 - CURVAS.saiQuad(c01((t - d.t) / 0.6));     // no ar a sombra é grande e longe
        pintar(d.c, { x, y, r, s, vx, vy, ox: '50%', oy: '50%' });
        S(d.sombra, { x: x + 20 + 80 * alto, y: y + 30 + 140 * alto, r, s: s * (1 + 0.15 * alto), o: (0.45 - 0.25 * alto) * c01((t - d.t) * 4), transformOrigin: '50% 50%' });
      });
      const m = backSai(TEMP.passa * 1.2)(c01((t - TMAIS) / 0.45));
      S(mais, { x: 495, y: 940, s: Math.max(0, m), r: 90 * (1 - Math.min(1, m)), transformOrigin: '50% 50%' });
      const p = backSai(TEMP.passa)(c01((t - TRES) / 0.5));
      S(pil, { x: 160, y: 1380, s: Math.max(0, p) * (1 - 0.05 * pancada(t, TRES + 0.3, 0.3, 0.4)), transformOrigin: '50% 50%' });
      S(pilTx, { x: 60, y: 0, o: CURVAS.saiQuad(c01((t - TRES - 0.1) / 0.25)) });
    },
  };
}

// ==========================================================================================
// "Olho" da pílula e a estação de tipografia dentro dele (escala 1/20): a câmera atravessa.
// ==========================================================================================
const ZT = 20;
function estacaoTipo(ox, oy) {
  const olho = el('div', 'abs', mundo); S(olho, { width: 130, height: 130, borderRadius: '50%', background: '#121212', boxShadow: '0 0 0 9px var(--destaque)' });
  const st = el('div', 'abs', mundo); S(st, { x: ox - 540, y: oy - 960, width: W, height: H, s: 1 / ZT, transformOrigin: '540px 960px' });
  const CLARO = '#F1EDE4';
  const L = (k) => ({ x: ox + (k[0] - 540) / ZT, y: oy + (k[1] - 960) / ZT });     // ponto local -> mundo
  // grupo 1
  const g1 = linhaMascara(st, [['texto', 'disp']], { y: 760, tam: 300, cor: CLARO });
  const g1b = linhaMascara(st, [['que importa', 'serif']], { y: 1080, tam: 130, cor: 'var(--destaque)' });
  // grupo 2 (de lado: a câmera gira para ler)
  const g2 = el('div', 'abs', st); S(g2, { x: 1700, y: 1900, r: -90, transformOrigin: '0 0' });
  const fica = el('div', 'abs disp', g2, 'fica'); S(fica, { x: -260, y: -250, fontSize: 280, color: CLARO });
  const parado = el('div', 'abs disp', g2, 'parado'); S(parado, { x: -330, y: 30, fontSize: 200, color: 'var(--destaque)' });
  // grupo 3
  const g3 = el('div', 'abs', st); S(g3, { x: 1700, y: 3300 });
  const LET = 'tempo'.split('').map((l) => { const e = el('div', 'abs disp', g3, l); S(e, { fontSize: 330, color: 'var(--destaque)', lineHeight: '0.8' }); return e; });
  const pre = el('div', 'abs serif', g3, 'o'); S(pre, { x: -600, y: -40, fontSize: 200, color: CLARO });
  const tw = el('div', 'abs mono', g3); S(tw, { x: -420, y: 340, fontSize: 64, color: CLARO, letterSpacing: '.04em' });
  const FRASE = 'de ser lido.';
  const T1 = 35.25, T2 = 37.25, T3 = 39.3, T4 = 40.05;
  const qT = curva('quique:0.3:2'), pos3 = [];
  som(T1, 'pop_tom', { f: nota(5), vol: 0.35 }); som(T1 + 0.45, 'pop_tom', { f: nota(7), vol: 0.3 });
  som(T2 - 0.4, 'troca_sopro', { f: 1400, vol: 0.5 }); som(T2, 'thump', { vol: 0.5 });
  som(T3 - 0.5, 'troca_sopro', { f: 1850, vol: 0.5 });
  LET.forEach((_, i) => som(T3 + i * 0.07 + 0.36 * 0.42, 'contato', { peso: 0.3, f: nota(8 + i), vol: 0.5 }));
  FRASE.split('').forEach((ch, i) => ch !== ' ' && som(T4 + i * 0.045, 'tecla_solta', { vol: 0.22 }));
  return {
    L, olho,
    seek(t) {
      const vivo = t > 33.4 && t < 42.3;
      if (!vis(st, vivo || t > 53)) { /* fora */ }
      // o olho cresce enquanto a câmera está dentro (ninguém vê a borda) e volta antes do mapa final
      const dentro = t > 35.4 && t < 42.3;
      S(olho, { x: ox - 65, y: oy - 65, s: (dentro ? 8 : 1) * Math.max(0, backSai(1.2)(c01((t - 33.0) / 0.5))), transformOrigin: '50% 50%' });
      if (!vivo) return;
      g1.revelar(t, T1, { passo: 0.06 }); g1b.revelar(t, T1 + 0.45);
      // "fica": vem do fundo (escala e desfoque de foco), "parado" chega sem pressa
      const a = CURVAS.saiExpo(c01((t - T2) / 0.6));
      pintar(fica, { x: -260, y: -250, s: 1.3 - 0.3 * a, o: CURVAS.saiQuad(c01((t - T2) / 0.2)), blur: 18 * (1 - CURVAS.saiQuad(c01((t - T2) / 0.35))), ox: '50%', oy: '50%' });
      const b = CURVAS.saiExpo(c01((t - T2 - 0.35) / 0.8));
      pintar(parado, { x: -330 + 120 * (1 - b), y: 30, o: b });
      // "tempo": letras caem e quicam pouco; depois respiram devagar (texto parado, mas vivo)
      if (!pos3.length) { const ws = LET.map((l) => l.offsetWidth + 6); let x = -ws.reduce((a, b) => a + b, 0) / 2; LET.forEach((_, i) => { pos3.push(x); x += ws[i]; }); }
      const creep = 1 + 0.025 * c01((t - (T3 + 0.8)) / 2.5);
      LET.forEach((l, i) => {
        const t0 = T3 + i * 0.07, fn = (tt) => -700 * (1 - qT.f(c01((tt - t0) / 0.42)));
        const y = fn(t), vy = velocidade(fn, t);
        const ct = t0 + qT.contatos[0] * 0.42;
        const sy = 1 + Math.min(0.12, Math.abs(vy) / 12000) - TEMP.achata * 1.3 * pancada(t, ct, 0.3, 0.45);
        pintar(l, { x: pos3[i], y: -260 + y, sy, sx: 1 / sy, s: creep, o: t >= t0 ? 1 : 0, vy, ox: '50%', oy: '100%' });
      });
      S(pre, { x: -600, o: CURVAS.saiQuad(c01((t - T3 + 0.2) / 0.3)), y: -40 + 40 * (1 - CURVAS.saiExpo(c01((t - T3 + 0.2) / 0.5))) });
      const n = Math.max(0, Math.min(FRASE.length, Math.floor((t - T4) / 0.045) + 1));
      const pisca = Math.floor((t - T4) * 3) % 2 === 0 || n < FRASE.length;
      tw.innerHTML = t < T4 ? '' : FRASE.slice(0, n) + `<span style="opacity:${pisca ? 1 : 0};color:var(--destaque)">▍</span>`;
    },
  };
}

// ==========================================================================================
// G: 3D. Colunas crescem em onda; a bola cai, quica e pula de coluna em coluna (arco de gravidade,
// achata no pouso, a coluna afunda e acende); a câmera orbita devagar.
// ==========================================================================================
function estacaoG() {
  const st = estacao('G');
  const rot = el('div', 'abs mono', st, 'três dimensões · mesma física'); S(rot, { x: 90, y: 180, fontSize: 30, color: '#F1EDE4', opacity: 0.7, zIndex: 3 });
  const ALTS = [1.0, 1.6, 2.2, 2.8, 3.5], XS = [-3, -1.5, 0, 1.5, 3];
  const TC = 42.45, TB = 43.35, R = 0.42;
  const hops = [44.25, 44.85, 45.45, 46.05];        // saída de cada pulo (o pouso é 0,46 s depois)
  const DH = 0.46;
  const Qb = curva('quique:0.45:2'), DQ = 0.8, quedaH = 7;
  const contB = Qb.contatos.map((c) => TB + c * DQ);
  contB.forEach((c, k) => som(c, 'contato', { peso: 0.5, f: nota(4), vol: 0.7 / (k + 1) }));
  hops.forEach((h, i) => som(h + DH, 'contato', { peso: 0.5, f: nota(6 + i * 2), vol: 0.7, forte: i === 3 }));
  ALTS.forEach((_, i) => som(TC + i * 0.09, 'pop_tom', { f: nota(3 + i), vol: 0.3 }));
  som(hops[3] + DH + 0.05, 'ding', { vol: 0.4 });
  const camada = camada3d({
    ini: 41.6, fim: 1e9, fundo: '#141416', fov: 30, entrada: 0.01,
    montar: ({ THREE, cena, camera }) => {
      luzEstudio(cena, { principal: 2.6, recorte: 2.2, ambiente: 0.8, corRecorte: '#9fb4ff' });
      const chaoM = new THREE.Mesh(new THREE.CircleGeometry(30, 64), new THREE.MeshStandardMaterial({ color: '#1b1b1f', roughness: 0.9 }));
      chaoM.rotation.x = -Math.PI / 2; cena.add(chaoM);
      const cores = ['#2F5BFF', '#F1EDE4', '#2F5BFF', '#F1EDE4', '#D9FF3D'];
      const cols = ALTS.map((h, i) => {
        const m = new THREE.Mesh(new RoundedBoxGeometry(1.1, 1, 1.1, 4, 0.12), new THREE.MeshStandardMaterial({ color: cores[i], roughness: 0.45, emissive: '#D9FF3D', emissiveIntensity: 0 }));
        m.position.x = XS[i]; cena.add(m); return m;
      });
      const bola = new THREE.Mesh(new THREE.SphereGeometry(R, 48, 32), new THREE.MeshStandardMaterial({ color: '#FF4B2B', roughness: 0.3 }));
      cena.add(bola);
      const sombra = new THREE.Mesh(new THREE.CircleGeometry(R * 1.1, 32), new THREE.MeshBasicMaterial({ color: '#000', transparent: true, opacity: 0.5 }));
      sombra.rotation.x = -Math.PI / 2; cena.add(sombra);
      const anel = new THREE.Mesh(new THREE.TorusGeometry(1, 0.05, 12, 80), new THREE.MeshBasicMaterial({ color: '#D9FF3D', transparent: true }));
      anel.rotation.x = -Math.PI / 2; cena.add(anel);
      const topo = (i, t) => ALTS[i] * colEsc(i, t);
      const colEsc = (i, t) => Math.max(0.001, CURVAS.saiExpo(c01((t - TC - i * 0.09) / 0.8)));
      const pousos = hops.map((h) => h + DH);
      // posição da bola no tempo (função pura): queda com quique na coluna 0, depois pulos em arco
      function bolaEm(t) {
        let i = 0; for (let k = 0; k < hops.length; k++) if (t >= hops[k]) i = k + 1;
        if (i === 0) return { x: XS[0], y: ALTS[0] + R + quedaH * (1 - Qb.f(c01((t - TB) / DQ))), col: 0 };
        const h = hops[i - 1], u = c01((t - h) / DH);
        if (u >= 1) return { x: XS[i], y: ALTS[i] + R, col: i };
        const y0 = ALTS[i - 1] + R, y1 = ALTS[i] + R, topoArc = Math.max(y0, y1) + 1.3;
        // subida em saiQuad, descida em entQuad (gravidade), tempos proporcionais às alturas
        const ts = Math.sqrt(topoArc - y0) / (Math.sqrt(topoArc - y0) + Math.sqrt(topoArc - y1));
        const y = u < ts ? y0 + (topoArc - y0) * CURVAS.saiQuad(u / ts) : topoArc - (topoArc - y1) * CURVAS.entQuad((u - ts) / (1 - ts));
        return { x: XS[i - 1] + (XS[i] - XS[i - 1]) * CURVAS.saiQuad(u) * 0.15 + (XS[i] - XS[i - 1]) * u * 0.85, y, col: -1 };
      }
      return (t) => {
        cols.forEach((m, i) => {
          let s = colEsc(i, t);
          const toques = [...(i === 0 ? contB : []), ...pousos.filter((_, k) => k + 1 === i)];
          let af = 0; toques.forEach((c, k) => { af += 0.07 / (k + 1) * pancada(t, c, 0.35, 0.4); });
          m.scale.set(1 + af * 0.5, ALTS[i] * s * (1 - af), 1 + af * 0.5);
          m.position.y = (ALTS[i] * s * (1 - af)) / 2;
          m.material.emissiveIntensity = i === 4 ? 0.6 * CURVAS.saiExpo(c01((t - pousos[3]) / 0.4)) : 0.35 * toques.reduce((a, c) => a + Math.max(0, pancada(t, c, 0.5, 0.9)), 0);
        });
        const b = bolaEm(t), vy = velocidade((tt) => bolaEm(tt).y, t);
        let sq = 0; [...contB, ...pousos].forEach((c) => { sq += TEMP.achata * 2 * pancada(t, c, 0.3, 0.42); });
        const st = 1 + Math.min(0.25, Math.abs(vy) / 30 * TEMP.estica * 2);
        const sy = st * (1 - sq), sxz = 1 / Math.sqrt(sy);
        bola.scale.set(sxz, sy, sxz);
        bola.position.set(b.x, b.y - R * (1 - sy), 0);
        bola.visible = t > TB - 0.1;
        const baseY = b.col >= 0 ? ALTS[b.col] : 0.01;
        const sob = XS.findIndex((x) => Math.abs(x - b.x) < 0.55), solo = sob >= 0 ? topo(sob, t) + 0.01 : 0.01;
        sombra.position.set(b.x, solo, 0);
        const alt = Math.max(0, b.y - R - solo + 0 * baseY);
        sombra.scale.setScalar(1 + alt * 0.15); sombra.material.opacity = bola.visible ? 0.55 / (1 + alt * 0.5) : 0;
        const ua = c01((t - pousos[3]) / 1.1);
        anel.position.set(XS[4], 0.02, 0); anel.scale.setScalar(0.8 + 3.2 * CURVAS.saiExpo(ua)); anel.material.opacity = ua > 0 ? 0.9 * (1 - CURVAS.saiQuad(ua)) : 0;
        // câmera: órbita lenta + aproximação, um tranco no pouso final
        const orb = (28 - 46 * CURVAS.ioCub(c01((t - 42) / 7))) * Math.PI / 180;
        const dist = 25 - 5 * CURVAS.ioCub(c01((t - 42) / 6));
        const tr = trauma(t, [{ t: pousos[3], forca: 0.4 * TEMP.tremor }]) ** 2;
        camera.position.set(Math.sin(orb) * dist + ruidoFbm(t * 12, 4) * tr * 0.3, 7 + 3 * CURVAS.ioCub(c01((t - 42) / 6)) + ruidoFbm(t * 12, 5) * tr * 0.3, Math.cos(orb) * dist);
        camera.lookAt(0, 2.5, 0);
      };
    },
  });
  // a camada 3D vira uma tela dentro do mundo
  const cv = [...tela.querySelectorAll(':scope > canvas')].at(-1);
  st.appendChild(cv); cv.style.borderRadius = '0';
  return { seek: (t) => { vis(st, (t > 41.5 && t < 50) || t > 53); camada.seek(t); } };
}

// ==========================================================================================
// H: CLÍMAX. Peças vêm de todo lado e montam um mosaico (onda a partir do centro), a batida forte
// pulsa tudo, o título entra, e a câmera recua até mostrar o mundo inteiro.
// ==========================================================================================
function estacaoH() {
  const st = estacao('H');
  const cores = cor('fichas').split(',').map((s) => s.trim());
  const N = 4, TAM = 150, G = 16, X0 = 540 - (N * TAM + (N - 1) * G) / 2, Y0 = 330;
  const r = rng(21), TA = 49.35;
  const pecas = [];
  for (let l = 0; l < N; l++) for (let c = 0; c < N; c++) {
    const e = el('div', 'abs', st), k = l * N + c, forma = k % 3;
    S(e, { width: TAM, height: TAM, background: cores[(k * 5) % cores.length], borderRadius: forma === 0 ? '50%' : forma === 1 ? '34px' : '75px 75px 12px 75px' });
    const x = X0 + c * (TAM + G), y = Y0 + l * (TAM + G);
    const ang = r() * Math.PI * 2, dist = 1300 + r() * 600;
    const atr = DEFASAGEM.semente(DEFASAGEM.ponto(x + TAM / 2, y + TAM / 2, 540, Y0 + 2 * TAM, 2600), 0.03, k, 0.3);
    pecas.push({ e, x, y, sx: x + Math.cos(ang) * dist, sy: y + Math.sin(ang) * dist, r0: (r() - 0.5) * 320, t0: TA + atr });
  }
  pecas.sort((a, b) => a.t0 - b.t0).forEach((p, i) => som(p.t0 + 0.32, 'contato', { peso: 0.15, f: nota(6 + Math.floor(i / 2)), vol: 0.28 }));
  const TBAT = 51.0;
  som(TBAT, 'thump', { vol: 0.9, forte: true }); som(TBAT, 'sino', { vol: 0.35 });
  const flash = el('div', 'abs', tela); S(flash, { width: W, height: H, background: '#fff', o: 0 });
  const tit = linhaMascara(st, [['movimento', 'disp']], { y: 1110, tam: 168 });
  const tit2 = linhaMascara(st, [['com', 'serif'], ['intenção', 'serif']], { y: 1290, tam: 140, cor: 'var(--acento)' });
  const rod = el('div', 'abs mono', st, 'gestos.js · 60 quadros por segundo · feito em código'); S(rod, { width: W, textAlign: 'center', y: 1560, fontSize: 28 });
  som(52.0, 'pop_tom', { f: nota(9), vol: 0.35 }); som(52.35, 'pop_tom', { f: nota(11), vol: 0.35 });
  som(53.5, 'riser', { vol: 0.25 }); som(56.0, 'conclusao', { vol: 0.9, forte: true });
  return {
    flash, TBAT,
    impactos: [{ t: TBAT, forca: 0.45 * TEMP.tremor }],
    seek(t) {
      S(flash, { o: 0.55 * (CURVAS.saiExpo(c01((t - TBAT) / 0.05)) - CURVAS.ioQuad(c01((t - TBAT - 0.05) / 0.35))) + 0.8 * (CURVAS.saiExpo(c01((t - 41.98) / 0.04)) - CURVAS.ioQuad(c01((t - 42.02) / 0.3))) });
      if (!vis(st, t > 48)) return;
      const pulsoBat = CURVAS.saiExpo(c01((t - TBAT) / 0.12)) - CURVAS.ioCub(c01((t - TBAT - 0.12) / 0.45));
      pecas.forEach((p) => {
        const fn = (tt) => { const u = c01((tt - p.t0) / 0.75); const e = CURVAS.saiExpo(u); return { x: p.sx + (p.x - p.sx) * e, y: p.sy + (p.y - p.sy) * e }; };
        const v = fn(t), vx = velocidade((tt) => fn(tt).x, t), vy = velocidade((tt) => fn(tt).y, t);
        const rr = p.r0 * (1 - CURVAS.saiQuart(c01((t - p.t0) / 0.85)));
        const { est, ang } = esticaPelaVelocidade(vx, vy, TEMP.estica * 1.5, 6000);
        // onda da batida: sai do centro e passa por cada peça
        const d = Math.hypot(p.x + TAM / 2 - 540, p.y + TAM / 2 - (Y0 + 2 * TAM));
        const onda = pancada(t, TBAT + d / 1800, 0.5, 0.4);
        pintar(p.e, { x: v.x, y: v.y, r: rr, s: 1 + 0.08 * pulsoBat + 0.12 * onda, est, ang, vx, vy, o: t >= p.t0 ? 1 : 0, ox: '50%', oy: '50%' });
      });
      tit.revelar(t, 51.95); tit2.revelar(t, 52.3);
      S(rod, { o: 0.6 * CURVAS.saiQuad(c01((t - 52.9) / 0.4)), y: 1560 + 20 * (1 - CURVAS.saiExpo(c01((t - 52.9) / 0.5))) });
    },
  };
}

// ==========================================================================================
// Montagem e câmera
// ==========================================================================================
const A = estacaoA(), B = estacaoB(), C = estacaoC(), D = estacaoD(), E = estacaoE(), F = estacaoF();
const TIPO = estacaoTipo(F.pilula.x, F.pilula.y);
const G = estacaoG(), Hh = estacaoH();

// Plano da câmera: cada ir() leva a câmera a um alvo absoluto; os movimentos se somam e se sobrepõem.
const plano = { x: centro('A').x, y: centro('A').y + 120, zoom: 0.38, giro: 0 };
const inicio = { ...plano }, movs = [];
function ir(ini, dur, alvo, c = 'ioCub') {
  const m = { ini, dur, c };
  for (const k of ['x', 'y', 'zoom', 'giro']) if (alvo[k] !== undefined) { m[k] = alvo[k] - plano[k]; plano[k] = alvo[k]; }
  movs.push(m); return m;
}
// chicote: acelera saindo (termina no pico de velocidade, onde fica o corte) e assenta chegando
function chicote(ini, alvo, { saida = 0.22, chegada = 0.55, parte = 0.42 } = {}) {
  const meio = {}; for (const k in alvo) meio[k] = plano[k] + (alvo[k] - plano[k]) * parte;
  ir(ini, saida, meio, 'entQuint'); ir(ini + saida, chegada, alvo, 'saiExpo');
  som(ini + saida - 0.25, 'chicote', { vol: 0.55 });
}
// Gancho: a câmera já começa andando (zoom de impacto saindo do perto).
ir(0, 1.1, { zoom: 0, y: centro('A').y }, 'saiExpo');
ir(1.2, 3.0, { zoom: 0.05 }, 'linear');                            // deriva de aproximação
chicote(4.3, centro('B'));
ir(5.0, 3.6, { zoom: 0.1 }, 'linear');
// empurrão para a direita (troca por empurrar) com giro leve que volta
ir(8.8, 0.8, { ...centro('C'), zoom: 0 }, 'ioQuint'); som(8.85, 'troca_sopro', { f: 1850, vol: 0.55 });
ir(9.7, 3.8, { zoom: 0.06 }, 'linear');
// aproxima no clique (punch) e solta
ir(10.48, 0.5, { zoom: 0.2 }, 'saiExpo'); ir(11.3, 1.2, { zoom: 0.08 }, 'ioCub');
// grua para baixo
ir(13.85, 1.0, { ...centro('D'), zoom: -0.05 }, 'ioQuint'); som(13.9, 'troca_sopro', { f: 1400, vol: 0.55 });
ir(15.0, 5.0, { zoom: 0.08 }, 'linear');
// para a esquerda girando (roll de transição) e ainda com o zoom saindo
ir(20.45, 0.8, { ...centro('E'), zoom: 0 }, 'ioQuint'); ir(20.45, 0.4, { giro: 7 }, 'ioQuad'); ir(20.75, 0.6, { giro: 0 }, 'ioCub');
som(20.55, 'chicote', { vol: 0.45 });
ir(21.9, 0.45, { zoom: 0.14 }, 'saiExpo'); ir(22.5, 1.3, { zoom: 0.02, y: centro('E').y + 60 }, 'ioCub').apos = true;   // segura o soco de zoom de propósito
ir(24.0, 3.2, { zoom: 0.08 }, 'linear');
// corte escondido atrás da bola que rola
const TCORTE = 28.05;
ir(TCORTE, 0.0001, { ...centro('F'), zoom: 0.04 }, 'linear');
ir(28.1, 4.6, { zoom: 0.05 }, 'linear');
// zoom que atravessa: mergulha no olho da pílula e sai dentro da tipografia
const alvoT = (lx, ly, zl = 0, giro = 0) => ({ ...TIPO.L([lx, ly]), zoom: Math.log(ZT) + zl, giro });
ir(33.9, 0.5, { x: F.pilula.x, y: F.pilula.y, zoom: 1.2 }, 'entQuint');
ir(34.4, 0.8, alvoT(540, 900, -0.05), 'saiExpo'); som(34.15, 'chicote', { vol: 0.5 });
ir(35.3, 1.5, alvoT(540, 960, 0.03), 'linear');
// gira 90 graus para ler o texto de lado, e volta
ir(36.8, 0.6, alvoT(1700 - 60, 1900 - 40, -0.02, -90), 'ioQuint');
ir(37.5, 1.3, alvoT(1640, 1840, 0.03, -90), 'linear');
ir(38.8, 0.6, alvoT(1700, 3460, -0.08, 0), 'ioQuint');
ir(39.5, 2.4, alvoT(1700, 3460, 0.0, 0), 'linear');
// flash e corte para o 3D
const TFLASH = 42.0;
ir(TFLASH, 0.0001, { ...centro('G'), zoom: 0.08, giro: 0 }, 'linear');
ir(42.1, 6.5, { zoom: 0 }, 'linear');
som(TFLASH, 'thump', { vol: 0.6, forte: true });
chicote(48.75, centro('H'));
ir(49.6, 1.3, { zoom: 0.06 }, 'linear');
ir(51.0, 0.5, { zoom: 0.24 }, 'saiExpo'); ir(51.7, 1.4, { zoom: 0.05 }, 'ioCub').apos = true;   // segura o soco de zoom de propósito
// recuo final: o mundo inteiro aparece
ir(53.6, 2.8, { x: 2040, y: 3360, zoom: -1.45 }, 'ioQuint');
ir(56.4, 1.6, { zoom: -1.5 }, 'linear');

const cam = cameraMundo(mundo, { inicio, movimentos: movs, deriva: { respira: 5, periodo: 7 }, impactos: [...A.impactos, ...D.impactos, ...Hh.impactos] });

// bola que rola (cobre a tela no corte): giro = distância / raio, nada escorrega
const RB = 1180;
const bola = el('div', 'abs', tela, `<div style="position:absolute;inset:0;border-radius:50%;background:repeating-conic-gradient(var(--destaque) 0 30deg, #c8ee2a 30deg 60deg)"></div><div style="position:absolute;left:35%;top:35%;width:30%;height:30%;border-radius:50%;background:var(--tinta)"></div>`);
S(bola, { width: RB * 2, height: RB * 2, borderRadius: '50%' });
const xBola = (t) => W + RB + 40 - (W + 2 * RB + 80) * CURVAS.ioCub(c01((t - 27.55) / 1.0));
som(27.8, 'chicote', { vol: 0.45 }); som(TCORTE, 'thump', { vol: 0.35 });

// bokeh na frente da câmera (move mais que o mundo: profundidade)
const bk = el('div', 'abs', tela); bk.style.zIndex = 20;
const rb = rng(5), BOKEH = Array.from({ length: 9 }, (_, i) => {
  const e = el('div', 'bokeh', bk), tam = 160 + rb() * 260;
  S(e, { width: tam, height: tam, background: [`var(--acento)`, `var(--destaque)`, `#fff`][i % 3], o: 0.22 });
  return { e, x: rb() * 4200 - 300, y: rb() * 7000 - 300, tam };
});

window.CUES = [];
montar({
  modelos: [
    { seek(t) {
      const ativa = (a, b) => t > a && t < b;
      const semDesfoque = Math.abs(t - TCORTE) < 0.02 || Math.abs(t - TFLASH) < 0.02 || (t > 35.0 && t < 42.05);
      const c = cam.seek(t, { desfoque: !semDesfoque });
      const z = Math.exp(c.zoom);
      A.seek(t); B.seek(t); C.seek(t); D.seek(t); E.seek(t); F.seek(t); TIPO.seek(t); G.seek(t); Hh.seek(t);
      vis(bola, ativa(27.5, 28.65));
      if (ativa(27.5, 28.65)) { const x = xBola(t); pintar(bola, { x: x - RB, y: H / 2 - RB, r: -((W + RB + 40 - x) / RB) * 180 / Math.PI, vx: velocidade(xBola, t) }); }
      // bokeh: paralaxe 1,6x, some dentro da tipografia e no 3D
      const fora = ativa(33.6, 42.2) ? 0 : 1;
      BOKEH.forEach((b) => S(b.e, { x: W / 2 + (b.x - c.x) * 1.6 * z - b.tam / 2, y: H / 2 + (b.y - c.y) * 1.6 * z - b.tam / 2, s: z, o: 0.2 * fora, transformOrigin: '50% 50%' }));
    }, cues: sons },
  ],
  legenda: false,
  musica: { bpm: 120, base: 1, faixas: [[0, 34.0, 2], [42.0, 53.6, 2]] },
});
// Lido pelo render.mjs --quadros (e pelo 09 --folha): avisos de encadeamento da câmera.
// A câmera estaciona de propósito em cada estação enquanto a ação acontece: parada de 0,3 s ou mais conta
// como pausa deliberada (apos). A deriva lenta (linear) é uma camada por cima do gesto (junto) e fica fora da conferência.
window.CHECAR = () => {
  const ord = [...movs].filter((m) => m.c !== 'linear').sort((a, b) => a.ini - b.ini);
  return checarCadeia([{ nome: 'câmera', movimentos: ord.map((m, i) => ({ ...m, p: 'cam',
    apos: m.apos || (i > 0 && m.ini - (ord[i - 1].ini + ord[i - 1].dur) >= 0.3) || undefined })) }]);
};
