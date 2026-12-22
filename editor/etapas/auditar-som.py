"""Audita o áudio de um vídeo final para o Julgador do som (editor/docs/julgadores/som.md).

Gera relatório de loudness, pico real, LRA e, quando o earshot opcional estiver instalado com os
extras [listen,images], também gera a linha do tempo de eventos, a sincronia com window.CUES e a
folha visual de som (folha-som.png).

Uso:
    python auditar-som.py meu-video
    python auditar-som.py meu-video --rapido            # só medição (sem modelos de audição)
    python auditar-som.py caminho/video.mp4 --info info.json -o pasta_saida

Sem earshot instalado, faz fallback limpo com FFmpeg (ebur128) para medir LUFS, pico real e LRA.
Instalação opcional do earshot: assets/sound-effects/earshot/LEIAME.md.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pastas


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
    lufs = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", texto)
    lra = re.findall(r"LRA:\s+(-?\d+\.\d+)\s+LU", texto)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", texto)
    linhas = [
        "=== Medição via FFmpeg (ebur128) ===",
        f"Arquivo: {video}",
        f"Loudness integrado: {lufs[-1] + ' LUFS' if lufs else 'não detectado'}",
        f"Faixa dinâmica (LRA): {lra[-1] + ' LU' if lra else 'não detectado'}",
        f"Pico real (True Peak): {peak[-1] + ' dBTP' if peak else 'não detectado'}",
        "",
        "Nota: earshot opcional não instalado. Para gerar folha-som.png e auditoria de sincronia,",
        "siga as instruções em assets/sound-effects/earshot/LEIAME.md.",
    ]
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
    parser = argparse.ArgumentParser(description="Audita áudio de vídeo final (FFmpeg + earshot opcional).")
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou arquivo .mp4")
    parser.add_argument("--de", choices=["legenda", "motion"], help="Qual saída escolher quando há mais de uma")
    parser.add_argument("--info", help="Caminho do info.json exportado pelo render.mjs (para checar sincronia de CUES)")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/previas ou pasta do vídeo)")
    parser.add_argument("--rapido", action="store_true", help="Roda só a medição (pula timeline e folha-som.png)")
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
    cues_path = converter_cues(info_path, pasta_saida / "cues-earshot.json") if info_path else None

    relatorio = [f"# Auditoria de som: {video.name}", ""]
    earshot_bin = shutil.which("earshot")

    if not earshot_bin:
        if shutil.which("ffmpeg") is None:
            sys.exit("Nem earshot nem ffmpeg encontrados no PATH.")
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

    arq_relatorio = pasta_saida / "auditoria-som.txt"
    arq_relatorio.write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print(f"  Relatório -> {arq_relatorio}")
    if (pasta_saida / "folha-som.png").is_file():
        print(f"  Folha     -> {pasta_saida / 'folha-som.png'}")


if __name__ == "__main__":
    main()
