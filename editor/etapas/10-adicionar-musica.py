"""Coloca uma música de fundo no vídeo final, que abaixa sozinha quando você fala (ducking).
Etapa opcional: o vídeo final não é alterado e a imagem não é recodificada.

Uso:
    python 10-adicionar-musica.py meu-video
    python 10-adicionar-musica.py meu-video --limite 15
    python 10-adicionar-musica.py meu-video -m outra-musica.mp3 --inicio 30
    python 10-adicionar-musica.py meu-video --volume -10
    python 10-adicionar-musica.py meu-video -m gerada
    python 10-adicionar-musica.py meu-video --de legenda

O vídeo pode ser informado pelo nome ou pela pasta videos/<nome> (usa o vídeo final mais recente:
FINAL-legenda.mp4, do 09-adicionar-legendas.py, ou FINAL-motion.mp4, do 09-motion-graphics.py; --de
escolhe qual), ou pelo caminho (veja pastas.py). A música padrão é assets/soundtracks/soundtrack-lofi-flat.mp3; use
-m para outra. -m gerada usa a música criada pelo 09-motion-graphics.py --musica
(videos/<nome>/motion/trilha.wav), que já tem a duração e as batidas do vídeo: use com --inicio 0.

O que é feito:
  - A música é medida e ajustada sozinha: nas pausas ela fica --volume dB abaixo da voz (padrão -8);
    enquanto você fala, o ducking a abaixa mais uns dB, para a voz ficar sempre à frente.
  - Corte de graves e uma reentrância em 2 kHz na música, para deixar espaço para a voz.
  - Entrada suave (1,5 s) e saída suave (3 s) no fim do vídeo.
  - O volume final do vídeo volta a ser normalizado (-16 LUFS, como no 06-tratar-audio.py).

É gerado o vídeo com o mesmo nome e -com-musica (FINAL-legenda-com-musica.mp4 ou
FINAL-motion-com-musica.mp4). Com --limite, que trata só os primeiros segundos
para testar, é gerado videos/<nome>/previas/previa-musica.mp4. Com -o, na pasta informada.

Requer o FFmpeg no PATH.
"""

import argparse
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pastas

MUSICA_PADRAO = pastas.PASTA_ASSETS / "soundtracks" / "soundtrack-lofi-flat.mp3"
NOME_PREVIA = "previa-musica.mp4"
PASTA_PREVIAS = "previas"
VOLUME_PADRAO = -8.0           # dB abaixo da voz, nas pausas
ENTRADA = 1.5                  # segundos de fade-in
SAIDA = 3.0                    # segundos de fade-out
EQUALIZACAO = "highpass=f=60,equalizer=f=2000:t=q:w=0.7:g=-3"
DUCKING = "sidechaincompress=threshold=0.04:ratio=4:attack=30:release=600:makeup=1"
TAXA = 48000


def _carregar_modulo_audio():
    """Importa o 06-tratar-audio.py (o nome tem hífen e começa com número, então não dá para usar import)."""
    caminho = Path(__file__).resolve().parent / "06-tratar-audio.py"
    spec = importlib.util.spec_from_file_location("tratar_audio", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


audio = _carregar_modulo_audio()


def duracao(arquivo):
    r = audio.rodar(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arquivo)])
    return float(r.stdout.strip())


def volume_integrado(arquivo, filtros="anull"):
    """Volume (LUFS) do áudio depois de `filtros`."""
    r = audio.rodar(["ffmpeg", "-y", "-v", "info", "-i", str(arquivo), "-af", f"{filtros},ebur128", "-f", "null", "-"])
    achados = re.findall(r"I:\s+(-?\d+\.\d+) LUFS", r.stderr)
    if not achados:
        raise RuntimeError("não foi possível medir o volume")
    return float(achados[-1])


def processar(video, args):
    nome = pastas.nome_do_video(video)
    total = duracao(video)
    if args.limite:
        total = min(total, args.limite)
    musica = Path(args.musica)
    if duracao(musica) - args.inicio < total:
        raise ValueError(f"a música tem só {duracao(musica) - args.inicio:.1f}s a partir de {args.inicio}s; "
                         f"o vídeo tem {total:.1f}s (use --inicio menor ou outra música)")

    destino = (Path(args.saida) / (f"{nome}-previa-musica.mp4" if args.limite else f"{nome}.mp4") if args.saida
               else pastas.pasta(nome, PASTA_PREVIAS) / NOME_PREVIA if args.limite
               else pastas.com_musica(video) if video.parent == pastas.pasta_do_video(nome)
               else pastas.pasta_do_video(nome) / f"{video.stem}{pastas.SUFIXO_MUSICA}.mp4")
    destino.parent.mkdir(parents=True, exist_ok=True)

    recorte = f"atrim=start={args.inicio}:duration={total},asetpts=PTS-STARTPTS"
    formato = f"aformat=sample_rates={TAXA}:channel_layouts=stereo"
    voz_lufs = volume_integrado(video, f"atrim=duration={total}")
    musica_lufs = volume_integrado(musica, f"{recorte},{EQUALIZACAO}")
    ganho = voz_lufs + args.volume - musica_lufs
    print(f"  Voz: {voz_lufs:.1f} LUFS; música: {musica_lufs:.1f} LUFS -> ganho de {ganho:+.1f} dB "
          f"(fundo a {voz_lufs + args.volume:.1f} LUFS nas pausas)")

    grafo = (
        f"[1:a]{recorte},{formato},{EQUALIZACAO},volume={ganho:.2f}dB,"
        f"afade=t=in:d={ENTRADA},afade=t=out:st={max(0.0, total - SAIDA):.2f}:d={SAIDA}[m];"
        f"[0:a]{formato},asplit=2[v][gatilho];"
        f"[m][gatilho]{DUCKING}[md];"
        f"[v][md]amix=inputs=2:normalize=0:duration=first[mix]"
    )
    with tempfile.TemporaryDirectory() as pasta_tmp:
        mistura, final = Path(pasta_tmp) / "mistura.wav", Path(pasta_tmp) / "final.wav"
        print("  Misturando...")
        audio.rodar(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(musica), "-t", str(total),
                     "-filter_complex", grafo, "-map", "[mix]", "-c:a", "pcm_s16le", str(mistura)])
        print("  Normalizando o volume...")
        m = audio.medir_volume(mistura, "anull", args.lufs, audio.PICO_PADRAO, audio.LRA_PADRAO)
        loudnorm = (f"loudnorm=I={args.lufs}:TP={audio.PICO_PADRAO}:LRA={audio.LRA_PADRAO}:measured_I={m['input_i']}"
                    f":measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
                    f":offset={m['target_offset']}:linear=true")
        audio.rodar(["ffmpeg", "-y", "-v", "error", "-i", str(mistura), "-af",
                     f"{loudnorm},aresample={TAXA},alimiter=limit=0.89:level=false", "-c:a", "pcm_s16le", str(final)])
        print("  Colocando o áudio no vídeo...")
        audio.juntar(video, final, destino, args.limite, final=True)
    print(f"  -> {destino}")


def main():
    parser = argparse.ArgumentParser(description="Adiciona música de fundo com ducking ao vídeo final.")
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou vídeo (com o nome: o FINAL-*.mp4 mais recente)")
    parser.add_argument("--de", choices=["legenda", "motion"], help="Qual vídeo final usar, quando há os dois (padrão: o mais recente)")
    parser.add_argument("-m", "--musica", default=str(MUSICA_PADRAO), help=f"Arquivo de música, ou gerada (a do 09-motion-graphics.py --musica) (padrão: {MUSICA_PADRAO.name})")
    parser.add_argument("--inicio", type=float, default=0.0, help="Segundo da música em que começar (padrão: 0)")
    parser.add_argument("--volume", type=float, default=VOLUME_PADRAO,
                        help=f"Volume da música nas pausas, em dB abaixo da voz (padrão: {VOLUME_PADRAO}); "
                             "mais negativo = mais baixa")
    parser.add_argument("--lufs", type=float, default=audio.LUFS_PADRAO, help=f"Volume final (padrão: {audio.LUFS_PADRAO})")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: ao lado do vídeo final, com -com-musica)")
    parser.add_argument("--limite", type=float, help="Trata só os primeiros N segundos, em previas/previa-musica.mp4")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")
    video = Path(args.video)
    if not video.is_file():
        nome = video.resolve().name if pastas.eh_pasta_de_video(video) else str(args.video)
        if args.de:
            video = pastas.pasta_do_video(nome) / (pastas.FINAL_LEGENDA if args.de == "legenda" else pastas.FINAL_MOTION)
        else:
            finais = pastas.finais(nome)
            video = finais[0] if finais else pastas.pasta_do_video(nome) / pastas.FINAL_LEGENDA
            if len(finais) > 1:
                print(f"  Há {len(finais)} vídeos finais; usando o mais recente, {video.name} (--de escolhe outro)")
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")
    if args.musica == "gerada":
        args.musica = str(pastas.pasta(pastas.nome_do_video(video), pastas.MOTION) / "trilha.wav")
    if not Path(args.musica).is_file():
        sys.exit(f"Música não encontrada: {args.musica}")

    print(f"Adicionando música em: {video.name} ({pastas.nome_do_video(video)})")
    try:
        processar(video, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
