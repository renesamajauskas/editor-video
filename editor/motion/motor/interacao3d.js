// Mão e seta do mouse em 3D, para mostrar interação numa tela recriada (skill motion).
//   mao3d:  tela de celular. Mão que entra, toca, arrasta ou faz pinça (zoom) e sai; entre um
//           gesto e outro ela se transforma (apontando <-> pinça). pinca3d é o atalho só de pinças.
//   seta3d: tela de computador. Seta da Lucide (mouse-pointer-2) com volume, que anda e clica.
//
// Uso (módulo, com o importmap do three; ver tres.js):
//   import { mao3d, seta3d } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/interacao3d.js';
//   montar({ modelos: [ mao3d({ modelo: 'b', toques: [{ t: 2, x: 540, y: 900 }, { t: 4, x: 540, y: 1100, ate: { x: 540, y: 700 }, dur: 0.6 }] }) ] });
//   montar({ modelos: [ mao3d({ toques: [{ t: 1, x: 540, y: 500 }, { t: 2.5, x: 540, y: 700, pinca: 'abrir' }, { t: 4.2, x: 540, y: 1078 }] }) ] });
//   montar({ modelos: [ seta3d({ cliques: [{ t: 1.5, x: 300, y: 400 }] }) ] });
//
// x, y em pixels da tela (window.TELA). t = instante do contato. Tudo é função pura de t.
// Modelos em editor/motion/modelos/mao/ (CC0, sem crédito; licenças em modelos/mao/licencas/):
//   'a' mão com gestos (toque, arraste, pinça): "Human Hands with armature", blendswap.com/blends/view/92895
//   'b' mão com pele fotográfica: "Hands (Textured + Simple Rig)", CerFriBar, blendswap.com/blends/view/69629
// Seta do mouse (seta3d): Lucide `mouse-pointer-2` (ISC License, modelos/mao/licencas/lucide-ISC-LICENSE.txt).
// Os GLB saem do Blender com a ponta do indicador na origem e o dedo em +Z (scripts em modelos/mao/LEIAME.md).

import { THREE, camada3d, carregarGLB, luzEstudio } from './tres.js';
import { SVGLoader } from 'three/addons/loaders/SVGLoader.js';

const PASTA = new URL('../modelos/mao/', import.meta.url).href;
const MODELOS = {
  b: { arquivo: 'mao-b.glb', rolo: 270 },
  a: { arquivo: 'mao-a-gestos.glb', rolo: 90 },
};
const ACABAMENTOS = {
  pele: { cor: '#d8a68c', aspereza: 0.6 },
  luva: { cor: '#f1f1ee', aspereza: 0.92 },
  marca: { cor: null, aspereza: 0.7 },   // cor: o --destaque do estilo da cena
};

const cl = (x) => Math.min(1, Math.max(0, x));
const suav = (u) => { u = cl(u); return u * u * (3 - 2 * u); };

// pixel da tela -> ponto no plano z = 0 (a tela do app), pela câmera da camada
function noPlano(camera, x, y) {
  const { w, h } = window.TELA;
  const v = new THREE.Vector3((x / w) * 2 - 1, 1 - (y / h) * 2, 0.5).unproject(camera);
  const dir = v.sub(camera.position).normalize();
  return camera.position.clone().add(dir.multiplyScalar(-camera.position.z / dir.z));
}

// Linha do tempo de toques: devolve {p: ponto em pixels, altura 0..1 (1 = pairando, 0 = encostado), fase, contato}
function trajeto(toques, t, { descer = 0.22, segurar = 0.1, subir = 0.28, entrada, saida }) {
  const lista = toques.map((k) => ({ ...k, fimContato: k.t + segurar + (k.ate ? (k.dur ?? 0.6) : 0) }));
  const ponto = (k, u) => (k.ate ? { x: k.x + (k.ate.x - k.x) * u, y: k.y + (k.ate.y - k.y) * u } : { x: k.x, y: k.y });
  const primeiro = lista[0], ultimo = lista[lista.length - 1];
  if (t < primeiro.t - descer) {                                     // entrando
    const u = suav((t - (primeiro.t - descer - entrada.dur)) / entrada.dur);
    return { p: { x: entrada.x + (primeiro.x - entrada.x) * u, y: entrada.y + (primeiro.y - entrada.y) * u }, altura: 1, fase: 'desce' };
  }
  for (let i = 0; i < lista.length; i++) {
    const k = lista[i], prox = lista[i + 1];
    if (t < k.t) return { p: ponto(k, 0), altura: 1 - suav((t - (k.t - descer)) / descer), fase: 'desce' };
    if (t < k.fimContato) {
      const u = k.ate ? suav((t - k.t - segurar / 2) / (k.dur ?? 0.6)) : 0;
      return { p: ponto(k, u), altura: 0, fase: 'contato', contato: k };
    }
    const fimK = ponto(k, 1);
    if (prox && t < prox.t - descer) {                               // sobe e vai para o próximo
      const sobe = suav((t - k.fimContato) / subir);
      const anda = suav((t - k.fimContato) / Math.max(0.01, prox.t - descer - k.fimContato));
      return { p: { x: fimK.x + (prox.x - fimK.x) * anda, y: fimK.y + (prox.y - fimK.y) * anda }, altura: sobe, fase: 'sobe' };
    }
    if (!prox) {                                                     // saindo
      const u = suav((t - k.fimContato - subir * 0.5) / saida.dur);
      return { p: { x: fimK.x + (saida.x - fimK.x) * u, y: fimK.y + (saida.y - fimK.y) * u }, altura: suav((t - k.fimContato) / subir), fase: 'sobe' };
    }
  }
  return { p: ponto(ultimo, 1), altura: 1, fase: 'sobe' };
}

// Dobra do indicador (graus, + levanta, - aperta): sobe um pouco no meio da descida e dá o "tap" no contato.
function dobraDoDedo({ altura, fase }, { levanta = 5, aperta = 6 } = {}) {
  if (fase === 'contato') return -aperta;
  if (fase === 'desce') { const u = 1 - altura; return levanta * Math.sin(Math.PI * Math.min(1, u * 1.25)) - aperta * u ** 4; }
  return -aperta * (1 - altura);
}

// Círculo do toque (no plano da tela, por baixo da mão) e sombra de contato.
function marcasDeToque(cena) {
  const anel = new THREE.Mesh(new THREE.RingGeometry(0.8, 1, 64), new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, depthWrite: false }));
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'); const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(0,0,0,0.55)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  const sombra = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  anel.position.z = 0.002; sombra.position.z = 0.001;
  cena.add(sombra, anel);
  return { anel, sombra };
}

function atualizarMarcas({ anel, sombra }, camera, toques, t, tip, altura, escala) {
  // anel: abre e some em 0,45 s a partir de cada contato
  let k = null; for (const q of toques) if (t >= q.t && t < q.t + 0.45) k = q;
  anel.visible = !!k;
  if (k) {
    const u = (t - k.t) / 0.45, p = noPlano(camera, k.x, k.y);
    anel.position.set(p.x, p.y, 0.002); anel.scale.setScalar(0.06 + 0.22 * suav(u) * escala / 1.5);
    anel.material.opacity = 0.55 * (1 - u);
  }
  // sombra: embaixo e à direita da ponta, mais forte e menor quanto mais perto
  sombra.position.set(tip.x + 0.12 + 0.35 * altura, tip.y - 0.1 - 0.3 * altura, 0.001);
  sombra.scale.setScalar(escala * (0.5 + 0.5 * altura));
  sombra.material.opacity = 0.9 - 0.5 * altura;
}

// Mão única com gestos: cada item de toques é um TAP ({ t, x, y }), um ARRASTE ({ t, x, y, ate: { x, y }, dur })
// ou uma PINÇA ({ t, x, y, pinca: 'abrir' | 'fechar', dur }, com (x, y) = ponto entre os dois dedos).
// Entre um gesto e outro a mão se transforma no caminho (apontando <-> pinça), nos últimos `transicao`
// segundos antes de encostar. Só a mão A tem os gestos (mao-a-gestos.glb); a B toca rígida, sem pinça.
const OSSOS_GESTO = ['Bone', 'Bone001', 'Bone002', 'Bone021', 'Bone017', 'Bone018', 'Bone019'];   // indicador e polegar
const QUADRO_FECHADA = 10 / 24, QUADRO_ABERTA = 20 / 24;                                           // na animação "gestos"

function quaternioNoTempo(clip, nome, tempo) {
  const tr = clip.tracks.find((k) => k.name === nome + '.quaternion');
  if (!tr) return null;
  let i = 0; tr.times.forEach((x, j) => { if (Math.abs(x - tempo) < Math.abs(tr.times[i] - tempo)) i = j; });
  return new THREE.Quaternion().fromArray(tr.values, i * 4);
}

export function mao3d({ modelo = 'a', acabamento = 'luva', toques, ini, fim, escala = 1.5, pairar = 0.45,
  direcao = [-0.35, 0.55, -0.76], direcaoPinca = [-0.25, 0.95, -0.2], entrada = null, saida = null, sombra = true, tap = {}, transicao = 0.35 }) {
  const cfg = MODELOS[modelo];
  const { w, h } = window.TELA;
  const ent = { x: w * 1.15, y: h * 1.2, dur: 0.7, ...(entrada ?? {}) };
  const sai = { x: w * 1.15, y: h * 1.25, dur: 0.6, ...(saida ?? {}) };
  const lista = toques.map((k) => (k.pinca ? { ...k, dur: k.dur ?? 0.7, ate: { x: k.x, y: k.y } } : k));
  const fimDe = (k) => k.t + 0.1 + (k.ate ? (k.dur ?? 0.6) : 0);
  ini = ini ?? lista[0].t - 0.22 - ent.dur;
  fim = fim ?? fimDe(lista[lista.length - 1]) + 0.28 + sai.dur;
  const ehPinca = (k) => (k.pinca ? 1 : 0);

  // peso da pinça (0 = apontando, 1 = pinça) e abertura (0 fechada, 1 aberta) no instante t
  const estado = (t) => {
    let pw = ehPinca(lista[0]), u = lista[0].pinca === 'fechar' ? 1 : 0;
    for (let i = 0; i < lista.length; i++) {
      const k = lista[i], ant = lista[i - 1];
      const b = k.t - 0.22, a = ant ? Math.max(fimDe(ant), b - transicao) : b - transicao;
      if (t < a) break;
      const w0 = ant ? ehPinca(ant) : ehPinca(k);
      pw = w0 + (ehPinca(k) - w0) * suav((t - a) / Math.max(0.01, b - a));
      if (k.pinca) {
        const p = suav((t - k.t - 0.05) / k.dur);
        u = k.pinca === 'abrir' ? p : 1 - p;
      }
    }
    return { pw, u };
  };

  return camada3d({ ini, fim, entrada: 0.001, saida: 0.001, montar: ({ cena, camera }) => {
    luzEstudio(cena, { principal: 2.2, recorte: 1.2, ambiente: 1.0, corRecorte: '#ffffff' });
    const marcas = sombra ? marcasDeToque(cena) : null;
    const pontosToque = [0, 1].map(() => {
      const m = new THREE.Mesh(new THREE.CircleGeometry(1, 40), new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, depthWrite: false }));
      m.position.z = 0.003; m.visible = false; cena.add(m); return m;
    });
    const mao = new THREE.Group();
    const Z = new THREE.Vector3(0, 0, 1);
    const alvoTap = new THREE.Vector3(...direcao).normalize(), alvoPinca = new THREE.Vector3(...direcaoPinca).normalize();
    const oriTap = new THREE.Quaternion().setFromUnitVectors(Z, alvoTap), oriPinca = new THREE.Quaternion().setFromUnitVectors(Z, alvoPinca);
    const alvo = alvoTap.clone();                                  // direção do dedo no instante (tap -> pinça)
    const ori = new THREE.Group(); ori.quaternion.copy(oriTap);
    const rolo = new THREE.Group();
    ori.add(rolo); mao.add(ori); mao.scale.setScalar(escala); cena.add(mao);
    const roloTap = cfg.rolo * Math.PI / 180;
    let roloPinca = roloTap, ossos = [], pInd = null, pPol = null;

    const posar = (pw, u, dobra) => {
      ossos.forEach(({ b, q0, qF, qA }, i) => {
        const qP = qF.clone().slerp(qA, u);
        b.quaternion.copy(q0).slerp(qP, pw);
        if (i < 3 && dobra) b.quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), dobra * [0.55, 0.3, 0.15][i]));
      });
      let d = roloPinca - roloTap; d = Math.atan2(Math.sin(d), Math.cos(d));   // caminho mais curto
      rolo.rotation.z = roloTap + d * pw;
      ori.quaternion.slerpQuaternions(oriTap, oriPinca, pw);    // a pinça entra mais deitada que o tap
      alvo.copy(alvoTap).lerp(alvoPinca, pw).normalize();
    };
    const pontas = () => {
      mao.updateMatrixWorld(true);
      return [pInd.getWorldPosition(new THREE.Vector3()), (pPol ?? pInd).getWorldPosition(new THREE.Vector3())];
    };

    carregarGLB(PASTA + cfg.arquivo).then((g) => {
      if (modelo !== 'b') {
        const a = { ...(ACABAMENTOS[acabamento] ?? ACABAMENTOS.luva) };
        a.cor ??= getComputedStyle(document.documentElement).getPropertyValue('--destaque').trim() || '#f1f1ee';
        g.scene.traverse((o) => { if (o.isMesh) o.material = new THREE.MeshStandardMaterial({ color: a.cor, roughness: a.aspereza }); });
      }
      rolo.add(g.scene);
      pInd = g.scene.getObjectByName('ponta_indicador');
      pPol = g.scene.getObjectByName('ponta_polegar');
      if (!pInd) { pInd = new THREE.Object3D(); g.scene.add(pInd); }    // mão B: a ponta é a origem do GLB
      const clip = g.animations.find((c) => /gestos/.test(c.name));
      if (clip) {
        ossos = OSSOS_GESTO.map((n) => {
          let b = null; g.scene.traverse((o) => { if (o.isBone && o.name === n) b = o; });
          const qF = b && quaternioNoTempo(clip, n, QUADRO_FECHADA), qA = b && quaternioNoTempo(clip, n, QUADRO_ABERTA);
          return b && qF && qA ? { b, q0: b.quaternion.clone(), qF, qA } : null;
        }).filter(Boolean);
        // giro em volta do dedo para a pinça: com ela aberta, as duas pontas na mesma altura da tela e o polegar à esquerda
        let melhor = 0, nota = Infinity;
        for (let gr = 0; gr < 360; gr += 3) {
          roloPinca = gr * Math.PI / 180; posar(1, 1, 0);
          const [i, p] = pontas(); const v = p.clone().sub(i);
          const n = Math.abs(v.z) + (v.x > 0 ? 10 : 0);
          if (n < nota) { nota = n; melhor = gr; }
        }
        roloPinca = melhor * Math.PI / 180; posar(0, 0, 0);
      }
    });

    return (t) => {
      const tr = trajeto(lista, t, { entrada: ent, saida: sai });
      const { p, altura } = tr;
      const centro = noPlano(camera, p.x, p.y);
      mao.rotation.x = THREE.MathUtils.degToRad(-2 * (1 - altura));   // inclina de leve ao apertar
      const { pw, u } = ossos.length ? estado(t) : { pw: 0, u: 0 };
      if (pInd) posar(pw, u, THREE.MathUtils.degToRad(dobraDoDedo(tr, tap)) * (1 - pw));
      const desejado = centro.clone().addScaledVector(alvo, -pairar * altura * escala);
      mao.position.copy(desejado);
      if (pInd) {
        // o ponto que encosta (ponta do indicador no tap, meio dos dois dedos na pinça) vai para (x, y)
        const [i, q] = pontas();
        const ancora = i.clone().lerp(i.clone().add(q).multiplyScalar(0.5), pw);
        mao.position.add(desejado.clone().sub(ancora));
        const naPinca = tr.fase === 'contato' && tr.contato?.pinca;
        const [i2, q2] = pontas();
        [i2, q2].forEach((ponto, k) => {
          pontosToque[k].visible = !!naPinca;
          pontosToque[k].position.set(ponto.x, ponto.y, 0.003);
          pontosToque[k].scale.setScalar(0.035 * escala);
          pontosToque[k].material.opacity = 0.35;
        });
      }
      if (marcas) atualizarMarcas(marcas, camera, lista.filter((k) => !k.pinca), t, centro, altura, escala);
    };
  } });
}

// Atalho para a pinça sozinha: gestos [{ t, x, y, abrir, dur }]. É a mesma mão, só com pinças.
export function pinca3d({ gestos, ...resto }) {
  return mao3d({ ...resto, toques: gestos.map((g) => ({ ...g, pinca: g.abrir === false ? 'fechar' : 'abrir' })) });
}

// Seta da Lucide (mouse-pointer-2), extrudada; a ponta fica no (x, y) do clique.
const SETA_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M4.037 4.688a.495.495 0 0 1 .651-.651l16 6.5a.5.5 0 0 1-.063.947l-6.124 1.58a2 2 0 0 0-1.438 1.435l-1.579 6.126a.5.5 0 0 1-.947.063z"/></svg>';

export function seta3d({ cliques, ini, fim, escala = 0.42, cor = '#ffffff', borda = '#0A0A0B', entrada = null, saida = null }) {
  const { w, h } = window.TELA;
  const ent = { x: w * 0.85, y: h * 1.1, dur: 0.6, ...(entrada ?? {}) };
  const sai = { x: w * 0.9, y: h * 1.15, dur: 0.5, ...(saida ?? {}) };
  ini = ini ?? cliques[0].t - 0.22 - ent.dur;
  const ultimo = cliques[cliques.length - 1];
  fim = fim ?? ultimo.t + 0.1 + (ultimo.ate ? (ultimo.dur ?? 0.6) : 0) + 0.28 + sai.dur;
  return camada3d({ ini, fim, entrada: 0.001, saida: 0.001, montar: ({ cena, camera }) => {
    luzEstudio(cena, { principal: 2.0, recorte: 1.0, ambiente: 1.1, corRecorte: '#ffffff' });
    const marcas = marcasDeToque(cena);
    const forma = SVGLoader.createShapes(new SVGLoader().parse(SETA_SVG).paths[0])[0];
    const geo = new THREE.ExtrudeGeometry(forma, { depth: 1.2, bevelEnabled: true, bevelThickness: 0.35, bevelSize: 0.35, bevelSegments: 4 });
    // ponta na origem; girar 180° em X (e não espelhar) põe o y do SVG para cima sem inverter as faces
    geo.translate(-4.2, -4.2, 0); geo.scale(1 / 24, 1 / 24, 1 / 24); geo.rotateX(Math.PI); geo.computeVertexNormals();
    const corpo = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: cor, roughness: 0.35 }));
    const contorno = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: borda, side: THREE.BackSide }));
    contorno.scale.setScalar(1.1);
    const seta = new THREE.Group(); seta.add(contorno, corpo); seta.rotation.set(0.25, -0.2, 0); seta.scale.setScalar(escala);
    cena.add(seta);
    return (t) => {
      const { p, altura } = trajeto(cliques, t, { descer: 0.12, segurar: 0.08, subir: 0.15, entrada: ent, saida: sai });
      const tip = noPlano(camera, p.x, p.y);
      seta.position.set(tip.x, tip.y, 0.25 * altura + 0.02);
      seta.scale.setScalar(escala * (0.88 + 0.12 * altura));                         // encolhe no clique
      atualizarMarcas(marcas, camera, cliques, t, tip, 0.3 + 0.7 * altura, escala * 1.6);
    };
  } });
}
