// Personagem "palito": cabeça, tronco e cintura com volume; braços e pernas em traço;
// mãos e pés de ponto. Desenho próprio. Espaço 600 x 1000 (pés em y = 975), como o cartão de camada.js.
// Sem orelhas. Sempre expressivo: postura, sobrancelha, boca e mãos contam a cena.
//
//   desenharPalito(g, { pessoa, expr, pose, t, piscar, olhar, inclinar })
//   expr: neutro | feliz | rindo | mastigando | mordendo | culpa | desconfiado | surpreso | satisfeito | desejo
//   pose: parado | cintura | comendo | acenando | apontando | barriga | sentado (só palito, sem coxa e sem pé). Em cena 3D, use sentarPalito
//         pensando (mão no queixo) | alcancando (braço esticado para a direita da tela) | celular (olha a tela na mão) | provando (leva à boca)
//   objeto: 'celular' | 'maca' | 'caneca' na mão direita; mordidas: quantas a maçã já levou
//   boca: 'm' | 'e' | 'a' | 'o', vinda de bocaNaFala(palavras, t). Sem boca, vale a da expressão
//   linha: multiplica a grossura do traço (padrão 1; 1.35 quando o boneco aparece de longe)
//   t: tempo em s (respiração, mastigar, aceno, mordidas); inclinar: graus do corpo (+ = para a direita da tela)
//   troca: s desde a última troca de expressão/pose (vem de estadoNoTempo). Nos primeiros quadros: piscada,
//          cabeça dá um pequeno impulso e os braços deslizam da pose anterior (poseAntes) em vez de pular.
//
//   estadoNoTempo(linha, t): linha = [{t, expr, pose, olhar, ...}] em ordem. Devolve o estado vigente mais
//   troca e poseAntes, prontos para desenharPalito. Use sempre isso para trocar expressão numa cena.

const _marca = () => getComputedStyle(document.documentElement).getPropertyValue('--destaque').trim() || '#2f8f6a';   // cor da marca, do estilo da cena
export const TINTA = '#0d1114';
let LINHA = 1;                                              // grossura do traço no desenho em andamento
const BOCA = '#4a1a24', LINGUA = '#d8676f', DENTE = '#fbf7f2';
export const PELES = ['#f6d3b3', '#e8b48f', '#c98d63', '#8d5a3b'];

// Elenco padrão (cresce com o tempo: cada personagem novo entra aqui com nome e acessórios)
export const ELENCO = {
  // Elenco neutro do motor. Personagem próprio da marca entra aqui, com nome e acessórios.
  // roupa: 'camiseta' (padrão) | 'blazer' (camisa e lapela; com camiseta clara vira jaleco) | 'kimono'
  profissional: { pele: PELES[2], cabelo: '#2a1c18', penteado: 'coque', roupa: 'blazer', camiseta: '#f4f2ee', bermuda: '#3b3f52', tenis: '#25292E' },
  paciente: { pele: PELES[1], cabelo: '#3a2a22', penteado: 'curto', camiseta: '#6f8fa8', bermuda: '#33465c', tenis: '#f2f4f6' },
  amiga: { pele: PELES[0], cabelo: '#7a4a2a', penteado: 'longo', camiseta: '#b55a7a', bermuda: '#2e3a48', tenis: '#f2f4f6', oculos: true },
  amigo: { pele: PELES[3], cabelo: '#1e1412', penteado: 'careca', barba: '#1e1412', camiseta: '#d08a3c', bermuda: '#2e3a48', tenis: '#25292E' },
  atleta: { pele: PELES[1], cabelo: '#2a1c18', penteado: 'curto', forte: true, camiseta: '#2a2d31', bermuda: '#33465c', tenis: '#f2f4f6', bone: '#3b4a5c' },
  churrasqueiro: { pele: PELES[2], cabelo: '#2a1c18', penteado: 'careca', barba: '#2a1c18', camiseta: '#8a9a5b', bermuda: '#2e3a48', tenis: '#25292E', avental: '#7a3b32' },
};

const esc = (hex, k) => {
  const n = parseInt(hex.slice(1), 16), c = (v) => Math.max(0, Math.min(255, Math.round(v * k))).toString(16).padStart(2, '0');
  return `#${c(n >> 16 & 255)}${c(n >> 8 & 255)}${c(n & 255)}`;
};
const lerp = (a, b, k) => a + (b - a) * k;
const suave = (x) => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

// preenche o caminho atual, sombra em degrau no lado oposto à luz (luz vem da esquerda) e contorno
function pintar(g, cor, box, { sombra = 0.84, contorno = 8, lado = 0.64, brilho = false } = {}) {
  g.fillStyle = cor; g.fill();
  g.save(); g.clip();
  if (sombra < 1) {
    const gr = g.createLinearGradient(box[0], 0, box[0] + box[2], 0), s = esc(cor, sombra);
    gr.addColorStop(0, 'rgba(0,0,0,0)'); gr.addColorStop(lado, 'rgba(0,0,0,0)'); gr.addColorStop(lado, s); gr.addColorStop(1, s);
    g.fillStyle = gr; g.fillRect(box[0] - 6, box[1] - 6, box[2] + 12, box[3] + 12);
  }
  if (brilho) { g.fillStyle = 'rgba(255,255,255,0.18)'; g.beginPath(); g.ellipse(box[0] + box[2] * 0.28, box[1] + box[3] * 0.22, box[2] * 0.12, box[3] * 0.07, -0.5, 0, Math.PI * 2); g.fill(); }
  g.restore();
  if (contorno) { g.lineWidth = contorno * LINHA; g.strokeStyle = TINTA; g.lineJoin = 'round'; g.stroke(); }
}
function traco(g, pts, w = 9, cor = TINTA) {
  g.lineCap = 'round'; g.lineJoin = 'round'; g.strokeStyle = cor; g.lineWidth = w * LINHA; g.beginPath(); g.moveTo(...pts[0]);
  if (pts.length === 2) g.lineTo(...pts[1]);
  else if (pts.length === 3) g.quadraticCurveTo(...pts[1], ...pts[2]);
  else g.bezierCurveTo(...pts[1], ...pts[2], ...pts[3]);
  g.stroke();
}
const ponto = (g, x, y, r, cor = TINTA) => { g.fillStyle = cor; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); };

// ---------------- rosto ----------------
const SOBR = { // [inclinação interna (+ = franze), altura extra] por expressão
  neutro: [0, 0], feliz: [-0.15, -6], rindo: [-0.2, -10], mastigando: [-0.08, -2], mordendo: [0.1, -4], culpa: [-0.45, 2],
  desconfiado: [0.35, 4], surpreso: [-0.1, -22], satisfeito: [-0.25, -4], desejo: [-0.35, -14],
};
export function rosto(g, P, hx, hy, r, expr, piscar, olhar, t, boca) {
  const u = r / 100, ox = olhar * 6 * u;
  const ey = hy + 6 * u, dx = 33 * u;
  const [inc, alt] = SOBR[expr] ?? [0, 0];
  // olhos
  for (const s of [-1, 1]) {
    const x = hx + s * dx + ox;
    const fechado = piscar || expr === 'rindo' || expr === 'satisfeito' || (expr === 'mastigando' && (t % 1.4) < 0.5);
    if (fechado) {
      g.lineCap = 'round'; g.strokeStyle = TINTA; g.lineWidth = 6 * u; g.beginPath();
      if (expr === 'rindo' || expr === 'satisfeito') g.arc(x, ey + 6 * u, 10 * u, Math.PI * 1.15, Math.PI * 1.85); // arco feliz
      else { g.moveTo(x - 9 * u, ey + 2 * u); g.quadraticCurveTo(x, ey + 6 * u, x + 9 * u, ey + 2 * u); }
      g.stroke(); continue;
    }
    if (expr === 'surpreso') { g.fillStyle = DENTE; g.beginPath(); g.ellipse(x, ey, 14 * u, 17 * u, 0, 0, Math.PI * 2); g.fill(); g.lineWidth = 4 * u; g.strokeStyle = TINTA; g.stroke(); ponto(g, x + ox * 0.5, ey + 2 * u, 6 * u); continue; }
    if (expr === 'desejo') { // olho grande e brilhando
      g.fillStyle = TINTA; g.beginPath(); g.ellipse(x, ey, 12 * u, 15 * u, 0, 0, Math.PI * 2); g.fill();
      ponto(g, x - 4 * u, ey - 6 * u, 4.6 * u, '#ffffff'); ponto(g, x + 4.5 * u, ey + 5 * u, 2.4 * u, '#ffffff'); continue;
    }
    g.fillStyle = TINTA; g.beginPath(); g.ellipse(x, ey, 7.5 * u, 10 * u, 0, 0, Math.PI * 2); g.fill();
    if (P.olhoClaro) { g.fillStyle = P.olhoClaro; g.beginPath(); g.ellipse(x, ey + 1.5 * u, 4.5 * u, 6 * u, 0, 0, Math.PI * 2); g.fill(); ponto(g, x, ey + 1.5 * u, 2.5 * u); }
    ponto(g, x - 2.5 * u, ey - 3.5 * u, 2.2 * u, 'rgba(255,255,255,0.85)');                   // brilho do olho
    // pálpebra: corta o topo do olho (desconfiado, culpa, mordendo)
    const lid = { desconfiado: 0.55, culpa: 0.35, mordendo: 0.4, feliz: 0.15 }[expr] ?? 0;
    if (lid) { g.fillStyle = P.pele; g.beginPath(); g.rect(x - 12 * u, ey - 14 * u, 24 * u, (24 * lid) * u); g.fill(); traco(g, [[x - 11 * u, ey - 14 * u + 24 * lid * u + s * inc * 4 * u], [x + 11 * u, ey - 14 * u + 24 * lid * u - s * inc * 4 * u]], 4 * u); }
    if (expr === 'feliz') { g.fillStyle = P.pele; g.beginPath(); g.ellipse(x, ey + 13 * u, 12 * u, 6 * u, 0, 0, Math.PI * 2); g.fill(); } // bochecha empurra o olho
  }
  // sobrancelhas
  for (const s of [-1, 1]) {
    const x = hx + s * dx + ox * 0.6, by = ey - 27 * u + alt * u;
    traco(g, [[x - s * 14 * u, by + inc * 14 * u], [x, by - 2 * u], [x + s * 13 * u, by - inc * 10 * u]], 6.5 * u, esc(P.cabelo, 0.75));
  }
  // bochechas coradas
  if (['feliz', 'rindo', 'satisfeito', 'culpa', 'desejo'].includes(expr)) {
    g.fillStyle = expr === 'culpa' ? 'rgba(220,90,90,0.30)' : 'rgba(230,110,100,0.24)';
    for (const s of [-1, 1]) { g.beginPath(); g.ellipse(hx + s * 52 * u, hy + 34 * u, 14 * u, 8 * u, 0, 0, Math.PI * 2); g.fill(); }
  }
  // gota de suor (culpa)
  if (expr === 'culpa') { g.fillStyle = '#9fd4ff'; g.beginPath(); const sx = hx + 70 * u, sy = hy - 40 * u + (t % 1.2) * 10 * u; g.moveTo(sx, sy - 10 * u); g.quadraticCurveTo(sx + 8 * u, sy + 4 * u, sx, sy + 8 * u); g.quadraticCurveTo(sx - 8 * u, sy + 4 * u, sx, sy - 10 * u); g.fill(); g.lineWidth = 2.5 * u; g.strokeStyle = TINTA; g.stroke(); }
  // boca
  const mx = hx + ox * 0.4, my = hy + 46 * u;
  g.lineCap = 'round'; g.strokeStyle = TINTA; g.lineWidth = 5.5 * u;
  const aberta = (w, h, dentes, lingua) => {
    const L = new Path2D(); L.moveTo(mx - w, my - 2 * u); L.quadraticCurveTo(mx, my - 6 * u, mx + w, my - 2 * u); L.quadraticCurveTo(mx + w * 0.7, my + h, mx, my + h); L.quadraticCurveTo(mx - w * 0.7, my + h, mx - w, my - 2 * u); L.closePath();
    g.fillStyle = BOCA; g.fill(L);
    g.save(); g.clip(L);
    if (dentes) { g.fillStyle = DENTE; g.fillRect(mx - w, my - 8 * u, w * 2, 7 * u); }
    if (lingua) { g.fillStyle = LINGUA; g.beginPath(); g.ellipse(mx + 2 * u, my + h, w * 0.55, h * 0.45, 0, 0, Math.PI * 2); g.fill(); }
    g.restore(); g.stroke(L);
  };
  if (boca) { // fala: quatro formas bastam nesse tamanho de rosto
    if (boca === 'm') traco(g, [[mx - 11 * u, my + 2 * u], [mx, my + 3.5 * u], [mx + 11 * u, my + 2 * u]], 5.5 * u);
    else if (boca === 'o') { g.fillStyle = BOCA; g.beginPath(); g.ellipse(mx, my + 5 * u, 8 * u, 10 * u, 0, 0, Math.PI * 2); g.fill(); g.stroke(); }
    else if (boca === 'e') aberta(17 * u, 9 * u, true, false);
    else aberta(17 * u, 20 * u, true, true);
    return;
  }
  switch (expr) {
    case 'desejo': aberta(13 * u, 11 * u, false, true); break;
    case 'neutro': if (P.sorrisoCanto) { traco(g, [[mx - 14 * u, my + 1 * u], [mx + 4 * u, my + 4 * u], [mx + 17 * u, my - 5 * u]], 5.5 * u); break; }
      traco(g, [[mx - 11 * u, my], [mx, my + 1.5 * u], [mx + 11 * u, my - 1 * u]], 5.5 * u); break;
    case 'feliz': aberta(19 * u, 16 * u, true, false); break;
    case 'rindo': aberta(24 * u, 26 * u + 3 * u * Math.sin(t * 22), true, true); break;
    case 'surpreso': g.fillStyle = BOCA; g.beginPath(); g.ellipse(mx, my + 6 * u, 9 * u, 12 * u, 0, 0, Math.PI * 2); g.fill(); g.stroke(); break;
    case 'culpa': traco(g, [[mx - 16 * u, my + 3 * u], [mx - 6 * u, my - 3 * u], [mx + 3 * u, my + 3 * u], [mx + 15 * u, my - 1 * u]], 5 * u); break;
    case 'desconfiado': traco(g, [[mx - 13 * u, my + 1 * u], [mx + 4 * u, my + 1 * u], [mx + 14 * u, my - 5 * u]], 5.5 * u); break;
    case 'satisfeito': traco(g, [[mx - 16 * u, my - 3 * u], [mx, my + 10 * u], [mx + 16 * u, my - 3 * u]], 5.5 * u); break;
    case 'mordendo': aberta(17 * u, 20 * u, true, false); break;
    case 'mastigando': { // boca fechada torta + bochecha cheia que sobe e desce
      const k = 0.5 + 0.5 * Math.sin(t * 11);
      g.fillStyle = esc(P.pele, 0.97); g.beginPath(); g.ellipse(hx + 34 * u, hy + 36 * u - 3 * k * u, (15 + 4 * k) * u, (12 + 3 * k) * u, 0, 0, Math.PI * 2); g.fill();
      g.lineWidth = 4.5 * u; g.strokeStyle = esc(P.pele, 0.7); g.beginPath(); g.arc(hx + 34 * u, hy + 36 * u - 3 * k * u, (15 + 4 * k) * u, Math.PI * 0.1, Math.PI * 0.7); g.stroke();
      traco(g, [[mx - 12 * u, my + 1 * u], [mx + 2 * u, my + (3 + 3 * k) * u], [mx + 15 * u, my - 2 * u]], 5.5 * u);
      break;
    }
  }
}

// cabelo longo: cai atrás do corpo até os ombros, com as pontas viradas para dentro. Desenhado ANTES do tronco
// (se vier depois, contorna o queixo por cima da camiseta e parece barba).
function cabeloLongo(g, P, hx, hy, r) {
  const u = r / 100;
  g.beginPath(); g.moveTo(hx, hy - 90 * u);
  g.bezierCurveTo(hx + 100 * u, hy - 95 * u, hx + 112 * u, hy - 30 * u, hx + 114 * u, hy + 30 * u);
  g.bezierCurveTo(hx + 116 * u, hy + 90 * u, hx + 136 * u, hy + 140 * u, hx + 104 * u, hy + 172 * u);
  g.quadraticCurveTo(hx + 78 * u, hy + 186 * u, hx + 52 * u, hy + 170 * u); g.lineTo(hx - 52 * u, hy + 170 * u);
  g.quadraticCurveTo(hx - 78 * u, hy + 186 * u, hx - 104 * u, hy + 172 * u);
  g.bezierCurveTo(hx - 136 * u, hy + 140 * u, hx - 116 * u, hy + 90 * u, hx - 114 * u, hy + 30 * u);
  g.bezierCurveTo(hx - 112 * u, hy - 30 * u, hx - 100 * u, hy - 95 * u, hx, hy - 90 * u); g.closePath();
  pintar(g, P.cabelo, [hx - 125 * u, hy - 90 * u, 250 * u, 270 * u], { lado: 0.6 });
  for (const s of [-1, 1]) traco(g, [[hx + s * 102 * u, hy + 70 * u], [hx + s * 106 * u, hy + 112 * u], [hx + s * 96 * u, hy + 150 * u]], 4 * u, esc(P.cabelo, 0.62));
}

function cabelo(g, P, hx, hy, r, frente) {
  const u = r / 100;
  if (!frente) {
    if (P.penteado === 'coque') { g.beginPath(); g.arc(hx + 18 * u, hy - 108 * u, 40 * u, 0, Math.PI * 2); pintar(g, P.cabelo, [hx - 22 * u, hy - 148 * u, 80 * u, 80 * u], { brilho: true }); }
    return;
  }
  if (P.penteado === 'careca') { g.fillStyle = 'rgba(255,255,255,0.22)'; g.beginPath(); g.ellipse(hx - 38 * u, hy - 62 * u, 18 * u, 9 * u, -0.6, 0, Math.PI * 2); g.fill(); return; }
  g.beginPath(); // franja/topo: calota com mechas
  g.moveTo(hx - 101 * u, hy - 8 * u);
  const topo = P.penteado === 'longo' ? 132 : 120;               // no longo a calota cobre o alto da cabeça inteiro
  g.bezierCurveTo(hx - 110 * u, hy - topo * u, hx + 110 * u, hy - topo * u, hx + 101 * u, hy - 8 * u);
  g.quadraticCurveTo(hx + 80 * u, hy - 46 * u, hx + 50 * u, hy - 52 * u);
  g.quadraticCurveTo(hx + 30 * u, hy - 30 * u, hx + 8 * u, hy - 50 * u);
  g.quadraticCurveTo(hx - 30 * u, hy - 30 * u, hx - 55 * u, hy - 48 * u);
  g.quadraticCurveTo(hx - 85 * u, hy - 40 * u, hx - 101 * u, hy - 8 * u); g.closePath();
  pintar(g, P.cabelo, [hx - 105 * u, hy - 110 * u, 210 * u, 110 * u], { brilho: true });
}

function bone(g, P, hx, hy, r) {
  const u = r / 100;
  g.beginPath(); g.moveTo(hx - 104 * u, hy - 22 * u); g.bezierCurveTo(hx - 104 * u, hy - 135 * u, hx + 104 * u, hy - 135 * u, hx + 104 * u, hy - 22 * u); g.closePath();
  pintar(g, P.bone, [hx - 104 * u, hy - 120 * u, 208 * u, 100 * u], { brilho: true });
  g.beginPath(); g.moveTo(hx - 20 * u, hy - 30 * u); g.bezierCurveTo(hx + 60 * u, hy - 42 * u, hx + 150 * u, hy - 34 * u, hx + 158 * u, hy - 18 * u); g.quadraticCurveTo(hx + 90 * u, hy - 10 * u, hx - 20 * u, hy - 22 * u); g.closePath();
  pintar(g, esc(P.bone, 0.85), [hx - 20 * u, hy - 40 * u, 180 * u, 30 * u], { sombra: 1 });
  ponto(g, hx, hy - 112 * u, 7 * u, esc(P.bone, 0.7));
  g.fillStyle = _marca(); g.beginPath(); g.ellipse(hx - 18 * u, hy - 68 * u, 16 * u, 10 * u, 0, 0, Math.PI * 2); g.fill(); // detalhe na cor da marca
}
function oculos(g, hx, hy, r, olhar) {
  const u = r / 100, ey = hy + 6 * u, ox = olhar * 4 * u;
  g.lineWidth = 5 * u; g.strokeStyle = TINTA;
  for (const s of [-1, 1]) { g.beginPath(); g.ellipse(hx + s * 33 * u + ox, ey, 22 * u, 19 * u, 0, 0, Math.PI * 2); g.fillStyle = 'rgba(200,230,255,0.18)'; g.fill(); g.stroke(); traco(g, [[hx + s * 40 * u + ox, ey - 10 * u], [hx + s * 46 * u + ox, ey - 4 * u]], 3 * u, 'rgba(255,255,255,0.8)'); }
  traco(g, [[hx - 11 * u + ox, ey - 2 * u], [hx + ox, ey - 6 * u], [hx + 11 * u + ox, ey - 2 * u]], 5 * u);
}

// objeto preso à mão direita, que fica em (x, y)
function objetoNaMao(g, tipo, x, y, mordidas) {
  g.save(); g.translate(x, y);
  if (tipo === 'celular') { // de costas para quem assiste, inclinado para o rosto
    g.rotate(-0.22); g.beginPath(); g.roundRect(-27, -84, 54, 104, 11); pintar(g, '#39424d', [-27, -84, 54, 104], { contorno: 6 });
    g.beginPath(); g.roundRect(-20, -77, 20, 25, 6); g.fillStyle = '#1b2026'; g.fill(); ponto(g, -13, -69, 4, '#7f8b98'); ponto(g, -8, -60, 4, '#7f8b98');
  } else if (tipo === 'maca') {
    g.translate(0, -27); g.beginPath(); g.moveTo(0, -24); g.bezierCurveTo(16, -36, 40, -24, 35, 4); g.bezierCurveTo(31, 30, 13, 36, 0, 29); g.bezierCurveTo(-13, 36, -31, 30, -35, 4); g.bezierCurveTo(-40, -24, -16, -36, 0, -24); g.closePath();
    pintar(g, '#d9473c', [-38, -34, 76, 70], { contorno: 6, brilho: true });
    traco(g, [[0, -24], [2, -34], [8, -42]], 5, '#5a3b22'); g.beginPath(); g.ellipse(17, -42, 11, 5, -0.4, 0, Math.PI * 2); pintar(g, '#4f9a57', [6, -48, 22, 12], { contorno: 4, sombra: 1 });
    if (mordidas) { g.beginPath(); g.ellipse(-29, -8, 15, 19, 0.25, 0, Math.PI * 2); g.fillStyle = '#fbeecb'; g.fill(); g.lineWidth = 4 * LINHA; g.strokeStyle = TINTA; g.stroke(); }
  } else if (tipo === 'caneca') {
    g.beginPath(); g.ellipse(30, -14, 14, 17, 0, 0, Math.PI * 2); g.lineWidth = 8 * LINHA; g.strokeStyle = TINTA; g.stroke();
    g.beginPath(); g.roundRect(-26, -42, 52, 58, 8); pintar(g, _marca(), [-26, -42, 52, 58], { contorno: 6 });
  }
  g.restore();
}

// espetinho: mão em (x, y), apontando na direção ang (rad). n pedaços de carne restantes; mordida mostra marca.
function espeto(g, x, y, ang, n, t) {
  const c = Math.cos(ang), s = Math.sin(ang), at = (d, o = 0) => [x + c * d - s * o, y + s * d + c * o];
  traco(g, [at(-40), at(n ? 52 + (n - 1) * 40 + 26 : 60)], 6, '#7a5a38'); traco(g, [at(-40), at(n ? 52 + (n - 1) * 40 + 26 : 60)], 2.5, '#b08a5a');
  const cores = ['#7a3b22', '#c86a3c', '#6e3420', '#9a4f2c'];
  for (let i = 0; i < 4; i++) {
    const d = 52 + i * 40;
    if (i >= n) continue;                                          // já comido (os da ponta saem primeiro)
    const [px, py] = at(d);
    g.save(); g.translate(px, py); g.rotate(ang); g.scale(1.2, 1.2);
    g.beginPath();
    if (i === n - 1 && n < 4) { g.moveTo(-18, -16); g.lineTo(10, -17); g.arc(14, -6, 7, -Math.PI / 2, Math.PI / 2, true); g.arc(14, 8, 6, -Math.PI / 2, Math.PI / 2, true); g.lineTo(-18, 16); g.closePath(); } // marca da mordida
    else { g.moveTo(-18, -16); g.lineTo(18, -15); g.quadraticCurveTo(24, 0, 18, 16); g.lineTo(-18, 16); g.quadraticCurveTo(-24, 0, -18, -16); }
    pintar(g, cores[i], [-22, -17, 44, 34], { contorno: 6, sombra: 0.8, lado: 0.5 });
    traco(g, [[-10, -10], [-4, -6]], 3, 'rgba(255,240,220,0.55)');  // brilho de gordura
    traco(g, [[-14, 6], [-6, 10]], 2.5, 'rgba(40,15,10,0.5)');       // marca de grelha
    traco(g, [[2, 6], [10, 10]], 2.5, 'rgba(40,15,10,0.5)');
    g.restore();
  }
  // fumacinha quente subindo do pedaço da ponta
  if (n > 0) {
    const [px, py] = at(52 + (n - 1) * 40);
    for (let k = 0; k < 2; k++) {
      const f = (t * 0.8 + k * 0.5) % 1, sx = px - 6 + k * 14, sy = py - 26 - f * 60;
      g.globalAlpha = 0.55 * (1 - f); traco(g, [[sx, sy + 20], [sx + 8 * Math.sin(f * 7), sy + 10], [sx, sy]], 3.5, '#ffffff'); g.globalAlpha = 1;
    }
  }
}

// Boca da fala a partir dos tempos das palavras [{ p, i, f }] (as de DADOS.palavras): cada vogal abre a boca, entre elas fecha.
// Devolve null fora da fala, e aí vale a boca da expressão.
const FORMA = { a: 'a', e: 'e', i: 'e', o: 'o', u: 'o' };
export function bocaNaFala(palavras, t) {
  const p = palavras.find((q) => t >= q.i && t < q.f);
  if (!p) return palavras.some((q) => t >= q.f && t - q.f < 0.12) ? 'm' : null;
  const silabas = p.p.normalize('NFD').replace(/[^a-z]/gi, '').toLowerCase().match(/[aeiou]+/g) ?? ['a'];
  const x = (t - p.i) / (p.f - p.i) * silabas.length, i = Math.min(silabas.length - 1, Math.floor(x));
  return x - i < 0.28 ? 'm' : FORMA[silabas[i][0]];
}

// Braço de palito em 3D, para planos sem o corpo: mão entrando no quadro, celular visto pelos olhos do personagem.
// mover(de, para, curva): pontos [x, y, z]; a mão fica em para.
export function bracoPalito({ THREE, cena }, { raio = 0.0075, pai = cena } = {}) {
  const tinta = new THREE.MeshBasicMaterial({ color: TINTA }), g = new THREE.Group(), braco = new THREE.Mesh(new THREE.BufferGeometry(), tinta), mao = new THREE.Mesh(new THREE.SphereGeometry(raio * 2.1, 24, 16), tinta);
  for (const m of [braco, mao]) { m.castShadow = true; g.add(m); } pai.add(g);
  g.userData.mover = (de, para, curva = [0, 0, 0]) => {
    const A = new THREE.Vector3(...de), B = new THREE.Vector3(...para), m = A.clone().lerp(B, 0.5).add(new THREE.Vector3(...curva));
    braco.geometry.dispose(); braco.geometry = new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(A, m, B), 24, raio, 12); mao.position.copy(B);
  };
  return g;
}

export function estadoNoTempo(linha, t) {
  let i = 0; while (i < linha.length - 1 && t >= linha[i + 1].t) i++;
  const e = linha[i], antes = linha[i - 1];
  return { ...e, troca: antes ? t - e.t : 99, poseAntes: antes?.pose ?? e.pose, tPose: t - e.t };
}

// Senta o personagem num assento 3D (sofá, cadeira, banco do carro). O tronco é o cartão, com a barra da bermuda
// na altura do assento; as pernas são o mesmo palito do desenho, com o comprimento da perna em pé: metade deitada
// até a borda, metade dobrada para baixo. Nunca acrescentar coxa, pé ou tênis.
//   sentarPalito(ctx, { x, topo, borda, dir, altura, desenhar })
//   topo: altura do assento (m); borda: z da borda da frente; dir: 1 se ele olha para +z, -1 para -z
//   desenhar(g, t, extra): repasse extra ao desenharPalito, ex.: desenharPalito(g, { pessoa, expr, t, ...extra })
const MEIA_PERNA = 172;   // px do desenho: metade da perna em pé (da cintura, 622, à sola, 965)
export function sentarPalito({ THREE, cena, mundo, cartao }, { x = 0, topo, borda, dir = 1, altura = 1.6, chave, desenhar }) {
  const e = altura / 1000, meia = MEIA_PERNA * e, zTronco = borda + dir * (0.02 - meia), y = topo + 0.025;
  const extra = { pose: 'sentado', pernas: false };
  const P = cartao({ altura, ...(chave ? { chave } : {}), desenhar: (g, t) => desenhar(g, t, extra) });
  P.position.set(x, topo + 0.02 - (975 - 630) * e, zTronco); cena.add(P);
  const tinta = mundo(TINTA), geo = new THREE.CylinderGeometry(4.5 * e, 4.5 * e, meia, 8);
  for (const s of [-1, 1]) {
    const deitada = new THREE.Mesh(geo, tinta); deitada.rotation.x = Math.PI / 2; deitada.position.set(x + s * 34 * e, y, zTronco + dir * meia / 2);
    const dobrada = new THREE.Mesh(geo, tinta); dobrada.position.set(x + s * 37 * e, y - meia / 2, zTronco + dir * meia);
    for (const m of [deitada, dobrada]) { m.castShadow = true; cena.add(m); }
  }
  return P;
}

// gola, kimono, blazer e avental; também usados no boneco com volume (palito-volume.js)
export function roupaFrente(g, P, { cx, ombro, quadril, cintura, w, wo, wq }) {
  traco(g, [[cx - 26, ombro + 2], [cx, ombro + 26], [cx + 26, ombro + 2]], 5, esc(P.camiseta, 0.55));   // gola
  traco(g, [[cx - w * 0.42, quadril - 34], [cx - w * 0.3, quadril - 30]], 3.5, esc(P.camiseta, 0.7));  // dobra do tecido
  if (P.roupa === 'kimono') { // lapelas cruzadas grossas + faixa preta com ponta e listras
    const lap = (x0, x1, y1) => { g.beginPath(); g.moveTo(x0 - 16, ombro - 4); g.lineTo(x0 + 16, ombro - 4); g.lineTo(x1 + 14, y1); g.lineTo(x1 - 14, y1); g.closePath(); pintar(g, '#e9e9e4', [x0 - 20, ombro, 40, y1 - ombro], { contorno: 5, sombra: 0.9 }); };
    lap(cx + w * 0.24, cx - w * 0.06, quadril - 30); lap(cx - w * 0.24, cx + w * 0.1, quadril - 70);
    g.beginPath(); g.moveTo(cx - w * 0.22, ombro + 6); g.lineTo(cx, ombro + 70); g.lineTo(cx + w * 0.22, ombro + 6); g.closePath(); g.fillStyle = esc(P.pele, 0.9); g.fill(); // peito à mostra
    g.beginPath(); g.rect(cx - w * 0.5 * wq, quadril - 30, w * wq, 30); pintar(g, '#1c1f22', [cx - w * 0.5 * wq, quadril - 30, w * wq, 30], { contorno: 5, sombra: 1 });
    g.beginPath(); g.ellipse(cx - 10, quadril - 15, 22, 18, 0, 0, Math.PI * 2); pintar(g, '#26292c', [cx - 32, quadril - 33, 44, 36], { contorno: 5, sombra: 1 });
    for (const s2 of [-1, 1]) { g.save(); g.translate(cx - 10 + s2 * 14, quadril - 2); g.rotate(s2 * 0.25); g.beginPath(); g.rect(-11, 0, 22, 62); pintar(g, '#1c1f22', [-11, 0, 22, 62], { contorno: 5, sombra: 1 }); if (s2 > 0) { g.fillStyle = '#c0322c'; g.fillRect(-9, 30, 18, 30); g.fillStyle = '#fff'; for (let k = 0; k < 3; k++) g.fillRect(-9, 36 + k * 8, 18, 3); } g.restore(); }
  }
  if (P.roupa === 'blazer') {
    g.beginPath(); g.moveTo(cx - w * 0.2, ombro); g.lineTo(cx, ombro + 120); g.lineTo(cx + w * 0.2, ombro); g.closePath(); pintar(g, '#f4f2ee', [cx - w * 0.2, ombro, w * 0.4, 120], { contorno: 5, sombra: 0.92 });
    traco(g, [[cx - 14, ombro + 4], [cx, ombro + 20], [cx + 14, ombro + 4]], 4); traco(g, [[cx - 40, ombro + 10], [cx - 6, ombro + 140]], 5, '#3f7fb8'); // cordão de crachá
    for (const s2 of [-1, 1]) { g.beginPath(); g.moveTo(cx + s2 * w * 0.22, ombro - 2); g.lineTo(cx + s2 * 6, ombro + 150); g.lineTo(cx + s2 * w * 0.34, ombro + 60); g.closePath(); pintar(g, esc(P.camiseta, 0.88), [cx - w * 0.34, ombro, w * 0.68, 150], { contorno: 5, sombra: 1 }); }
  }
  if (P.avental) {
    g.beginPath(); g.moveTo(cx - w * 0.3, ombro + 40); g.lineTo(cx + w * 0.3, ombro + 40); g.lineTo(cx + w * 0.4, cintura + 30); g.quadraticCurveTo(cx, cintura + 40, cx - w * 0.4, cintura + 30); g.closePath();
    pintar(g, P.avental, [cx - w * 0.4, ombro + 40, w * 0.8, cintura - ombro]);
    g.beginPath(); g.rect(cx - 34, quadril - 10, 68, 44); pintar(g, esc(P.avental, 0.88), [cx - 34, quadril - 10, 68, 44], { contorno: 5, sombra: 1 });
    traco(g, [[cx - w * 0.28, ombro + 42], [cx - 30, ombro - 6]], 5, esc(P.avental, 0.8)); traco(g, [[cx + w * 0.28, ombro + 42], [cx + 30, ombro - 6]], 5, esc(P.avental, 0.8));
    // garfo de churrasco desenhado no avental (detalhe)
    traco(g, [[cx - 8, ombro + 70], [cx + 8, ombro + 120]], 4, '#f2f4f6'); traco(g, [[cx - 16, ombro + 72], [cx - 10, ombro + 62]], 3, '#f2f4f6'); traco(g, [[cx - 4, ombro + 68], [cx + 2, ombro + 58]], 3, '#f2f4f6');
  }
}
export function barbaNoRosto(g, P, hx, hy, r) {
  if (P.barba) { g.save(); g.beginPath(); g.arc(hx, hy, r - 4, 0, Math.PI * 2); g.clip(); g.fillStyle = esc(P.barba, 1); g.globalAlpha = 0.9; g.beginPath(); g.ellipse(hx, hy + r * 0.78, r * 0.75, r * 0.42, 0, 0, Math.PI * 2); g.fill();
    if (P.barbaGrisalha) { g.beginPath(); g.moveTo(hx - r * 0.98, hy + r * 0.1); g.quadraticCurveTo(hx - r * 0.7, hy + r * 1.05, hx, hy + r * 1.08); g.quadraticCurveTo(hx + r * 0.7, hy + r * 1.05, hx + r * 0.98, hy + r * 0.1); g.lineTo(hx + r * 0.75, hy + r * 0.3); g.quadraticCurveTo(hx, hy + r * 0.25, hx - r * 0.75, hy + r * 0.3); g.closePath(); g.fill();
      g.globalAlpha = 0.5; g.strokeStyle = '#d9d4cc'; g.lineWidth = 2.5; for (let k = 0; k < 14; k++) { const a = (k * 37 % 100) / 100, bx2 = hx + (a - 0.5) * r * 1.2, by2 = hy + r * (0.6 + (k * 53 % 40) / 100); g.beginPath(); g.moveTo(bx2, by2); g.lineTo(bx2 + 3, by2 + 9); g.stroke(); }
      g.globalAlpha = 0.9; g.fillStyle = P.barba; g.beginPath(); g.ellipse(hx, hy + r * 0.38, r * 0.34, r * 0.09, 0, 0, Math.PI * 2); g.fill(); } // bigode
    g.restore(); g.globalAlpha = 1; }
}

export function desenharPalito(g, { pessoa = 'paciente', expr = 'neutro', pose = 'parado', t = 0, piscar = false, olhar = 0, inclinar = 0, troca = 99, poseAntes = null, pernas = true, objeto = null, mordidas = 0, boca = null, linha = 1 } = {}) {
  LINHA = linha;
  if (troca < 0.07) piscar = true;                                         // piscada de 2 quadros na troca
  const impulso = troca < 0.35 ? Math.sin(Math.min(1, troca / 0.35) * Math.PI) * (1 - troca / 0.35) : 0; // cabeça sobe e assenta
  const kPose = poseAntes && poseAntes !== pose ? Math.min(1, troca / 0.22) : 1;  // braços deslizam ~0,22 s
  const ease = kPose * kPose * (3 - 2 * kPose);
  const P = typeof pessoa === 'string' ? ELENCO[pessoa] : pessoa;
  const cx = 300, sola = 975;
  const resp = Math.sin(t * 2.2);                            // respiração
  const r = 122;
  // proporção: cabeça grande, tronco feijão curto, pernas longas e finas
  const ombro = 370 + resp * 3, quadril = 575 + resp * 1.5, cintura = 628, w = P.forte ? 240 : 186;
  const wo = P.forte ? 1.1 : 1, wq = P.forte ? 0.86 : 1, bw = P.forte ? 14 : 9; // forte: ombro largo, cintura menor (V leve), braço mais grosso
  let incl = inclinar * Math.PI / 180;
  if (pose === 'cintura') incl += -0.05;
  if (pose === 'barriga') incl += 0.04 * Math.sin(t * 1.3);
  g.save(); g.translate(cx, sola); g.rotate(incl); g.translate(-cx, -sola);

  // pernas: traço fino com leve joelho; pés de ponto alongado virados para fora
  const pe = { cintura: [-1, 1], barriga: [-1, 1] }[pose] ? 1.15 : 1;
  if (pose === 'sentado') { if (pernas) for (const s of [-1, 1]) {   // só palito: sem coxa em volume e sem pé
    const xj = cx + s * w * 0.24, yj = cintura + 22;                  // de frente, a metade deitada quase some; a outra metade desce
    traco(g, [[cx + s * w * 0.18, cintura - 6], [xj, yj]], 9); traco(g, [[xj, yj], [xj + s * 4, yj + MEIA_PERNA]], 9);
  } }
  else for (const s of [-1, 1]) {
    const x0 = cx + s * w * 0.18, x1 = cx + s * w * 0.24 * pe;
    traco(g, [[x0, cintura - 6], [x0 + s * 10, (cintura + sola) / 2], [x1, sola - 10]], 9);
    g.fillStyle = TINTA; g.beginPath(); g.ellipse(x1 + s * 16, sola - 8, 25, 11, s * 0.12, 0, Math.PI * 2); g.fill();
    if (P.tenis) g.fillStyle = P.tenis; else g.fillStyle = 'rgba(0,0,0,0)'; g.beginPath(); g.ellipse(x1 + s * 18, sola - 11, 13, 4, s * 0.12, 0, Math.PI * 2); g.fill(); // sola clara
  }
  // cabeça (com leve balanço e inclinação na direção da comida)
  let hx = cx + 4 * Math.sin(t * 1.1), hy = ombro - r + 22 + resp * 2;
  let hRot = 0;
  const comer = pose === 'comendo';
  const ciclo = 2.4, fase = (t % ciclo) / ciclo;                // aproxima (0-0.3), morde (0.3-0.45), afasta e mastiga
  const garfadas = Math.floor(t / ciclo);
  const perto = comer ? (fase < 0.3 ? suave(fase / 0.3) : fase < 0.45 ? 1 : 1 - suave((fase - 0.45) / 0.25)) : 0;
  if (comer) { hRot = 0.10 * perto; hx += 10 * perto; }
  if (expr === 'rindo') { hRot = 0.05 * Math.sin(t * 22); hy -= 4; }
  if (expr === 'surpreso') hy -= 10;
  hy -= 14 * impulso; hRot += 0.04 * impulso * (olhar >= 0 ? 1 : -1);
  if (expr === 'desconfiado') hRot = -0.12;
  if (expr === 'culpa') { hRot = 0.10; hy += 8; }
  if (pose === 'pensando') hRot += 0.07;
  if (pose === 'celular') { hRot += 0.09 * ease; hy += 6 * ease; }
  const girarCabeca = () => { g.translate(hx, hy + r); g.rotate(hRot); g.translate(-hx, -(hy + r)); };
  if (P.penteado === 'longo') { g.save(); girarCabeca(); cabeloLongo(g, P, hx, hy, r); g.restore(); }

  // cintura (bermuda) com volume
  g.beginPath(); g.moveTo(cx - w * 0.46 * wq, quadril - 16); g.lineTo(cx + w * 0.46 * wq, quadril - 16);
  g.quadraticCurveTo(cx + w * 0.5 * wq, cintura - 4, cx + w * 0.32 * wq, cintura + 2); g.lineTo(cx - w * 0.32 * wq, cintura + 2); g.quadraticCurveTo(cx - w * 0.5 * wq, cintura - 4, cx - w * 0.46 * wq, quadril - 16); g.closePath();
  pintar(g, P.bermuda, [cx - w / 2, quadril - 16, w, cintura - quadril + 18]);
  traco(g, [[cx, quadril + 2], [cx, cintura - 8]], 3, esc(P.bermuda, 0.6));              // costura do meio
  // tronco feijão (camiseta), barriga estufa na pose barriga
  const bar = pose === 'barriga' ? 14 : 0;
  g.beginPath();
  g.moveTo(cx - w * 0.3 * wo, ombro);
  g.bezierCurveTo(cx - w * 0.62 * wo, ombro + 10, cx - w * (0.6 + bar / 200) * wq, quadril - 40, cx - w * 0.46 * wq, quadril - 4);
  g.quadraticCurveTo(cx, quadril + 14, cx + w * 0.46 * wq, quadril - 4);
  g.bezierCurveTo(cx + w * (0.62 + bar / 200) * wq, quadril - 50, cx + w * 0.6 * wo, ombro + 6, cx + w * 0.3 * wo, ombro);
  g.quadraticCurveTo(cx, ombro - 22, cx - w * 0.3 * wo, ombro); g.closePath();
  pintar(g, P.camiseta, [cx - w * 0.62, ombro - 20, w * 1.24, quadril - ombro + 30]);
  roupaFrente(g, P, { cx, ombro, quadril, cintura, w, wo, wq });

  // braços (atrás da cabeça só o esquerdo; o direito vem por cima quando faz gesto)
  const omb = (s) => [cx + s * w * 0.5 * wo, ombro + 30];
  const maoParada = (s) => [cx + s * w * 0.66, quadril - 6 + resp * 2];
  const bracos = (pose) => {
    let E = { cot: [cx - w * 0.62, ombro + 130], mao: maoParada(-1) };
  let D = { cot: [cx + w * 0.62, ombro + 130], mao: maoParada(1) };
    if (pose === 'cintura') D = { cot: [cx + w * 0.98, ombro + 96], mao: [cx + w * 0.5, quadril - 34] };
    if (pose === 'barriga') { E = { cot: [cx - w * 0.75, ombro + 120], mao: [cx - w * 0.15, quadril - 40] }; D = { cot: [cx + w * 0.75, ombro + 110], mao: [cx + w * 0.22, quadril - 70 + 6 * Math.sin(t * 2.6)] }; }
    if (pose === 'acenando') { const a = Math.sin(t * 10); D = { cot: [cx + w * 0.9, ombro + 30], mao: [cx + w * 1.0 + 28 * a, ombro - 130] }; }
    if (pose === 'apontando') D = { cot: [cx + w * 0.85, ombro + 50], mao: [cx + w * 1.32, ombro + 20] };
    if (pose === 'pensando') D = { cot: [cx + w * 0.92, ombro + 120], mao: [hx + r * 0.42, hy + r * 0.98] };
    if (pose === 'alcancando') D = { cot: [cx + w * 0.95, ombro + 40], mao: [cx + w * 1.4, ombro - 14 + 3 * Math.sin(t * 5)] };
    if (pose === 'celular') D = { cot: [cx + w * 0.98, ombro + 170], mao: [cx + w * 0.8, ombro + 62] };
    if (pose === 'provando') D = { cot: [cx + w * 1.02, ombro + 110], mao: [hx + r * 0.36, hy + r * 0.86] };
    if (pose === 'comendo') {
    E = { cot: [cx - w * 0.7, ombro + 110], mao: [cx - w * 0.2, quadril - 50] };                     // a outra mão segura o prato imaginário na barriga
    // a ponta do espeto chega na boca em diagonal (vem de baixo e da direita); a mão fica a ~175 px da boca
    const ANG = Math.PI + 1.0, bx = hx + 4, by = hy + r * 0.5;
    const perto2 = { x: bx - Math.cos(ANG) * 178, y: by - Math.sin(ANG) * 178 };
    const mx = lerp(perto2.x + 70, perto2.x, perto), my = lerp(perto2.y + 110, perto2.y, perto);
    D = { cot: [cx + w * 0.95, ombro + 200 - 20 * perto], mao: [mx, my], ang: ANG + 0.3 * (1 - perto) };
  }
    return { E, D };
  };
  let { E, D } = bracos(pose);
  if (ease < 1) { const B0 = bracos(poseAntes), mix = (p, q) => [lerp(p[0], q[0], ease), lerp(p[1], q[1], ease)];
    E = { ...E, cot: mix(B0.E.cot, E.cot), mao: mix(B0.E.mao, E.mao) }; D = { ...D, cot: mix(B0.D.cot, D.cot), mao: mix(B0.D.mao, D.mao) }; }
  traco(g, [omb(-1), E.cot, E.mao], bw); ponto(g, ...E.mao, bw + 4);

  // cabeça
  g.save(); girarCabeca();
  cabelo(g, P, hx, hy, r, false);
  g.beginPath(); g.arc(hx, hy, r, 0, Math.PI * 2);
  pintar(g, P.pele, [hx - r, hy - r, 2 * r, 2 * r], { sombra: 0.9, lado: 0.7 });
  barbaNoRosto(g, P, hx, hy, r);
  cabelo(g, P, hx, hy, r, true);
  if (P.bone) bone(g, P, hx, hy, r);
  rosto(g, P, hx, hy, r, comer && perto > 0.85 ? 'mordendo' : comer ? 'mastigando' : expr, piscar, olhar + (comer ? 0.6 * perto : 0), t, boca);
  if (P.oculos) oculos(g, hx, hy, r, olhar);
  g.restore();

  // braço direito por cima
  traco(g, [omb(1), D.cot, D.mao], bw);
  if (comer) espeto(g, D.mao[0], D.mao[1], D.ang, 4 - (garfadas % 4), t);
  if (pose === 'apontando') traco(g, [D.mao, [D.mao[0] + 26, D.mao[1] - 4]], 7);
  if (objeto) objetoNaMao(g, objeto, D.mao[0], D.mao[1], mordidas);
  ponto(g, ...D.mao, bw + 4);
  if (pose === 'acenando') for (const k of [1, 2]) { g.globalAlpha = 0.5 / k; traco(g, [[D.mao[0] - 40 - 14 * k, D.mao[1] - 10], [D.mao[0] - 28 - 14 * k, D.mao[1] - 36], [D.mao[0] - 10 - 14 * k, D.mao[1] - 50]], 4); g.globalAlpha = 1; }
  g.restore();
}
