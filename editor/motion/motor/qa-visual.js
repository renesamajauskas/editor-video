// QA visual automático das cenas (Story 06). Script clássico, sem dependências.
// O render.mjs --quadros injeta este arquivo na página e, em cada instante da folha de quadros, confere:
//   1. Texto cortado: texto escapando da caixa visível dele ou cortado por um recorte (máscara do
//      SplitText, caixa com overflow escondido, borda da tela). Mede a tinta real das letras (acentos e
//      pernas do "ç", "p", "g"), não a caixa da linha.
//   2. Área segura do Reels (telas 1080x1920, ou o formato de DADOS.formato): texto de leitura nas faixas
//      que a interface do Instagram cobre (topo, base e laterais), pela tabela ZONAS do legenda.js.
//   3. Contraste WCAG AA: texto de leitura abaixo de 4,5:1 sobre o fundo real (o fundo é lido de um print
//      da tela com os textos escondidos, então vale para vídeo, gradiente, foto e 3D).
// Só entra texto parado (mesma posição e opacidade um quadro depois), para não acusar palavra no meio
// da entrada ou da saída. Elementos com o atributo data-decorativo (e tudo dentro deles) ficam de fora
// das três checagens: use em texto que é enfeite, como palavra gigante de fundo ou marca d'água.
//
// A grade da prévia ao vivo (render.mjs --previa, previa.html) usa a mesma tabela ZONAS e a mesma regra de formato.

(() => {
  // Área segura: as faixas que a interface do Instagram cobre vêm da tabela ZONAS do legenda.js (fonte única,
  // a mesma que posiciona a legenda e que o editor em Python lê). O render.mjs e a prévia leem essa tabela e a
  // publicam em window.ZONAS_FORMATO antes de carregar este arquivo. O formato é DADOS.formato; sem ele, uma
  // tela 1080x1920 conta como "reels-organico" e as outras telas não passam por esta checagem.
  function formatoDaTela() {
    const W = window.TELA?.w ?? 1080, H = window.TELA?.h ?? 1920;
    const padrao = W === 1080 && H === 1920 ? 'reels-organico'
      : W === 1080 && H === 1440 ? 'carrossel-3x4'
      : W === 1080 && H === 1350 ? 'carrossel-4x5' : null;
    const f = window.DADOS?.formato ?? padrao;
    const z = f && window.ZONAS_FORMATO?.[f];
    return z ? { formato: f, ...z } : null;
  }

  function zonasSeguras(w = window.TELA?.w ?? 1080, h = window.TELA?.h ?? 1920) {
    const z = formatoDaTela();
    if (!z) return [];
    const topo = h * z.topo, base = h * (1 - z.base);
    const esq = w * (z.esq ?? z.lados ?? 0.06), dir = w * (z.dir ?? z.lados ?? 0.06);
    const ehReels = z.formato.startsWith('reels');
    return [
      { id: 'topo', nome: ehReels ? 'do topo (cabeçalho do Instagram)' : 'da margem superior', x0: 0, y0: 0, x1: w, y1: topo },
      { id: 'base', nome: ehReels ? 'da base (perfil, legenda e botões)' : 'da margem inferior (rodapé e paginação)', x0: 0, y0: base, x1: w, y1: h },
      { id: 'esquerda', nome: 'da lateral esquerda', x0: 0, y0: topo, x1: esq, y1: base },
      { id: 'direita', nome: ehReels ? 'da lateral direita (botões do Reels)' : 'da lateral direita', x0: w - dir, y0: topo, x1: w, y1: base },
    ].filter((r) => r.x1 - r.x0 > 0 && r.y1 - r.y0 > 0);
  }

  window.formatoDaTela = formatoDaTela;
  window.zonasSeguras = zonasSeguras;

  const CONTRASTE_MIN = 4.5;
  const num = (x, casas = 1) => x.toFixed(casas).replace('.', ',');

  // ----------------------------------------------------------------------------------------------
  // Medição dos textos
  // ----------------------------------------------------------------------------------------------

  const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });

  // Elementos com texto próprio (nós de texto diretos), dentro de #tela, fora de SVG.
  function elementosDeTexto() {
    const raiz = document.getElementById('tela') ?? document.body;
    const vistos = new Set();
    const andar = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (n.nodeValue.trim() && n.parentElement && !n.parentElement.closest('svg, script, style, #__guias-zona-segura')
        ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT),
    });
    while (andar.nextNode()) vistos.add(andar.currentNode.parentElement);
    return [...vistos];
  }

  function opacidadeEfetiva(el) {
    let o = 1;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) o *= Number(getComputedStyle(e).opacity);
    return o;
  }

  function corRGBA(css) {
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = '#000';
    ctx.fillStyle = css;
    ctx.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  }

  // Tinta real das letras de cada linha (a caixa da linha do navegador vai do topo ao pé da fonte, não
  // das letras): mede no canvas a altura das letras deste texto e posiciona dentro de cada linha.
  function tintaDe(el, cs) {
    const texto = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.nodeValue).join('');
    let amostra = texto.trim();
    if (cs.textTransform === 'uppercase') amostra = amostra.toUpperCase();
    ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const m = ctx.measureText(amostra);
    const fA = m.fontBoundingBoxAscent, fD = m.fontBoundingBoxDescent;
    const linhas = [];
    const intervalo = document.createRange();
    for (const n of el.childNodes) {
      if (n.nodeType !== 3 || !n.nodeValue.trim()) continue;
      intervalo.selectNodeContents(n);
      for (const r of intervalo.getClientRects()) {
        if (r.width < 0.5 || r.height < 0.5) continue;
        const k = r.height / (fA + fD || r.height);
        linhas.push({
          l: r.left, r: r.right,
          t: r.top + (fA - m.actualBoundingBoxAscent) * k,
          b: r.top + (fA + m.actualBoundingBoxDescent) * k,
        });
      }
    }
    return { texto: texto.replace(/\s+/g, ' ').trim(), linhas };
  }

  const uniao = (ls) => ls.reduce((u, x) => ({ l: Math.min(u.l, x.l), t: Math.min(u.t, x.t), r: Math.max(u.r, x.r), b: Math.max(u.b, x.b) }),
    { l: Infinity, t: Infinity, r: -Infinity, b: -Infinity });

  function rotulo(el) {
    const comId = el.closest('[id]');
    if (comId && comId.id !== 'tela') return '#' + comId.id;
    const c = [...el.classList][0];
    return el.tagName.toLowerCase() + (c ? '.' + c : '');
  }

  function medirTudo() {
    const lista = [];
    for (const el of elementosDeTexto()) {
      if (!el.getClientRects().length) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility !== 'visible') continue;
      const opac = opacidadeEfetiva(el);
      if (opac < 0.1) continue;
      const { texto, linhas } = tintaDe(el, cs);
      if (!linhas.length) continue;
      lista.push({ el, cs, texto, linhas, caixa: uniao(linhas), opac, decorativo: !!el.closest('[data-decorativo]') });
    }
    return lista;
  }

  // ----------------------------------------------------------------------------------------------
  // Checagens
  // ----------------------------------------------------------------------------------------------

  const TELA_W = () => window.TELA?.w ?? 1080, TELA_H = () => window.TELA?.h ?? 1920;

  // Recortes acima do texto: o próprio elemento e os ancestrais com overflow escondido, mais a tela.
  function recortes(el) {
    const lista = [];
    const tela = document.getElementById('tela');
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e);
      const cx = cs.overflowX !== 'visible', cy = cs.overflowY !== 'visible';
      if (cx || cy) {
        const r = e.getBoundingClientRect();
        const bl = parseFloat(cs.borderLeftWidth), br = parseFloat(cs.borderRightWidth), bt = parseFloat(cs.borderTopWidth), bb = parseFloat(cs.borderBottomWidth);
        // a máscara do SplitText (mask: 'lines') é uma cópia da linha com overflow: clip e vertical-align: top
        const mascara = /mask/i.test(e.className?.baseVal ?? e.className ?? '') || (e.style.overflow === 'clip' && e.style.verticalAlign === 'top');
        const nome = mascara ? 'máscara do SplitText' : e === tela ? 'borda da tela' : `recorte de ${rotulo(e)} (overflow escondido)`;
        lista.push({ nome, cx, cy, l: r.left + bl, r: r.right - br, t: r.top + bt, b: r.bottom - bb });
      }
      if (e === tela) break;
    }
    lista.push({ nome: 'borda da tela', cx: true, cy: true, l: 0, t: 0, r: TELA_W(), b: TELA_H() });
    return lista;
  }

  // Caixa visível mais próxima (fundo ou borda pintados): o "balão" ou cartão do texto.
  function caixaVisivel(el) {
    const tela = document.getElementById('tela');
    for (let e = el; e && e !== tela && e.nodeType === 1; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.display === 'inline' || cs.display === 'contents') continue;
      const fundo = corRGBA(cs.backgroundColor)[3] > 0.05 || cs.backgroundImage !== 'none';
      const borda = parseFloat(cs.borderTopWidth) > 0 && corRGBA(cs.borderTopColor)[3] > 0.05;
      if (fundo || borda) return e;
    }
    return null;
  }

  const LADOS = { t: 'em cima', b: 'embaixo', l: 'à esquerda', r: 'à direita' };

  function excesso(linhas, c, cx = true, cy = true) {
    let pior = { px: 0, lado: null };
    let visivel = false;
    for (const x of linhas) {
      const fora = { t: cy ? c.t - x.t : 0, b: cy ? x.b - c.b : 0, l: cx ? c.l - x.l : 0, r: cx ? x.r - c.r : 0 };
      // linha inteira do lado de fora do recorte = escondida de propósito, não cortada
      const escondida = (cy && (x.b <= c.t || x.t >= c.b)) || (cx && (x.r <= c.l || x.l >= c.r));
      if (escondida) continue;
      visivel = true;
      for (const lado in fora) if (fora[lado] > pior.px) pior = { px: fora[lado], lado };
    }
    return visivel ? pior : { px: 0, lado: null };
  }

  function checarCorte(m) {
    const avisos = [];
    for (const c of recortes(m.el)) {
      const { px, lado } = excesso(m.linhas, c, c.cx, c.cy);
      if (px > 1) {
        avisos.push({ tipo: 'corte', chave: `corte|${rotulo(m.el)}|${c.nome}|${lado}`, px,
          onde: `cortado ${num(px)} px ${LADOS[lado]} pela ${c.nome} (${rotulo(m.el)})` });
        return avisos;   // um recorte basta para o mesmo texto
      }
    }
    const caixa = caixaVisivel(m.el);
    if (caixa) {
      const r = caixa.getBoundingClientRect();
      const { px, lado } = excesso(m.linhas, { l: r.left, t: r.top, r: r.right, b: r.bottom });
      if (px > 2) {
        avisos.push({ tipo: 'corte', chave: `escapa|${rotulo(caixa)}|${lado}`, px,
          onde: `escapa ${num(px)} px ${LADOS[lado]} da caixa ${rotulo(caixa)}` });
      }
    }
    return avisos;
  }

  function checarAreaSegura(m) {
    const c = m.caixa;
    const avisos = [];
    for (const z of zonasSeguras()) {
      const dx = Math.min(c.r, z.x1) - Math.max(c.l, z.x0), dy = Math.min(c.b, z.y1) - Math.max(c.t, z.y0);
      if (dx > 4 && dy > 4) {
        const px = z.id === 'topo' ? z.y1 - c.t : z.id === 'base' ? c.b - z.y0 : z.id === 'esquerda' ? z.x1 - c.l : c.r - z.x0;
        avisos.push({ tipo: 'area', chave: `area|${z.id}`, px,
          onde: `até ${num(px, 0)} px dentro da zona ${z.nome}` });
      }
    }
    return avisos;
  }

  const lum = ([r, g, b]) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const contraste = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

  function corContornoOuSombra(cs) {
    const strokeW = parseFloat(cs.webkitTextStrokeWidth || '0');
    if (strokeW >= 1 && cs.webkitTextStrokeColor) {
      const c = corRGBA(cs.webkitTextStrokeColor);
      if (c[3] >= 0.5) return c;
    }
    const ts = cs.textShadow;
    if (ts && ts !== 'none') {
      const m = ts.match(/rgba?\([^)]+\)/);
      if (m) {
        const c = corRGBA(m[0]);
        if (c[3] >= 0.45) return c;
      }
    }
    return null;
  }

  function checarContraste(m, fundo) {
    const [r, g, b, a] = corRGBA(m.cs.color);
    const alfa = a * m.opac;
    if (alfa < 0.05) return [];   // texto com gradiente (background-clip: text) ou invisível
    const contorno = corContornoOuSombra(m.cs);
    if (contorno) {
      const txDireto = [r, g, b];
      if (contraste(txDireto, contorno) >= CONTRASTE_MIN) return [];
    }
    const c = m.caixa;
    const x0 = Math.max(0, Math.floor(c.l)), y0 = Math.max(0, Math.floor(c.t));
    const x1 = Math.min(fundo.width, Math.ceil(c.r)), y1 = Math.min(fundo.height, Math.ceil(c.b));
    if (x1 - x0 < 2 || y1 - y0 < 2) return [];
    const valores = [];
    const passoX = Math.max(1, (x1 - x0) / 40), passoY = Math.max(1, (y1 - y0) / 12);
    for (let y = y0; y < y1; y += passoY) {
      for (let x = x0; x < x1; x += passoX) {
        const i = (Math.floor(y) * fundo.width + Math.floor(x)) * 4;
        const bg = [fundo.data[i], fundo.data[i + 1], fundo.data[i + 2]];
        const tx = [r * alfa + bg[0] * (1 - alfa), g * alfa + bg[1] * (1 - alfa), b * alfa + bg[2] * (1 - alfa)];
        valores.push(contraste(tx, bg));
      }
    }
    valores.sort((p, q) => p - q);
    // 20º percentil: pega trechos de fundo difícil sem distorcer por um pixel isolado.
    const tipico = valores[Math.floor(valores.length * 0.2)];
    if (tipico >= CONTRASTE_MIN) return [];
    return [{ tipo: 'contraste', chave: `contraste|${rotulo(m.el)}|${m.cs.color}`, px: CONTRASTE_MIN - tipico,
      onde: `${num(tipico, 2)}:1 (p20), abaixo de 4,5:1 (${rotulo(m.el)}, cor ${m.cs.color})` }];
  }

  // ----------------------------------------------------------------------------------------------
  // Roteiro usado pelo render.mjs em cada instante t (a cena já está pintada em t):
  //   1. medir(t, dt): mede tudo em t e em t + dt (para separar texto parado de texto em movimento)
  //   2. esconderTexto(true) -> print -> esconderTexto(false)
  //   3. avaliar(png em base64): devolve os avisos de t
  // ----------------------------------------------------------------------------------------------

  let medidas = [];

  function medir(t, dt) {
    const agora = medirTudo();
    const dur = window.DADOS?.duracao ?? t + 1;
    const t2 = t + dt <= dur ? t + dt : t - dt;
    window.seek(t2);
    const depois = new Map(medirTudo().map((m) => [m.el, m]));
    window.seek(t);
    medidas = agora.filter((m) => {
      const d = depois.get(m.el);
      if (!d) return false;
      const a = m.caixa, b = d.caixa;
      return Math.max(Math.abs(a.l - b.l), Math.abs(a.t - b.t), Math.abs(a.r - b.r), Math.abs(a.b - b.b)) < 0.75
        && Math.abs(m.opac - d.opac) < 0.03 && d.texto === m.texto;
    });
    // as medidas de t (agora) continuam válidas: seek(t) repinta o mesmo estado
    return medidas.filter((m) => !m.decorativo).length;
  }

  function esconderTexto(sim) {
    let s = document.getElementById('__qa-sem-texto');
    if (sim && !s) {
      s = document.createElement('style');
      s.id = '__qa-sem-texto';
      s.textContent = '#tela, #tela * { color: transparent !important; text-shadow: none !important; -webkit-text-stroke-color: transparent !important; text-decoration-color: transparent !important; }';
      document.head.appendChild(s);
    } else if (!sim && s) s.remove();
  }

  async function avaliar(pngBase64) {
    let fundo = null;
    if (pngBase64) {
      const img = new Image();
      img.src = 'data:image/png;base64,' + pngBase64;
      await img.decode();
      const cv = document.createElement('canvas');
      cv.width = img.naturalWidth; cv.height = img.naturalHeight;
      const c2 = cv.getContext('2d', { willReadFrequently: true });
      c2.drawImage(img, 0, 0);
      fundo = c2.getImageData(0, 0, cv.width, cv.height);
    }
    const avisos = [];
    for (const m of medidas) {
      if (m.decorativo) continue;
      const texto = m.texto.length > 38 ? m.texto.slice(0, 36) + '…' : m.texto;
      const achados = [...checarCorte(m), ...checarAreaSegura(m), ...(fundo ? checarContraste(m, fundo) : [])];
      for (const a of achados) avisos.push({ ...a, texto });
    }
    return avisos;
  }

  window.qaVisual = { medir, esconderTexto, avaliar, formato: formatoDaTela };
})();
