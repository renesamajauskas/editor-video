// Estilos (opção estilo, ou --leg-estilo no CSS da marca): pilula (padrão), palavra, contorno, karaoke,
// chave e discreta. Guia de escolha e de leitura: editor/docs/LEGENDAS.md.
//
// pilula, a legenda cinética: uma caixa que cresce palavra a palavra e muda de forma (morph) a cada grupo, com
// uma pílula de destaque que desliza até a palavra falada. As palavras entram no tempo exato da fala.
// Cores do estilo da cena (--leg-fundo, --leg-texto, --destaque, --tinta-destaque).
//
// criarLegenda({ocultar, enfase, y, tamanho, batida}) -> {seek(t), grupos}
//   ocultar: intervalos [[t0, t1], ...] sem legenda (cenas que mostram o texto de outro jeito)
//   enfase:  palavras (objetos de DADOS.palavras, veja P()) em serifada itálica, na cor de destaque
//            (o estilo da marca pode trocar: --fonte-enfase, --enfase-estilo, --enfase-peso e --leg-enfase-cor)
//   formato: onde a peça vai ser publicada (veja ZONAS abaixo). A legenda fica fora das faixas que a interface cobre.
//            Também aceita window.DADOS.formato. Sem formato, a posição não é conferida.
//   y:       centro vertical em px, 'auto' (abaixo do rosto) ou 'fala' (52% da altura; 47% em anúncio)
//   batida:  a caixa dá um leve pulso a cada batida da música

// ------------------------------------------------------------------------------------------
// Faixas reservadas por formato (frações da altura e da largura). Fonte única: o editor em Python
// (09-adicionar-legendas.py --formato) lê este mesmo bloco. confirmado:false = ainda não conferido
// numa página oficial; a "nota" diz de onde vem o número. Tabela e fontes: editor/docs/LEGENDAS.md.
// ZONAS-INICIO
const ZONAS = {
  "reels-anuncio":       { "topo": 0.14,  "base": 0.35,  "lados": 0.06,  "esq": 0.06,  "dir": 0.13,  "grade3x4": 0.125, "confirmado": true,  "nota": "Meta Ads Guide (9:16 1080x1920): 14% topo (269px), 35% base (672px), 6% esquerda (65px) e 13% direita (140px) pelos botões verticais do Reels." },
  "reels-anuncio-aviso": { "topo": 0.14,  "base": 0.40,  "lados": 0.06,  "esq": 0.06,  "dir": 0.13,  "grade3x4": 0.125, "confirmado": false, "nota": "Reels em anúncio com aviso legal (disclaimer): base sobe para 40% (768px) segundo guias de terceiros; conferir no celular." },
  "stories-anuncio":     { "topo": 0.14,  "base": 0.35,  "lados": 0.06,  "esq": 0.06,  "dir": 0.06,  "confirmado": true,  "nota": "Meta Ads Guide para Stories (9:16 1080x1920): 14% topo (269px), 35% base (672px para CTA), 6% laterais (65px)." },
  "reels-organico":      { "topo": 0.13,  "base": 0.22,  "lados": 0.06,  "esq": 0.06,  "dir": 0.13,  "grade3x4": 0.125, "confirmado": false, "nota": "Consenso empírico de editores para Reels orgânico (1080x1920, sem tabela oficial da Meta): ~13% topo (250px), ~22% base (422px cobrindo @perfil, legenda de 1-2 linhas e áudio), 6% esq (65px) e 13% dir (140px, coluna de botões). Conferir em print real; para impulsionar como anúncio, usar reels-anuncio (35% base, oficial Meta)." },
  "stories-organico":    { "topo": 0.14,  "base": 0.22,  "lados": 0.06,  "esq": 0.06,  "dir": 0.06,  "confirmado": false, "nota": "Stories orgânico: 14% topo (269px) e 22% base (~422px, barra de responder e reações); sem coluna lateral direita. Conferir no celular." },
  "feed-4x5":            { "topo": 0.05,  "base": 0.05,  "lados": 0.06,  "esq": 0.06,  "dir": 0.06,  "confirmado": false, "nota": "Feed 4:5: interface fora da imagem; margem de respiro visual de design." },
  "feed-1x1":            { "topo": 0.05,  "base": 0.05,  "lados": 0.06,  "esq": 0.06,  "dir": 0.06,  "confirmado": false, "nota": "Feed 1:1: interface fora da imagem; margem de respiro visual de design." },
  "carrossel-3x4":       { "topo": 0.056, "base": 0.089, "lados": 0.074, "esq": 0.074, "dir": 0.074, "confirmado": true,  "nota": "Carrossel oficial 3:4 (1080x1440, casa 1:1 com a grade do perfil): 80px topo/lados e 128px base (reserva do @perfil e das bolinhas)." },
  "carrossel-4x5":       { "topo": 0.06,  "base": 0.095, "lados": 0.074, "esq": 0.074, "dir": 0.074, "confirmado": false, "nota": "Carrossel 4:5 (1080x1350): ~81px topo, ~128px base e ~80px laterais." },
  "capa-grade-3x4":      { "topo": 0.125, "base": 0.125, "lados": 0.06,  "esq": 0.06,  "dir": 0.06,  "confirmado": true,  "nota": "Corte geométrico da capa de Reels 9:16 (1080x1920) na grade do perfil 3:4 (sobram 1440px centrais: 240px livres em cima e 240px embaixo)." }
};
// ZONAS-FIM
window.ZONAS = ZONAS;

// Limita o centro vertical y de um bloco de altura "alto" (px) às faixas do formato.
function dentroDasZonas(y, alto, formato) {
  const z = ZONAS[formato];
  if (!z) throw new Error(`legenda: formato "${formato}" não existe (${Object.keys(ZONAS).join(', ')})`);
  const min = TELA.h * z.topo + alto / 2, max = TELA.h * (1 - z.base) - alto / 2;
  if (max < min) console.warn(`legenda: o bloco (${Math.round(alto)} px) não cabe na área livre de "${formato}"`);
  return Math.min(Math.max(y, min), Math.max(min, max));
}
const formatoDaCena = (opcoes) => opcoes.formato ?? window.DADOS?.formato ?? null;

const ESTILOS_LEGENDA = ['pilula', 'palavra', 'contorno', 'karaoke', 'chave', 'discreta'];

// Grupos de palavras: quebra em pausa, pontuação, limite de palavras ou caracteres, ou borda de intervalo oculto.
function agruparPalavras(oculta, maxPalavras, maxCaracteres) {
  const pontuada = (w) => /[.!?,;:…]$/.test(w.p);
  const grupos = [];
  let atual = null;
  for (const w of DADOS.palavras) {
    if (oculta(w.i)) { atual = null; continue; }
    const ant = atual?.palavras.at(-1);
    const chars = atual ? atual.palavras.reduce((n, p) => n + p.p.length + 1, 0) + w.p.length : 0;
    if (!atual || w.i - ant.f > 0.28 || pontuada(ant) || atual.palavras.length >= maxPalavras || chars > maxCaracteres) {
      atual = { palavras: [] };
      grupos.push(atual);
    }
    atual.palavras.push(w);
  }
  return grupos;
}

// Estilos sem a caixa que se transforma: um bloco centralizado por grupo, dentro da área segura.
const SOLTAS = {
  palavra:  { palavras: 1, caracteres: 20, escala: 1.7,  y: 1150, caixaAlta: true },
  contorno: { palavras: 3, caracteres: 18, escala: 1.05, y: 1180, caixaAlta: true },
  karaoke:  { palavras: 4, caracteres: 22, escala: 0.95, y: 1180, caixaAlta: true },
  chave:    { palavras: 5, caracteres: 30, escala: 0.72, y: 1180, caixaAlta: false },
  discreta: { palavras: 7, caracteres: 38, escala: 0.6,  y: 1210, caixaAlta: false },
};

const SOLTA_CSS = `
.ls { position:absolute; display:flex; flex-wrap:wrap; justify-content:center; align-items:baseline; column-gap:.36em; row-gap:.08em;
      text-align:center; transform:translateY(-50%); font-family:var(--fonte-display,'Archivo'); font-weight:800; line-height:1.08; color:#fff; }
.ls-p { position:relative; display:inline-block; white-space:nowrap; -webkit-text-stroke:.16em #0b0b0b; paint-order:stroke fill;
        text-shadow:0 .06em .18em rgba(0,0,0,.45); }
.ls-p.enf { font-family:var(--fonte-enfase,'Instrument Serif'); font-style:var(--enfase-estilo,italic); font-weight:var(--enfase-peso,500); color:var(--leg-enfase-cor,inherit); text-transform:none; }
.ls-cheio { position:absolute; left:0; top:0; overflow:hidden; white-space:nowrap; color:var(--leg-cor,var(--destaque)); }
.ls-discreta { font-weight:600; line-height:1.3; }
.ls-discreta .ls-fundo { display:flex; flex-wrap:wrap; justify-content:center; column-gap:.28em; background:rgba(10,10,10,.72);
      border-radius:.3em; padding:.28em .6em; }
.ls-discreta .ls-p { -webkit-text-stroke:0; text-shadow:none; }
`;

function legendaSolta(estilo, { ocultar = [], enfase = [], y = null, tamanho = 78, maxPalavras, maxCaracteres, batida = true } = {}) {
  const c = SOLTAS[estilo];
  el('style', null, document.head, SOLTA_CSS);
  const fator = TELA.h / 1920, corpo = tamanho * c.escala;
  const formato = formatoDaCena(arguments[0] ?? {});
  const ehAnuncio = String(formato || '').includes('anuncio');
  let centro = y === 'fala' ? Math.round(TELA.h * (ehAnuncio ? 0.47 : 0.52)) : typeof y === 'number' ? y : c.y * fator;
  // até duas linhas (a "discreta" tem caixa com respiro) ou cinco palavras da "chave"
  if (formato) centro = dentroDasZonas(centro, corpo * 2.6, formato);
  else console.warn('legenda: sem formato, a posição não foi conferida com as faixas da interface (use formato: "reels-organico" etc.)');
  const margemLateral = formato ? Math.max(ZONAS[formato].esq ?? ZONAS[formato].lados, ZONAS[formato].dir ?? ZONAS[formato].lados) : 0.07;
  const largura = Math.round(TELA.w * (1 - 2 * margemLateral));   // centralizado no falante e livre dos botões da direita
  const oculta = (t) => ocultar.some(([a, b]) => t >= a && t < b);
  const ehEnfase = new Set(enfase);
  const letras = (w) => w.p.replace(/[^\p{L}\p{N}]/gu, '').length;
  const grupos = agruparPalavras(oculta, maxPalavras ?? c.palavras, maxCaracteres ?? c.caracteres);

  const raiz = el('div', 'abs', null);
  raiz.style.zIndex = 10;
  grupos.forEach((g, n) => {
    g.el = el('div', 'ls ls-' + estilo, raiz);
    Object.assign(g.el.style, { left: (TELA.w - largura) / 2 + 'px', width: largura + 'px', top: centro + 'px', fontSize: corpo + 'px' });
    const dentro = estilo === 'discreta' ? el('div', 'ls-fundo', g.el) : g.el;
    // chave: sem ênfase marcada, a palavra mais longa do grupo (7 letras ou mais) é a palavra-chave
    const longa = [...g.palavras].sort((a, b) => letras(b) - letras(a))[0];
    const chaves = g.palavras.filter((w) => ehEnfase.has(w));
    if (estilo === 'chave' && !chaves.length && letras(longa) >= 7) chaves.push(longa);
    g.spans = g.palavras.map((w) => {
      const bruto = w.p.replace(/[,;:]+$/, '');
      const texto = estilo === 'discreta' ? w.p : c.caixaAlta ? bruto.toUpperCase() : bruto;
      const chave = estilo === 'chave' && chaves.includes(w);
      const enf = estilo !== 'chave' && estilo !== 'karaoke' && ehEnfase.has(w);
      const s = el('span', 'ls-p' + (enf ? ' enf' : ''), dentro, enf ? bruto.replace(/[.!?…]+$/, '').toLowerCase() : texto);
      if (enf) s.style.fontSize = '1.22em';
      if (chave) Object.assign(s.style, { fontSize: '1.9em', textTransform: 'uppercase', color: 'var(--leg-cor,var(--destaque))' });
      if (estilo === 'karaoke') { s.style.color = '#fff'; s.cheio = el('span', 'ls-cheio', s, texto); }
      s.enf = enf; s.chave = chave;
      return s;
    });
    g.ini = g.palavras[0].i - 0.06;
  });
  grupos.forEach((g, n) => {
    const fimFala = fimReal(g.palavras.at(-1)) + 0.35;
    g.fim = grupos[n + 1] ? Math.min(grupos[n + 1].ini, fimFala + 0.6) : fimFala;
  });

  function seek(t) {
    for (const g of grupos) {
      const ativo = !oculta(t) && t >= g.ini && t < g.fim;
      g.el.style.display = ativo ? 'flex' : 'none';
      if (!ativo) continue;
      g.el.style.opacity = suave(faixa(t, g.ini, g.ini + 0.08));
      // uma palavra comprida demais encolhe o bloco para caber na área segura
      const maior = Math.max(...g.spans.map((s) => s.offsetWidth));
      const cabe = Math.min(1, largura / (maior * (estilo === 'palavra' ? 1.08 : 1) || 1));
      const pulsa = batida && estilo !== 'discreta' ? 1 + 0.015 * pulso(t, 12) : 1;
      g.el.style.transform = `translateY(-50%) scale(${cabe * pulsa})`;
      const k = g.palavras.findLastIndex((w) => t >= w.i - 0.04);
      g.spans.forEach((s, i) => {
        const w = g.palavras[i], m = mola(t - (w.i - 0.05), 420, 26);
        if (estilo === 'palavra') {
          s.style.transform = `scale(${0.7 + 0.3 * m})`;
          s.style.color = s.enf ? 'var(--leg-cor,var(--destaque))' : '#fff';
        } else if (estilo === 'contorno') {
          s.style.color = i === k ? 'var(--leg-cor,var(--destaque))' : '#fff';
          s.style.transform = `scale(${i === k ? 1 + 0.08 * clamp(m) : 1})`;
        } else if (estilo === 'karaoke') {
          s.style.opacity = t >= w.i ? 1 : 0.8;
          s.cheio.style.width = 100 * faixa(t, w.i, Math.max(w.i + 0.08, Math.min(fimReal(w), w.i + 0.6))) + '%';
        } else if (estilo === 'chave') {
          s.style.opacity = clamp(m * 1.6);
          s.style.transform = s.chave ? `scale(${0.75 + 0.25 * m})` : 'none';
        }
      });
    }
  }
  return { seek, grupos };
}

const LEGENDA_CSS = `
.leg-caixa { position:absolute; left:0; top:0; background:var(--leg-fundo); border-radius:28px; overflow:hidden; }
.leg-pilula { position:absolute; left:0; top:0; background:var(--destaque); border-radius:16px; }
.leg-grupo { position:absolute; left:0; top:0; white-space:nowrap; }
.leg-p { position:absolute; top:0; font-family:var(--fonte-display,'Archivo'); font-weight:var(--leg-peso,800); font-stretch:80%; text-transform:uppercase;
         letter-spacing:-.01em; color:var(--leg-texto); line-height:1; }
.leg-p.enf { font-family:var(--fonte-enfase,'Instrument Serif'); font-style:var(--enfase-estilo,italic); font-weight:var(--enfase-peso,400); text-transform:none; letter-spacing:0;
             color:var(--leg-enfase-cor,var(--destaque)); }
.leg-p.falada { color:var(--tinta-destaque); }
.leg-medir { position:absolute; visibility:hidden; white-space:nowrap; }
.leg-medir span { position:static; display:inline-block; margin-right:.26em; }
`;

function criarLegenda({ estilo, ...opcoes } = {}) {
  const daMarca = getComputedStyle(document.documentElement).getPropertyValue('--leg-estilo').trim();
  const escolhido = estilo || daMarca || 'pilula';
  if (!ESTILOS_LEGENDA.includes(escolhido)) throw new Error(`legenda: estilo "${escolhido}" não existe (${ESTILOS_LEGENDA.join(', ')})`);
  return escolhido === 'pilula' ? legendaPilula(opcoes) : legendaSolta(escolhido, opcoes);
}

function legendaPilula({ ocultar = [], enfase = [], y = 'auto', tamanho = 78, maxPalavras = 3, maxCaracteres = 18, batida = true } = {}) {
  el('style', null, document.head, LEGENDA_CSS);
  const PAD_X = 30, PAD_Y = 24, PILULA = 10;
  // Posição: 'fala' crava em 52% no Reels orgânico (ou 47% em anúncio, deixando o slot de cards livre abaixo);
  // 'auto' posiciona abaixo do rosto. Com formato, as faixas da interface são respeitadas.
  const f = TELA.h / 1920;
  const formato = formatoDaCena(arguments[0] ?? {});
  const ehAnuncio = String(formato || '').includes('anuncio');
  if (y === 'fala') y = Math.round(TELA.h * (ehAnuncio ? 0.47 : 0.52));
  else if (y === 'auto') y = DADOS.rosto ? clamp(DADOS.rosto.y1 * TELA.h + 260 * f, 1000 * f, 1250 * f) : 1180 * f;
  if (formato) y = dentroDasZonas(y, tamanho + 2 * 24, formato);
  else console.warn('legenda: sem formato, a posição não foi conferida com as faixas da interface (use formato: "reels-organico" etc.)');
  const oculta = (t) => ocultar.some(([a, b]) => t >= a && t < b);
  const ehEnfase = new Set(enfase);
  const grupos = agruparPalavras(oculta, maxPalavras, maxCaracteres);

  const raiz = el('div', 'abs', null);
  raiz.style.zIndex = 10;
  const caixa = el('div', 'leg-caixa', raiz);
  const pilula = el('div', 'leg-pilula', caixa);
  const medir = el('div', 'leg-medir', raiz);
  const altura = tamanho + 2 * PAD_Y;

  for (const g of grupos) {
    g.el = el('div', 'leg-grupo', caixa);
    g.spans = g.palavras.map((w) => {
      const enf = ehEnfase.has(w);
      const s = el('span', 'leg-p' + (enf ? ' enf' : ''), g.el, enf ? w.p.replace(/[.,!?;:…]+$/, '').toLowerCase() : w.p.replace(/[,;:]+$/, ''));
      s.style.fontSize = (enf ? tamanho * 1.28 : tamanho) + 'px';
      return s;
    });
    g.ini = g.palavras[0].i - 0.06;
  }

  // Sessões: grupos seguidos com pausa curta dividem a mesma caixa, que só muda de largura.
  const sessoes = [];
  grupos.forEach((g, n) => {
    const fimFala = fimReal(g.palavras.at(-1)) + 0.35;
    const prox = grupos[n + 1];
    g.fim = prox ? Math.min(prox.ini, fimFala + 0.6) : fimFala;
    const s = sessoes.at(-1);
    if (s && g.ini - s.fim < 0.5 && !ocultar.some(([a]) => a >= s.fim && a <= g.ini)) { s.grupos.push(g); s.fim = g.fim; }
    else sessoes.push({ grupos: [g], ini: g.ini - 0.04, fim: g.fim });
  });

  let medido = false;
  function medirTudo() {
    for (const g of grupos) {
      medir.innerHTML = '';
      const copias = g.spans.map((s) => { const c = s.cloneNode(true); medir.appendChild(c); return c; });
      g.pos = copias.map((c) => ({ x: c.offsetLeft + PAD_X, w: c.offsetWidth, enf: c.classList.contains('enf') }));
      g.spans.forEach((s, i) => {
        s.style.left = g.pos[i].x + 'px';
        s.style.top = (g.pos[i].enf ? PAD_Y - tamanho * 0.12 : PAD_Y + tamanho * 0.02) + 'px';
      });
    }
    medir.remove();
    medido = true;
  }

  function seek(t) {
    if (!medido) medirTudo();
    const s = oculta(t) ? null : sessoes.find((s) => t >= s.ini && t < s.fim + 0.3);
    for (const g of grupos) g.el.style.display = 'none';
    if (!mostrar(caixa, !!s)) return;

    // A caixa cresce até a borda da última palavra dita e encolhe no grupo seguinte.
    const larguras = s.grupos.flatMap((g) => g.palavras.map((w, j) => [j ? w.i - 0.05 : g.ini, g.pos[j].x + g.pos[j].w + PAD_X]));
    const larg = trilha(t, larguras, MOLA.rapida);
    const escala = clamp(mola(t - s.ini, 300, 20), 0, 1.3) * (1 - suave(faixa(t, s.fim, s.fim + 0.18))) * (1 + (batida ? 0.02 * pulso(t, 12) : 0));
    S(caixa, { x: 540 - larg / 2, y: y - altura / 2, s: escala, width: larg, height: altura, transformOrigin: '50% 50%' });

    const g = s.grupos.findLast((g) => t >= g.ini) ?? s.grupos[0];
    const k = g.palavras.findLastIndex((w) => t >= w.i - 0.04);
    const alvo = (i) => ({ x: g.pos[i].x - PILULA, w: g.pos[i].w + 2 * PILULA });
    const chaves = [[g.ini, alvo(0)], ...g.palavras.slice(1).map((w, i) => [w.i - 0.04, alvo(i + 1)])];
    const p = trilha(t, chaves, MOLA.rapida);
    // A palavra só fica escura quando a pílula já está embaixo dela (senão some no fundo escuro).
    const chegou = k >= 0 && Math.abs(p.x - alvo(k).x) < 0.35 * alvo(k).w;

    g.el.style.display = 'block';
    g.el.style.opacity = suave(faixa(t, g.ini, g.ini + 0.06));
    g.spans.forEach((span, i) => {
      const m = mola(t - (g.palavras[i].i - 0.05), 420, 26);
      S(span, { y: 30 * (1 - clamp(m)), o: clamp(m * 1.6), s: 0.8 + 0.2 * m, transformOrigin: '50% 80%' });
      span.classList.toggle('falada', i === k && chegou);
    });

    if (k < 0) { pilula.style.opacity = 0; return; }
    S(pilula, { x: p.x, y: PAD_Y - 10, width: p.w, height: tamanho + 20, o: 1 });
  }
  return { seek, grupos };
}
