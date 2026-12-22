"""Analisa uma música pronta externa: BPM real, fase, ponto de início ideal (virada) e grade.js.

Quando a trilha não vem do compor.py (faixa externa em MP3/WAV/M4A), este script:
  1. Mede o BPM real, a fase das batidas e o perfil de energia/graves (sem depender de chute).
  2. Com --virada <seg> e --duracao <seg>, sugere os melhores pontos de início (--inicio) para o
     crescimento/impacto da música cair exatamente na virada do roteiro.
  3. Gera o grade.js compatível com motor.js (window.GRADE com bpm, batidas e envelopes de bandas
     grave/medio/agudo a 50 Hz para animações reativas determinísticas via reagirBanda()).
  4. Opcionalmente desenha mapa.svg com energia e graves batida por batida.

Algoritmos adaptados de Leonxlnx/cinetic (rhythm.py e sfx.mjs, licença MIT).

Uso (da pasta editor-video/ ou editor/etapas/):
    python editor/etapas/analisar-musica.py musica.mp3
    python editor/etapas/analisar-musica.py musica.mp3 --duracao 30 --virada 4.5
    python editor/etapas/analisar-musica.py musica.mp3 --inicio 12.4 --duracao 30 --grade videos/meu/motion/grade.js --mapa mapa.svg
"""

import argparse
import html as html_lib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

HZ = 250  # 16000 / 64 = 4 ms por passo de análise


def decodificar_mono(arquivo: Path, inicio: float = 0.0, duracao: float | None = None, taxa: int = 16000) -> np.ndarray:
    """Decodifica escolhendo o canal mais forte em estéreo (evita cancelamento de fase na soma L+R)."""
    r_ch = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=channels", "-of", "csv=p=0", str(arquivo),
    ], capture_output=True, text=True)
    canais = 1 if (r_ch.stdout or "").strip() == "1" else 2
    cmd = ["ffmpeg", "-nostdin", "-v", "error"]
    if inicio > 0:
        cmd += ["-ss", f"{inicio:.6f}"]
    cmd += ["-i", str(arquivo)]
    if duracao is not None:
        cmd += ["-t", f"{duracao:.6f}"]
    cmd += ["-vn", "-map", "0:a:0", "-ac", str(canais), "-ar", str(taxa), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"FFmpeg falhou ao decodificar {arquivo}")
    pcm = np.frombuffer(r.stdout, "<f4")
    n = (len(pcm) // canais) * canais
    pcm = pcm[:n].reshape(-1, canais)
    x = pcm[:, int(np.argmax(np.sum(pcm * pcm, axis=0)))].copy()
    if not len(x) or float(np.max(np.abs(x))) < 1e-6:
        raise ValueError("Trecho de áudio vazio ou silencioso.")
    return x


def extrair_caracteristicas(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fluxo espectral em 3 faixas (4 ms por quadro), energia grave e potência total."""
    if len(x) < 16000 * 3:
        raise ValueError("Selecione pelo menos 3 segundos de música para análise de andamento.")
    quadros = np.lib.stride_tricks.sliding_window_view(np.pad(x, (256, 256)), 512)[::64]
    win = np.hanning(512).astype(np.float32)
    blocos = []
    prev = np.zeros((2, 257), dtype=np.float32)
    for i in range(0, len(quadros), 1024):
        seg = quadros[i:i + 1024]
        mag = np.abs(np.fft.rfft(seg * win, axis=1))
        log = np.log1p(2.0 * mag)
        flux = np.maximum(log - np.concatenate([prev, log])[:-2], 0.0)
        prev = log[-2:]
        blocos.append(np.stack([
            flux[:, 1:6].sum(1),
            flux[:, 6:54].sum(1),
            flux[:, 54:].sum(1),
            np.sum(mag[:, 1:6] ** 2, 1),
            np.mean(seg ** 2, 1),
        ]))
    low, mid, high, grave, potencia = np.concatenate(blocos, axis=1)

    def norm(a):
        return np.minimum(2.0, a / max(1e-10, float(np.percentile(a, 98.5))))

    onset = 0.44 * norm(low) + 0.36 * norm(mid) + 0.20 * norm(high)
    return np.r_[0.0, onset[:-1]], grave, potencia


def estimar_bpm(fluxo: np.ndarray) -> list[float]:
    """Autocorrelação por FFT com reforço harmônico em 1x, 2x, 4x e 8x."""
    x = fluxo - np.mean(fluxo)
    n = 2 ** (len(x) * 2 - 1).bit_length()
    r = np.fft.irfft(np.abs(np.fft.rfft(x, n)) ** 2, n)[:len(x)]
    bpms = np.arange(65.0, 186.0, 0.05)
    score = np.zeros(len(bpms))
    for k in range(1, 17):
        lag = k * (60.0 * HZ) / bpms
        peso = (1.5 if k in (1, 2, 4, 8) else 0.75) / (1.0 + 0.055 * k)
        score += peso * np.interp(lag, np.arange(len(r)), r, right=0.0)
    escolhas = []
    for i in np.argsort(-score):
        b = round(float(bpms[i]), 2)
        if all(abs(b - v) > 2.0 for v in escolhas):
            escolhas.append(b)
        if len(escolhas) == 3:
            break
    return escolhas


def estimar_fase(fluxo: np.ndarray, bpm: float) -> float:
    """Histograma circular suavizado (1024 divisões) para achar a fase da batida."""
    periodo = 60.0 / bpm
    fase = np.rint((np.arange(len(fluxo)) / (HZ * periodo)) * 1024).astype(np.int64) % 1024
    hist = np.bincount(fase, weights=fluxo, minlength=1024)
    dist = np.minimum(np.arange(1024), 1024 - np.arange(1024)) * periodo / 1024.0
    suave = np.fft.irfft(np.fft.rfft(hist) * np.fft.rfft(np.exp(-0.5 * (dist / 0.011) ** 2)))
    i = int(np.argmax(suave))
    return float(periodo * i / 1024.0)


def envelopes_bandas(x: np.ndarray, taxa: int = 16000, passo_s: float = 0.02) -> dict:
    """Envelopes [0..1] a 50 Hz para grave (20-180 Hz), médio (180-2000 Hz) e agudo (2000-7500 Hz)."""
    passo = max(1, round(taxa * passo_s))
    jan = 512
    pad = np.pad(x, (jan, jan))
    janelas = np.lib.stride_tricks.sliding_window_view(pad, jan)[::passo]
    n_quadros = int(math.ceil(len(x) / passo))
    janelas = janelas[:n_quadros]
    win = np.hanning(jan).astype(np.float32)
    hz = np.fft.rfftfreq(jan, 1.0 / taxa)
    m_g = (hz >= 20) & (hz < 180)
    m_m = (hz >= 180) & (hz < 2000)
    m_a = (hz >= 2000) & (hz <= 7500)

    g, m, a = np.empty(len(janelas)), np.empty(len(janelas)), np.empty(len(janelas))
    for i in range(0, len(janelas), 512):
        p = np.abs(np.fft.rfft(janelas[i:i + 512] * win, axis=1)) ** 2
        g[i:i + len(p)] = p[:, m_g].sum(1)
        m[i:i + len(p)] = p[:, m_m].sum(1)
        a[i:i + len(p)] = p[:, m_a].sum(1)

    def suavizar_e_norm(arr):
        db = 10.0 * np.log10(np.maximum(arr, 1e-12))
        piso = float(np.percentile(db, 15))
        teto = max(piso + 6.0, float(np.percentile(db, 97)))
        bruto = np.clip((db - piso) / (teto - piso), 0.0, 1.0)
        # Ataque rápido (15 ms), queda suave (80 ms)
        up = 1.0 - math.exp(-passo_s / 0.015)
        dn = 1.0 - math.exp(-passo_s / 0.080)
        y = np.zeros_like(bruto)
        for k in range(len(bruto)):
            ant = y[k - 1] if k > 0 else 0.0
            v = bruto[k]
            y[k] = ant + (v - ant) * (up if v > ant else dn)
        return [round(float(v), 3) for v in y]

    return {
        "passo": round(passo_s, 4),
        "grave": suavizar_e_norm(g),
        "medio": suavizar_e_norm(m),
        "agudo": suavizar_e_norm(a),
    }


def analisar_faixa(arquivo: Path, *, inicio: float = 0.0, duracao: float | None = None, bpm: float | None = None) -> dict:
    x = decodificar_mono(arquivo, inicio=inicio, duracao=duracao)
    fluxo, grave, potencia = extrair_caracteristicas(x)
    candidatos = estimar_bpm(fluxo)
    bpm_final = float(bpm) if bpm else candidatos[0]
    fase = estimar_fase(fluxo, bpm_final)
    passo = 60.0 / bpm_final
    dur = len(x) / 16000.0
    if fase > passo - 0.018:
        fase = 0.0

    # Escolhe qual das 4 fases de compasso (0..3) concentra mais energia de ataque/grave (tempo forte)
    batidas = []
    t = fase
    while t < dur - 1e-4:
        batidas.append(round(t, 4))
        t += passo
    forcas = [0.0, 0.0, 0.0, 0.0]
    for k, tb in enumerate(batidas):
        idx = min(len(fluxo) - 1, round(tb * HZ))
        a, b = max(0, idx - 6), min(len(fluxo), idx + 7)
        forcas[k % 4] += float(fluxo[a:b].max())
    desloc_compasso = int(np.argmax(forcas))
    if desloc_compasso > 0:
        batidas = batidas[desloc_compasso:]

    forte_ref = float(np.percentile(fluxo, 95))
    media_grave = max(1e-9, float(np.mean(grave)))
    linhas = []
    for k, tb in enumerate(batidas):
        idx = min(len(fluxo) - 1, round(tb * HZ))
        a, b = max(0, idx - 14), min(len(fluxo), idx + 14)
        pico = a + int(np.argmax(fluxo[a:b]))
        i0, i1 = idx, min(len(potencia), round((tb + passo) * HZ))
        if i0 >= i1:
            continue
        linhas.append({
            "batida": k,
            "tempo_s": round(tb, 4),
            "origem_s": round(inicio + tb, 4),
            "ataque": round(float(fluxo[pico] / max(1e-9, forte_ref)), 2),
            "rms_db": round(float(10.0 * np.log10(max(1e-12, float(np.mean(potencia[i0:i1]))))), 1),
            "grave_rel_db": round(float(10.0 * np.log10(max(1e-12, float(np.mean(grave[i0:i1])) / media_grave))), 1),
        })

    return {
        "arquivo": arquivo.name,
        "inicio": inicio,
        "duracao": round(dur, 3),
        "bpm": bpm_final,
        "candidatos_bpm": candidatos,
        "batidas": batidas,
        "linhas": linhas,
        "bandas": envelopes_bandas(x),
        "_potencia": potencia,
        "_fluxo": fluxo,
    }


def sugerir_inicio_para_virada(analise: dict, virada_s: float, duracao_video: float, top_n: int = 5) -> list[dict]:
    """Encontra pontos de início (s) onde um lift/impacto da música cai exatamente em virada_s."""
    pot = analise["_potencia"]
    fluxo = analise["_fluxo"]
    dur = analise["duracao"]
    f_max = max(1e-9, float(np.max(fluxo)))
    pico_db = 10.0 * np.log10(max(1e-12, float(np.percentile(pot, 98))))

    def db_faixa(a_s, b_s):
        i0, i1 = max(0, round(a_s * HZ)), min(len(pot), round(b_s * HZ))
        if i1 <= i0:
            return -90.0
        return float(10.0 * np.log10(max(1e-12, float(np.mean(pot[i0:i1])))))

    cand = []
    for k, tb in enumerate(analise["batidas"]):
        if k % 4 != 0:
            continue  # alinha virada ao 1º tempo do compasso
        ini = tb - virada_s
        if ini < 0.0 or ini + duracao_video > dur - 0.3:
            continue
        lift = db_faixa(tb, tb + 2.0) - db_faixa(max(0.0, tb - 2.0), tb)
        corpo = db_faixa(ini, ini + duracao_video) - pico_db
        abertura = db_faixa(ini, ini + 1.0) - pico_db
        idx = min(len(fluxo) - 1, round(tb * HZ))
        kick = float(np.max(fluxo[max(0, idx - 3):min(len(fluxo), idx + 4)])) / f_max
        nota = min(lift, 12.0) + 3.0 * kick + 1.5 * min(0.0, corpo + 8.0) + 0.5 * min(0.0, abertura + 22.0)
        cand.append({
            "inicio_s": round(ini, 3),
            "virada_na_musica_s": round(tb, 3),
            "salto_energia_db": round(lift, 1),
            "ataque": round(kick, 2),
            "pontuacao": round(nota, 2),
        })
    cand.sort(key=lambda x: -x["pontuacao"])
    escolhidos = []
    for c in cand:
        if all(abs(c["inicio_s"] - e["inicio_s"]) >= 2.0 for e in escolhidos):
            escolhidos.append(c)
        if len(escolhidos) >= top_n:
            break
    return escolhidos


def salvar_grade_js(analise: dict, destino: Path):
    """Escreve grade.js compatível com motor.js (BATIDAS, compasso(), pulso() e reagirBanda())."""
    payload = {
        "bpm": analise["bpm"],
        "origem": analise["arquivo"],
        "inicio": analise["inicio"],
        "batidas": analise["batidas"],
        "bandas": analise["bandas"],
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("window.GRADE = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")


def salvar_mapa_svg(analise: dict, destino: Path):
    linhas = analise["linhas"]
    por_linha = 32
    alt = 110 + math.ceil(max(1, len(linhas)) / por_linha) * 150
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="{alt}" viewBox="0 0 1180 {alt}">',
        "<style>text{font:13px system-ui,sans-serif;fill:#222} .n{font:12px monospace} .t{font-size:20px;font-weight:700}</style>",
        '<rect width="100%" height="100%" fill="#f8f7f3"/>',
        f'<text class="t" x="28" y="34">{html_lib.escape(analise["arquivo"][:56])} · {analise["bpm"]:g} BPM</text>',
        '<text x="28" y="60">Cada coluna é uma batida. Azul = energia geral, laranja = graves relativos, ponto = força do ataque.</text>',
    ]
    for i, r in enumerate(linhas):
        col = i % por_linha
        x = 116 + col * 32
        y = 98 + (i // por_linha) * 150
        if col == 0:
            partes.append(f'<text class="n" x="24" y="{y + 54}">{r["tempo_s"]:.1f} s</text>')
        cor_fundo = "#e7e6e1" if (col // 4) % 2 == 0 else "#f0efe9"
        partes.append(f'<rect x="{x}" y="{y}" width="32" height="104" fill="{cor_fundo}"/>')
        if col % 4 == 0:
            partes.append(f'<text class="n" x="{x + 2}" y="{y - 6}">c{r["batida"] // 4}</text>')
        amp = max(0.0, min(74.0, (r["rms_db"] + 40.0) * 2.0))
        gr = max(0.0, min(20.0, (r["grave_rel_db"] + 9.0) * 1.25))
        partes.append(f'<rect x="{x + 4}" y="{y + 76 - amp:.1f}" width="24" height="{amp:.1f}" fill="#2157ce"/>')
        partes.append(f'<rect x="{x + 4}" y="{y + 100 - gr:.1f}" width="24" height="{gr:.1f}" fill="#de562b"/>')
        partes.append(f'<circle cx="{x + 16}" cy="{y + 72 - amp:.1f}" r="{min(4.0, 2.5 * r["ataque"]):.1f}" fill="#1a1a1a"/>')
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(partes + ["</svg>"]), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Analisa música externa: BPM, encaixe de virada e grade.js com bandas.")
    parser.add_argument("musica", type=Path, help="Arquivo de áudio (.mp3, .wav, .m4a...)")
    parser.add_argument("--inicio", type=float, default=None, help="Segundo inicial do trecho (padrão: 0, ou melhor sugestão de --virada)")
    parser.add_argument("--duracao", type=float, help="Duração do vídeo/trecho em segundos")
    parser.add_argument("--bpm", type=float, help="Forçar BPM conhecido (opcional)")
    parser.add_argument("--virada", type=float, help="Segundo do vídeo onde ocorre o gancho/virada principal (sugere --inicio)")
    parser.add_argument("--grade", type=Path, help="Salva grade.js compatível com motor.js")
    parser.add_argument("--mapa", type=Path, help="Salva mapa visual .svg das batidas e graves")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado no PATH.")
    musica = args.musica.resolve(strict=True)

    sug = []
    if args.virada is not None:
        an_completa = analisar_faixa(musica, inicio=0.0, duracao=None, bpm=args.bpm)
        print(f"Música: {an_completa['arquivo']} ({an_completa['duracao']:.1f} s) | BPM: {an_completa['bpm']:g} (candidatos: {an_completa['candidatos_bpm']})")
        print(f"Batidas detectadas na faixa: {len(an_completa['batidas'])} ({len(an_completa['batidas']) // 4} compassos)")
        dur_vid = args.duracao or min(30.0, an_completa["duracao"])
        sug = sugerir_inicio_para_virada(an_completa, args.virada, dur_vid)
        print(f"\nMelhores pontos de --inicio para virada em {args.virada:.2f} s (vídeo de {dur_vid:.1f} s):")
        if not sug:
            print("  (nenhum ponto cobre a duração inteira; tente música mais longa ou --duracao menor)")
        for i, s in enumerate(sug, 1):
            print(f"  {i}. --inicio {s['inicio_s']:6.2f}  (virada cai em {s['virada_na_musica_s']:6.2f} s da faixa | "
                  f"salto {s['salto_energia_db']:+4.1f} dB | ataque {s['ataque']:.2f})")

        if args.grade or args.mapa:
            if args.inicio is not None:
                inicio_saida = args.inicio
            elif sug:
                inicio_saida = sug[0]["inicio_s"]
                print(f"\nUsando melhor --inicio sugerido ({inicio_saida:.2f} s) para gerar os arquivos.")
            else:
                inicio_saida = 0.0
            an = analisar_faixa(musica, inicio=inicio_saida, duracao=args.duracao, bpm=args.bpm or an_completa["bpm"])
        else:
            an = an_completa
    else:
        inicio_saida = args.inicio if args.inicio is not None else 0.0
        an = analisar_faixa(musica, inicio=inicio_saida, duracao=args.duracao, bpm=args.bpm)
        print(f"Música: {an['arquivo']} ({an['duracao']:.1f} s) | BPM: {an['bpm']:g} (candidatos: {an['candidatos_bpm']})")
        print(f"Batidas detectadas: {len(an['batidas'])} ({len(an['batidas']) // 4} compassos)")

    if args.grade:
        salvar_grade_js(an, args.grade.resolve())
        print(f"  grade.js -> {args.grade.resolve()}")
    if args.mapa:
        salvar_mapa_svg(an, args.mapa.resolve())
        print(f"  mapa.svg -> {args.mapa.resolve()}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
