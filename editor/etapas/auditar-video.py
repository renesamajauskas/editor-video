"""Audita o MP4 final decodificado antes dos Julgadores de movimento e imagem (Fase 3).

Mede diretamente o vídeo já codificado (sem depender da página HTML), cobrindo o que a folha de
quadros esparsa não enxerga:
  1. Cor Rec.709 no bitstream H.264 (SPS/VUI) vs. container MP4 (via ffmpeg trace_headers).
  2. Cadência de pacotes (PTS perdidos/irregulares) e quadros repetidos (pulldown 30 em 60 fps).
  3. Glitches de 1 quadro (flashes locais 4x4) e blocos pretos não pintados pelo WebGL/Chromium.
  4. Degraus de pixel (stepping), paradas secas e trechos congelados.
  5. Ritmo visual (tempo.py): janelas mais paradas vs. janela mais viva no vídeo decodificado.
  6. Tiras quadro a quadro das emendas (CORTES / seções) e dos alertas, direto do MP4 final.

Algoritmos adaptados de Leonxlnx/cinetic (licença MIT: review.py, tempo.py e frames.mjs).

Uso (da pasta editor-video/ ou editor/etapas/):
    python editor/etapas/auditar-video.py meu-video
    python editor/etapas/auditar-video.py caminho/video.mp4 --info info.json --tiras
    python editor/etapas/auditar-video.py meu-video --cortes 3.5,12.0,24.4 --estrito
"""

import argparse
import html as html_lib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote

import numpy as np

import pastas


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def metadados_video(video: Path) -> dict:
    r = rodar(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)])
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe falhou em {video}: {r.stderr.strip()}")
    dados = json.loads(r.stdout)
    vids = [s for s in dados.get("streams", []) if s.get("codec_type") == "video"]
    if not vids:
        raise ValueError("Nenhuma faixa de vídeo encontrada.")
    v = vids[0]
    try:
        fps = float(Fraction(v.get("avg_frame_rate") or v.get("r_frame_rate")))
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    dur = float(v.get("duration") or dados.get("format", {}).get("duration") or 0.0)
    return {
        "codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "largura": int(v.get("width", 0)),
        "altura": int(v.get("height", 0)),
        "fps": fps,
        "duracao": dur,
        "stream_cor": {
            "color_primaries": v.get("color_primaries"),
            "color_transfer": v.get("color_transfer"),
            "color_space": v.get("color_space"),
            "color_range": v.get("color_range"),
        },
        "field_order": v.get("field_order"),
    }


def checar_cor_rec709(video: Path, meta: dict) -> dict:
    """Compara as tags Rec.709 do primeiro quadro H.264 codificado com o container MP4."""
    problemas = []
    esperado_stream = {
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "color_space": "bt709",
        "color_range": "tv",
    }
    if meta["stream_cor"] != esperado_stream:
        faltando = [f"{k}={meta['stream_cor'].get(k)}" for k, v in esperado_stream.items() if meta["stream_cor"].get(k) != v]
        problemas.append("Stream não especifica Rec.709 limitado (tv): " + ", ".join(faltando))

    if meta["codec"] != "h264":
        return {"stream": meta["stream_cor"], "bitstream": {}, "container": {}, "problemas": problemas}

    campos = ("colour_primaries", "transfer_characteristics", "matrix_coefficients", "video_full_range_flag")
    esperado = dict(zip(campos, (1, 1, 1, 0)))
    bitstream, container = {}, {}
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "trace", "-threads", "1",
        "-i", str(video.resolve()), "-map", "0:v:0", "-frames:v", "1",
        "-an", "-c:v", "copy", "-bsf:v", "trace_headers", "-f", "null", "-",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace") as proc:
        for linha in proc.stderr:
            if "trace_headers @" in linha:
                m = re.match(r"^\[trace_headers @ [^]]+\]\s+\d+\s+(\w+)\s+[01]+\s+=\s+(\d+)\s*$", linha)
                if m and m[1] in campos:
                    bitstream.setdefault(m[1], int(m[2]))
            elif linha.startswith("[mov,"):
                m = re.search(r"\] (nclx|nclc): pri (\d+) trc (\d+) matrix (\d+)(?: full (\d+))?", linha)
                if m:
                    for k, val in zip(campos, m.groups()[1:]):
                        if val is not None:
                            container.setdefault(k, int(val))
        proc.wait()

    for lado, tags in (("container", container), ("bitstream H.264", bitstream)):
        errados = [f"{k}={v}" for k, v in tags.items() if v != esperado[k]]
        if errados:
            problemas.append(f"{lado} fora de Rec.709 limitado: {', '.join(errados)}")

    return {
        "stream": meta["stream_cor"],
        "bitstream": bitstream,
        "container": container,
        "problemas": problemas,
    }


def checar_cadencia_pts(video: Path, fps: float) -> dict:
    """Verifica intervalos PTS entre pacotes para pegar quadros perdidos ou irregulares."""
    r = rodar([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "packet=pts_time", "-of", "json", str(video),
    ])
    if r.returncode != 0:
        return {"total_pacotes": 0, "irregulares": []}
    pacotes = json.loads(r.stdout).get("packets", [])
    pts = sorted(float(p["pts_time"]) for p in pacotes if "pts_time" in p)
    irregulares = [i for i in range(1, len(pts)) if abs((pts[i] - pts[i - 1]) * fps - 1.0) > 0.15]
    return {"total_pacotes": len(pts), "irregulares": irregulares}


def decodificar_grade_cinza(video: Path, largura: int, altura: int) -> np.ndarray:
    """Decodifica todos os quadros em escala de cinza uint8 (N, H, W) numa única passada do FFmpeg."""
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
        "-map", "0:v:0", "-vf", f"scale={largura}:{altura}:flags=area,format=gray",
        "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-",
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"Falha ao decodificar vídeo {video}: {r.stderr.decode('utf-8', 'replace').strip()}")
    tam = largura * altura
    n = len(r.stdout) // tam
    return np.frombuffer(r.stdout[:n * tam], dtype=np.uint8).reshape(n, altura, largura)


def detectar_flashes_locais(quadros: np.ndarray) -> list[dict]:
    """Detecta glitches de 1 quadro (patch 4x4 onde anterior e posterior concordam, mas o meio salta)."""
    n, h, w = quadros.shape
    if n < 3 or h < 4 or w < 4:
        return []
    q = quadros.astype(np.int16)
    flashes = []
    for i in range(1, n - 1):
        a, b, c = q[i - 1], q[i], q[i + 1]
        masc = (np.abs(a - b) > 15) & (np.abs(c - b) > 15) & (np.abs(a - c) < 9)
        if not masc.any():
            continue
        # Soma 2D em janelas 4x4 via imagem integral
        ii = np.pad(masc.astype(np.int32), ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
        blocos = ii[4:, 4:] - ii[:-4, 4:] - ii[4:, :-4] + ii[:-4, :-4]
        hits = np.argwhere(blocos == 16)
        if len(hits):
            y, x = int(hits[0][0]) + 2, int(hits[0][1]) + 2
            flashes.append({"quadro": i, "x_frac": round(x / w, 3), "y_frac": round(y / h, 3)})
    return flashes


def _sequencias(flags: list[bool], minimo: int) -> list[list[int]]:
    out, ini = [], None
    for i, v in enumerate(list(flags) + [False]):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if i - ini >= minimo:
                out.append([ini, i - 1])
            ini = None
    return out


def detectar_quadros_repetidos(deltas: np.ndarray, fps: float) -> list[list[int]]:
    """Localiza trechos de pulldown / quadros dobrados durante movimento (ex.: 30 fps dentro de 60 fps)."""
    traco = "".join("0" if v < 0.065 else "1" if v > 0.55 else "?" for v in deltas)
    achados = []
    for distintos, periodo in ((1, 2), (1, 3), (1, 4), (1, 5), (2, 5), (5, 12), (5, 6)):
        padrao = "".join(str(((i + 1) * distintos) // periodo - (i * distintos) // periodo) for i in range(periodo))
        janela = max(3 * periodo, round(fps * (0.2 if distintos == 1 else 0.36)))
        if len(traco) < janela:
            continue
        rep = padrao * (janela // periodo + 2)
        fases = {rep[j:j + janela] for j in range(periodo)}
        validos = [traco[i:i + janela] in fases for i in range(len(traco) - janela + 1)]
        for a, b in _sequencias(validos, 1):
            achados.append([max(0, a - 1), b + janela - 1])
    mesclados = []
    for a, b in sorted(achados):
        if mesclados and a <= mesclados[-1][1] + 1:
            mesclados[-1][1] = max(mesclados[-1][1], b)
        else:
            mesclados.append([a, b])
    return mesclados


def _componentes_4(mask: np.ndarray) -> list[list[tuple[int, int]]]:
    h, w = mask.shape
    visto = np.zeros_like(mask, dtype=bool)
    grupos = []
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or visto[y, x]:
                continue
            pilha, comp = [(y, x)], []
            visto[y, x] = True
            while pilha:
                cy, cx = pilha.pop()
                comp.append((cy, cx))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visto[ny, nx]:
                        visto[ny, nx] = True
                        pilha.append((ny, nx))
            grupos.append(comp)
    return grupos


def detectar_blocos_pretos(quadros: np.ndarray) -> list[dict]:
    """Detecta blocos pretos não pintados pelo Chromium/WebGL (1 a 11 quadros, grade 16x16)."""
    n, h, w = quadros.shape
    if n < 3 or h < 16 or w < 16:
        return []
    th, tw = h // 16, w // 16
    corte = quadros[:, :th * 16, :tw * 16].reshape(n, 16, th, 16, tw).transpose(0, 1, 3, 2, 4).reshape(n, 16, 16, th * tw)
    medias = corte.mean(axis=-1)
    variancias = corte.var(axis=-1)
    preto = (corte <= 6).mean(axis=-1)
    plano_preto = (medias <= 4.0) & (variancias <= 3.0) & (preto >= 0.98)
    diffs = np.zeros((n, 16, 16), dtype=np.float32)
    diffs[1:] = np.abs(corte[1:].astype(np.int16) - corte[:-1].astype(np.int16)).mean(axis=-1)

    escuro = preto >= 0.35
    achados = []
    for i in range(1, n - 1):
        cand = escuro[i] & (medias[i - 1] >= 12.0) & (preto[i - 1] < 0.1) & (diffs[i] >= 10.0)
        if not cand.any():
            continue
        for dur in range(1, min(12, n - i)):
            j = i + dur - 1
            if j + 1 >= n:
                break
            recupera = (medias[j + 1] >= 12.0) & (preto[j + 1] < 0.1) & (diffs[j + 1] >= 10.0)
            bloco = cand & escuro[i:j + 1].all(axis=0) & recupera
            if bloco.sum() < 12:  # >= ~4.5% de 256 tiles
                continue
            for comp in _componentes_4(bloco):
                if len(comp) < 12 or len(comp) > 218:
                    continue
                masc_c = np.zeros((16, 16), dtype=bool)
                for y, x in comp:
                    masc_c[y, x] = True
                # Exige núcleo sólido 2x3 ou 3x2 de preto plano
                fp = plano_preto[i] & masc_c
                tem_nucleo = False
                for y in range(15):
                    for x in range(14):
                        if fp[y:y + 2, x:x + 3].all():
                            tem_nucleo = True
                            break
                if not tem_nucleo:
                    for y in range(14):
                        for x in range(15):
                            if fp[y:y + 3, x:x + 2].all():
                                tem_nucleo = True
                                break
                if not tem_nucleo:
                    continue
                fora = ~masc_c
                if fora.sum() >= 24 and (diffs[i][fora] > 12.0).mean() < 0.2 and diffs[i][fora].mean() < 6.0:
                    achados.append({"inicio": i, "fim": j, "tiles": len(comp)})
                    break
            if achados and achados[-1]["inicio"] == i:
                break
    return achados


def analisar_movimento_e_ritmo(quadros: np.ndarray, fps: float, cauda: float = 1.2, janela_s: float = 1.4) -> dict:
    """Telemetria de movimento (frames.mjs) + ritmo visual por janelas de 200 ms (tempo.py)."""
    n, h, w = quadros.shape
    dur = n / fps
    q16 = quadros.astype(np.int16)
    deltas = np.zeros(n, dtype=np.float32)
    if n > 1:
        deltas[1:] = np.abs(q16[1:] - q16[:-1]).mean(axis=(1, 2))

    # Grade 8x8 para paradas secas, congelamento e stepping
    ch, cw = max(1, h // 8), max(1, w // 8)
    g8 = q16[:, :ch * 8, :cw * 8].reshape(n, 8, ch, 8, cw).transpose(0, 1, 3, 2, 4)
    celulas = np.zeros((n, 8, 8), dtype=np.float32)
    if n > 1:
        celulas[1:] = np.abs(g8[1:] - g8[:-1]).mean(axis=(3, 4))

    ruido = float(np.quantile(celulas[1:], 0.20)) if n > 1 else 0.0
    limiar = max(0.35, min(3.0, ruido * 4.0 + 0.2))
    ativo = (celulas > limiar).any(axis=(1, 2))

    # Cortes automáticos
    cortes_auto = []
    for i in range(1, n):
        amplas = int((celulas[i] > 12.0).sum())
        viz = deltas[max(1, i - 3):min(n, i + 4)]
        med_viz = float(np.median(viz)) if len(viz) else 0.0
        if amplas >= 45 and deltas[i] > 16.0 and deltas[i] > 2.5 * max(0.5, med_viz):
            cortes_auto.append(i)
    perto_de_corte = lambda f: any(abs(f - c) <= 2 for c in cortes_auto)

    # Trechos congelados (excluindo cauda final)
    fim_corpo = max(0, n - round(cauda * fps))
    congelados = _sequencias([not bool(ativo[i]) for i in range(1, fim_corpo)], max(9, round(0.5 * fps)))
    congelados = [[a + 1, b + 1] for a, b in congelados]
    frac_parado = round(float(np.mean(~ativo[1:fim_corpo])), 4) if fim_corpo > 2 else 0.0

    # Paradas secas (dead stops)
    paradas_secas = []
    for i in range(5, max(5, fim_corpo - 3)):
        if perto_de_corte(i):
            continue
        antes = celulas[i - 4:i]
        depois = celulas[i:i + 3]
        pico_antes = antes.max(axis=0)
        seca = (antes > limiar).all(axis=0) & (celulas[i - 1] > np.maximum(limiar * 3.0, pico_antes * 0.6)) & (depois <= limiar).all(axis=0)
        if int(seca.sum()) >= 2:
            if not paradas_secas or i - paradas_secas[-1] > 4:
                paradas_secas.append(i)

    # Stepping (degraus de pixel em janelas de 10 quadros)
    regioes = [
        deltas,
        celulas[:, :4, :4].mean(axis=(1, 2)),
        celulas[:, :4, 4:].mean(axis=(1, 2)),
        celulas[:, 4:, :4].mean(axis=(1, 2)),
        celulas[:, 4:, 4:].mean(axis=(1, 2)),
    ]
    degraus = []
    if n >= 12:
        flag_step = [False] * n
        for serie in regioes:
            for i in range(1, n - 10):
                if any(perto_de_corte(f) for f in range(i, i + 10)):
                    continue
                jan = serie[i:i + 10]
                hi = float(np.quantile(jan, 0.8))
                lo = float(np.quantile(jan, 0.2))
                if 0.12 <= hi <= 12.0 and lo <= hi * 0.3:
                    bits = jan > hi * 0.5
                    trocas = int(np.sum(bits[1:] != bits[:-1]))
                    if trocas >= 8:
                        for f in range(i, i + 10):
                            flag_step[f] = True
        degraus = _sequencias(flag_step, 10)

    # Ritmo visual estilo tempo.py (comparação a cada 200 ms, amostra a cada 100 ms)
    amostras = []
    instantes = np.arange(0.0, max(0.0, dur - 1e-6), 0.1)
    idxs = [min(n - 1, int(round(t * fps))) for t in instantes]
    for j in range(2, len(idxs)):
        i_ant, i_atu = idxs[j - 2], idxs[j]
        mudou = np.abs(q16[i_atu] - q16[i_ant]) > 16
        miolo = mudou[h // 4:h - h // 4, w // 4:w - w // 4]
        amostras.append({
            "t": round(float(instantes[j]), 1),
            "quadro": i_atu,
            "anterior": i_ant,
            "area": round(float(mudou.mean()), 5),
            "centro": round(float(miolo.mean()), 5),
        })

    corpo = [r for r in amostras if r["t"] < max(0.3, dur - cauda - 1e-6)]
    ritmo = {"area_mediana": 0.0, "trechos_parados": [], "inspecionar": [], "mais_forte": None}
    if corpo:
        areas = np.array([r["area"] for r in corpo])
        centros = np.array([r["centro"] for r in corpo])
        calmo = (areas < 0.035) & (centros < 0.085)
        if len(calmo) > 2:
            calmo[1:-1] |= calmo[:-2] & calmo[2:] & (areas[1:-1] < 0.065)

        def passagem(lo, hi):
            return {
                "inicio_s": round(max(0.0, corpo[lo]["t"] - 0.2), 1),
                "fim_s": corpo[hi - 1]["t"],
                "quadro_ini": corpo[lo]["anterior"],
                "quadro_fim": corpo[hi - 1]["quadro"],
                "area_media": round(float(areas[lo:hi].mean()), 4),
            }

        lulls = [passagem(a, b + 1) for a, b in _sequencias(calmo.tolist(), 9)]
        lulls.sort(key=lambda x: -(x["fim_s"] - x["inicio_s"]))

        larg_jan = min(len(corpo), max(1, round(10 * janela_s) - 1))
        custos = np.convolve(0.72 * areas + 0.28 * centros, np.ones(larg_jan) / larg_jan, mode="valid")
        escolhas = []
        for idx_c in np.argsort(custos, kind="stable"):
            idx_c = int(idx_c)
            if all(abs(idx_c - k) >= larg_jan + 1 for k in escolhas):
                escolhas.append(idx_c)
            if len(escolhas) == 3:
                break
        ritmo = {
            "area_mediana": round(float(np.median(areas)), 4),
            "trechos_parados": lulls,
            "inspecionar": [passagem(k, k + larg_jan) for k in escolhas],
            "mais_forte": passagem(int(np.argmax(custos)), int(np.argmax(custos)) + larg_jan),
        }

    return {
        "limiar_ruido": round(limiar, 3),
        "deltas_quadro": [round(float(x), 3) for x in deltas],
        "cortes_auto": cortes_auto,
        "congelados": congelados,
        "fracao_parado": frac_parado,
        "paradas_secas": paradas_secas,
        "degraus_pixel": degraus,
        "quadros_repetidos": detectar_quadros_repetidos(deltas, fps),
        "ritmo_visual": ritmo,
    }


def curva_audio_por_quadro(video: Path, n_quadros: int, fps: float) -> list[float]:
    """Pico de áudio por quadro (dBFS) em mono sem ganho extra no centro (rematrix_maxval=1)."""
    taxa = 48000
    r = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
        "-map", "0:a:0", "-vn", "-af", "aresample=ochl=mono:rematrix_maxval=1",
        "-ar", str(taxa), "-f", "f32le", "-",
    ], capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return []
    onda = np.frombuffer(r.stdout, "<f4")
    if not len(onda):
        return []
    curva = []
    for i in range(n_quadros):
        a = max(0, round(i / fps * taxa))
        b = max(a + 1, round((i + 1) / fps * taxa))
        seg = onda[a:min(len(onda), b)]
        pico = float(np.max(np.abs(seg))) if len(seg) else 0.0
        curva.append(round(20.0 * math.log10(max(1e-5, pico)), 1))
    return curva


def gerar_detalhe_e_scan(video: Path, quadro: int, x: int, y: int, pasta: Path, fps: float, raio: int = 3, larg: int = 320) -> dict:
    """Recorte 1:1 nativo em torno de (x, y) + slit-scan horizontal da linha y ao longo dos quadros."""
    import cv2
    from PIL import Image, ImageDraw

    pasta.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return {}
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cw = min(w, larg)
    ch = min(h, max(16, round(cw * 9 / 16)))
    x0 = min(max(0, x - cw // 2), w - cw)
    y0 = min(max(0, y - ch // 2), h - ch)
    y_scan = min(max(0, y), h - 1)
    faixa = [f for f in range(max(0, quadro - raio), min(total, quadro + raio + 1))]

    borda = 4
    rodape = 20
    tira = Image.new("RGB", (len(faixa) * (cw + borda * 2), ch + borda * 2 + rodape), (24, 26, 30))
    draw = ImageDraw.Draw(tira)
    linhas_scan = []
    for pos, f in enumerate(faixa):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, img = cap.read()
        if not ok:
            continue
        rgb = np.ascontiguousarray(img[:, :, ::-1])
        recorte = Image.fromarray(rgb[y0:y0 + ch, x0:x0 + cw])
        px = pos * (cw + borda * 2)
        if f == quadro:
            draw.rectangle([px, 0, px + cw + borda * 2 - 1, ch + borda * 2 - 1], fill=(255, 178, 50))
        tira.paste(recorte, (px + borda, borda))
        draw.text((px + borda + 4, ch + borda * 2 + 2), f"f{f} ({f / fps:.2f}s)", fill=(230, 232, 236))
        linhas_scan.append(np.repeat(rgb[y_scan:y_scan + 1, :], 6, axis=0))
    cap.release()

    arq_det = pasta / f"detalhe-f{quadro:05d}-{x}-{y}.png"
    tira.save(arq_det)
    arq_scan = pasta / f"scan-f{quadro:05d}-y{y_scan}.png"
    if linhas_scan:
        Image.fromarray(np.vstack(linhas_scan)).save(arq_scan)
    return {"detalhe": str(arq_det), "scan": str(arq_scan), "recorte_xywh": [x0, y0, cw, ch], "linha_y": y_scan}


def gerar_player_html(video: Path, resultado: dict, pasta_saida: Path) -> Path:
    """Player offline de revisão de corte com gráfico duplo, alertas clicáveis e comparação A/B local."""
    fps = resultado["meta"]["fps"]
    deltas = resultado["movimento"].get("deltas_quadro", [])
    curva_a = curva_audio_por_quadro(video, len(deltas), fps)
    try:
        caminho_vid = quote(Path(os.path.relpath(video.resolve(), pasta_saida.resolve())).as_posix(), safe="/")
    except ValueError:
        caminho_vid = video.resolve().as_uri()

    eventos = []
    for f in resultado["flashes_locais"]:
        eventos.append({"tipo": "ERRO · Flash 1q", "f": f["quadro"], "t": round(f["quadro"] / fps, 2), "desc": f"x={f['x_frac']}, y={f['y_frac']}"})
    for b in resultado["blocos_pretos"]:
        eventos.append({"tipo": "ERRO · Bloco preto", "f": b["inicio"], "t": round(b["inicio"] / fps, 2), "desc": f"f{b['inicio']}-f{b['fim']} ({b['tiles']} tiles)"})
    for f in resultado["movimento"]["paradas_secas"]:
        eventos.append({"tipo": "Parada seca", "f": f, "t": round(f / fps, 2), "desc": "freou de repente"})
    for a, b in resultado["movimento"]["congelados"]:
        eventos.append({"tipo": "Congelado", "f": a, "t": round(a / fps, 2), "desc": f"até {b / fps:.2f} s"})
    for sp in resultado["movimento"]["ritmo_visual"].get("inspecionar", [])[:2]:
        eventos.append({"tipo": "Ritmo fraco", "f": sp["quadro_ini"], "t": sp["inicio_s"], "desc": f"{sp['inicio_s']}-{sp['fim_s']}s ({sp['area_media']*100:.1f}%)"})

    payload = {
        "video": caminho_vid,
        "nome": video.name,
        "fps": fps,
        "duracao": resultado["meta"]["duracao"],
        "deltas": deltas,
        "audio": curva_a,
        "eventos": eventos,
        "bloqueantes": resultado["bloqueantes"],
        "avisos": resultado["avisos"],
    }
    bruto = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
    tit = html_lib.escape(video.name)
    html_txt = f"""<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Revisão de corte: {tit}</title>
<style>
  :root {{ --bg:#0b0d10; --card:#14171d; --line:#262b35; --text:#eef0f4; --muted:#959daa; --amb:#f0a646; --mint:#43c07a; --err:#ef4f4f; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:14px/1.4 system-ui,'Segoe UI',sans-serif; background:var(--bg); color:var(--text); padding:16px; }}
  .grid {{ max-width:1180px; margin:0 auto; display:grid; grid-template-columns:minmax(260px,360px) 1fr; gap:16px; align-items:start; }}
  @media (max-width:820px) {{ .grid {{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px; display:flex; flex-direction:column; gap:10px; }}
  video {{ width:100%; max-height:580px; background:#000; border-radius:8px; display:block; }}
  canvas#graf {{ width:100%; height:96px; background:#0d1015; border:1px solid var(--line); border-radius:8px; cursor:pointer; display:block; }}
  .ctrl {{ display:flex; gap:6px; flex-wrap:wrap; align-items:center; }}
  .bt {{ background:#1d222b; color:var(--text); border:1px solid var(--line); border-radius:8px; padding:7px 10px; cursor:pointer; font:600 12px/1.2 inherit; }}
  .bt.ativo {{ background:var(--mint); border-color:var(--mint); color:#061a0f; }}
  .lista {{ display:flex; flex-direction:column; gap:6px; max-height:360px; overflow:auto; }}
  .ev {{ display:flex; justify-content:space-between; gap:8px; background:#10131a; border:1px solid var(--line); border-radius:8px; padding:8px 10px; cursor:pointer; font-size:12px; text-align:left; color:var(--text); }}
  .ev:hover {{ border-color:var(--amb); }}
  .ev.erro {{ border-color:var(--err); }}
  .tempo {{ margin-left:auto; font:12px/1 ui-monospace,Consolas,monospace; color:var(--muted); }}
  .tag {{ font:600 11px/1 ui-monospace,Consolas,monospace; padding:3px 7px; border-radius:99px; background:#1e232e; color:var(--amb); }}
</style>
<body>
<div class="grid">
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <strong id="rotulo-versao">Versão A · {tit}</strong>
      <span class="tag" id="tag-ab">A</span>
    </div>
    <video id="vid" controls playsinline></video>
    <div class="ctrl">
      <button class="bt ativo" id="play">▶ Tocar</button>
      <button class="bt" id="prev">-1q</button>
      <button class="bt" id="next">+1q</button>
      <button class="bt" id="loop">Loop 1s (L)</button>
      <button class="bt" data-v="0.25">0,25x</button>
      <button class="bt" data-v="0.5">0,5x</button>
      <button class="bt ativo" data-v="1">1x</button>
    </div>
    <div class="ctrl">
      <label class="bt" style="cursor:pointer;">Comparar corte B (.mp4)<input id="arq-b" type="file" accept="video/*" style="display:none"></label>
      <button class="bt" id="bt-ab" style="display:none">Alternar A/B</button>
      <span class="tempo" id="tempo">0,00 s</span>
    </div>
  </div>
  <div class="card">
    <strong>Telemetria quadro a quadro (cima: variação visual · baixo: pico de áudio dBFS)</strong>
    <canvas id="graf" width="760" height="96"></canvas>
    <div style="font-size:12px;color:var(--muted)">
      Bloqueantes: <b style="color:{('#ef4f4f' if resultado['bloqueantes'] else '#43c07a')}">{len(resultado['bloqueantes'])}</b> ·
      Avisos: <b>{len(resultado['avisos'])}</b> · Atalhos: <b>Espaço</b> tocar, <b>←/→</b> quadro, <b>L</b> loop 1s, <b>A/B</b> trocar versão.
    </div>
    <div class="lista" id="lista"></div>
  </div>
</div>
<script>
const D = {bruto};
const vid = document.getElementById('vid'), graf = document.getElementById('graf'), ctx = graf.getContext('2d');
let srcA = D.video, srcB = null, nomeB = '', emB = false, loopAtivo = false, loopIni = 0;
vid.src = srcA;

function irPara(t) {{ vid.currentTime = Math.max(0, Math.min(D.duracao, t)); loopIni = vid.currentTime; }}

function desenharGraf() {{
  const w = graf.width, h = graf.height, meio = h / 2;
  ctx.clearRect(0, 0, w, h);
  const n = Math.max(1, D.deltas.length), bw = w / n;
  const maxD = Math.max(1, ...D.deltas.map(x => Math.sqrt(x)));
  for (let i = 0; i < D.deltas.length; i++) {{
    const alt = (Math.sqrt(D.deltas[i]) / maxD) * (meio - 4);
    ctx.fillStyle = '#f0a646';
    ctx.fillRect(i * bw, meio - alt, Math.max(1, bw), alt);
    if (D.audio.length === D.deltas.length) {{
      const norm = Math.max(0, Math.min(1, (D.audio[i] + 42) / 42));
      ctx.fillStyle = '#43c07a';
      ctx.fillRect(i * bw, meio + 1, Math.max(1, bw), norm * (meio - 4));
    }}
  }}
  const x = (vid.currentTime / Math.max(0.1, D.duracao)) * w;
  ctx.fillStyle = '#ffffff'; ctx.fillRect(x - 1, 0, 2, h);
}}

const lista = document.getElementById('lista');
if (!D.eventos.length) {{
  lista.innerHTML = '<div style="color:#43c07a;font-size:13px">Nenhum alerta detectado nos quadros decodificados.</div>';
}} else {{
  D.eventos.forEach(ev => {{
    const b = document.createElement('button');
    b.className = 'ev' + (ev.tipo.startsWith('ERRO') ? ' erro' : '');
    b.innerHTML = `<span><b>${{ev.tipo}}</b> · ${{ev.desc}}</span><span>${{ev.t.toFixed(2).replace('.', ',')}} s (f${{ev.f}})</span>`;
    b.onclick = () => {{ irPara(Math.max(0, ev.t - 0.15)); vid.pause(); }};
    lista.appendChild(b);
  }});
}}

function trocarAB(paraB) {{
  if (!srcB) return;
  const t = vid.currentTime, tocava = !vid.paused;
  emB = paraB;
  vid.src = emB ? srcB : srcA;
  document.getElementById('tag-ab').textContent = emB ? 'B' : 'A';
  document.getElementById('rotulo-versao').textContent = emB ? `Versão B · ${{nomeB}}` : `Versão A · ${{D.nome}}`;
  vid.onloadeddata = () => {{ vid.currentTime = t; if (tocava) vid.play().catch(() => {{}}); }};
}}

document.getElementById('arq-b').onchange = (e) => {{
  const f = e.target.files?.[0]; if (!f) return;
  if (srcB) URL.revokeObjectURL(srcB);
  srcB = URL.createObjectURL(f); nomeB = f.name;
  document.getElementById('bt-ab').style.display = '';
  trocarAB(true);
}};
document.getElementById('bt-ab').onclick = () => trocarAB(!emB);
document.getElementById('play').onclick = () => {{ if (vid.paused) vid.play().catch(() => {{}}); else vid.pause(); }};
vid.onplay = () => {{ document.getElementById('play').textContent = '⏸ Pausar'; }};
vid.onpause = () => {{ document.getElementById('play').textContent = '▶ Tocar'; }};
document.getElementById('prev').onclick = () => {{ vid.pause(); irPara(vid.currentTime - 1 / D.fps); }};
document.getElementById('next').onclick = () => {{ vid.pause(); irPara(vid.currentTime + 1 / D.fps); }};
document.getElementById('loop').onclick = () => {{
  loopAtivo = !loopAtivo; loopIni = vid.currentTime;
  document.getElementById('loop').classList.toggle('ativo', loopAtivo);
}};
document.querySelectorAll('[data-v]').forEach(b => b.onclick = () => {{
  vid.playbackRate = Number(b.dataset.v);
  document.querySelectorAll('[data-v]').forEach(x => x.classList.toggle('ativo', x === b));
}});
graf.onclick = (e) => {{
  const r = graf.getBoundingClientRect();
  irPara(((e.clientX - r.left) / r.width) * D.duracao);
}};
document.addEventListener('keydown', (e) => {{
  if (e.key === ' ') {{ e.preventDefault(); document.getElementById('play').click(); }}
  else if (e.key === 'ArrowLeft') document.getElementById('prev').click();
  else if (e.key === 'ArrowRight') document.getElementById('next').click();
  else if (e.key === 'l' || e.key === 'L') document.getElementById('loop').click();
  else if ((e.key === 'a' || e.key === 'A') && srcB) trocarAB(false);
  else if ((e.key === 'b' || e.key === 'B') && srcB) trocarAB(true);
}});

function laco() {{
  if (loopAtivo && !vid.paused && vid.currentTime >= loopIni + 1.0) vid.currentTime = loopIni;
  document.getElementById('tempo').textContent = `${{vid.currentTime.toFixed(2).replace('.', ',')}} s · f${{Math.round(vid.currentTime * D.fps)}}`;
  desenharGraf();
  requestAnimationFrame(laco);
}}
requestAnimationFrame(laco);
</script>
</html>
"""
    destino = pasta_saida / "revisar-corte.html"
    destino.write_text(html_txt, encoding="utf-8")
    return destino


def gerar_tiras(video: Path, alvos: list[tuple[str, int]], pasta_tiras: Path, fps: float, raio: int = 3, larg_cel: int = 240) -> list[Path]:
    """Extrai tiras [f-raio .. f+raio] direto do MP4 final, destacando o quadro central em amarelo."""
    if not alvos:
        return []
    import cv2
    from PIL import Image, ImageDraw

    pasta_tiras.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return []
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    alt_cel = max(2, round(larg_cel * h / max(1, w)))

    salvas = []
    for rotulo, centro in alvos:
        faixa = [f for f in range(max(0, centro - raio), min(total, centro + raio + 1))]
        if not faixa:
            continue
        borda = 4
        rodape = 22
        tira = Image.new("RGB", (len(faixa) * (larg_cel + borda * 2), alt_cel + borda * 2 + rodape), (24, 26, 30))
        draw = ImageDraw.Draw(tira)
        for pos, f in enumerate(faixa):
            cap.set(cv2.CAP_PROP_POS_FRAMES, f)
            ok, img = cap.read()
            if not ok:
                continue
            mini = cv2.resize(img, (larg_cel, alt_cel), interpolation=cv2.INTER_AREA)
            pil = Image.fromarray(np.ascontiguousarray(mini[:, :, ::-1]))
            x0 = pos * (larg_cel + borda * 2)
            if f == centro:
                draw.rectangle([x0, 0, x0 + larg_cel + borda * 2 - 1, alt_cel + borda * 2 - 1], fill=(255, 178, 50))
            tira.paste(pil, (x0 + borda, borda))
            draw.text((x0 + borda + 4, alt_cel + borda * 2 + 3), f"f{f} ({f / fps:.2f}s)", fill=(230, 232, 236))
        nome_arq = re.sub(r"[^a-zA-Z0-9_-]+", "_", rotulo).strip("_")
        destino = pasta_tiras / f"tira-{nome_arq}-f{centro:05d}.jpg"
        tira.save(destino, quality=88)
        salvas.append(destino)
    cap.release()
    return salvas


def auditar_arquivo(video: Path, *, cauda: float = 1.2, janela_s: float = 1.4, cortes_s: list[float] | None = None,
                    pasta_tiras: Path | None = None) -> dict:
    meta = metadados_video(video)
    fps = meta["fps"]
    cor = checar_cor_rec709(video, meta)
    cadencia = checar_cadencia_pts(video, fps)

    # Proxy 160 px no lado maior (mantém proporção para vertical 9:16 ou horizontal 16:9)
    if meta["altura"] >= meta["largura"]:
        ph = 160
        pw = max(16, (round(160 * meta["largura"] / max(1, meta["altura"])) // 2) * 2)
    else:
        pw = 160
        ph = max(16, (round(160 * meta["altura"] / max(1, meta["largura"])) // 2) * 2)
    quadros = decodificar_grade_cinza(video, pw, ph)

    # Proxy 96x54 (ou 54x96 em vertical) para detector de flash 4x4
    fw, fh = (54, 96) if meta["altura"] > meta["largura"] else (96, 54)
    q_flash = decodificar_grade_cinza(video, fw, fh)
    flashes = detectar_flashes_locais(q_flash)
    blocos_pretos = detectar_blocos_pretos(quadros)
    mov = analisar_movimento_e_ritmo(quadros, fps, cauda=cauda, janela_s=janela_s)

    bloqueantes = []
    if cor["problemas"]:
        bloqueantes.extend([f"Cor Rec.709: {p}" for p in cor["problemas"]])
    if cadencia["irregulares"]:
        bloqueantes.append(f"Cadência PTS irregular em {len(cadencia['irregulares'])} pacote(s) (ex.: f{cadencia['irregulares'][0]})")
    if flashes:
        ex = ", ".join(f"f{x['quadro']} ({x['quadro']/fps:.2f}s)" for x in flashes[:5])
        bloqueantes.append(f"Flash/glitch de 1 quadro detectado ({len(flashes)}): {ex}")
    if blocos_pretos:
        ex = ", ".join(f"f{x['inicio']}-f{x['fim']}" for x in blocos_pretos[:4])
        bloqueantes.append(f"Bloco preto não pintado (WebGL/Chromium): {ex}")

    avisos = []
    if mov["quadros_repetidos"]:
        ex = ", ".join(f"{a/fps:.2f}-{b/fps:.2f}s" for a, b in mov["quadros_repetidos"][:4])
        avisos.append(f"Quadros repetidos durante movimento: {ex}")
    if mov["degraus_pixel"]:
        ex = ", ".join(f"{a/fps:.2f}-{b/fps:.2f}s" for a, b in mov["degraus_pixel"][:4])
        avisos.append(f"Possível degrau de pixel (stepping em left/top/fontSize): {ex}")
    if mov["paradas_secas"]:
        ex = ", ".join(f"{f/fps:.2f}s" for f in mov["paradas_secas"][:5])
        avisos.append(f"Parada seca sem assentamento: {ex}")
    if mov["congelados"]:
        ex = ", ".join(f"{a/fps:.2f}-{b/fps:.2f}s" for a, b in mov["congelados"][:4])
        avisos.append(f"Trecho congelado (>0,5 s sem movimento): {ex}")
    if mov["ritmo_visual"]["trechos_parados"]:
        ex = ", ".join(f"{x['inicio_s']:.1f}-{x['fim_s']:.1f}s" for x in mov["ritmo_visual"]["trechos_parados"][:3])
        avisos.append(f"Trecho visualmente lento (ritmo): {ex}")

    tiras = []
    if pasta_tiras is not None:
        alvos = []
        for x in flashes[:4]:
            alvos.append(("flash", x["quadro"]))
        for x in blocos_pretos[:3]:
            alvos.append(("bloco-preto", x["inicio"]))
        for t_s in (cortes_s or []):
            alvos.append(("emenda", int(round(t_s * fps))))
        if not cortes_s:
            for c in mov["cortes_auto"][:6]:
                alvos.append(("corte", c))
        tiras = [str(p) for p in gerar_tiras(video, alvos, pasta_tiras, fps)]

    return {
        "arquivo": video.name,
        "meta": meta,
        "cor_rec709": cor,
        "cadencia_pts": cadencia,
        "flashes_locais": flashes,
        "blocos_pretos": blocos_pretos,
        "movimento": mov,
        "bloqueantes": bloqueantes,
        "avisos": avisos,
        "tiras": tiras,
    }


def formatar_relatorio(r: dict) -> str:
    m = r["meta"]
    fps = m["fps"]
    linhas = [
        f"# Auditoria pós-render: {r['arquivo']}",
        f"Vídeo: {m['largura']}x{m['altura']} | {fps:.2f} fps | {m['duracao']:.2f} s | {m['codec']} ({m['pix_fmt']})",
        "",
    ]
    if r["bloqueantes"]:
        linhas.append(f"=== BLOQUEANTES ({len(r['bloqueantes'])}) ===")
        linhas.extend(f"  [ERRO] {b}" for b in r["bloqueantes"])
    else:
        linhas.append("=== BLOQUEANTES: nenhum (0) ===")
    linhas.append("")
    if r["avisos"]:
        linhas.append(f"=== AVISOS PARA CONFERIR ({len(r['avisos'])}) ===")
        linhas.extend(f"  [AVISO] {a}" for a in r["avisos"])
    else:
        linhas.append("=== AVISOS: nenhum (0) ===")

    rv = r["movimento"]["ritmo_visual"]
    linhas.extend([
        "",
        "=== Ritmo visual (comparação a cada 200 ms) ===",
        f"Área média alterada (mediana): {rv['area_mediana'] * 100:.1f}% | Fração parada: {r['movimento']['fracao_parado'] * 100:.1f}%",
    ])
    for sp in rv.get("inspecionar", [])[:2]:
        linhas.append(f"  Mais fraco: {sp['inicio_s']:.1f}-{sp['fim_s']:.1f} s (quadros {sp['quadro_ini']}-{sp['quadro_fim']}, área média {sp['area_media'] * 100:.1f}%)")
    if rv.get("mais_forte"):
        sp = rv["mais_forte"]
        linhas.append(f"  Mais vivo:  {sp['inicio_s']:.1f}-{sp['fim_s']:.1f} s (quadros {sp['quadro_ini']}-{sp['quadro_fim']}, área média {sp['area_media'] * 100:.1f}%)")
    if r["tiras"]:
        linhas.append("")
        linhas.append(f"Tiras de conferência geradas ({len(r['tiras'])}):")
        linhas.extend(f"  - {t}" for t in r["tiras"])
    return "\n".join(linhas)


def resolver_video(arg: str, de: str | None) -> tuple[Path, str | None]:
    p = Path(arg)
    if p.is_file():
        nome = pastas.nome_do_video(p) if pastas.eh_pasta_de_video(p.parent) else None
        return p.resolve(), nome
    nome = p.resolve().name if pastas.eh_pasta_de_video(p) else arg
    pasta_v = pastas.pasta_do_video(nome)
    if de == "legenda":
        cand = [pasta_v / f"{Path(pastas.FINAL_LEGENDA).stem}{pastas.SUFIXO_MUSICA}.mp4", pasta_v / pastas.FINAL_LEGENDA]
    elif de == "motion":
        cand = [pasta_v / f"{Path(pastas.FINAL_MOTION).stem}{pastas.SUFIXO_MUSICA}.mp4", pasta_v / pastas.FINAL_MOTION]
    else:
        cand = [
            pasta_v / f"{Path(pastas.FINAL_MOTION).stem}{pastas.SUFIXO_MUSICA}.mp4",
            pasta_v / pastas.FINAL_MOTION,
            pasta_v / f"{Path(pastas.FINAL_LEGENDA).stem}{pastas.SUFIXO_MUSICA}.mp4",
            pasta_v / pastas.FINAL_LEGENDA,
        ]
    for c in cand:
        if c.is_file():
            return c.resolve(), nome
    sys.exit(f"Vídeo não encontrado para '{arg}'. Informe o nome do vídeo ou o caminho de um .mp4.")


def extrair_cortes_info(info_path: Path | None) -> list[float]:
    if not info_path or not info_path.is_file():
        return []
    dados = json.loads(info_path.read_text(encoding="utf-8"))
    if isinstance(dados.get("CORTES"), list):
        return [float(c["t"] if isinstance(c, dict) else c) for c in dados["CORTES"]]
    secoes = (dados.get("MUSICA") or {}).get("secoes") or []
    return [float(s[0]) for s in secoes if float(s[0]) > 0.1]


def main():
    parser = argparse.ArgumentParser(description="Audita o MP4 final decodificado (cor, cadência, flashes, blocos pretos e ritmo visual).")
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou arquivo .mp4")
    parser.add_argument("--de", choices=["legenda", "motion"], help="Qual saída escolher quando há mais de uma")
    parser.add_argument("--info", help="Caminho do info.json do render.mjs (para extrair tiras das emendas)")
    parser.add_argument("--cortes", help="Instantes de corte/emenda em segundos separados por vírgula (ex.: 3.5,12.0)")
    parser.add_argument("--cauda", type=float, default=1.2, help="Segundos finais excluídos do ritmo (fecho/logo; padrão: 1,2)")
    parser.add_argument("--janela", type=float, default=1.4, help="Tamanho das janelas de ritmo em segundos (padrão: 1,4)")
    parser.add_argument("--tiras", action="store_true", help="Gera tiras quadro a quadro das emendas e dos alertas")
    parser.add_argument("--html", action="store_true", help="Gera revisar-corte.html com gráfico duplo, alertas clicáveis e comparação A/B")
    parser.add_argument("--detalhe", help="Recorte 1:1 + slit-scan temporal em QUADRO,X,Y (ex.: 45,540,960)")
    parser.add_argument("--estrito", action="store_true", help="Sai com código 2 se houver qualquer bloqueante")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/previas ou pasta do vídeo)")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado no PATH.")

    video, nome = resolver_video(args.video, args.de)
    if args.saida:
        pasta_saida = Path(args.saida).resolve()
    elif nome:
        pasta_saida = pastas.pasta(nome, "previas")
    else:
        pasta_saida = video.parent / "auditoria-video"
    pasta_saida.mkdir(parents=True, exist_ok=True)

    info_path = Path(args.info).resolve() if args.info else (
        pastas.pasta(nome, pastas.MOTION) / "info.json" if nome else None
    )
    cortes = [float(x) for x in args.cortes.split(",") if x.strip()] if args.cortes else extrair_cortes_info(info_path)
    pasta_tiras = (pasta_saida / "tiras-auditoria") if args.tiras else None

    resultado = auditar_arquivo(video, cauda=args.cauda, janela_s=args.janela, cortes_s=cortes, pasta_tiras=pasta_tiras)
    if args.detalhe:
        partes_det = [int(x.strip()) for x in args.detalhe.split(",")]
        if len(partes_det) != 3:
            sys.exit("--detalhe espera QUADRO,X,Y (ex.: 45,540,960)")
        det = gerar_detalhe_e_scan(video, partes_det[0], partes_det[1], partes_det[2],
                                   pasta_saida / "tiras-auditoria", resultado["meta"]["fps"])
        resultado["detalhe"] = det
        print(f"  Detalhe 1:1 -> {det.get('detalhe')}")
        print(f"  Slit-scan   -> {det.get('scan')}")

    texto = formatar_relatorio(resultado)
    print(texto)

    arq_txt = pasta_saida / "auditoria-video.txt"
    arq_json = pasta_saida / "auditoria-video.json"
    arq_txt.write_text(texto + "\n", encoding="utf-8")
    # Remove deltas_quadro do JSON enxuto se for grande, mantendo tudo que o HTML precisa antes
    if args.html:
        arq_html = gerar_player_html(video, resultado, pasta_saida)
        print(f"  Player A/B  -> {arq_html}")
    res_json = {**resultado, "movimento": {k: v for k, v in resultado["movimento"].items() if k != "deltas_quadro"}}
    arq_json.write_text(json.dumps(res_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n  Relatório -> {arq_txt}")
    print(f"  JSON      -> {arq_json}")

    if args.estrito and resultado["bloqueantes"]:
        sys.exit(2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
