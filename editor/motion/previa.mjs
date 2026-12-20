// Prévia ao vivo de uma cena no navegador. Chamada por: node editor/motion/render.mjs <cena.html> --previa
//
// Sobe um servidor local (só nesta máquina, 127.0.0.1) que serve:
//   /                    a tela do player (previa.html), com a cena num iframe
//   /<caminho>           arquivos das pastas liberadas em raiz.mjs, com suporte a Range (o <video> precisa para pular no tempo)
//   /__midia?c=<arquivo> vídeo ou áudio de DADOS.video / DADOS.audio, citado no dados.js ou na cena
//   /__previa            dados da prévia (endereço da cena e tabela ZONAS do legenda.js)
//   /__sfx (POST)        sintetiza os efeitos sonoros da cena (window.CUES) num .wav, com o mesmo sfx.mjs do render
//   /__eventos           avisa o player quando algo muda na pasta da cena ou no motor (recarga automática)
// Nada é gravado em disco. Ctrl+C encerra.

import { spawn } from 'node:child_process';
import { createReadStream, readFileSync, readdirSync, statSync, watch } from 'node:fs';
import { createServer } from 'node:http';
import { basename, dirname, extname, isAbsolute, join, relative, resolve, sep } from 'node:path';
import { MOTION as motion, RAIZ as raiz, arquivoDoPedido, ehArquivo, liberado } from './raiz.mjs';
import { sintetizar } from './sfx.mjs';

const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream', '.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4',
  '.aac': 'audio/aac', '.mp4': 'video/mp4', '.mov': 'video/quicktime', '.webm': 'video/webm' };
const MIDIA = new Set(['.mp4', '.mov', '.webm', '.wav', '.mp3', '.m4a', '.aac']);

function servirArquivo(req, res, arquivo) {
  const tamanho = statSync(arquivo).size;
  const tipo = TIPOS[extname(arquivo).toLowerCase()] ?? 'application/octet-stream';
  const cabecalho = { 'Content-Type': tipo, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store' };
  const faixa = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? '');
  if (faixa) {
    let ini = faixa[1] === '' ? tamanho - Number(faixa[2]) : Number(faixa[1]);
    let fim = faixa[1] !== '' && faixa[2] !== '' ? Number(faixa[2]) : tamanho - 1;
    ini = Math.max(0, ini); fim = Math.min(fim, tamanho - 1);
    if (ini > fim) { res.writeHead(416, { 'Content-Range': `bytes */${tamanho}` }); res.end(); return; }
    res.writeHead(206, { ...cabecalho, 'Content-Range': `bytes ${ini}-${fim}/${tamanho}`, 'Content-Length': fim - ini + 1 });
    createReadStream(arquivo, { start: ini, end: fim }).pipe(res);
    return;
  }
  res.writeHead(200, { ...cabecalho, 'Content-Length': tamanho });
  createReadStream(arquivo).pipe(res);
}

export async function previa({ pagina, zonas, porta = 5190, abrir = true }) {
  if (!ehArquivo(pagina)) throw new Error('cena não encontrada: ' + pagina);
  if (!liberado(pagina)) throw new Error('a cena precisa estar na pasta do editor ou em Operacao/marketing: ' + pagina);
  const urlCena = '/' + relative(raiz, pagina).split(sep).join('/');
  const clientes = new Set();
  const barras = (s) => s.replace(/\\+/g, '/').toLowerCase();
  const citado = (arquivo) => ['dados.js', basename(pagina)].map((f) => join(dirname(pagina), f))
    .some((f) => ehArquivo(f) && barras(readFileSync(f, 'utf8')).includes(barras(arquivo)));

  const servidor = createServer((req, res) => {
    const url = new URL(req.url, 'http://x');
    const caminho = decodeURIComponent(url.pathname);
    try {
      if (caminho === '/' || caminho === '/index.html') return servirArquivo(req, res, join(motion, 'previa.html'));
      if (caminho === '/__previa') {
        res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
        res.end(JSON.stringify({ cena: urlCena, nome: relative(raiz, pagina).split(sep).join('/'), zonas }));
        return;
      }
      if (caminho === '/__eventos') {
        res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store', Connection: 'keep-alive' });
        res.write('retry: 1000\n\n');
        clientes.add(res);
        req.on('close', () => clientes.delete(res));
        return;
      }
      if (caminho === '/__sfx' && req.method === 'POST') {
        let corpo = '';
        req.on('data', (d) => { corpo += d; });
        req.on('end', () => {
          try {
            const { cues, duracao } = JSON.parse(corpo);
            const wav = sintetizar(cues, duracao);
            res.writeHead(200, { 'Content-Type': 'audio/wav', 'Content-Length': wav.length, 'Cache-Control': 'no-store' });
            res.end(wav);
          } catch (e) { res.writeHead(500); res.end(String(e.message)); }
        });
        return;
      }
      if (caminho === '/__midia') {
        // Só vídeo e áudio, por caminho absoluto, e só de pasta liberada ou citado pela própria cena.
        const pedido = url.searchParams.get('c') ?? '', arquivo = resolve(pedido);
        if (!isAbsolute(pedido) || !MIDIA.has(extname(arquivo).toLowerCase()) || !ehArquivo(arquivo) || !(liberado(arquivo) || citado(arquivo))) { res.writeHead(404); res.end(); return; }
        return servirArquivo(req, res, arquivo);
      }
      const arquivo = arquivoDoPedido(caminho);
      if (!arquivo) { res.writeHead(404); res.end(); return; }
      servirArquivo(req, res, arquivo);
    } catch (e) {
      if (!res.headersSent) res.writeHead(500);
      res.end(String(e.message));
    }
  });

  // Porta fixa (endereço fácil de lembrar); se estiver ocupada, outra livre.
  await new Promise((ok) => {
    servidor.once('error', () => servidor.listen(0, '127.0.0.1', ok));
    servidor.listen(porta, '127.0.0.1', ok);
  });
  const endereco = `http://127.0.0.1:${servidor.address().port}/`;

  // Recarga automática: qualquer arquivo salvo na pasta da cena (cena.html, dados.js, grade.js) ou no motor.
  // O Windows às vezes avisa mudança só porque o arquivo foi lido: só conta se a data de modificação mudou.
  const versoes = new Map();
  const versao = (f) => { try { const s = statSync(f); return s.isFile() ? `${s.mtimeMs}:${s.size}` : null; } catch { return null; } };
  const lembrar = (pasta, recursivo) => {
    for (const f of readdirSync(pasta, { recursive: recursivo })) versoes.set(join(pasta, f), versao(join(pasta, f)));
  };
  lembrar(dirname(pagina), false);
  lembrar(join(motion, 'motor'), true);
  let espera = null;
  const avisar = (pasta, arquivo, rotuloArq) => {
    if (!arquivo || /(^|[\\/])(previa.*\.mp4|folha.*\.jpg|.*\.tmp|.*~)$/i.test(arquivo)) return;   // saídas do render não contam
    const caminho = join(pasta, arquivo), v = versao(caminho);
    if (v === versoes.get(caminho)) return;
    versoes.set(caminho, v);
    arquivo = rotuloArq;
    clearTimeout(espera);
    espera = setTimeout(() => {
      console.log(`  Arquivo salvo (${arquivo ?? '?'}): recarregando a cena`);
      for (const c of clientes) c.write(`event: recarregar\ndata: ${JSON.stringify(arquivo ?? '')}\n\n`);
    }, 200);
  };
  const vigias = [watch(dirname(pagina), (_, f) => avisar(dirname(pagina), f, f)),
    watch(join(motion, 'motor'), { recursive: true }, (_, f) => avisar(join(motion, 'motor'), f, f && 'motor/' + f.split(sep).join('/')))];

  console.log(`  Prévia ao vivo de ${relative(raiz, pagina)}`);
  console.log(`  Abra no navegador: ${endereco}`);
  console.log('  Espaço: tocar/pausar. Setas: 1 quadro (com Shift: 1 s). G: grade da área segura. R: recarregar.');
  console.log('  Salvar a cena recarrega sozinho. Ctrl+C encerra.');
  if (abrir) {
    const [cmd, ...resto] = process.platform === 'win32' ? ['cmd', '/c', 'start', '""'] : [process.platform === 'darwin' ? 'open' : 'xdg-open'];
    spawn(cmd, [...resto, endereco], { stdio: 'ignore', detached: true, windowsVerbatimArguments: process.platform === 'win32' }).unref();
  }

  await new Promise((ok) => { process.once('SIGINT', ok); process.once('SIGTERM', ok); });
  for (const v of vigias) v.close();
  for (const c of clientes) c.end();
  servidor.close();
}
