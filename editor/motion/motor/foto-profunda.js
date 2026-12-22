// Foto parada com profundidade: uma câmera virtual se move dentro da foto, e o que está perto anda mais que o fundo.
// Script clássico, carregado depois do motor.js e do modelos.js. Guia de uso: editor/docs/motion/foto-profunda.md.
//
//   montar({ modelos: [fotoProfunda({ ini: 0, fim: 5, foto: 'mesa.jpg', movimento: 'aproximar', alvo: [0.6, 0.35] })] })
//
// O mapa de profundidade (<foto>-prof.png) sai de profundidade/gerar.mjs. Como no resto do motor, cada quadro é função
// pura do tempo. Adaptado do depthshot.js do repositório cinematic-skills (AustinZ21), licença MIT:
// Copyright (c) AustinZ21. O aviso completo da licença está em profundidade/LICENCA-cinematic-skills.txt.

// Conferido em fotos de teste. Acima disso não foi aprovado: as bordas tendem a esticar.
const DOSE_LIMITE = 1;
const PROF_FORCA = 0.09, PROF_LADO = 0.025, PROF_ZOOM = [0.10, 0.26];

const PROF_VERT = `#version 300 es
in vec2 p; out vec2 uv;
void main() { uv = vec2(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5); gl_Position = vec4(p, 0.0, 1.0); }`;

// Para cada ponto da tela, desce do mais perto para o fundo até encostar na foto: quem está na frente cobre quem está
// atrás, e a borda sai limpa. Os 6 sub-quadros de desfoque de movimento são somados em float32 no próprio shader,
// evitando faixas (banding) de acumulação em 8 bits em céus e degradês lisos.
const PROF_FRAG = `#version 300 es
precision highp float;
in vec2 uv; out vec4 cor;
uniform sampler2D foto, prof;
uniform vec2 centros[6], corte0, corteT;
uniform float zooms[6], forcas[6], lados[6];
uniform float foco, aspecto;
vec2 naFoto(vec2 s) { return corte0 + s * corteT; }
vec2 volta(float d, vec2 centro, float lado, float zoom, float forca) {
  vec2 v = vec2((uv.x - 0.5) * aspecto, uv.y - 0.5) - vec2(lado, 0.0) * (d - foco);
  v /= zoom * (1.0 + forca * (d - foco));
  return centro + vec2(v.x / aspecto, v.y);
}
void main() {
  vec3 acum = vec3(0.0);
  for (int k = 0; k < 6; k++) {
    vec2 centro = centros[k];
    float zoom = zooms[k], forca = forcas[k], lado = lados[k];
    float fora = 1.0, dentro = 0.0;
    for (int i = 0; i <= 48; i++) {
      float d = 1.0 - float(i) / 48.0;
      if (texture(prof, naFoto(volta(d, centro, lado, zoom, forca))).r >= d) { dentro = d; break; }
      fora = d;
    }
    for (int i = 0; i < 6; i++) {
      float d = 0.5 * (fora + dentro);
      if (texture(prof, naFoto(volta(d, centro, lado, zoom, forca))).r >= d) dentro = d; else fora = d;
    }
    acum += texture(foto, naFoto(volta(dentro, centro, lado, zoom, forca))).rgb;
  }
  cor = vec4(acum / 6.0, 1.0);
}`;

// foto, profundidade: caminhos (padrão da profundidade: <foto>-prof.png)
// movimento: 'aproximar' | 'afastar' | 'lado'      dose: 0 a 1 (1 = limite testado)
// alvo: [x, y] na tela, de 0 a 1: para onde a câmera vai (o rosto, o prato)
// corte: [x, y] de 0 a 1: que parte da foto fica quando ela é mais larga ou mais alta que a tela
// foco: profundidade que fica parada (0 = fundo, 1 = perto); padrão: a do alvo
// chega: instante (segundos ou ['palavra', perto]) em que o movimento principal termina; depois só deriva leve
// naFrente: true põe a foto por cima dos elementos da cena; padrão: atrás deles, logo depois do vídeo base
function fotoProfunda({ ini = 0, fim = null, foto, profundidade = null, movimento = 'aproximar', dose = 1, alvo = [0.5, 0.4],
                        corte = [0.5, 0.5], foco = null, chega = null, entrada = 0, saida = 0, naFrente = false }) {
  const MOVIMENTOS = ['aproximar', 'afastar', 'lado'];
  if (!foto) throw new Error('fotoProfunda: falta a foto');
  if (!MOVIMENTOS.includes(movimento)) throw new Error(`fotoProfunda: movimento "${movimento}" não existe (${MOVIMENTOS.join(', ')})`);
  if (dose < 0 || dose > DOSE_LIMITE) console.warn(`fotoProfunda: dose ${dose} fora de 0 a ${DOSE_LIMITE}; as bordas podem quebrar`);
  const a = T(ini), b = fim === null ? DADOS.duracao : T(fim), c = chega === null ? null : T(chega);
  const { w: W, h: H } = TELA, SUB = 6, OBTURADOR = 0.5 / (DADOS.fps ?? 30);

  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  canvas.style.cssText = `position:absolute;left:0;top:0;width:${W}px;height:${H}px;display:none`;
  const tela = document.getElementById('tela'), base = document.getElementById('video');
  if (naFrente || !base) tela.appendChild(canvas); else base.after(canvas);

  const gl = canvas.getContext('webgl2', { alpha: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error('fotoProfunda: o navegador não abriu o WebGL2');
  const parte = (tipo, fonte) => {
    const s = gl.createShader(tipo); gl.shaderSource(s, fonte); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const prog = gl.createProgram();
  gl.attachShader(prog, parte(gl.VERTEX_SHADER, PROF_VERT));
  gl.attachShader(prog, parte(gl.FRAGMENT_SHADER, PROF_FRAG));
  gl.linkProgram(prog); gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const ap = gl.getAttribLocation(prog, 'p');
  gl.enableVertexAttribArray(ap); gl.vertexAttribPointer(ap, 2, gl.FLOAT, false, 0, 0);
  const U = (n) => gl.getUniformLocation(prog, n);
  const textura = (img, n, nome) => {
    gl.activeTexture(gl.TEXTURE0 + n); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, n ? gl.LINEAR : gl.LINEAR_MIPMAP_LINEAR);
    for (const e of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, e, gl.CLAMP_TO_EDGE);
    gl.uniform1i(U(nome), n);
  };
  const abrir = (url) => new Promise((ok, erro) => {
    const img = new Image();
    img.onload = () => ok(img);
    img.onerror = () => erro(new Error(`fotoProfunda: não abriu ${url}. O mapa sai de profundidade/gerar.mjs`));
    img.src = url;
  });

  let pronto = false, parado = foco;
  const carregar = Promise.all([abrir(foto), abrir(profundidade ?? foto.replace(/\.\w+$/, '-prof.png'))]).then(([f, p]) => {
    if (Math.abs(f.naturalWidth / f.naturalHeight - p.naturalWidth / p.naturalHeight) > 0.01)
      throw new Error('fotoProfunda: a foto e o mapa têm proporções diferentes; gere o mapa de novo');
    const af = f.naturalWidth / f.naturalHeight, at = W / H;
    const t = af > at ? [at / af, 1] : [1, af / at], o = [(1 - t[0]) * corte[0], (1 - t[1]) * corte[1]];
    textura(f, 0, 'foto'); textura(p, 1, 'prof');
    gl.uniform2f(U('corte0'), ...o); gl.uniform2f(U('corteT'), ...t); gl.uniform1f(U('aspecto'), at);
    if (parado === null) {
      const leitor = document.createElement('canvas'); leitor.width = leitor.height = 1;
      const g = leitor.getContext('2d'), n = Math.max(4, Math.round(p.naturalWidth * 0.04));
      g.drawImage(p, (o[0] + alvo[0] * t[0]) * p.naturalWidth - n / 2, (o[1] + alvo[1] * t[1]) * p.naturalHeight - n / 2, n, n, 0, 0, 1, 1);
      parado = g.getImageData(0, 0, 1, 1).data[0] / 255;
    }
    pronto = true;
  });
  window.PRONTO = window.PRONTO ? Promise.all([window.PRONTO, carregar]) : carregar;

  const macio = (x) => x * x * (3 - 2 * x), lim = (x) => Math.min(1, Math.max(0, x));
  // Nunca congela: sem "chega", anda o tempo todo; com "chega", 88% do caminho até a palavra e o resto em deriva.
  const andou = (t) => {
    const u = lim((t - a) / (b - a));
    return c === null ? 0.5 * u + 0.5 * macio(u) : 0.88 * macio(lim((t - a) / Math.max(0.1, c - a))) + 0.12 * u;
  };
  const camera = (t) => {
    const e = movimento === 'afastar' ? 1 - andou(t) : andou(t);
    const zoom = Math.exp(movimento === 'lado' ? PROF_ZOOM[0] : PROF_ZOOM[0] + (PROF_ZOOM[1] - PROF_ZOOM[0]) * e);
    const vao = Math.max(0, 0.5 - 0.5 / zoom - 0.02);                    // folga para a borda da foto nunca aparecer
    const centro = alvo.map((v) => 0.5 + Math.max(-vao, Math.min(vao, (v - 0.5) * 0.5)) * (movimento === 'lado' ? 0 : e));
    return { zoom, centro, forca: movimento === 'lado' ? 0 : PROF_FORCA * dose * e, lado: PROF_LADO * dose * (1 - 2 * e) };
  };

  const uCentros = new Float32Array(SUB * 2);
  const uZooms = new Float32Array(SUB), uForcas = new Float32Array(SUB), uLados = new Float32Array(SUB);
  return {
    seek(t) {
      const visivel = pronto && t >= a && t < b + saida;
      canvas.style.display = visivel ? 'block' : 'none';
      if (!visivel) return;
      canvas.style.opacity = Math.min(entrada ? lim((t - a) / entrada) : 1, saida ? 1 - lim((t - b) / saida) : 1);
      gl.uniform1f(U('foco'), parado);
      gl.disable(gl.BLEND);
      for (let k = 0; k < SUB; k++) {
        const q = camera(t + (k / (SUB - 1) - 0.5) * OBTURADOR);
        uCentros[k * 2] = q.centro[0]; uCentros[k * 2 + 1] = q.centro[1];
        uZooms[k] = q.zoom; uForcas[k] = q.forca; uLados[k] = q.lado;
      }
      gl.uniform2fv(U('centros'), uCentros);
      gl.uniform1fv(U('zooms'), uZooms);
      gl.uniform1fv(U('forcas'), uForcas);
      gl.uniform1fv(U('lados'), uLados);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    },
  };
}
