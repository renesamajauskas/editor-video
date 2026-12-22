"""Estuda vídeos de referência lado a lado e testa a primeira impressão no mudo.

Dois modos práticos (adaptados de Leonxlnx/cinetic, scripts/study.py e assets/pair.html, licença MIT):
  1. --primeira-impressao: gera 01-abertura.png (16 quadros dos primeiros 6 s, sem rótulo nem legenda)
     e 01-resto.png (25 quadros do restante) para testar se o gancho se explica no mudo.
  2. --par INST_A INST_B: alinha dois vídeos (mesmo com FPS diferentes, ex.: 30 vs 60 fps) em torno
     do mesmo evento (em segundos ou quadros) e gera index.html interativo com:
       - Reprodução sincronizada quadro a quadro (0,25x / 0,5x / 1x) com áudio opcional (--som)
       - Gráfico espelhado de atividade visual (A em cima, B embaixo)
       - Seleção de retângulo sobre o texto/ação + tecla D para comparar movimento dentro vs. fora da caixa

Uso (da pasta editor-video/ ou editor/etapas/):
    python editor/etapas/estudar-referencia.py video.mp4 --primeira-impressao -o pasta_saida
    python editor/etapas/estudar-referencia.py ref.mp4 nosso.mp4 --par 2.4 2.1 --antes 0.5 --depois 0.9 --som -o pasta_saida
"""

import argparse
import base64
import html as html_lib
import json
import math
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def meta_video(arquivo: Path) -> dict:
    r = rodar([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,r_frame_rate,duration",
        "-show_entries", "format=duration", "-of", "json", str(arquivo),
    ])
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe falhou em {arquivo}: {r.stderr.strip()}")
    d = json.loads(r.stdout)
    v = d["streams"][0]
    try:
        fps = float(Fraction(v.get("avg_frame_rate") or v.get("r_frame_rate")))
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    dur = float(v.get("duration") or d.get("format", {}).get("duration") or 0.0)
    return {"w": int(v["width"]), "h": int(v["height"]), "fps": fps, "duracao": dur}


def _ler_quadros_rgb(arquivo: Path, largura: int, altura: int, inicio_s: float = 0.0, duracao_s: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-nostdin", "-v", "error"]
    if inicio_s > 0:
        cmd += ["-ss", f"{inicio_s:.6f}"]
    cmd += ["-i", str(arquivo)]
    if duracao_s is not None:
        cmd += ["-t", f"{duracao_s:.6f}"]
    cmd += [
        "-map", "0:v:0", "-vf", f"scale={largura}:{altura}:flags=area",
        "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"FFmpeg falhou ao decodificar {arquivo}: {r.stderr.decode('utf-8', 'replace')[-200:]}")
    tam = largura * altura * 3
    n = len(r.stdout) // tam
    return np.frombuffer(r.stdout[:n * tam], dtype=np.uint8).reshape(n, altura, largura, 3)


def primeira_impressao(arquivos: list[Path], saida: Path, lado_maior: int = 352) -> list[dict]:
    """Gera grades cegas (sem texto nem nome) para testar clareza da abertura no mudo."""
    saida.mkdir(parents=True, exist_ok=True)
    resumo = []
    for idx, arq in enumerate(arquivos, start=1):
        m = meta_video(arq)
        corte = min(6.0, m["duracao"] / 3.0)
        cap = cv2.VideoCapture(str(arq))
        if not cap.isOpened():
            raise RuntimeError(f"Não abri {arq}")
        escala = lado_maior / max(1, max(m["w"], m["h"]))
        cw = max(2, round(m["w"] * escala))
        ch = max(2, round(m["h"] * escala))

        def montar_grade(tempos: list[float], cols: int, destino: Path):
            linhas = math.ceil(len(tempos) / cols)
            borda = 4
            img = Image.new("RGB", (cols * (cw + borda) + borda, linhas * (ch + borda) + borda), (18, 20, 24))
            for k, t in enumerate(tempos):
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, round(t * m["fps"])))
                ok, frame = cap.read()
                if not ok:
                    continue
                mini = cv2.resize(frame, (cw, ch), interpolation=cv2.INTER_AREA)
                pil = Image.fromarray(np.ascontiguousarray(mini[:, :, ::-1]))
                x = borda + (k % cols) * (cw + borda)
                y = borda + (k // cols) * (ch + borda)
                img.paste(pil, (x, y))
            img.save(destino)

        t_abre = [corte * (i + 0.5) / 16.0 for i in range(16)]
        t_resto = [corte + max(0.01, m["duracao"] - corte) * (i + 0.5) / 25.0 for i in range(25)]
        arq_abre = saida / f"{idx:02d}-abertura.png"
        arq_resto = saida / f"{idx:02d}-resto.png"
        montar_grade(t_abre, 4, arq_abre)
        montar_grade(t_resto, 5, arq_resto)
        cap.release()
        resumo.append({
            "indice": idx,
            "arquivo": arq.name,
            "duracao_s": round(m["duracao"], 3),
            "corte_abertura_s": round(corte, 3),
            "abertura": arq_abre.name,
            "resto": arq_resto.name,
        })
    (saida / "tempos.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return resumo


def _dim_preview(w: int, h: int, lado_max: int = 360) -> tuple[int, int]:
    s = min(1.0, lado_max / max(1, max(w, h)))
    pw = max(12, (round(w * s) // 6) * 6)
    ph = max(12, (round(h * s) // 6) * 6)
    return pw, ph


def _metricas_blocos(quadros: np.ndarray) -> tuple[list[float], list[list[float] | None], list[str], int, int]:
    """Calcula fração de mudança por passo, centroide e mapa 6x6 em base64 para caixa interativa."""
    n, h, w, _ = quadros.shape
    tw, th = w // 6, h // 6
    areas, centros, mapas = [0.0], [None], [base64.b64encode(bytes(tw * th)).decode("ascii")]
    q16 = quadros.astype(np.int16)
    for i in range(1, n):
        mudou = np.max(np.abs(q16[i] - q16[i - 1]), axis=-1) >= 22
        areas.append(round(float(mudou.mean()), 5))
        ys, xs = np.nonzero(mudou)
        centros.append([round(float(xs.mean() / w), 4), round(float(ys.mean() / h), 4)] if len(xs) else None)
        blocos = mudou[:th * 6, :tw * 6].reshape(th, 6, tw, 6).sum(axis=(1, 3)).astype(np.uint8)
        mapas.append(base64.b64encode(blocos.tobytes()).decode("ascii"))
    return areas, centros, mapas, tw, th


def _extrair_som(arquivo: Path, inicio_s: float, duracao_s: float, destino: Path) -> bool:
    r = rodar([
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-ss", f"{inicio_s:.6f}", "-i", str(arquivo), "-t", f"{duracao_s:.6f}",
        "-vn", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", str(destino),
    ])
    return r.returncode == 0 and destino.is_file()


def montar_par(arq_a: Path, arq_b: Path, t_a: float, t_b: float, saida: Path, *,
               antes: float = 0.5, depois: float = 0.9, com_som: bool = False, lado_max: int = 360) -> dict:
    """Alinha dois clipes no instante zero relativo (mesmo com FPS diferentes) e monta o player HTML."""
    saida.mkdir(parents=True, exist_ok=True)
    ma, mb = meta_video(arq_a), meta_video(arq_b)
    antes_ef = min(antes, t_a, t_b)
    depois_ef = min(depois, max(0.05, ma["duracao"] - t_a), max(0.05, mb["duracao"] - t_b))
    dur = max(0.1, antes_ef + depois_ef)
    ini_a, ini_b = max(0.0, t_a - antes_ef), max(0.0, t_b - antes_ef)

    wa, ha = _dim_preview(ma["w"], ma["h"], lado_max)
    wb, hb = _dim_preview(mb["w"], mb["h"], lado_max)
    qa = _ler_quadros_rgb(arq_a, wa, ha, ini_a, dur)
    qb = _ler_quadros_rgb(arq_b, wb, hb, ini_b, dur)
    if not len(qa) or not len(qb):
        raise RuntimeError("Um dos trechos ficou sem quadros. Confira os tempos passados em --par.")

    # Linha do tempo unificada em microssegundos (lida com 30 fps vs 60 fps)
    ts_a = [round((i / ma["fps"] - antes_ef) * 1_000_000) for i in range(len(qa))]
    ts_b = [round((i / mb["fps"] - antes_ef) * 1_000_000) for i in range(len(qb))]
    todos = sorted(set(ts_a + ts_b))
    # Mescla instantes separados por <= 2 ms
    passos_us = []
    for u in todos:
        if not passos_us or u - passos_us[-1] > 2000:
            passos_us.append(u)
    passos_us = passos_us[:480]

    def indice_em(ts, u):
        idx = 0
        for k, v in enumerate(ts):
            if v <= u + 1000:
                idx = k
            else:
                break
        return idx

    areas_a, cent_a, map_a, tw_a, th_a = _metricas_blocos(qa)
    areas_b, cent_b, map_b, tw_b, th_b = _metricas_blocos(qb)

    # Exporta folhas PNG (8 pares por folha) para o navegador carregar sem precisar decodificar vídeo
    por_folha = 8
    folhas = []
    passos = []
    cel_h = max(ha, hb)
    borda = 4
    larg_par = wa + wb + borda * 3
    for i, u in enumerate(passos_us):
        ia, ib = indice_em(ts_a, u), indice_em(ts_b, u)
        folha_idx = i // por_folha
        slot = i % por_folha
        passos.append({
            "ms": round(u / 1000.0, 1),
            "folha": folha_idx,
            "slot": slot,
            "fa": ia,
            "fb": ib,
            "aa": areas_a[ia],
            "ab": areas_b[ib],
            "ca": cent_a[ia],
            "cb": cent_b[ib],
            "ma": map_a[ia],
            "mb": map_b[ib],
        })

    n_folhas = math.ceil(len(passos) / por_folha)
    for fi in range(n_folhas):
        grupo = passos[fi * por_folha:(fi + 1) * por_folha]
        folha_img = Image.new("RGB", (larg_par, len(grupo) * (cel_h + borda) + borda), (16, 18, 22))
        draw = ImageDraw.Draw(folha_img)
        for slot, p in enumerate(grupo):
            y0 = borda + slot * (cel_h + borda)
            if abs(p["ms"]) <= 17.0:
                draw.rectangle([0, y0 - 2, larg_par - 1, y0 + cel_h + 1], fill=(240, 166, 70))
            folha_img.paste(Image.fromarray(qa[p["fa"]]), (borda, y0 + (cel_h - ha) // 2))
            folha_img.paste(Image.fromarray(qb[p["fb"]]), (borda * 2 + wa, y0 + (cel_h - hb) // 2))
        nome_f = f"folha-{fi + 1:03d}.png"
        folha_img.save(saida / nome_f)
        folhas.append(nome_f)

    som_a = "som-a.m4a" if (com_som and _extrair_som(arq_a, ini_a, dur, saida / "som-a.m4a")) else None
    som_b = "som-b.m4a" if (com_som and _extrair_som(arq_b, ini_b, dur, saida / "som-b.m4a")) else None

    dados = {
        "a": {"nome": arq_a.name, "w": wa, "h": ha, "fps": round(ma["fps"], 2), "tw": tw_a, "th": th_a, "som": som_a},
        "b": {"nome": arq_b.name, "w": wb, "h": hb, "fps": round(mb["fps"], 2), "tw": tw_b, "th": th_b, "som": som_b},
        "cel_h": cel_h,
        "borda": borda,
        "antes_ms": round(antes_ef * 1000.0, 1),
        "folhas": folhas,
        "passos": passos,
    }
    (saida / "par.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (saida / "index.html").write_text(gerar_html_par(dados), encoding="utf-8")
    return dados


def gerar_html_par(dados: dict) -> str:
    bruto = json.dumps(dados, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    tit = html_lib.escape(f"{dados['a']['nome']} vs {dados['b']['nome']}")
    return f"""<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Comparador: {tit}</title>
<style>
  :root {{ --bg:#0b0d10; --card:#14171d; --line:#262b35; --text:#eef0f4; --muted:#969eaa; --a:#43c07a; --b:#8da2fb; --zero:#f0a646; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:14px/1.4 system-ui,'Segoe UI',sans-serif; background:var(--bg); color:var(--text); padding:16px; }}
  .wrap {{ max-width:1160px; margin:0 auto; display:flex; flex-direction:column; gap:12px; }}
  h1 {{ margin:0; font-size:18px; }}
  .sub {{ margin:0; color:var(--muted); font-size:13px; }}
  .pares {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
  @media (max-width:760px) {{ .pares {{ grid-template-columns:1fr; }} }}
  .lado {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px; display:flex; flex-direction:column; gap:8px; align-items:center; }}
  .cab {{ width:100%; display:flex; justify-content:space-between; font:600 12px/1.2 ui-monospace,Consolas,monospace; color:var(--muted); }}
  .cab .na {{ color:var(--a); }} .cab .nb {{ color:var(--b); }}
  canvas.vis {{ max-width:100%; max-height:460px; background:#000; border-radius:6px; cursor:crosshair; touch-action:none; }}
  .barra {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:12px; display:flex; flex-direction:column; gap:10px; }}
  canvas#graf {{ width:100%; height:84px; background:#0d1015; border:1px solid var(--line); border-radius:6px; cursor:pointer; display:block; }}
  .ctrl {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; }}
  .bt {{ background:#1d222b; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:7px 11px; cursor:pointer; font:600 12px/1.2 inherit; }}
  .bt.ativo {{ background:var(--a); border-color:var(--a); color:#061a0f; }}
  .info {{ margin-left:auto; font:12px/1.2 ui-monospace,Consolas,monospace; color:var(--muted); }}
</style>
<body>
<div class="wrap">
  <div>
    <h1>Comparador lado a lado: {tit}</h1>
    <p class="sub"><b>Espaço</b> tocar/pausar · <b>←/→</b> passo a passo · <b>0</b> ir para o evento alinhado · <b>Arraste</b> nos quadros para marcar área de texto e aperte <b>D</b> para medir dentro vs. fora da caixa.</p>
  </div>
  <div class="pares">
    <div class="lado">
      <div class="cab"><span class="na">A · <span id="na"></span></span><span id="ma"></span></div>
      <canvas id="ca" class="vis"></canvas>
    </div>
    <div class="lado">
      <div class="cab"><span class="nb">B · <span id="nb"></span></span><span id="mb"></span></div>
      <canvas id="cb" class="vis"></canvas>
    </div>
  </div>
  <div class="barra">
    <canvas id="graf" width="900" height="84"></canvas>
    <div class="ctrl">
      <button class="bt ativo" id="play">▶ Tocar</button>
      <button class="bt" id="zero">0 ms (evento)</button>
      <button class="bt" data-v="0.25">0,25x</button>
      <button class="bt" data-v="0.5">0,5x</button>
      <button class="bt ativo" data-v="1">1x</button>
      <button class="bt" id="modo">Medição: Quadro inteiro (D)</button>
      <button class="bt" id="centro">Centro de mudança: desligado</button>
      <button class="bt" id="som" style="display:none">Som: A</button>
      <span class="info" id="info"></span>
    </div>
  </div>
</div>
<script>
const D = {bruto};
const ca = document.getElementById('ca'), cb = document.getElementById('cb'), graf = document.getElementById('graf');
ca.width = D.a.w; ca.height = D.a.h; cb.width = D.b.w; cb.height = D.b.h;
document.getElementById('na').textContent = `${{D.a.nome}} (${{D.a.fps}} fps)`;
document.getElementById('nb').textContent = `${{D.b.nome}} (${{D.b.fps}} fps)`;

const imgs = D.folhas.map(src => {{ const im = new Image(); im.src = src; return im; }});
const decodificar = (b64, tw, th) => {{
  const bin = atob(b64), sat = new Uint32Array((th + 1) * (tw + 1));
  for (let y = 0; y < th; y++) {{
    let linha = 0;
    for (let x = 0; x < tw; x++) {{
      linha += bin.charCodeAt(y * tw + x);
      sat[(y + 1) * (tw + 1) + (x + 1)] = sat[y * (tw + 1) + (x + 1)] + linha;
    }}
  }}
  return sat;
}};
const satA = D.passos.map(p => decodificar(p.ma, D.a.tw, D.a.th));
const satB = D.passos.map(p => decodificar(p.mb, D.b.tw, D.b.th));

let boxA = null, boxB = null, modo = 0, mostrarCentro = false;
const MODOS = ['Quadro inteiro', 'Dentro da caixa', 'Fora da caixa'];
let idx = D.passos.findIndex(p => p.ms >= 0); if (idx < 0) idx = 0;
let tocando = false, vel = 1, tRef = 0, msRef = D.passos[idx].ms;

const somA = D.a.som ? new Audio(D.a.som) : null;
const somB = D.b.som ? new Audio(D.b.som) : null;
let ladoSom = somA ? 'a' : (somB ? 'b' : null);
if (ladoSom) {{
  const btSom = document.getElementById('som');
  btSom.style.display = '';
  btSom.textContent = 'Som: ' + ladoSom.toUpperCase();
  btSom.onclick = () => {{
    if (somA && somB) ladoSom = ladoSom === 'a' ? 'b' : (ladoSom === 'b' ? 'mudo' : 'a');
    else ladoSom = ladoSom === 'mudo' ? (somA ? 'a' : 'b') : 'mudo';
    btSom.textContent = 'Som: ' + ladoSom.toUpperCase();
    sincronizarSom();
  }};
}}

function somaCaixa(sat, tw, th, b) {{
  const x0 = Math.max(0, Math.min(tw, Math.floor(b.x0 / 6)));
  const y0 = Math.max(0, Math.min(th, Math.floor(b.y0 / 6)));
  const x1 = Math.max(x0 + 1, Math.min(tw, Math.ceil(b.x1 / 6)));
  const y1 = Math.max(y0 + 1, Math.min(th, Math.ceil(b.y1 / 6)));
  const s = tw + 1;
  const px = sat[y1 * s + x1] - sat[y0 * s + x1] - sat[y1 * s + x0] + sat[y0 * s + x0];
  const tot = (x1 - x0) * (y1 - y0) * 36;
  const totalTudo = sat[th * s + tw];
  const areaTudo = tw * th * 36;
  return {{ dentro: px / Math.max(1, tot), fora: (totalTudo - px) / Math.max(1, areaTudo - tot) }};
}}

function valorPasso(i, qual) {{
  const p = D.passos[i];
  const box = qual === 'a' ? boxA : boxB;
  if (modo === 0 || !box) return qual === 'a' ? p.aa : p.ab;
  const r = somaCaixa(qual === 'a' ? satA[i] : satB[i], D[qual].tw, D[qual].th, box);
  return modo === 1 ? r.dentro : r.fora;
}}

function desenharLado(cv, qual, p) {{
  const ctx = cv.getContext('2d'), im = imgs[p.folha];
  if (!im.complete) {{ im.onload = desenhar; return; }}
  const sx = qual === 'a' ? D.borda : D.borda * 2 + D.a.w;
  const sy = D.borda + p.slot * (D.cel_h + D.borda) + Math.floor((D.cel_h - D[qual].h) / 2);
  ctx.drawImage(im, sx, sy, D[qual].w, D[qual].h, 0, 0, D[qual].w, D[qual].h);
  const box = qual === 'a' ? boxA : boxB;
  if (box) {{
    ctx.strokeStyle = '#f0a646'; ctx.lineWidth = 2;
    ctx.strokeRect(box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0);
  }}
  const c = qual === 'a' ? p.ca : p.cb;
  if (mostrarCentro && c) {{
    ctx.fillStyle = '#f0a646';
    ctx.beginPath(); ctx.arc(c[0] * D[qual].w, c[1] * D[qual].h, 5, 0, Math.PI * 2); ctx.fill();
  }}
}}

function desenharGrafico() {{
  const ctx = graf.getContext('2d'), w = graf.width, h = graf.height, meio = h / 2;
  ctx.clearRect(0, 0, w, h);
  const va = D.passos.map((_, i) => valorPasso(i, 'a'));
  const vb = D.passos.map((_, i) => valorPasso(i, 'b'));
  const maxV = Math.max(0.05, ...va, ...vb);
  const bw = w / D.passos.length;
  for (let i = 0; i < D.passos.length; i++) {{
    const ha = (va[i] / maxV) * (meio - 4), hb = (vb[i] / maxV) * (meio - 4);
    ctx.fillStyle = i === idx ? '#fff' : '#43c07a';
    ctx.fillRect(i * bw, meio - ha, Math.max(1, bw - 0.5), ha);
    ctx.fillStyle = i === idx ? '#fff' : '#8da2fb';
    ctx.fillRect(i * bw, meio, Math.max(1, bw - 0.5), hb);
    if (Math.abs(D.passos[i].ms) <= 17) {{
      ctx.fillStyle = 'rgba(240,166,70,0.45)';
      ctx.fillRect(i * bw, 0, Math.max(2, bw), h);
    }}
  }}
}}

function desenhar() {{
  const p = D.passos[idx];
  desenharLado(ca, 'a', p); desenharLado(cb, 'b', p); desenharGrafico();
  document.getElementById('ma').textContent = `f${{p.fa}} · ${{(valorPasso(idx, 'a') * 100).toFixed(1)}}%`;
  document.getElementById('mb').textContent = `f${{p.fb}} · ${{(valorPasso(idx, 'b') * 100).toFixed(1)}}%`;
  document.getElementById('info').textContent = `${{p.ms >= 0 ? '+' : ''}}${{p.ms.toFixed(1)}} ms (passo ${{idx + 1}}/${{D.passos.length}})`;
}}

function habilitarArraste(cv, qual) {{
  let ini = null;
  const pos = (e) => {{
    const r = cv.getBoundingClientRect();
    return {{ x: (e.clientX - r.left) * cv.width / r.width, y: (e.clientY - r.top) * cv.height / r.height }};
  }};
  cv.onpointerdown = (e) => {{ ini = pos(e); cv.setPointerCapture(e.pointerId); }};
  cv.onpointermove = (e) => {{
    if (!ini) return;
    const p = pos(e);
    const b = {{ x0: Math.min(ini.x, p.x), y0: Math.min(ini.y, p.y), x1: Math.max(ini.x, p.x), y1: Math.max(ini.y, p.y) }};
    if (qual === 'a') boxA = b; else boxB = b;
    desenhar();
  }};
  cv.onpointerup = () => {{ ini = null; }};
}}
habilitarArraste(ca, 'a'); habilitarArraste(cb, 'b');

function sincronizarSom() {{
  for (const s of [somA, somB]) if (s) {{ s.pause(); s.playbackRate = vel; }}
  if (!tocando || !ladoSom || ladoSom === 'mudo') return;
  const ativo = ladoSom === 'a' ? somA : somB;
  if (!ativo) return;
  ativo.currentTime = Math.max(0, (D.passos[idx].ms + D.antes_ms) / 1000);
  ativo.play().catch(() => {{}});
}}

function laco() {{
  if (!tocando) return;
  const agoraMs = msRef + (performance.now() - tRef) * vel;
  if (agoraMs > D.passos[D.passos.length - 1].ms) {{
    idx = 0; msRef = D.passos[0].ms; tRef = performance.now(); sincronizarSom();
  }} else {{
    while (idx < D.passos.length - 1 && D.passos[idx + 1].ms <= agoraMs) idx++;
  }}
  desenhar();
  requestAnimationFrame(laco);
}}

document.getElementById('play').onclick = () => {{
  tocando = !tocando;
  document.getElementById('play').textContent = tocando ? '⏸ Pausar' : '▶ Tocar';
  if (tocando) {{ msRef = D.passos[idx].ms; tRef = performance.now(); sincronizarSom(); requestAnimationFrame(laco); }}
  else sincronizarSom();
}};
document.getElementById('zero').onclick = () => {{
  idx = Math.max(0, D.passos.findIndex(p => p.ms >= 0));
  msRef = D.passos[idx].ms; tRef = performance.now(); sincronizarSom(); desenhar();
}};
document.querySelectorAll('[data-v]').forEach(b => b.onclick = () => {{
  vel = Number(b.dataset.v);
  document.querySelectorAll('[data-v]').forEach(x => x.classList.toggle('ativo', x === b));
  msRef = D.passos[idx].ms; tRef = performance.now(); sincronizarSom();
}});
document.getElementById('modo').onclick = () => {{
  modo = (modo + 1) % 3;
  document.getElementById('modo').textContent = `Medição: ${{MODOS[modo]}} (D)`;
  desenhar();
}};
document.getElementById('centro').onclick = () => {{
  mostrarCentro = !mostrarCentro;
  document.getElementById('centro').textContent = `Centro de mudança: ${{mostrarCentro ? 'ligado' : 'desligado'}}`;
  desenhar();
}};
graf.onclick = (e) => {{
  const r = graf.getBoundingClientRect();
  idx = Math.max(0, Math.min(D.passos.length - 1, Math.floor((e.clientX - r.left) / r.width * D.passos.length)));
  msRef = D.passos[idx].ms; tRef = performance.now(); sincronizarSom(); desenhar();
}};
document.addEventListener('keydown', (e) => {{
  if (e.key === ' ') {{ e.preventDefault(); document.getElementById('play').click(); }}
  else if (e.key === 'ArrowLeft') {{ idx = Math.max(0, idx - 1); desenhar(); }}
  else if (e.key === 'ArrowRight') {{ idx = Math.min(D.passos.length - 1, idx + 1); desenhar(); }}
  else if (e.key === '0') document.getElementById('zero').click();
  else if (e.key === 'd' || e.key === 'D') document.getElementById('modo').click();
}});
desenhar();
</script>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Estuda vídeos de referência lado a lado e testa primeira impressão no mudo.")
    parser.add_argument("arquivos", nargs="+", type=Path, help="1 ou mais vídeos (.mp4) para estudar")
    parser.add_argument("-o", "--saida", type=Path, required=True, help="Pasta de saída")
    parser.add_argument("--primeira-impressao", action="store_true", help="Gera grades cegas (abertura + resto) sem legendas")
    parser.add_argument("--par", type=float, nargs=2, metavar=("SEG_A", "SEG_B"),
                        help="Alinha 2 vídeos nos segundos SEG_A e SEG_B e cria o comparador HTML")
    parser.add_argument("--antes", type=float, default=0.5, help="Segundos antes do evento no --par (padrão: 0,5)")
    parser.add_argument("--depois", type=float, default=0.9, help="Segundos depois do evento no --par (padrão: 0,9)")
    parser.add_argument("--som", action="store_true", help="Inclui o áudio dos trechos no --par")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado no PATH.")
    arquivos = [a.resolve(strict=True) for a in args.arquivos]
    saida = args.saida.resolve()

    if args.primeira_impressao:
        res = primeira_impressao(arquivos, saida)
        for item in res:
            print(f"  #{item['indice']:02d} {item['arquivo']} -> {item['abertura']} (0-{item['corte_abertura_s']:.1f}s) e {item['resto']}")
        print(f"  Grades salvas em {saida}")
        return

    if args.par:
        if len(arquivos) != 2:
            sys.exit("--par exige exatamente 2 vídeos.")
        dados = montar_par(arquivos[0], arquivos[1], args.par[0], args.par[1], saida,
                           antes=args.antes, depois=args.depois, com_som=args.som)
        print(f"  Comparador ({len(dados['passos'])} passos, {len(dados['folhas'])} folha(s)) -> {saida / 'index.html'}")
        return

    parser.error("Escolha --primeira-impressao ou --par SEG_A SEG_B.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
