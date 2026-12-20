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
from pathlib import Path

import desempenho
import pastas

EXTENSOES_VIDEO = pastas.EXTENSOES_VIDEO
SILENCIO_MINIMO_PADRAO = 0.5   # segundos sem fala para considerar silêncio
MARGEM_PADRAO = 0.15           # segundos de silêncio mantidos ao redor da fala
DURACAO_MINIMA_TRECHO = 0.02   # trechos menores que isso são ignorados
FADE_EMENDA = 0.01             # segundos de fade de áudio nas emendas entre trechos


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


def montar_filtro(trechos):
    """Monta o filtro do FFmpeg que recorta cada trecho e os concatena."""
    partes = []
    for i, (inicio, fim) in enumerate(trechos):
        # fade curto nas pontas do áudio de cada trecho evita estalos nas emendas
        fade = min(FADE_EMENDA, (fim - inicio) / 2)
        partes.append(
            f"[0:v]trim=start={inicio:.3f}:end={fim:.3f},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim=start={inicio:.3f}:end={fim:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d={fade:.3f},afade=t=out:st={fim - inicio - fade:.3f}:d={fade:.3f}[a{i}];"
        )
    entradas = "".join(f"[v{i}][a{i}]" for i in range(len(trechos)))
    partes.append(f"{entradas}concat=n={len(trechos)}:v=1:a=1[v][a]")
    return "\n".join(partes)


def cortar_video(video, trechos, destino):
    """Gera o vídeo contendo apenas os trechos mantidos. Retorna True em caso de sucesso."""
    with tempfile.TemporaryDirectory() as pasta_tmp:
        script = Path(pasta_tmp) / "filtro.txt"
        script.write_text(montar_filtro(trechos), encoding="utf-8")
        comando = [
            "ffmpeg", "-y", "-v", "error", "-stats",
            "-i", str(video),
            "-/filter_complex", str(script),
            "-map", "[v]", "-map", "[a]",
            *desempenho.flags_video("intermediario"),
            "-c:a", "aac", "-b:a", "192k",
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
