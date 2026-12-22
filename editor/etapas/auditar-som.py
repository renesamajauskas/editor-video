"""Audita o áudio de um vídeo final para o Julgador do som (editor/docs/julgadores/som.md).

Gera relatório com:
  1. Loudness integrado (LUFS), pico real (dBTP) e faixa dinâmica (LRA) via FFmpeg (ebur128) ou earshot.
  2. Compatibilidade em mono (detecção de cancelamento de fase em alto-falante de celular, em blocos de 100 ms).
  3. Auditoria nativa de sincronia dos window.CUES no áudio decodificado (desvio em ms até o pico/subida local),
     além de conferência de bordas (início e fim cortados ou silêncio longo no fecho).
  4. Quando o earshot opcional estiver instalado com os extras [listen,images], também gera a linha do tempo
     de eventos e a folha visual de som (folha-som.png).

Medições de fase mono e curva de sincronia adaptadas de Leonxlnx/cinetic (licença MIT).

Uso:
    python auditar-som.py meu-video
    python auditar-som.py meu-video --rapido            # só medições leves (pula earshot timeline/sheet)
    python auditar-som.py caminho/video.mp4 --info info.json -o pasta_saida
"""

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

import pastas

TAXA = 48000


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def converter_cues(info_path: Path, destino_cues: Path) -> Path | None:
    if not info_path or not info_path.is_file():
        return None
    info = json.loads(info_path.read_text(encoding="utf-8"))
    cues = info.get("CUES") or []
    if not cues:
        return None
    fps = float(info.get("fps") or 30)
    duracao = float(info.get("duracao") or 0)
    eventos = []
    for i, c in enumerate(cues):
        t = float(c.get("t", 0))
        tipo = str(c.get("tipo") or c.get("arquivo") or "sfx")
        eventos.append({
            "f": int(round(t * fps)),
            "kind": tipo,
            "id": f"cue:{tipo}:{i + 1}",
            "weight": float(c.get("vol", 1.0)),
            "pan": float(c.get("pan", 0.0)),
        })
    dados = {
        "fps": fps,
        "total": int(round(duracao * fps)) if duracao else (max((e["f"] for e in eventos), default=0) + int(fps)),
        "events": eventos,
    }
    destino_cues.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino_cues


def medir_ffmpeg(video: Path) -> str:
    r = rodar(["ffmpeg", "-hide_banner", "-i", str(video), "-af", "ebur128=peak=true", "-f", "null", "-"])
    texto = r.stderr or ""
    resumo = texto.rsplit("Summary:", 1)[-1] if "Summary:" in texto else texto
    lufs = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", resumo)
    lra = re.findall(r"LRA:\s+(-?\d+\.\d+)\s+LU", resumo)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", resumo)
    linhas = [
        "=== Medição via FFmpeg (ebur128) ===",
        f"Arquivo: {video}",
        f"Loudness integrado: {lufs[-1] + ' LUFS' if lufs else 'não detectado'}",
        f"Faixa dinâmica (LRA): {lra[-1] + ' LU' if lra else 'não detectado'}",
        f"Pico real (True Peak): {peak[-1] + ' dBTP' if peak else 'não detectado'}",
    ]
    return "\n".join(linhas)


def decodificar_pcm(video: Path, canais: int = 2, taxa: int = TAXA) -> np.ndarray:
    """Decodifica a primeira faixa de áudio em float32 normalizado."""
    af = "aresample=ochl=mono:rematrix_maxval=1" if canais == 1 else "anull"
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(video),
        "-map", "0:a:0", "-vn", "-af", af,
        "-ac", str(canais), "-ar", str(taxa), "-f", "f32le", "-",
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return np.zeros((0, canais), dtype=np.float32) if canais > 1 else np.zeros(0, dtype=np.float32)
    x = np.frombuffer(r.stdout, "<f4")
    if canais > 1:
        n = (len(x) // canais) * canais
        return x[:n].reshape(-1, canais)
    return x


def medir_fase_mono(pcm_estereo: np.ndarray, taxa: int = TAXA) -> dict:
    """Compara potência estéreo vs. soma mono em blocos de 100 ms (adaptado de Leonxlnx/cinetic, MIT).

    Perda >= 3 dB em blocos audíveis indica cancelamento de fase perceptível em alto-falante mono de celular.
    """
    if pcm_estereo.ndim != 2 or pcm_estereo.shape[1] < 2 or len(pcm_estereo) < taxa // 10:
        return {"pior_perda_db": 0.0, "instante_s": 0.0, "alerta": False, "blocos_afetados": 0}
    bloco = taxa // 10
    n_blocos = len(pcm_estereo) // bloco
    secoes = pcm_estereo[:n_blocos * bloco].reshape(n_blocos, bloco, pcm_estereo.shape[1])
    estereo = (secoes ** 2).mean(axis=(1, 2))
    mono = (secoes.mean(axis=2) ** 2).mean(axis=1)
    perda = 10.0 * np.log10((estereo + 1e-16) / (mono + 1e-16))
    piso = max(1e-6, float(estereo.max()) * 0.001)
    elegivel = np.where(estereo > piso, perda, 0.0)
    pos = int(np.argmax(elegivel))
    pior = round(float(elegivel[pos]), 2)
    afetados = int(np.sum(elegivel >= 3.0))
    return {
        "pior_perda_db": pior,
        "instante_s": round(pos / 10.0, 2),
        "alerta": pior >= 3.0,
        "blocos_afetados": afetados,
    }


def medir_bordas(pcm_mono: np.ndarray, taxa: int = TAXA) -> dict:
    """Analisa início e final do áudio decodificado: silêncio final e risco de corte seco."""
    if len(pcm_mono) < taxa // 20:
        return {"duracao_s": 0.0, "silencio_final_s": 0.0, "corte_seco_fim": False}
    dur = len(pcm_mono) / taxa
    passo = taxa // 100  # 10 ms
    n = len(pcm_mono) // passo
    blocos = pcm_mono[:n * passo].reshape(n, passo)
    rms = np.sqrt((blocos ** 2).mean(axis=1))
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    ativos = np.flatnonzero(rms_db > -45.0)
    silencio_final = round((n - 1 - int(ativos[-1])) * 0.01, 2) if len(ativos) else round(dur, 2)
    ultimos_50ms = float(rms_db[-5:].mean()) if n >= 5 else -120.0
    corte_seco = ultimos_50ms > -24.0
    return {
        "duracao_s": round(dur, 2),
        "silencio_final_s": silencio_final,
        "nivel_fim_dbfs": round(ultimos_50ms, 1),
        "corte_seco_fim": corte_seco,
    }


def medir_sincronia_cues(pcm_mono: np.ndarray, cues: list[dict], taxa: int = TAXA, janela_ms: float = 85.0) -> list[dict]:
    """Mede o ataque real no áudio decodificado em torno de cada cue de window.CUES (sem precisar de earshot).

    Usa envelope RMS de 5 ms e compara a subida de energia (fluxo positivo) em [-janela_ms, +janela_ms].
    """
    if not len(pcm_mono) or not cues:
        return []
    passo = max(1, round(taxa * 0.005))  # 5 ms
    n = len(pcm_mono) // passo
    if n < 6:
        return []
    blocos = pcm_mono[:n * passo].reshape(n, passo)
    rms = np.sqrt((blocos ** 2).mean(axis=1))
    pico_bloco = np.max(np.abs(blocos), axis=1)
    # Fluxo positivo de energia em dB contra a média dos 40 ms anteriores (8 blocos)
    db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    base = np.convolve(np.pad(db, (8, 0), mode="edge"), np.ones(8) / 8.0, mode="valid")[:n]
    subida = db - base
    raio = max(1, round(janela_ms / 5.0))

    resultados = []
    for c in cues:
        t = float(c.get("t", 0.0))
        tipo = str(c.get("tipo") or c.get("arquivo") or "sfx")
        idx = int(round(t / 0.005))
        if idx < 0 or idx >= n:
            continue
        a, b = max(0, idx - raio), min(n, idx + raio + 1)
        seg_sub = subida[a:b]
        seg_pico = pico_bloco[a:b]
        melhor_rel = int(np.argmax(seg_sub))
        melhor = a + melhor_rel
        subida_db = float(seg_sub[melhor_rel])
        offset_ms = round((melhor - idx) * 5.0, 1)
        pico_dbfs = round(20.0 * math.log10(max(1e-6, float(seg_pico.max()))), 1)
        no_alvo_dbfs = round(20.0 * math.log10(max(1e-6, float(pico_bloco[idx]))), 1)

        if subida_db < 2.0:
            estado = "sutil"
        elif abs(offset_ms) <= 66.0:
            estado = "ok"
        elif abs(offset_ms) <= 120.0:
            estado = "atencao"
        else:
            estado = "fora"
        resultados.append({
            "t": round(t, 3),
            "tipo": tipo,
            "offset_ms": offset_ms,
            "subida_db": round(subida_db, 1),
            "pico_dbfs": pico_dbfs,
            "no_alvo_dbfs": no_alvo_dbfs,
            "estado": estado,
        })
    return resultados


def formatar_auditoria_nativa(fase: dict, bordas: dict, sinc: list[dict]) -> str:
    linhas = ["", "=== Auditoria nativa (fase mono, bordas e sincronia) ==="]
    status_mono = "ALERTA (cancelamento perceptível em celular mono)" if fase["alerta"] else "ok"
    linhas.append(
        f"Compatibilidade mono: pior perda {fase['pior_perda_db']:.2f} dB em {fase['instante_s']:.2f} s "
        f"({fase['blocos_afetados']} bloco(s) >= 3 dB) -> {status_mono}"
    )
    aviso_borda = []
    if bordas["corte_seco_fim"]:
        aviso_borda.append(f"nível alto nos últimos 50 ms ({bordas['nivel_fim_dbfs']:.1f} dBFS: possível corte seco)")
    if bordas["silencio_final_s"] >= 2.0:
        aviso_borda.append(f"silêncio final longo ({bordas['silencio_final_s']:.2f} s)")
    linhas.append(
        f"Bordas do áudio: duração {bordas['duracao_s']:.2f} s, silêncio no fim {bordas['silencio_final_s']:.2f} s"
        + (f" -> ALERTA: {'; '.join(aviso_borda)}" if aviso_borda else " -> ok")
    )
    if sinc:
        fora = [x for x in sinc if x["estado"] in ("atencao", "fora")]
        ok_n = sum(1 for x in sinc if x["estado"] == "ok")
        sutil_n = sum(1 for x in sinc if x["estado"] == "sutil")
        linhas.append(
            f"Sincronia de CUES (janela ±85 ms): {len(sinc)} evento(s) analisado(s) "
            f"({ok_n} ok, {sutil_n} sutil/baixo, {len(fora)} atenção/fora)"
        )
        for item in sinc:
            if item["estado"] in ("atencao", "fora") or len(sinc) <= 20:
                linhas.append(
                    f"  - {item['t']:6.2f} s [{item['tipo']:14s}] offset {item['offset_ms']:+5.1f} ms | "
                    f"subida {item['subida_db']:+4.1f} dB | pico {item['pico_dbfs']:5.1f} dBFS | {item['estado']}"
                )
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


def main():
    parser = argparse.ArgumentParser(description="Audita áudio de vídeo final (FFmpeg + fase mono + sincronia + earshot opcional).")
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou arquivo .mp4")
    parser.add_argument("--de", choices=["legenda", "motion"], help="Qual saída escolher quando há mais de uma")
    parser.add_argument("--info", help="Caminho do info.json exportado pelo render.mjs (para checar sincronia de CUES)")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/previas ou pasta do vídeo)")
    parser.add_argument("--rapido", action="store_true", help="Roda só medições rápidas (pula earshot timeline e folha-som.png)")
    parser.add_argument("--detail", choices=["low", "normal", "high"], default="normal", help="Detalhe do earshot timeline/sheet")
    args = parser.parse_args()

    video, nome = resolver_video(args.video, args.de)
    if args.saida:
        pasta_saida = Path(args.saida).resolve()
    elif nome:
        pasta_saida = pastas.pasta(nome, "previas")
    else:
        pasta_saida = video.parent / "auditoria-som"
    pasta_saida.mkdir(parents=True, exist_ok=True)

    info_path = Path(args.info).resolve() if args.info else (
        pastas.pasta(nome, pastas.MOTION) / "info.json" if nome else None
    )
    cues_info = []
    if info_path and info_path.is_file():
        cues_info = json.loads(info_path.read_text(encoding="utf-8")).get("CUES") or []
    cues_path = converter_cues(info_path, pasta_saida / "cues-earshot.json") if info_path else None

    relatorio = [f"# Auditoria de som: {video.name}", ""]
    earshot_bin = shutil.which("earshot")

    if shutil.which("ffmpeg") is None and not earshot_bin:
        sys.exit("Nem earshot nem ffmpeg encontrados no PATH.")

    if not earshot_bin:
        relatorio.append(medir_ffmpeg(video))
    else:
        print(f"  Medindo com earshot measure: {video.name}")
        rm = rodar([earshot_bin, "measure", str(video)])
        relatorio.append("=== earshot measure ===")
        relatorio.append((rm.stdout or rm.stderr).strip())

        if not args.rapido:
            cmd_tl = [earshot_bin, "timeline", str(video), "--detail", args.detail]
            if cues_path:
                cmd_tl += ["--cues", str(cues_path)]
            print("  Gerando linha do tempo (earshot timeline)...")
            rt = rodar(cmd_tl)
            relatorio.append("\n=== earshot timeline ===")
            if rt.returncode == 0:
                relatorio.append(rt.stdout.strip())
            else:
                relatorio.append(f"[indisponível] {(rt.stderr or rt.stdout).strip()}")

            folha = pasta_saida / "folha-som.png"
            cmd_sh = [earshot_bin, "sheet", str(video), "-o", str(folha), "--detail", args.detail]
            if cues_path:
                cmd_sh += ["--cues", str(cues_path)]
            print(f"  Gerando folha visual de som ({folha.name})...")
            rs = rodar(cmd_sh)
            if rs.returncode == 0 and folha.is_file():
                relatorio.append(f"\nFolha visual gerada: {folha}")
            else:
                relatorio.append(f"\n[folha-som.png indisponível] {(rs.stderr or rs.stdout).strip()}")

    if shutil.which("ffmpeg") is not None:
        pcm_st = decodificar_pcm(video, canais=2)
        pcm_mono = decodificar_pcm(video, canais=1)
        fase = medir_fase_mono(pcm_st)
        bordas = medir_bordas(pcm_mono)
        sinc = medir_sincronia_cues(pcm_mono, cues_info)
        relatorio.append(formatar_auditoria_nativa(fase, bordas, sinc))
        (pasta_saida / "auditoria-som.json").write_text(
            json.dumps({"arquivo": video.name, "fase_mono": fase, "bordas": bordas, "sincronia_cues": sinc},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    arq_relatorio = pasta_saida / "auditoria-som.txt"
    arq_relatorio.write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print(f"  Relatório -> {arq_relatorio}")
    if (pasta_saida / "folha-som.png").is_file():
        print(f"  Folha     -> {pasta_saida / 'folha-som.png'}")


if __name__ == "__main__":
    main()
