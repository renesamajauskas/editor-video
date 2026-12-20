"""Extrai o áudio de vídeos usando o FFmpeg e salva em MP3 dentro do projeto.

Uso:
    python 01-extrair-audio-do-video.py meu-video
    python 01-extrair-audio-do-video.py caminho/do/video.mp4 --mover
    python 01-extrair-audio-do-video.py videos
    python 01-extrair-audio-do-video.py video1.mp4 video2.mov -o minha_pasta

Cada vídeo tem a sua pasta, <projeto>/videos/<nome>/ (veja pastas.py). A entrada pode ser o
nome do vídeo (usa videos/<nome>/original.*), a pasta videos/<nome>, a pasta videos (todos
os vídeos), um arquivo de vídeo ou uma pasta qualquer com vídeos.

O MP3 é salvo, por padrão, em videos/<nome>/audio/<nome>.mp3. Para um vídeo que ainda está
fora de videos/, o nome é o do arquivo; com --mover ele é levado para
videos/<nome>/original.<extensão> (trocando _ por - no nome), para as próximas etapas o
acharem só pelo nome.
Requer o FFmpeg instalado e disponível no PATH.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import pastas

EXTENSOES_VIDEO = pastas.EXTENSOES_VIDEO


def mover_para_o_projeto(video):
    """Leva um vídeo de fora de videos/ para videos/<nome>/original.<extensão> (com - no lugar de _)."""
    if pastas.PASTA_VIDEOS in video.resolve().parents:
        return video
    nome = pastas.nome_do_video(video).replace("_", "-")
    destino = pastas.pasta_do_video(nome) / f"{pastas.NOME_ORIGINAL}{video.suffix.lower()}"
    if destino.exists():
        print(f"[aviso] {destino} já existe; o vídeo não foi movido")
        return video
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(video), str(destino))
    print(f"  Vídeo movido para {destino}")
    return destino


def extrair_audio(video, pasta_saida):
    """Extrai o áudio de um vídeo para MP3. Retorna o caminho do MP3 ou None em caso de erro."""
    nome = pastas.nome_do_video(video)
    pasta_saida = Path(pasta_saida) if pasta_saida else pastas.pasta(nome, pastas.AUDIO)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / f"{nome}.mp3"
    comando = [
        "ffmpeg",
        "-y",               # sobrescreve se já existir
        "-i", str(video),
        "-vn",              # ignora o vídeo
        # Alguns vídeos têm o áudio começando depois do vídeo (start_time > 0). Preenche esse
        # atraso com silêncio para o tempo do MP3 ser igual ao tempo do vídeo.
        "-af", "aresample=async=1:first_pts=0",
        "-acodec", "libmp3lame",
        "-q:a", "2",        # qualidade VBR alta (~190 kbps)
        str(destino),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True)
    if resultado.returncode != 0:
        print(f"[erro] Falha ao processar {video.name}:\n{resultado.stderr[-500:]}")
        return None
    return destino


def main():
    parser = argparse.ArgumentParser(description="Extrai o áudio de vídeos para MP3 usando FFmpeg.")
    parser.add_argument(
        "entradas", nargs="+",
        help="Nomes de vídeo, arquivos de vídeo ou pastas (videos, videos/<nome> ou outra pasta com vídeos)",
    )
    parser.add_argument(
        "-o", "--saida",
        help="Pasta de saída dos MP3 (padrão: videos/<nome>/audio)",
    )
    parser.add_argument(
        "--mover", action="store_true",
        help="Move vídeos que estão fora de videos/ para videos/<nome>/original.<extensão>",
    )
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None:
        sys.exit("FFmpeg não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    videos = pastas.expandir(args.entradas, None, EXTENSOES_VIDEO)
    if not videos:
        sys.exit("Nenhum vídeo encontrado.")

    sucessos = 0
    for video in videos:
        print(f"Extraindo áudio de: {video.name} ({pastas.nome_do_video(video)})")
        if args.mover:
            video = mover_para_o_projeto(video)
        destino = extrair_audio(video, args.saida)
        if destino:
            print(f"  -> {destino}")
            sucessos += 1

    print(f"\nConcluído: {sucessos}/{len(videos)} arquivo(s) convertido(s).")


if __name__ == "__main__":
    main()
