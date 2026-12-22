"""Remove os silêncios de vídeos com base na transcrição e reajusta os tempos da transcrição.

Uso:
    python 03-remover-silencios.py meu-video
    python 03-remover-silencios.py "videos/meu-video/original.mp4"
    python 03-remover-silencios.py videos --silencio-minimo 0.4 --margem 0.1
    python 03-remover-silencios.py video1.mp4 video2.mp4 -o minha_pasta -t pasta_transcricoes

A entrada pode ser o nome do vídeo (usa videos/<nome>/original.*), a pasta videos/<nome>, a
pasta videos (todos os vídeos), um arquivo de vídeo ou uma pasta qualquer com vídeos (veja
pastas.py). Para cada vídeo é lida a transcrição videos/<nome>/transcricoes/<nome>.json
(gerada pelo 02-transcrever-audio.py). Um silêncio é todo intervalo sem fala maior que --silencio-minimo
(inclusive no início e no fim do vídeo). Em cada silêncio removido, uma margem
(--margem) de cada lado é mantida para a fala não ficar cortada seca.

São gerados, em videos/<nome>/etapas/03-sem-silencio (ou -o):
  - <nome>.mp4, o vídeo sem os silêncios;
  - <nome>.json e <nome>.txt, a transcrição com os tempos ajustados ao novo vídeo
    (mesmo formato do 02-transcrever-audio.py, além do campo "cortes_removidos").
Os tempos estão em segundos.

Requer o FFmpeg instalado e disponível no PATH.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import desempenho
import pastas

EXTENSOES_VIDEO = pastas.EXTENSOES_VIDEO
SILENCIO_MINIMO_PADRAO = 0.5   # segundos sem fala para considerar silêncio
MARGEM_PADRAO = 0.15           # segundos de silêncio mantidos ao redor da fala
DURACAO_MINIMA_TRECHO = 0.02   # trechos menores que isso são ignorados
FADE_EMENDA = 0.01             # segundos de fade de áudio nas emendas entre trechos
TRANSFERENCIAS_HDR = {"arib-std-b67", "smpte2084"}
FILTRO_HDR_PARA_SDR = (
    "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
    "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
)


def listar_videos(entradas):
    """Expande os nomes de vídeo, arquivos e pastas recebidos em uma lista de vídeos originais."""
    return pastas.expandir(entradas, None, EXTENSOES_VIDEO)


def duracao_do_video(video):
    """Lê a duração do vídeo com o ffprobe."""
    comando = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True)
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr[-500:])
    return float(resultado.stdout.strip())


def calcular_cortes(palavras, duracao, silencio_minimo, margem):
    """Devolve a lista de intervalos (inicio, fim) a remover.

    Um intervalo sem fala (entre palavras, antes da primeira ou depois da última)
    só é cortado se for maior que `silencio_minimo`; o corte preserva `margem` de cada lado.
    """
    # limites da fala: (fim da palavra anterior, início da próxima)
    lacunas = [(0.0, palavras[0]["inicio"])]
    for atual, proxima in zip(palavras, palavras[1:]):
        lacunas.append((atual["fim"], proxima["inicio"]))
    lacunas.append((palavras[-1]["fim"], duracao))

    cortes = []
    for i, (inicio, fim) in enumerate(lacunas):
        if fim - inicio <= silencio_minimo:
            continue
        # no começo e no fim do vídeo só há margem do lado da fala
        corte_inicio = inicio + (margem if i > 0 else 0.0)
        corte_fim = fim - (margem if i < len(lacunas) - 1 else 0.0)
        if corte_fim - corte_inicio > DURACAO_MINIMA_TRECHO:
            cortes.append((round(corte_inicio, 3), round(corte_fim, 3)))
    return cortes


def trechos_mantidos(cortes, duracao):
    """Inverte a lista de cortes: devolve os intervalos (inicio, fim) que permanecem."""
    trechos = []
    posicao = 0.0
    for inicio, fim in cortes:
        if inicio - posicao > DURACAO_MINIMA_TRECHO:
            trechos.append((posicao, inicio))
        posicao = fim
    if duracao - posicao > DURACAO_MINIMA_TRECHO:
        trechos.append((posicao, duracao))
    return trechos


def ajustar_tempo(tempo, cortes):
    """Converte um tempo do vídeo original para o tempo do vídeo sem silêncios."""
    removido = 0.0
    for inicio, fim in cortes:
        if tempo >= fim:
            removido += fim - inicio
        elif tempo > inicio:
            removido += tempo - inicio
        else:
            break
    return tempo - removido


def ajustar_transcricao(dados, cortes, duracao_nova):
    """Cria a transcrição com os tempos recalculados após a remoção dos silêncios."""
    palavras = []
    for p in dados["palavras"]:
        inicio = ajustar_tempo(p["inicio"], cortes)
        fim = ajustar_tempo(p["fim"], cortes)
        palavras.append({
            "palavra": p["palavra"],
            "inicio": round(inicio, 3),
            "fim": round(max(fim, inicio), 3),
        })
    return {
        "arquivo": dados.get("arquivo"),
        "duracao": round(duracao_nova, 3),
        "duracao_original": dados["duracao"],
        "cortes_removidos": [{"inicio": i, "fim": f} for i, f in cortes],
        "palavras": palavras,
    }


def sondar_video(video):
    """Retorna (fps: Fraction, eh_hdr: bool) do stream de vídeo."""
    comando = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=avg_frame_rate,r_frame_rate,color_transfer",
        "-of", "json", str(video),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True)
    fps = Fraction(30, 1)
    hdr = False
    if resultado.returncode == 0:
        streams = json.loads(resultado.stdout).get("streams") or []
        if streams:
            st = streams[0]
            for chave in ("avg_frame_rate", "r_frame_rate"):
                bruto = st.get(chave, "")
                if bruto and bruto != "0/0":
                    try:
                        cand = Fraction(bruto)
                        if 10 <= float(cand) <= 120:
                            fps = cand
                            break
                    except ValueError:
                        pass
            hdr = (st.get("color_transfer") or "").strip().lower() in TRANSFERENCIAS_HDR
    return fps, hdr


def alinhar_trechos_a_quadro(trechos, fps):
    """Converte trechos [(ini, fim)] em segundos para quadros inteiros [(f_ini, f_fim)]."""
    taxa = float(fps)
    quadros = []
    for inicio, fim in trechos:
        f_ini = max(0, int(round(inicio * taxa)))
        f_fim = max(f_ini + 1, int(round(fim * taxa)))
        if quadros and f_ini < quadros[-1][1]:
            f_ini = quadros[-1][1]
        if f_fim > f_ini:
            quadros.append((f_ini, f_fim))
    return quadros


def montar_filtro(trechos, fps=None, hdr=False):
    """Monta o filtro do FFmpeg que recorta cada trecho e os concatena.

    Quando `fps` é informado, normaliza VFR e recorta vídeo em quadros inteiros (start_frame/end_frame)
    com áudio no instante exato correspondente (f / fps), evitando deriva de 1 quadro por emenda.
    """
    partes = []
    n = len(trechos)
    if fps is not None:
        quadros = alinhar_trechos_a_quadro(trechos, fps)
        n = len(quadros)
        fps_txt = f"{fps.numerator}/{fps.denominator}"
        pre_v = f"fps={fps_txt},setpts=PTS-STARTPTS"
        if hdr:
            pre_v += f",{FILTRO_HDR_PARA_SDR}"
        split_v = f",split={n}" + "".join(f"[s{i}]" for i in range(n)) if n > 1 else "[s0]"
        split_a = f"asplit={n}" + "".join(f"[b{i}]" for i in range(n)) if n > 1 else "anull[b0]"
        partes.append(f"[0:v]{pre_v}{split_v};")
        partes.append(f"[0:a]{split_a};")
        taxa = float(fps)
        for i, (f_ini, f_fim) in enumerate(quadros):
            t_ini, t_fim = f_ini / taxa, f_fim / taxa
            dur = t_fim - t_ini
            fade = min(FADE_EMENDA, dur / 2)
            partes.append(
                f"[s{i}]trim=start_frame={f_ini}:end_frame={f_fim},setpts=PTS-STARTPTS[v{i}];"
                f"[b{i}]atrim=start={t_ini:.6f}:end={t_fim:.6f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d={fade:.4f},afade=t=out:st={max(0.0, dur - fade):.4f}:d={fade:.4f}[a{i}];"
            )
    else:
        for i, (inicio, fim) in enumerate(trechos):
            dur = fim - inicio
            fade = min(FADE_EMENDA, dur / 2)
            partes.append(
                f"[0:v]trim=start={inicio:.3f}:end={fim:.3f},setpts=PTS-STARTPTS[v{i}];"
                f"[0:a]atrim=start={inicio:.3f}:end={fim:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:d={fade:.4f},afade=t=out:st={max(0.0, dur - fade):.4f}:d={fade:.4f}[a{i}];"
            )
    entradas = "".join(f"[v{i}][a{i}]" for i in range(n))
    partes.append(f"{entradas}concat=n={n}:v=1:a=1[vc][a];[vc]{desempenho.FILTRO_COR_BT709}[v]")
    return "\n".join(partes)


def cortar_video(video, trechos, destino):
    """Gera o vídeo contendo apenas os trechos mantidos. Retorna True em caso de sucesso."""
    fps, hdr = sondar_video(video)
    if hdr:
        print("  Vídeo HDR detectado: convertendo para SDR (BT.709).")
    with tempfile.TemporaryDirectory() as pasta_tmp:
        script = Path(pasta_tmp) / "filtro.txt"
        script.write_text(montar_filtro(trechos, fps=fps, hdr=hdr), encoding="utf-8")
        comando = [
            "ffmpeg", "-y", "-v", "error", "-stats",
            "-i", str(video),
            "-/filter_complex", str(script),
            "-map", "[v]", "-map", "[a]",
            *desempenho.flags_video("intermediario"),
            *desempenho.flags_audio("intermediario"),
            "-movflags", "+faststart",
            str(destino),
        ]
        resultado = subprocess.run(comando)
    return resultado.returncode == 0


def carregar_transcricao(video, pasta_transcricoes):
    caminho = Path(pasta_transcricoes) / f"{pastas.nome_do_video(video)}.json"
    if not caminho.is_file():
        raise FileNotFoundError(
            f"Transcrição não encontrada: {caminho}\nRode antes a etapa anterior."
        )
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    if not dados.get("palavras"):
        raise ValueError("A transcrição não tem palavras.")
    return dados


def processar(video, args):
    nome = pastas.nome_do_video(video)
    dados = carregar_transcricao(video, args.transcricoes or pastas.pasta(nome, pastas.TRANSCRICOES))
    duracao = duracao_do_video(video)
    cortes = calcular_cortes(dados["palavras"], duracao, args.silencio_minimo, args.margem)
    trechos = trechos_mantidos(cortes, duracao)
    if not cortes:
        print("  Nenhum silêncio encontrado; o vídeo não foi alterado.")
        return False

    removido = sum(f - i for i, f in cortes)
    duracao_nova = duracao - removido
    print(f"  {len(cortes)} silêncio(s) removido(s): {removido:.1f}s de {duracao:.1f}s "
          f"(novo vídeo: {duracao_nova:.1f}s)")

    pasta_saida = Path(args.saida) if args.saida else pastas.pasta(nome, pastas.SEM_SILENCIO)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / f"{nome}.mp4"
    if not cortar_video(video, trechos, destino):
        raise RuntimeError("O FFmpeg falhou ao cortar o vídeo.")

    nova = ajustar_transcricao(dados, cortes, duracao_nova)
    destino_json = pasta_saida / f"{nome}.json"
    destino_json.write_text(json.dumps(nova, ensure_ascii=False, indent=2), encoding="utf-8")
    destino_txt = pasta_saida / f"{nome}.txt"
    destino_txt.write_text(" ".join(p["palavra"] for p in nova["palavras"]), encoding="utf-8")
    print(f"  -> {destino}")
    print(f"  -> {destino_json}")
    print(f"  -> {destino_txt}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Remove os silêncios de vídeos com base na transcrição e ajusta os tempos dela."
    )
    parser.add_argument(
        "entradas", nargs="+",
        help="Nomes de vídeo, arquivos de vídeo ou pastas (videos, videos/<nome> ou outra pasta com vídeos)",
    )
    parser.add_argument(
        "-o", "--saida",
        help="Pasta de saída (padrão: videos/<nome>/etapas/03-sem-silencio)",
    )
    parser.add_argument(
        "-t", "--transcricoes",
        help="Pasta com os JSON de transcrição (padrão: videos/<nome>/transcricoes)",
    )
    parser.add_argument(
        "-s", "--silencio-minimo", type=float, default=SILENCIO_MINIMO_PADRAO,
        help=f"Segundos sem fala para considerar silêncio (padrão: {SILENCIO_MINIMO_PADRAO})",
    )
    parser.add_argument(
        "-m", "--margem", type=float, default=MARGEM_PADRAO,
        help=f"Segundos de silêncio mantidos ao redor da fala (padrão: {MARGEM_PADRAO})",
    )
    args = parser.parse_args()

    if args.margem < 0 or args.silencio_minimo < 2 * args.margem:
        sys.exit("--silencio-minimo deve ser pelo menos o dobro de --margem (e --margem >= 0).")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    videos = listar_videos(args.entradas)
    if not videos:
        sys.exit("Nenhum vídeo encontrado.")

    sucessos = 0
    for video in videos:
        print(f"Removendo silêncios de: {video.name}")
        try:
            if processar(video, args):
                sucessos += 1
        except Exception as erro:
            print(f"[erro] Falha ao processar {video.name}:\n{erro}")

    print(f"\nConcluído: {sucessos}/{len(videos)} arquivo(s) processado(s).")


if __name__ == "__main__":
    main()
