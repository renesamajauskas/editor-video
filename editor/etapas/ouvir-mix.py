"""Sala de audição A/B com loudness igualado e simulação de alto-falante de celular.

Permite comparar de ouvido, no navegador:
  - 2 a 6 opções de música ou mixagem sobre o MESMO vídeo (sem o viés do mais alto parecer melhor)
  - Modo "Alto-falante de celular" (mono 280 Hz a 6,4 kHz) para conferir clareza da voz e dos efeitos
  - Alternância instantânea entre mix completo e só efeitos (--efeitos) sem piscar a imagem
  - Cópia da decisão direto para o chat

Adaptado de Leonxlnx/cinetic (scripts/listen.py e assets/listen.html, licença MIT).

Uso (da pasta editor-video/ ou editor/etapas/):
    python editor/etapas/ouvir-mix.py mixA.mp4 mixB.mp4 -o videos/meu/previas/ouvir-mix
    python editor/etapas/ouvir-mix.py trilha1.wav trilha2.wav --video videos/meu/FINAL-motion.mp4 --celular -o pasta
    python editor/etapas/ouvir-mix.py videos/meu/FINAL-motion-com-musica.mp4 --celular --efeitos sfx.wav -o pasta
"""

import argparse
import html as html_lib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

TAXA = 48000
FILTRO_CELULAR = "pan=stereo|c0=.5*c0+.5*c1|c1=.5*c0+.5*c1,highpass=f=280,lowpass=f=6400"


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def info_midia(arquivo: Path) -> dict:
    r = rodar(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(arquivo)])
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe falhou em {arquivo}: {r.stderr.strip()}")
    meta = json.loads(r.stdout)
    streams = meta.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not a:
        raise ValueError(f"{arquivo.name} não tem faixa de áudio.")
    dur = float((v or a).get("duration") or meta.get("format", {}).get("duration") or 0.0)
    return {
        "tem_video": bool(v),
        "canais": int(a.get("channels", 2)),
        "duracao": dur,
    }


def medir_ebur128(arquivo: Path, cadeia: str = "anull") -> dict:
    cmd = ["ffmpeg", "-nostdin", "-v", "info", "-nostats", "-i", str(arquivo),
           "-map", "0:a:0", "-vn", "-af", f"{cadeia},ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    r = rodar(cmd)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg ebur128 falhou em {arquivo}: {r.stderr[-300:]}")
    resumo = r.stderr.rsplit("Summary:", 1)[-1]
    lufs = re.search(r"I:\s*(-?\d+\.?\d*)\s+LUFS", resumo)
    pico = re.search(r"Peak:\s*(-?\d+\.?\d*)\s+dBFS", resumo)
    if not (lufs and pico) or float(lufs[1]) <= -60.0:
        raise ValueError(f"Sem sinal audível utilizável em {arquivo.name}.")
    return {"lufs": float(lufs[1]), "pico": float(pico[1])}


def perfil_onda_e_mono(arquivo: Path, duracao: float, canais: int) -> tuple[list[list[int]], dict]:
    """Gera barras [pico, grave, agudo] para o player e mede pior perda em mono (100 ms)."""
    r = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(arquivo),
        "-t", f"{duracao:.6f}", "-map", "0:a:0", "-vn",
        "-ar", str(TAXA), "-ac", str(canais), "-f", "f32le", "-",
    ], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return [], {"em_s": 0.0, "perda_db": 0.0}
    bruto = np.frombuffer(r.stdout, "<f4")
    n = (len(bruto) // canais) * canais
    x = bruto[:n].reshape(-1, canais)
    if len(x) < TAXA // 10:
        return [], {"em_s": 0.0, "perda_db": 0.0}

    # Perda de fase em mono (blocos de 100 ms)
    bloco = TAXA // 10
    sec = x[:(len(x) // bloco) * bloco].reshape(-1, bloco, canais)
    st = (sec ** 2).mean(axis=(1, 2))
    mn = (sec.mean(axis=2) ** 2).mean(axis=1)
    perda = 10.0 * np.log10((st + 1e-16) / (mn + 1e-16))
    eleg = np.where(st > max(1e-6, float(st.max()) * 0.001), perda, 0.0)
    pos = int(np.argmax(eleg))
    mono_info = {"em_s": round(pos / 10.0, 2), "perda_db": round(float(eleg[pos]), 2)}

    # Barras espectrais (pico + graves <180 Hz + agudos >=2500 Hz)
    bins = max(80, min(600, round(duracao * 24)))
    passo = max(1, len(x) // bins)
    barras = []
    for k in range(bins):
        seg = x[k * passo:min(len(x), (k + 1) * passo)]
        if not len(seg):
            continue
        p = float(np.max(np.abs(seg)))
        p_norm = max(0.0, min(1.0, 1.0 + 20.0 * np.log10(p + 1e-8) / 58.0))
        m = seg.mean(axis=1)
        win = np.hanning(len(m)).astype(np.float32)
        spec = np.abs(np.fft.rfft(m * win)) ** 2
        hz = np.fft.rfftfreq(len(m), 1.0 / TAXA)
        tot = float(spec.sum()) + 1e-12
        grave = float(spec[hz < 180].sum()) / tot
        agudo = float(spec[hz >= 2500].sum()) / tot
        barras.append([int(round(p_norm * 255)), int(round(min(1.0, grave) * 255)), int(round(min(1.0, agudo) * 255))])
    return barras, mono_info


def preparar_faixas(arquivos: list[Path], video_base: Path | None, pasta: Path, *,
                    alvo_lufs: float = -18.0, celular: bool = False,
                    efeitos_stem: Path | None = None, cego: bool = False) -> list[dict]:
    """Gera cópias niveladas por ganho constante (até 3 passadas EBU R128) prontas para troca sem piscar."""
    pasta.mkdir(parents=True, exist_ok=True)
    if video_base:
        duracao = info_midia(video_base)["duracao"]
    else:
        duracao = min(info_midia(a)["duracao"] for a in arquivos)

    itens = []
    for idx, arq in enumerate(arquivos):
        inf = info_midia(arq)
        base_cadeia = f"aresample={TAXA}"
        if inf["canais"] == 1:
            base_cadeia += ",pan=stereo|c0=c0|c1=c0"
        base_cadeia += f",apad,atrim=duration={duracao:.6f}"
        for modo_cel in ([False, True] if celular else [False]):
            cadeia = base_cadeia + ("," + FILTRO_CELULAR if modo_cel else "")
            inicial = medir_ebur128(arq, cadeia)
            alvo_lufs = min(alvo_lufs, inicial["lufs"] - inicial["pico"] - 2.0)
            itens.append((arq, idx, modo_cel, cadeia, inicial, inf["tem_video"]))

    correcoes = [0.0] * len(itens)
    faixas = []
    for _ in range(3):
        faixas = []
        for k, (arq, idx, modo_cel, cadeia, inicial, tem_vid_orig) in enumerate(itens):
            letra = chr(65 + idx)
            chave = f"{letra.lower()}{'-celular' if modo_cel else ''}"
            tem_video = bool(video_base) or tem_vid_orig
            ext = ".mp4" if tem_video else ".wav"
            dst = pasta / (chave + ext)
            ganho = alvo_lufs - inicial["lufs"] + correcoes[k]

            cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(arq)]
            if video_base:
                cmd += ["-i", str(video_base), "-map", "1:v:0", "-map", "0:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]
            elif tem_vid_orig:
                cmd += ["-map", "0:v:0", "-map", "0:a:0",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart"]
            else:
                cmd += ["-map", "0:a:0", "-c:a", "pcm_s16le"]
            cmd += ["-af", f"{cadeia},volume={ganho:.4f}dB", "-ar", str(TAXA), str(dst)]
            r = rodar(cmd)
            if r.returncode != 0:
                raise RuntimeError(f"FFmpeg falhou ao gerar {dst.name}: {r.stderr}")

            med = medir_ebur128(dst)
            onda, mono_info = perfil_onda_e_mono(dst, duracao, 2)
            rotulo_base = f"Opção {letra}" if cego else f"{letra} · {arq.stem}"
            rotulo = rotulo_base + (" (Celular mono)" if modo_cel else "")
            faixas.append({
                "id": chave,
                "titulo": rotulo,
                "origem": arq.name,
                "src": dst.name,
                "tem_video": tem_video,
                "celular": modo_cel,
                "duracao": round(duracao, 3),
                "lufs": round(med["lufs"], 2),
                "pico": round(med["pico"], 2),
                "ganho_db": round(ganho, 2),
                "lufs_original": round(inicial["lufs"], 2),
                "mono": mono_info,
                "onda": onda,
            })

        pico_max = max(f["pico"] for f in faixas)
        desvio_max = max(abs(f["lufs"] - alvo_lufs) for f in faixas)
        if pico_max <= -1.0 and desvio_max <= 0.35:
            break
        for k, f in enumerate(faixas):
            correcoes[k] += alvo_lufs - f["lufs"]
        alvo_lufs -= max(0.0, pico_max + 1.4)

    # Stem opcional "Só efeitos" pareado ao mesmo vídeo (sem alterar ganho)
    if efeitos_stem and efeitos_stem.is_file():
        vid_ref = video_base or next((a for a in arquivos if info_midia(a)["tem_video"]), None)
        if vid_ref:
            dst_fx = pasta / "so-efeitos.mp4"
            cmd = [
                "ffmpeg", "-nostdin", "-y", "-v", "error", "-i", str(vid_ref), "-i", str(efeitos_stem),
                "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                "-af", f"aresample={TAXA},apad,atrim=duration={duracao:.6f}", "-movflags", "+faststart", str(dst_fx),
            ]
            r = rodar(cmd)
            if r.returncode == 0 and dst_fx.is_file():
                med_fx = medir_ebur128(dst_fx)
                onda_fx, mono_fx = perfil_onda_e_mono(dst_fx, duracao, 2)
                faixas.append({
                    "id": "so-efeitos",
                    "titulo": "Só efeitos (stem)",
                    "origem": efeitos_stem.name,
                    "src": dst_fx.name,
                    "tem_video": True,
                    "celular": False,
                    "duracao": round(duracao, 3),
                    "lufs": round(med_fx["lufs"], 2),
                    "pico": round(med_fx["pico"], 2),
                    "ganho_db": 0.0,
                    "lufs_original": round(med_fx["lufs"], 2),
                    "mono": mono_fx,
                    "onda": onda_fx,
                })
    return faixas


def gerar_html(faixas: list[dict], titulo: str, cego: bool) -> str:
    dados_json = json.dumps({"titulo": titulo, "cego": cego, "faixas": faixas}, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    titulo_esc = html_lib.escape(titulo)
    return f"""<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo_esc}</title>
<style>
  :root {{ --bg:#0b0d10; --card:#14171d; --line:#262b35; --text:#eef0f4; --muted:#959daa; --accent:#43c07a; --warn:#f0a646; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:14px/1.45 system-ui,'Segoe UI',sans-serif; background:var(--bg); color:var(--text); padding:20px; }}
  .wrap {{ max-width:980px; margin:0 auto; display:flex; flex-direction:column; gap:16px; }}
  h1 {{ margin:0; font-size:20px; }}
  .sub {{ margin:2px 0 0; color:var(--muted); font-size:13px; }}
  .palco {{ display:grid; grid-template-columns:minmax(220px,320px) 1fr; gap:18px; align-items:start; }}
  @media (max-width:740px) {{ .palco {{ grid-template-columns:1fr; }} }}
  .video-wrap {{ position:relative; background:#000; border:1px solid var(--line); border-radius:12px; overflow:hidden; aspect-ratio:9/16; max-height:520px; margin:0 auto; width:100%; }}
  .video-wrap video, .video-wrap canvas {{ position:absolute; inset:0; width:100%; height:100%; object-fit:contain; }}
  #still {{ pointer-events:none; opacity:0; transition:opacity .05s; }}
  #still.ativo {{ opacity:1; }}
  .painel {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:12px; }}
  .faixas {{ display:flex; flex-wrap:wrap; gap:8px; }}
  .bt {{ background:#1d222b; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:8px 12px; cursor:pointer; font:600 13px/1.2 inherit; }}
  .bt:hover {{ border-color:#4c5669; }}
  .bt.ativo {{ background:var(--accent); border-color:var(--accent); color:#07190f; }}
  .bt.pri {{ background:#2563eb; border-color:#2563eb; color:#fff; }}
  canvas#onda {{ width:100%; height:72px; background:#0d1015; border:1px solid var(--line); border-radius:8px; cursor:pointer; display:block; }}
  .controles {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; }}
  .tempo {{ font:13px/1 ui-monospace,Consolas,monospace; color:var(--muted); margin-left:auto; }}
  .meta {{ font:12px/1.5 ui-monospace,Consolas,monospace; color:var(--muted); background:#0e1116; padding:10px 12px; border-radius:8px; border:1px solid var(--line); }}
  .alerta {{ color:var(--warn); font-weight:700; }}
  .decisao {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; border-top:1px solid var(--line); padding-top:12px; }}
  select, input[type=text] {{ background:#0d1015; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:8px 10px; font:13px inherit; }}
  input[type=text] {{ flex:1; min-width:200px; }}
  .ok {{ color:var(--accent); font-weight:600; font-size:13px; }}
</style>
<body>
<div class="wrap">
  <div>
    <h1>{titulo_esc}</h1>
    <p class="sub">Todas as opções foram niveladas para o mesmo loudness integrado (ganho constante). Use <b>[</b> e <b>]</b> para alternar sem pausar, <b>Espaço</b> para tocar/pausar e <b>M</b> para mudo.</p>
  </div>
  <div class="palco">
    <div class="video-wrap" id="box-midia">
      <video id="vid" playsinline preload="auto"></video>
      <canvas id="still"></canvas>
    </div>
    <div class="painel">
      <div class="faixas" id="lista-faixas"></div>
      <canvas id="onda" width="600" height="72"></canvas>
      <div class="controles">
        <button class="bt ativo" id="bt-play">▶ Tocar</button>
        <button class="bt" id="bt-ini">⏮ 0s</button>
        <button class="bt" id="bt-mudo">Som</button>
        <button class="bt" id="bt-revelar" style="display:none">Revelar nomes</button>
        <span class="tempo" id="tempo">0,00 s / 0,00 s</span>
      </div>
      <div class="meta" id="meta"></div>
      <div class="decisao">
        <select id="escolha"></select>
        <input id="obs" type="text" placeholder="Observação ou ajuste (ex.: música 2 dB mais baixa na voz)...">
        <button class="bt pri" id="bt-copiar">Copiar escolha</button>
        <span class="ok" id="status"></span>
      </div>
    </div>
  </div>
</div>
<script>
const DADOS = {dados_json};
const vid = document.getElementById('vid');
const still = document.getElementById('still');
const onda = document.getElementById('onda');
const ctxOnda = onda.getContext('2d');
let idxAtual = 0, revelado = !DADOS.cego;

if (!DADOS.faixas.some(f => f.tem_video)) {{
  document.getElementById('box-midia').style.display = 'none';
  document.querySelector('.palco').style.gridTemplateColumns = '1fr';
}}
if (DADOS.cego) document.getElementById('bt-revelar').style.display = '';

function fmt(x) {{ return Number(x || 0).toFixed(2).replace('.', ','); }}

function renderLista() {{
  const cont = document.getElementById('lista-faixas');
  const sel = document.getElementById('escolha');
  const valorSel = sel.value;
  cont.innerHTML = ''; sel.innerHTML = '';
  DADOS.faixas.forEach((f, i) => {{
    const nome = revelado ? `${{f.titulo}} (${{f.origem}})` : f.titulo;
    const b = document.createElement('button');
    b.className = 'bt' + (i === idxAtual ? ' ativo' : '');
    b.textContent = nome;
    b.onclick = () => trocarFaixa(i);
    cont.appendChild(b);
    const o = document.createElement('option');
    o.value = f.origem + (f.celular ? ' [celular]' : '');
    o.textContent = 'Escolher: ' + nome;
    sel.appendChild(o);
  }});
  if (valorSel) sel.value = valorSel;
}}

function atualizarMeta() {{
  const f = DADOS.faixas[idxAtual];
  const monoAl = f.mono.perda_db >= 3
    ? `<span class="alerta">perda mono ${{f.mono.perda_db}} dB em ${{fmt(f.mono.em_s)}} s (risco de fase)</span>`
    : `mono ok (pior perda ${{f.mono.perda_db}} dB)`;
  document.getElementById('meta').innerHTML =
    `<b>${{revelado ? f.origem : f.titulo}}</b> · Loudness ${{f.lufs}} LUFS · Pico ${{f.pico}} dBTP` +
    (revelado ? ` · Original ${{f.lufs_original}} LUFS (ganho ${{f.ganho_db >= 0 ? '+' : ''}}${{f.ganho_db}} dB)` : '') +
    `<br>${{monoAl}}`;
}}

function desenharOnda() {{
  const f = DADOS.faixas[idxAtual], w = onda.width, h = onda.height;
  ctxOnda.clearRect(0, 0, w, h);
  const b = f.onda || [];
  if (!b.length) return;
  const bw = w / b.length;
  for (let i = 0; i < b.length; i++) {{
    const [amp, grave, agudo] = b[i];
    const alt = Math.max(2, h * 0.86 * Math.pow(amp / 255, 2.2));
    const r = Math.round(90 + (agudo / 255) * 145);
    const g = Math.round(135 + (grave / 255) * 55);
    const bl = Math.round(145 + (grave / 255) * 105);
    ctxOnda.fillStyle = `rgb(${{r}},${{g}},${{bl}})`;
    ctxOnda.fillRect(i * bw, (h - alt) / 2, Math.max(1, bw - 0.5), alt);
  }}
  const x = (vid.currentTime / Math.max(0.1, f.duracao)) * w;
  ctxOnda.fillStyle = '#43c07a';
  ctxOnda.fillRect(x - 1, 0, 2, h);
}}

function congelarQuadro() {{
  if (!vid.videoWidth || !vid.videoHeight) return;
  still.width = vid.videoWidth; still.height = vid.videoHeight;
  still.getContext('2d').drawImage(vid, 0, 0);
  still.classList.add('ativo');
}}

function trocarFaixa(novoIdx) {{
  novoIdx = (novoIdx + DADOS.faixas.length) % DADOS.faixas.length;
  const estavaTocando = !vid.paused;
  const t = vid.currentTime || 0;
  if (DADOS.faixas[idxAtual].tem_video && DADOS.faixas[novoIdx].tem_video) congelarQuadro();
  idxAtual = novoIdx;
  const f = DADOS.faixas[idxAtual];
  vid.src = f.src;
  const liberar = () => {{
    requestAnimationFrame(() => requestAnimationFrame(() => still.classList.remove('ativo')));
  }};
  vid.onloadeddata = () => {{
    vid.currentTime = Math.min(t, Math.max(0, (vid.duration || f.duracao) - 0.02));
    if (estavaTocando) vid.play().catch(() => {{}});
    liberar();
  }};
  renderLista(); atualizarMeta(); desenharOnda();
}}

function laco() {{
  const f = DADOS.faixas[idxAtual];
  document.getElementById('tempo').textContent = `${{fmt(vid.currentTime)}} s / ${{fmt(f.duracao)}} s`;
  desenharOnda();
  requestAnimationFrame(laco);
}}

document.getElementById('bt-play').onclick = () => {{
  if (vid.paused) vid.play().catch(() => {{}}); else vid.pause();
}};
vid.onplay = () => {{ document.getElementById('bt-play').textContent = '⏸ Pausar'; }};
vid.onpause = () => {{ document.getElementById('bt-play').textContent = '▶ Tocar'; }};
document.getElementById('bt-ini').onclick = () => {{ vid.currentTime = 0; }};
document.getElementById('bt-mudo').onclick = () => {{
  vid.muted = !vid.muted;
  document.getElementById('bt-mudo').textContent = vid.muted ? 'Mudo' : 'Som';
}};
document.getElementById('bt-revelar').onclick = () => {{
  revelado = !revelado;
  document.getElementById('bt-revelar').textContent = revelado ? 'Ocultar nomes' : 'Revelar nomes';
  renderLista(); atualizarMeta();
}};
onda.onclick = (e) => {{
  const r = onda.getBoundingClientRect();
  const frac = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
  vid.currentTime = frac * DADOS.faixas[idxAtual].duracao;
}};
document.getElementById('bt-copiar').onclick = () => {{
  const esc = document.getElementById('escolha').value;
  const obs = document.getElementById('obs').value.trim();
  const txt = `Escolha de mix/música: ${{esc}}` + (obs ? `\\nAjuste: ${{obs}}` : '');
  navigator.clipboard.writeText(txt).then(() => {{
    document.getElementById('status').textContent = 'Copiado! Cole no chat.';
    setTimeout(() => document.getElementById('status').textContent = '', 3000);
  }});
}};
document.addEventListener('keydown', (e) => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  if (e.key === ' ') {{ e.preventDefault(); document.getElementById('bt-play').click(); }}
  else if (e.key === '[') trocarFaixa(idxAtual - 1);
  else if (e.key === ']') trocarFaixa(idxAtual + 1);
  else if (e.key === 'm' || e.key === 'M') document.getElementById('bt-mudo').click();
}});

trocarFaixa(0);
requestAnimationFrame(laco);
</script>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Gera sala de audição A/B com loudness igualado e simulação de alto-falante de celular.")
    parser.add_argument("arquivos", nargs="+", type=Path, help="Vídeos ou áudios alinhados para comparar (1 a 6)")
    parser.add_argument("-o", "--saida", type=Path, required=True, help="Pasta de saída onde será criado index.html")
    parser.add_argument("--video", type=Path, help="Vídeo H.264 único para parear com arquivos só de áudio")
    parser.add_argument("--efeitos", type=Path, help="Stem WAV só dos efeitos sonoros para alternar contra o mix")
    parser.add_argument("--celular", action="store_true", help="Inclui cópia mono 280 Hz - 6,4 kHz (alto-falante de celular)")
    parser.add_argument("--cego", action="store_true", help="Oculta os nomes dos arquivos até clicar em Revelar")
    parser.add_argument("--alvo", type=float, default=-18.0, help="Teto de loudness em LUFS para a comparação (padrão: -18)")
    parser.add_argument("--titulo", default="Sala de audição A/B", help="Título da página")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado no PATH.")
    if len(args.arquivos) == 1 and not args.celular and not args.efeitos:
        sys.exit("Informe pelo menos 2 arquivos, ou 1 arquivo com --celular ou --efeitos.")
    arquivos = [a.resolve(strict=True) for a in args.arquivos]
    vid = args.video.resolve(strict=True) if args.video else None
    fx = args.efeitos.resolve(strict=True) if args.efeitos else None

    out = args.saida.resolve()
    faixas = preparar_faixas(arquivos, vid, out, alvo_lufs=args.alvo, celular=args.celular, efeitos_stem=fx, cego=args.cego)
    (out / "index.html").write_text(gerar_html(faixas, args.titulo, args.cego), encoding="utf-8")
    (out / "guia.json").write_text(json.dumps(faixas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for f in faixas:
        print(f"  {f['titulo']:28s} {f['lufs']:6.1f} LUFS | pico {f['pico']:5.1f} dBTP | mono perda {f['mono']['perda_db']:.2f} dB")
    print(f"  Sala de audição -> {out / 'index.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
