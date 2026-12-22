// Renderiza uma cena de motion graphics (página HTML com window.seek(t)), sobre o vídeo base ou sozinha.
// Normalmente chamado pelo editor/etapas/09-motion-graphics.py. Também serve para peças fora do editor
// (slide em vídeo de carrossel, story, anúncio).
//
// Uso:
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html                      vídeo inteiro
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html --inicio 9 --fim 22  só um trecho
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html --quadros 1,4.5,12   folha de quadros (para revisar)
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html --quadros 1,4 --guias [formato|fala]  folha com grade de área segura (ou anatomia de fala)
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html --info info.json     só exporta CUES/MUSICA/duração
//   node editor/motion/render.mjs videos/<nome>/motion/cena.html --previa             prévia ao vivo no navegador (previa.mjs):
//   ... --luz-real <pasta>   o cenário vem pronto do Blender (quadros calculados à parte): editor/motion/luz-real/LEIAME.md
//        play/pausa, barra de tempo, 0,5x/1x, vídeo e áudio em sincronia, grade da área segura do Reels e
//        recarga automática ao salvar. Opções: --porta 5190, --sem-abrir (não abre o navegador sozinho)
// (A cena pode estar em qualquer pasta de Operacao/marketing: videos/<nome>/motion/, organico/... etc.)
// Na folha de quadros, além do QA de movimento, roda o QA visual (motor/qa-visual.js) em cada instante:
// texto cortado, texto de leitura fora da área segura do Reels (telas 1080x1920) e contraste abaixo de 4,5:1.
// Texto enfeite fica de fora com o atributo data-decorativo.
//   opções: --saida arquivo.mp4|.jpg, --colunas 4 (na folha), --sem-sfx, --processos 8,
//           --retomar (salva blocos de 240 quadros em .cache-render/ com hash SHA-256 para retomar se interrompido),
//           --bloco 240 (tamanho do bloco no --retomar), --cache <pasta>,
//           --musica trilha.wav (mistura uma música; para vídeos sem voz, sem o ducking do 10)
//
// A página define window.TELA = {w, h} (tamanho de saída), window.seek(t) (pinta o instante t,
// sem estado entre quadros) e, opcionalmente, window.CUES = [{t, tipo, vol}] (efeitos sonoros,
// sintetizados em sfx.mjs) e window.MUSICA (para musica.py). Ela carrega dados.js: o vídeo base,
// o áudio e os tempos das palavras, ou video: null para um vídeo só de motion (sem voz). Com vídeo
// base, antes de cada seek, window.quadro(url) recebe o quadro do mesmo instante, extraído pelo FFmpeg.
//
// A página é servida por um servidor HTTP local que só entrega as pastas liberadas em raiz.mjs (as cenas com 3D carregam o
// Three.js como módulo, o que não funciona por file://), e o Chromium usa a placa de vídeo (WebGL).
// Como seek(t) não depende dos quadros anteriores, o vídeo é dividido em partes renderizadas em
// paralelo (--processos navegadores), depois emendadas sem recodificar.
//
// Saída padrão: <pasta da cena>/previa.mp4 (ou previa-<inicio>-<fim>.mp4, ou folha.jpg).

import { chromium } from 'playwright';
import { createHash } from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';
import { createReadStream, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { availableParallelism, tmpdir, totalmem } from 'node:os';
import { dirname, extname, join, relative, resolve, sep } from 'node:path';
import { MOTION, RAIZ, arquivoDoPedido, ehArquivo } from './raiz.mjs';
import { sintetizar } from './sfx.mjs';

const args = process.argv.slice(2);
const opcao = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
if (!args[0] || args[0].startsWith('--')) { console.error('Uso: node editor/motion/render.mjs <cena.html> [opções]'); process.exit(1); }
const pagina = resolve(args[0]);
const pastaCena = dirname(pagina);
// Aviso claro quando uma cena usa Three.js/GSAP/postprocessing sem node_modules instalado.
if (existsSync(pagina)) {
  const htmlCena = readFileSync(pagina, 'utf8');
  const nodeMods = join(MOTION, '..', 'node_modules');
  if (/(node_modules\/|gsap-ponte\.js|importmap)/.test(htmlCena) && !existsSync(nodeMods)) {
    console.error(`[erro] Esta cena depende de pacotes Node (Three.js/GSAP/postprocessing), mas ${nodeMods} não existe.\n       Rode: cd editor && npm install`);
    process.exit(1);
  }
}
const quadros = opcao('quadros')?.split(',').map(Number);
const idxGuias = args.indexOf('--guias');
const temGuias = idxGuias >= 0;
const formatoGuiasArg = temGuias && args[idxGuias + 1] && !args[idxGuias + 1].startsWith('--') ? args[idxGuias + 1] : null;
const cpus = availableParallelism();
const ramGb = totalmem() / 1073741824;
const padraoProcessos = Math.max(1, Math.min(12, Math.floor(cpus / 2), Math.floor((ramGb - 2) / 2.2)));
const processos = Number(opcao('processos', padraoProcessos));
// Faixas que a interface de cada rede cobre: tabela ZONAS do legenda.js (fonte única, também lida pelo editor em Python).
const ZONAS = (() => {
  const bloco = readFileSync(join(MOTION, 'motor', 'legenda.js'), 'utf8').split('// ZONAS-INICIO')[1].split('// ZONAS-FIM')[0];
  return JSON.parse(bloco.slice(bloco.indexOf('{'), bloco.lastIndexOf('}') + 1));
})();

// Prévia ao vivo: servidor próprio (com vídeo e áudio tocando), sem Playwright nem FFmpeg.
if (args.includes('--previa')) {
  const { previa } = await import('./previa.mjs');
  await previa({ pagina, zonas: ZONAS, porta: Number(opcao('porta', 5190)), abrir: !args.includes('--sem-abrir') });
  process.exit(0);
}
// Placa de vídeo: pedida sempre (adaptada ao sistema operacional); sem ela (ou com MOTION_SEM_GPU=1),
// o Chromium cai sozinho no WebGL por software (SwiftShader), que funciona igual, só mais devagar.
const angulo = process.platform === 'win32' ? ['--use-angle=d3d11']
  : process.platform === 'darwin' ? ['--use-angle=metal'] : [];
const GPU = process.env.MOTION_SEM_GPU ? ['--enable-unsafe-swiftshader']
  : [...angulo, '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'];

function testarCodificador(nome) {
  const r = spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=256x256:r=30:d=0.1',
    '-frames:v', '1', '-c:v', nome, '-pix_fmt', 'yuv420p', '-f', 'null', '-'], { stdio: 'ignore', timeout: 10000 });
  return r.status === 0;
}

const TAGS_BT709 = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv'];

function temFiltroDrawtext() {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-filters'], { encoding: 'utf8', timeout: 10000 });
  return r.status === 0 && /\bdrawtext\b/.test(r.stdout || '');
}

// Codificador FFmpeg adaptativo: usa GPU dedicada quando supera a CPU (NVIDIA NVENC ou Apple VideoToolbox);
// no macOS, render completo (final) usa libx264 CRF 18 para fidelidade superior ao VideoToolbox.
function escolherCodificador(threads, ehPrevia = false) {
  const forcado = (process.env.MOTION_CODIFICADOR || process.env.EDITOR_CODIFICADOR || 'auto').trim().toLowerCase();
  const nvenc = () => ({ nome: 'h264_nvenc (GPU NVIDIA)', args: ['-c:v', 'h264_nvenc', '-preset', 'p4', '-rc', 'vbr', '-cq', '17', '-b:v', '0', '-pix_fmt', 'yuv420p', ...TAGS_BT709] });
  const vt = () => ({ nome: 'h264_videotoolbox (GPU Apple)', args: ['-c:v', 'h264_videotoolbox', '-q:v', '70', '-pix_fmt', 'yuv420p', ...TAGS_BT709] });
  const cpu = (preset = 'veryfast', crf = '16') => ({ nome: `libx264 (${preset}, CRF ${crf}, ${threads} thread(s)/parte)`, args: ['-c:v', 'libx264', '-preset', preset, '-crf', crf, '-threads', String(threads), '-pix_fmt', 'yuv420p', ...TAGS_BT709] });
  if (['cpu', 'libx264', 'x264'].includes(forcado)) return cpu(ehPrevia ? 'veryfast' : 'fast', ehPrevia ? '18' : '16');
  if (['nvenc', 'h264_nvenc'].includes(forcado) && testarCodificador('h264_nvenc')) return nvenc();
  if (['videotoolbox', 'h264_videotoolbox'].includes(forcado) && testarCodificador('h264_videotoolbox')) return vt();
  if (process.platform === 'darwin') {
    if (ehPrevia && testarCodificador('h264_videotoolbox')) return vt();
    return cpu('fast', '18');
  }
  if (testarCodificador('h264_nvenc')) return nvenc();
  return cpu();
}

function ffmpeg(argumentos) {
  const r = spawnSync('ffmpeg', ['-v', 'error', '-y', ...argumentos], { stdio: 'inherit' });
  if (r.status !== 0) throw new Error('o FFmpeg falhou: ffmpeg ' + argumentos.join(' '));
}

// Mede loudness integrado (LUFS) e true peak (dBTP) via EBU R128 (adaptado de Leonxlnx/cinetic, licença MIT).
function medirEbur128(arquivo) {
  const r = spawnSync('ffmpeg', ['-hide_banner', '-v', 'info', '-i', arquivo, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
    { encoding: 'utf8', maxBuffer: 1 << 24 });
  const txt = r.stderr || '';
  const resumo = txt.includes('Summary:') ? txt.split('Summary:').pop() : txt;
  const lufs = resumo.match(/I:\s+(-?\d+\.\d+)\s+LUFS/);
  const pico = resumo.match(/Peak:\s+(-?\d+\.\d+)\s+dBFS/);
  return {
    lufs: lufs ? Number(lufs[1]) : null,
    pico: pico ? Number(pico[1]) : null,
  };
}

// Lê o start_time do primeiro stream de vídeo para compensar eventuais deslocamentos de mux AAC.
function inicioStreamVideo(arquivo) {
  const r = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=start_time', '-of', 'csv=p=0', arquivo],
    { encoding: 'utf8', timeout: 10000 });
  const v = Number((r.stdout || '').trim());
  return Number.isFinite(v) && Math.abs(v) > 0.0005 ? v : 0;
}

// Servidor local: /<caminho> = arquivo do projeto; /__tmp/<arquivo> = quadros extraídos do vídeo base.
const TIPOS = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml',
  '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream', '.wav': 'audio/wav', '.mp4': 'video/mp4' };
const tmp = mkdtempSync(join(tmpdir(), 'motion-'));
const servidor = createServer((req, res) => {
  const caminho = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  const temporario = resolve(tmp, '.' + caminho.replace(/^\/__tmp/, ''));
  const arquivo = !caminho.startsWith('/__tmp/') ? arquivoDoPedido(caminho)
    : temporario.startsWith(tmp + sep) && ehArquivo(temporario) ? temporario : null;
  if (!arquivo) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': TIPOS[extname(arquivo).toLowerCase()] ?? 'application/octet-stream' });
  createReadStream(arquivo).pipe(res);
});
await new Promise((r) => servidor.listen(0, '127.0.0.1', r));
const ORIGEM = `http://127.0.0.1:${servidor.address().port}`;
const urlDe = (arquivo) => (arquivo.startsWith(tmp) ? `${ORIGEM}/__tmp/${relative(tmp, arquivo).split(sep).join('/')}`
  : `${ORIGEM}/${relative(RAIZ, arquivo).split(sep).join('/')}`);

async function abrir(browser) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on('pageerror', (e) => console.error('  [página] ' + e.message));
  page.on('console', (m) => m.type() === 'error' && console.error('  [página] ' + m.text()));
  if (opcao('luz-real')) await page.addInitScript((x) => { window.LUZ_REAL = x; }, urlDe(resolve(opcao('luz-real'))));   // cenário calculado no Blender: editor/motion/luz-real/LEIAME.md
  await page.goto(urlDe(pagina));
  // Determinismo: pausa animações e transições CSS durante captura quadro a quadro.
  await page.addStyleTag({ content: '*, *::before, *::after { animation-play-state: paused !important; transition: none !important; }' });
  await page.evaluate(async () => { await document.fonts.ready; await window.PRONTO; });   // PRONTO: cenas 3D (modelos carregando)
  return page;
}

// No vídeo, o print vai em JPEG de qualidade 95 pelo DevTools (uns 10x mais rápido que PNG num quadro
// com o vídeo, e indistinguível depois da compressão H.264); na folha de quadros, em PNG.
async function pintar(page, t, arquivo, rapido = false) {
  await page.evaluate(async ([t, url]) => { if (url) await window.quadro(url); await window.ANTES_DO_QUADRO?.(t); window.seek(t); }, [t, arquivo ? urlDe(arquivo) : null]);
  if (!rapido) return page.screenshot({ type: 'png' });
  page.cdp ??= await page.context().newCDPSession(page);
  const { data } = await page.cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 95, optimizeForSpeed: true });
  return Buffer.from(data, 'base64');
}

const browser = await chromium.launch({ args: GPU });
const navegadores = [];
try {
  const page = await abrir(browser);
  const { TELA, DADOS, CUES, MUSICA, CORTES } = await page.evaluate(() => ({
    TELA: window.TELA,
    DADOS: window.DADOS,
    CUES: window.CUES ?? [],
    MUSICA: window.MUSICA ?? null,
    CORTES: window.CORTES ?? null,
  }));
  await page.setViewportSize({ width: TELA.w, height: TELA.h });
  const placa = await page.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); const d = g?.getExtension('WEBGL_debug_renderer_info');
    return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'sem WebGL'; });
  console.log(/SwiftShader|sem WebGL/.test(placa) ? '  Sem placa de vídeo: render por software (mais lento)' : `  Placa de vídeo: ${placa.replace(/^ANGLE \((.*)\)$/, '$1').split(',')[1]?.trim() ?? placa}`);
  const fps = DADOS.fps;
  const escala = `scale=${TELA.w}:${TELA.h}:flags=lanczos`;

  if (opcao('info')) {
    const infoOut = { duracao: DADOS.duracao, fps, CUES, MUSICA };
    if (Array.isArray(CORTES) && CORTES.length) infoOut.CORTES = CORTES;
    writeFileSync(resolve(opcao('info')), JSON.stringify(infoOut, null, 1));
    console.log(`  ${CUES.length} efeito(s) sonoro(s) -> ${resolve(opcao('info'))}`);
  } else if (quadros) {
    // Folha de quadros: um PNG por instante, juntados em grade. Em cada instante, o QA visual
    // (motor/qa-visual.js) mede os textos parados e confere corte, área segura e contraste.
    // Com --guias [formato], desenha as faixas de área segura por cima de folha.jpg (nunca no MP4
    // e escondidas durante a medição de contraste do qa-visual.js).
    await page.evaluate((z) => { window.ZONAS_FORMATO = z; }, ZONAS);
    await page.addScriptTag({ path: join(MOTION, 'motor', 'qa-visual.js') });
    if (temGuias) {
      const modoFala = formatoGuiasArg === 'fala' || args.includes('--fala');
      const formato = (formatoGuiasArg && formatoGuiasArg !== 'fala' ? formatoGuiasArg : null) ?? DADOS.formato ?? (
        TELA.w === 1080 && TELA.h === 1440 ? 'carrossel-3x4'
        : TELA.w === 1080 && TELA.h === 1350 ? 'carrossel-4x5'
        : TELA.w === TELA.h ? 'feed-1x1' : 'reels-organico'
      );
      const z = ZONAS[formato];
      if (!z) throw new Error(`Formato de guia desconhecido: "${formato}" (opções: ${Object.keys(ZONAS).join(', ')}, fala)`);
      await page.evaluate(({ formato, z, TELA, modoFala }) => {
        const W = TELA.w, H = TELA.h;
        const topo = Math.round(H * z.topo), base = Math.round(H * z.base);
        const esqFrac = z.esq ?? z.lados ?? 0.06, dirFrac = z.dir ?? z.lados ?? 0.06;
        const esq = Math.round(W * esqFrac), dir = Math.round(W * dirFrac);
        const livreW = W - esq - dir, livreH = H - topo - base;
        const ehReels = formato.startsWith('reels');

        const hud = document.createElement('div');
        hud.id = '__guias-zona-segura';
        hud.style.cssText = 'position:absolute;inset:0;z-index:999999;pointer-events:none;font-family:monospace;display:none;';

        // Modo fala (--guias fala): separa Reels orgânico (22% base) de anúncio pago (35% base Meta Ads).
        if (modoFala) {
          const ehAnuncio = formato.includes('anuncio');
          const ehAviso = formato.includes('aviso');
          const x = Math.round(W * 0.13), w = Math.round(W * 0.74);
          const bloco = (y0f, y1f, cssExtra, rotulo) => {
            const y = Math.round(H * y0f), h = Math.round(H * (y1f - y0f));
            const el = document.createElement('div');
            el.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:21px;font-weight:800;color:#fff;text-shadow:0 2px 6px rgba(0,0,0,0.95);box-sizing:border-box;border-radius:14px;${cssExtra}`;
            el.textContent = rotulo;
            return el;
          };
          const faixa = (css, rotulo) => {
            const d = document.createElement('div');
            d.style.cssText = `position:absolute;left:0;right:0;background:rgba(239,68,68,0.20);display:flex;align-items:center;justify-content:center;color:rgba(255,255,255,0.88);font-size:20px;font-weight:700;text-shadow:0 2px 6px rgba(0,0,0,0.9);${css}`;
            d.textContent = rotulo;
            return d;
          };
          const basePct = Math.round(z.base * 100);
          hud.appendChild(faixa(`top:0;height:${topo}px;border-bottom:2px dashed rgba(239,68,68,0.7);`, `TOPO ${Math.round(z.topo * 100)}% (${topo}px)`));
          hud.appendChild(faixa(`bottom:0;height:${base}px;border-top:2px dashed rgba(239,68,68,0.7);`, ehAnuncio ? `BASE ANÚNCIO META ${basePct}% (${base}px) · @PERFIL, LEGENDA E CTA` : `BASE ORGÂNICO ${basePct}% (${base}px) · @PERFIL, LEGENDA E ÁUDIO`));

          if (ehAnuncio) {
            const y1Base = ehAviso ? 0.60 : 0.65;
            hud.appendChild(bloco(0.14, 0.24, 'border:5px dashed #3DDC84;background:rgba(61,220,132,0.08);', 'SLOT TOPO · CARDS / PRINTS (14% a 24%)'));
            hud.appendChild(bloco(0.31, 0.36, 'background:rgba(61,220,132,0.40);border:2px solid #3DDC84;', `LINHA DOS OLHOS (33,5% · ${Math.round(H * 0.335)}px)`));
            hud.appendChild(bloco(0.44, 0.50, 'background:rgba(240,166,70,0.45);border:2px solid #F0A646;', `LEGENDAS · y: "fala" (47% · ${Math.round(H * 0.47)}px)`));
            hud.appendChild(bloco(0.52, y1Base, 'border:5px dashed #3DDC84;background:rgba(61,220,132,0.08);', `SLOT BASE ANÚNCIO (52% a ${Math.round(y1Base * 100)}%)`));
          } else {
            hud.appendChild(bloco(0.13, 0.23, 'border:5px dashed #3DDC84;background:rgba(61,220,132,0.08);', 'SLOT TOPO · CARDS / PRINTS (13% a 23%)'));
            hud.appendChild(bloco(0.31, 0.36, 'background:rgba(61,220,132,0.40);border:2px solid #3DDC84;', `LINHA DOS OLHOS (33,5% · ${Math.round(H * 0.335)}px)`));
            hud.appendChild(bloco(0.49, 0.55, 'background:rgba(240,166,70,0.45);border:2px solid #F0A646;', `LEGENDAS · y: "fala" (52% · ${Math.round(H * 0.52)}px)`));
            hud.appendChild(bloco(0.58, 0.76, 'border:5px dashed #3DDC84;background:rgba(61,220,132,0.08);', 'SLOT BASE ORGÂNICO · CARDS / PRINTS (58% a 76%)'));
            // Linha sutil de referência caso o vídeo seja impulsionado depois (35% Meta Ads)
            const lnAds = document.createElement('div');
            lnAds.style.cssText = `position:absolute;left:0;right:0;top:${Math.round(H * 0.65)}px;border-top:2px dashed rgba(240,166,70,0.55);`;
            const ltAds = document.createElement('span');
            ltAds.style.cssText = 'position:absolute;left:16px;top:-24px;background:rgba(8,12,15,0.85);color:#F0A646;padding:2px 8px;border-radius:6px;font-size:14px;font-weight:700;';
            ltAds.textContent = 'REF. SE IMPULSIONAR (BASE ANÚNCIO 35%)';
            lnAds.appendChild(ltAds);
            hud.appendChild(lnAds);
          }

          const colBotoes = document.createElement('div');
          colBotoes.style.cssText = 'position:absolute;right:24px;top:40%;display:flex;flex-direction:column;gap:34px;align-items:center;';
          for (const lbl of ['CURTIR', 'COMENT.', 'ENVIAR', 'SALVAR']) {
            const b = document.createElement('div');
            b.style.cssText = 'width:68px;height:68px;border-radius:50%;border:2px dashed rgba(255,255,255,0.75);background:rgba(239,68,68,0.28);display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;font-weight:700;';
            b.textContent = lbl;
            colBotoes.appendChild(b);
          }
          hud.appendChild(colBotoes);

          (document.getElementById('tela') ?? document.body).appendChild(hud);
          return;
        }

        const faixa = (css, rotulo = '') => {
          const d = document.createElement('div');
          d.style.cssText = `position:absolute;background:rgba(239,68,68,0.24);display:flex;align-items:center;justify-content:center;color:#fff;font-size:24px;font-weight:700;letter-spacing:0.05em;text-shadow:0 2px 6px rgba(0,0,0,0.9);${css}`;
          if (rotulo) d.textContent = rotulo;
          return d;
        };

        hud.appendChild(faixa(`top:0;left:0;right:0;height:${topo}px;`, `TOPO ${Math.round(z.topo * 100)}% (${topo}px)`));
        hud.appendChild(faixa(`bottom:0;left:0;right:0;height:${base}px;`, `BASE ${Math.round(z.base * 100)}% (${base}px)${ehReels ? ' · LEGENDA E BOTÕES IG' : ''}`));
        hud.appendChild(faixa(`top:${topo}px;bottom:${base}px;left:0;width:${esq}px;`));
        hud.appendChild(faixa(`top:${topo}px;bottom:${base}px;right:0;width:${dir}px;`));

        if (ehReels) {
          const colBotoes = document.createElement('div');
          colBotoes.style.cssText = `position:absolute;right:26px;bottom:${Math.round(base * 0.56)}px;display:flex;flex-direction:column;gap:32px;align-items:center;`;
          for (const lbl of ['CURTIR', 'COMENT.', 'ENVIAR', 'SALVAR']) {
            const b = document.createElement('div');
            b.style.cssText = 'width:70px;height:70px;border-radius:50%;border:2px dashed rgba(255,255,255,0.8);background:rgba(239,68,68,0.38);display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;font-weight:700;';
            b.textContent = lbl;
            colBotoes.appendChild(b);
          }
          hud.appendChild(colBotoes);
        }

        const caixa = document.createElement('div');
        caixa.style.cssText = `position:absolute;top:${topo}px;left:${esq}px;width:${livreW}px;height:${livreH}px;border:4px dashed rgba(61,220,132,0.95);box-sizing:border-box;`;
        const tag = document.createElement('div');
        tag.style.cssText = 'position:absolute;top:10px;left:10px;background:rgba(8,12,15,0.9);color:#3DDC84;border:2px solid #3DDC84;padding:6px 14px;border-radius:8px;font-size:20px;font-weight:700;';
        tag.textContent = `ÁREA SEGURA · ${formato} · ${livreW}x${livreH}px`;
        caixa.appendChild(tag);
        hud.appendChild(caixa);

        if (z.grade3x4) {
          const gPx = Math.round(H * z.grade3x4);
          for (const pos of [`top:${gPx}px;`, `bottom:${gPx}px;`]) {
            const ln = document.createElement('div');
            ln.style.cssText = `position:absolute;left:0;right:0;${pos}border-top:3px dashed rgba(112,179,247,0.92);`;
            const lt = document.createElement('span');
            lt.style.cssText = 'position:absolute;right:16px;top:-26px;background:rgba(8,12,15,0.88);color:#70B3F7;padding:2px 10px;border-radius:6px;font-size:16px;font-weight:700;';
            lt.textContent = `CORTE GRADE PERFIL 3:4 (${gPx}px)`;
            ln.appendChild(lt);
            hud.appendChild(ln);
          }
        }

        (document.getElementById('tela') ?? document.body).appendChild(hud);
      }, { formato, z, TELA, modoFala });
      console.log(`  Guias de área segura ativas: ${formato}${modoFala ? ' + anatomia de fala' : ''}`);
    }
    const achados = new Map();
    for (const [k, t] of quadros.entries()) {
      let jpg = null;
      if (DADOS.video) {
        jpg = join(tmp, `v_${k}.jpg`);
        ffmpeg(['-ss', String(t), '-i', DADOS.video, '-frames:v', '1', '-vf', escala, '-q:v', '2', jpg]);
      }
      if (temGuias) await page.evaluate(() => { const h = document.getElementById('__guias-zona-segura'); if (h) h.style.display = 'block'; });
      writeFileSync(join(tmp, `q_${String(k).padStart(3, '0')}.png`), await pintar(page, t, jpg));
      if (temGuias) await page.evaluate(() => { const h = document.getElementById('__guias-zona-segura'); if (h) h.style.display = 'none'; });
      const parados = await page.evaluate(([t, dt]) => window.qaVisual.medir(t, dt), [t, 1 / fps]);
      let semTexto = null;
      if (parados) {
        await page.evaluate(() => window.qaVisual.esconderTexto(true));
        semTexto = (await page.screenshot({ type: 'png' })).toString('base64');
        await page.evaluate(() => window.qaVisual.esconderTexto(false));
      }
      for (const a of await page.evaluate((b64) => window.qaVisual.avaliar(b64), semTexto)) {
        const atual = achados.get(a.chave) ?? { ...a, tempos: new Set(), textos: new Set() };
        if (a.px > atual.px) Object.assign(atual, { px: a.px, onde: a.onde });
        atual.tempos.add(t);
        atual.textos.add(a.texto);
        achados.set(a.chave, atual);
      }
    }
    const colunas = Number(opcao('colunas', Math.min(4, quadros.length)));
    const linhas = Math.ceil(quadros.length / colunas);
    const saida = resolve(opcao('saida', join(pastaCena, 'folha.jpg')));
    const usarNumero = !args.includes('--sem-numero') && temFiltroDrawtext();
    if (!args.includes('--sem-numero') && !usarNumero) {
      console.log('  [aviso] FFmpeg sem filtro drawtext: gerando folha sem numeração');
    }
    ffmpeg(['-framerate', '1', '-i', join(tmp, 'q_%03d.png'), '-vf',
      `scale=${Math.round(TELA.w / 2.5)}:-1,${usarNumero ? "drawtext=text='%{n}':x=12:y=12:fontsize=28:fontcolor=yellow:box=1:boxcolor=black," : ''}tile=${colunas}x${linhas}:padding=6`,
      '-frames:v', '1', '-q:v', '3', saida]);
    console.log(`  ${quadros.length} quadro(s) -> ${saida}`);
    // QA automático de movimento (gestos.js + gsap-ponte.js):
    // roda window.CHECAR() se a cena definiu manualmente; caso contrário roda window._checarAutomatico().
    const qa = await page.evaluate(() => {
      if (typeof window.CHECAR === 'function') return { modo: 'manual', avisos: window.CHECAR() };
      if (typeof window._checarAutomatico === 'function') return { modo: 'auto', avisos: window._checarAutomatico() };
      return null;
    });
    if (qa?.avisos?.length) {
      console.log(`  QA de movimento (${qa.modo}): ${qa.avisos.length} aviso(s)`);
      for (const a of qa.avisos) console.log(`    - ${a}`);
    } else if (qa) {
      console.log(`  QA de movimento (${qa.modo}): ok (0 avisos)`);
    }
    const f = await page.evaluate(() => window.qaVisual.formato());
    const pct = (x) => Math.round(x * 100) + '%';
    const esqF = f ? (f.esq ?? f.lados) : 0, dirF = f ? (f.dir ?? f.lados) : 0;
    const ladosTxt = esqF === dirF ? `${pct(esqF)} laterais` : `${pct(esqF)} esq / ${pct(dirF)} dir`;
    const area = f ? `área segura ${f.formato}: ${pct(f.topo)} topo, ${pct(f.base)} base, ${ladosTxt}`
      : `área segura pulada: tela ${TELA.w}x${TELA.h} sem DADOS.formato`;
    const titulo = `  QA visual (texto cortado, ${area}, contraste 4,5:1)`;
    const NOMES = { corte: 'Corte', area: 'Área segura', contraste: 'Contraste' };
    const lista = [...achados.values()].sort((a, b) => Object.keys(NOMES).indexOf(a.tipo) - Object.keys(NOMES).indexOf(b.tipo));
    console.log(`${titulo}: ${lista.length ? `${lista.length} aviso(s)` : 'ok (0 avisos)'}`);
    for (const a of lista) {
      const textos = [...a.textos].map((x) => `"${x}"`);
      const quais = textos.slice(0, 3).join(', ') + (textos.length > 3 ? ` e mais ${textos.length - 3}` : '');
      const quando = [...a.tempos].sort((x, y) => x - y).map((t) => String(t).replace('.', ',') + ' s').join(', ');
      console.log(`    - ${NOMES[a.tipo]}: ${quais} ${a.onde}, em ${quando}`);
    }
  } else {
    const inicio = Number(opcao('inicio', 0));
    const fim = Math.min(Number(opcao('fim', DADOS.duracao)), DADOS.duracao);
    const trecho = opcao('inicio') || opcao('fim');
    const saida = resolve(opcao('saida', join(pastaCena, trecho ? `previa-${inicio}-${fim}.mp4` : 'previa.mp4')));

    let total = Math.round((fim - inicio) * fps);
    if (DADOS.video) {
      console.log(`  Extraindo quadros do vídeo base (${inicio}-${fim.toFixed(1)} s)...`);
      ffmpeg(['-ss', String(inicio), '-i', DADOS.video, '-t', String(fim - inicio), '-vf', escala, '-q:v', '2', join(tmp, 'v_%05d.jpg')]);
      total = readdirSync(tmp).filter((f) => f.startsWith('v_')).length;
    }

    // Partes em paralelo: sem --retomar, divide em `n` blocos contínuos em tmp.
    // Com --retomar (ou --cache), divide em blocos fixos de `--bloco` quadros (padrão 240) identificados
    // por hash SHA-256 dos arquivos da cena, pulando blocos já prontos se um render longo for interrompido
    // (adaptado de Leonxlnx/cinetic stage.py, licença MIT).
    const usarCache = args.includes('--retomar') || Boolean(opcao('cache'));
    const tamBloco = Math.max(30, Number(opcao('bloco', 240)));
    const n = Math.max(1, Math.min(processos, Math.ceil(total / 30)));
    const threadsFf = Math.max(1, Math.min(3, Math.floor(cpus / (n * 2))));
    const cod = escolherCodificador(threadsFf, Boolean(trecho));

    let dirPartes = tmp;
    let blocos;
    if (usarCache) {
      const h = createHash('sha256');
      h.update(JSON.stringify({ w: TELA.w, h: TELA.h, fps, inicio, fim, cod: cod.nome, tamBloco, luzReal: opcao('luz-real') ?? '' }));
      const extrasCena = readdirSync(pastaCena)
        .filter((f) => /\.(js|mjs|css|json)$/i.test(f))
        .sort()
        .map((f) => join(pastaCena, f));
      for (const arq of [pagina, ...extrasCena]) {
        if (existsSync(arq) && statSync(arq).isFile()) { h.update(arq); h.update(readFileSync(arq)); }
      }
      const chave = h.digest('hex').slice(0, 16);
      const raizCache = opcao('cache') ? resolve(opcao('cache')) : join(pastaCena, '.cache-render');
      dirPartes = join(raizCache, chave);
      mkdirSync(dirPartes, { recursive: true });
      blocos = [];
      for (let a = 0; a < total; a += tamBloco) {
        const b = Math.min(total, a + tamBloco);
        const nome = `bloco_${String(a).padStart(5, '0')}_${String(b).padStart(5, '0')}.mp4`;
        blocos.push({ a, b, arquivo: join(dirPartes, nome) });
      }
    } else {
      blocos = [...Array(n).keys()].map((p) => ({
        a: Math.floor(total * p / n),
        b: Math.floor(total * (p + 1) / n),
        arquivo: join(tmp, `parte_${p}.mp4`),
      }));
    }

    const prontos = usarCache ? blocos.filter((bl) => existsSync(bl.arquivo) && statSync(bl.arquivo).size > 1024) : [];
    const pendentes = usarCache ? blocos.filter((bl) => !prontos.includes(bl)) : blocos;
    console.log(`  Perfil: ${ramGb.toFixed(1)} GB RAM, ${cpus} threads -> ${n} processo(s), ${cod.nome}`);
    if (usarCache) console.log(`  Cache retomável (${dirPartes}): ${prontos.length}/${blocos.length} bloco(s) já prontos`);
    console.log(`  Renderizando ${pendentes.reduce((s, bl) => s + (bl.b - bl.a), 0)} quadro(s) em ${Math.min(n, Math.max(1, pendentes.length))} processo(s)...`);

    const t0 = Date.now();
    let feitos = prontos.reduce((s, bl) => s + (bl.b - bl.a), 0), ultimoAviso = feitos, proxIdx = 0;
    const workers = Math.min(n, pendentes.length);
    await Promise.all([...Array(workers).keys()].map(async (wIdx) => {
      const nav = wIdx === 0 ? browser : await chromium.launch({ args: GPU });
      if (wIdx) navegadores.push(nav);
      const pg = wIdx === 0 ? page : await abrir(nav);
      await pg.setViewportSize({ width: TELA.w, height: TELA.h });
      while (proxIdx < pendentes.length) {
        const bl = pendentes[proxIdx++];
        const destinoTmp = usarCache ? bl.arquivo + '.tmp.mp4' : bl.arquivo;
        const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-i', '-',
          '-vf', 'scale=out_color_matrix=bt709:out_range=tv,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
          ...cod.args, '-r', String(fps), destinoTmp],
        { stdio: ['pipe', 'inherit', 'inherit'] });
        const fechou = new Promise((r) => ff.on('close', r));
        for (let q = bl.a; q < bl.b; q++) {
          const img = await pintar(pg, inicio + q / fps, DADOS.video ? join(tmp, `v_${String(q + 1).padStart(5, '0')}.jpg`) : null, true);
          if (!ff.stdin.write(img)) await new Promise((r) => ff.stdin.once('drain', r));
          if (++feitos - ultimoAviso >= total / 10) { ultimoAviso = feitos; console.log(`  ${Math.round(100 * feitos / total)}%`); }
        }
        ff.stdin.end();
        if ((await fechou) !== 0) throw new Error(`o FFmpeg falhou ao codificar bloco ${bl.a}-${bl.b}`);
        if (usarCache) renameSync(destinoTmp, bl.arquivo);
      }
    }));

    // Verificação opcional de loop (--verificar-loop): compara primeiro e último quadro via FFmpeg PSNR/diff.
    if (args.includes('--verificar-loop')) {
      const f0 = join(tmp, 'loop_inicio.png'), f1 = join(tmp, 'loop_fim.png');
      writeFileSync(f0, await pintar(page, inicio, DADOS.video ? join(tmp, 'v_00001.jpg') : null, false));
      writeFileSync(f1, await pintar(page, fim, DADOS.video ? join(tmp, `v_${String(total).padStart(5, '0')}.jpg`) : null, false));
      const rLoop = spawnSync('ffmpeg', ['-v', 'info', '-i', f0, '-i', f1,
        '-lavfi', 'blend=all_mode=difference,signalstats', '-f', 'null', '-'], { encoding: 'utf8' });
      const yMax = (rLoop.stderr || '').match(/YMAX:\s*(\d+)/);
      const yAvg = (rLoop.stderr || '').match(/YAVG:\s*([\d.]+)/);
      if (yMax) {
        const maxD = Number(yMax[1]), avgD = yAvg ? Number(yAvg[1]) : 0;
        console.log(`  Loop: diferença máxima ${maxD}/255, média ${avgD.toFixed(2)}/255 (${maxD <= 15 ? 'fecha limpo' : 'revisar emenda'})`);
      }
    }

    // Áudio: voz do vídeo base (se houver) + efeitos sonoros + música (--musica).
    // Sem voz com música: ganho estático único (-16 LUFS via ebur128) + limitador com oversampling 4x (192 kHz),
    // preservando a dinâmica de intros calmas e segurando picos inter-sample do AAC (adaptado de Leonxlnx/cinetic, MIT).
    // Com voz, quem cuida da normalização é o 06/10; aqui entra só o limitador 4x na soma.
    writeFileSync(join(tmp, 'partes.txt'), blocos.map((bl) => `file '${bl.arquivo.replace(/\\/g, '/').replace(/'/g, "'\\''")}'`).join('\n'));
    const videoConcat = join(tmp, 'video_concat.mp4');
    ffmpeg(['-f', 'concat', '-safe', '0', '-i', join(tmp, 'partes.txt'), '-c:v', 'copy', videoConcat]);
    const offsetVideo = inicioStreamVideo(videoConcat);

    const entradas = [];
    if (DADOS.audio) entradas.push('-ss', String(inicio), '-t', String(fim - inicio), '-i', DADOS.audio);
    const cues = args.includes('--sem-sfx') ? [] : CUES.filter((c) => c.t >= inicio && c.t < fim);
    if (cues.length) {
      writeFileSync(join(tmp, 'sfx.wav'), sintetizar(cues.map((c) => ({ ...c, t: c.t - inicio })), fim - inicio));
      entradas.push('-i', join(tmp, 'sfx.wav'));
    }
    if (opcao('musica')) entradas.push('-ss', String(inicio), '-t', String(fim - inicio), '-i', resolve(opcao('musica')));
    const nAudio = entradas.filter((x) => x === '-i').length;

    const durTrecho = fim - inicio;
    const argsOffset = offsetVideo ? ['-itsoffset', offsetVideo.toFixed(6)] : [];
    let audioFinalArgs;
    if (!nAudio) {
      audioFinalArgs = [...argsOffset, '-f', 'lavfi', '-t', String(durTrecho), '-i', 'anullsrc=r=48000:cl=stereo', '-map', '0:v', '-map', '1:a'];
    } else if (!DADOS.audio && opcao('musica')) {
      const mixCru = join(tmp, 'mix_cru.wav');
      const rotulosMix = [...Array(nAudio).keys()].map((i) => `[${i}:a]`).join('');
      ffmpeg([...entradas, '-filter_complex', `${rotulosMix}amix=inputs=${nAudio}:duration=longest:normalize=0,aresample=48000[m]`,
        '-map', '[m]', '-t', String(durTrecho), '-c:a', 'pcm_f32le', mixCru]);
      const med = medirEbur128(mixCru);
      const ganho = med.lufs !== null && med.lufs > -60 ? Math.max(-20, Math.min(20, -16.0 - med.lufs)) : 0;
      const filtroMaster = `volume=${ganho.toFixed(2)}dB,aresample=192000,alimiter=limit=0.74:attack=1:release=60:level=false,aresample=48000`;
      audioFinalArgs = [...argsOffset, '-i', mixCru, '-map', '0:v', '-map', '1:a', '-af', filtroMaster];
    } else {
      const rotulos = [...Array(nAudio).keys()].map((i) => `[${i + 1}:a]`).join('');
      const entradasAlinhadas = [];
      for (const item of entradas) {
        if (item === '-i' && argsOffset.length) entradasAlinhadas.push(...argsOffset);
        entradasAlinhadas.push(item);
      }
      // Sem voz e sem música, só efeitos: ganho fixo, para manter a proporção relativa entre sons discretos e fortes.
      const final = DADOS.audio
        ? (nAudio > 1 ? ',aresample=192000,alimiter=limit=0.84:attack=1:release=60:level=false,aresample=48000' : '')
        : ',volume=1.8,aresample=192000,alimiter=limit=0.80:attack=1:release=60:level=false,aresample=48000';
      audioFinalArgs = [...entradasAlinhadas, '-filter_complex', `${rotulos}amix=inputs=${nAudio}:duration=longest:normalize=0${final}[a]`, '-map', '0:v', '-map', '[a]'];
    }
    ffmpeg(['-i', videoConcat, ...audioFinalArgs,
      '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', String(durTrecho), '-movflags', '+faststart', saida]);
    console.log(`  ${total} quadros em ${((Date.now() - t0) / 1000).toFixed(0)} s, ${cues.length} efeito(s) sonoro(s) -> ${saida}`);
  }
} finally {
  await Promise.all([browser, ...navegadores].map((b) => b.close()));
  servidor.close();
  rmSync(tmp, { recursive: true, force: true });
}
