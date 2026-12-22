"""Trata o áudio do vídeo final (voz gravada com microfone de celular, por exemplo): tira ruído,
equaliza, uniformiza o volume e normaliza para o padrão de redes sociais. A imagem não é recodificada.

Uso:
    python 06-tratar-audio.py meu-video
    python 06-tratar-audio.py meu-video --limite 20
    python 06-tratar-audio.py meu-video --ruido ffmpeg --lufs -14
    python 06-tratar-audio.py meu-video --comparar-timbres 30 20
    python 06-tratar-audio.py meu-video --timbre autoridade-quente --lufs -14 --pico -1
    python 06-tratar-audio.py video.mp4 -o minha_pasta

O vídeo pode ser informado pelo nome (usa videos/<nome>/etapas/05-suavizados/<nome>.mp4), pela
pasta videos/<nome> ou pelo caminho (veja pastas.py).

Cadeia de tratamento (nesta ordem):
  1. Filtro de graves (80 Hz): tira ronco de motor, vento e vibração.
  2. Redução de ruído (--ruido):
       deepfilter  rede neural DeepFilterNet (padrão; a melhor para voz); precisa do executável
                   deep-filter (veja abaixo)
       ffmpeg      filtro afftdn do FFmpeg (mais simples, só ruído constante)
       nenhum      pula a etapa
  3. Equalização de voz: corta a região "embolada" (250 Hz) e dá presença (3,5 kHz).
  4. Compressor leve: aproxima o volume de trechos fracos e fortes da fala.
  5. Normalização de volume em duas passadas (loudnorm, EBU R128): --lufs (padrão -16) e pico
     máximo --pico (padrão -1,5 dBTP).

Timbre (--timbre): a limpeza (1 e 2) e a normalização (5) são sempre as mesmas; só a equalização e o
compressor (3 e 4) mudam.
  padrao               o tratamento de sempre
  autoridade-quente    grave com corpo, menos "caixa", fala próxima e firme (bom ponto de partida para voz
                       grave; combina com --lufs -14 --pico -1)
  autoridade-presenca  igual, com mais brilho; pode acentuar o "s"
--comparar-timbres INICIO DURACAO gera em provas/ o mesmo trecho em todos os timbres, no mesmo volume
(volume diferente engana o ouvido: o mais alto sempre parece melhor), e mostra o equilíbrio da voz.
Quem escolhe é a pessoa, de ouvido.

Com o deepfilter, o executável é procurado, nesta ordem, em --deepfilter, na variável de ambiente
DEEPFILTER, em ferramentas/ (na pasta do projeto) e no PATH. Sem ele, o script avisa e usa o ffmpeg.
No Windows ele já acompanha a pasta (ferramentas/deep-filter.exe). No Mac e no Linux, baixe o do seu sistema em
https://github.com/Rikorose/DeepFilterNet/releases, salve como ferramentas/deep-filter e rode chmod +x nele.
--atenuacao limita, em dB, o quanto o ruído é reduzido (menor = som mais natural, com mais ruído).

É gerado videos/<nome>/etapas/06-audio-tratado/<nome>.mp4, que é o vídeo usado pelo
09-adicionar-legendas.py. Com --limite, que trata só os primeiros segundos para testar, é gerado
videos/<nome>/previas/previa-audio.mp4. Com -o, os arquivos vão para a pasta informada. Com
--manter-audios, também os WAVs de cada etapa (original, sem ruído e tratado), na subpasta audios,
para comparar de ouvido.

Requer o FFmpeg no PATH.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import desempenho
import pastas

PASTA_AUDIOS = "audios"
PASTA_PREVIAS = "previas"
NOME_PREVIA = "previa-audio.mp4"
EXECUTAVEL = "deep-filter"
TAXA = 48000                   # o DeepFilterNet trabalha a 48 kHz
GRAVES_HZ = 80
EQUALIZACAO = "equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3500:t=q:w=1:g=2"
COMPRESSOR = "acompressor=threshold=-20dB:ratio=3:attack=10:release=150:makeup=2"
_QUENTE = ("equalizer=f=130:t=q:w=1:g=1.5,equalizer=f=320:t=q:w=1.2:g=-4,equalizer=f=700:t=q:w=1.5:g=-1.5")
_DOIS_COMPRESSORES = ("acompressor=threshold=-22dB:ratio=3:attack=5:release=80:makeup=1,"
                      "acompressor=threshold=-28dB:ratio=2:attack=40:release=400:makeup=2")
# nome: (equalização e compressão, faixa dinâmica do loudnorm)
TIMBRES = {
    "padrao": (f"{EQUALIZACAO},{COMPRESSOR}", 11.0),
    "autoridade-quente": (f"{_QUENTE},equalizer=f=3200:t=q:w=1:g=2,highshelf=f=9000:g=2,deesser=i=0.4,"
                          f"{_DOIS_COMPRESSORES}", 7.0),
    "autoridade-presenca": (f"{_QUENTE},equalizer=f=3200:t=q:w=1:g=3.5,equalizer=f=5000:t=q:w=1.5:g=1,"
                            "highshelf=f=9000:g=4,aexciter=amount=0.8:drive=6:freq=4000,deesser=i=0.5,"
                            f"{_DOIS_COMPRESSORES}", 7.0),
}
FAIXAS_DE_VOZ = (("corpo", 80, 200), ("caixa", 200, 500), ("meio", 500, 2000), ("presença", 2000, 5000),
                 ("brilho", 5000, 12000))
RUIDO_FFMPEG = "afftdn=nr=12:nf=-30"
LUFS_PADRAO = -16.0
PICO_PADRAO = -1.5
LRA_PADRAO = TIMBRES["padrao"][1]    # faixa dinâmica; também usada pelo 10
PRE_GANHO_ALVO_LUFS = -20.0    # nivela a entrada antes do compressor para gravações baixas comprimirem igual
RUIDOS = ("deepfilter", "ffmpeg", "nenhum")


def rodar(comando, **opcoes):
    r = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", errors="replace", **opcoes)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(comando[0]).name} falhou:\n{r.stderr[-800:]}")
    return r


def tem_audio(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
         str(video)],
        capture_output=True, text=True,
    )
    return bool(r.stdout.strip())


def achar_deepfilter(explicito):
    """Caminho do executável deep-filter (--deepfilter, DEEPFILTER, ferramentas/ ou PATH), ou None."""
    candidatos = [explicito, os.environ.get("DEEPFILTER")]
    ferramentas = pastas.PASTA_FERRAMENTAS
    if ferramentas.is_dir():
        # o deep-filter.exe que acompanha a pasta só roda no Windows
        candidatos += [f for f in sorted(ferramentas.glob("deep-filter*"))
                       if (f.suffix.lower() == ".exe") == (os.name == "nt") and os.access(f, os.X_OK)]
    candidatos.append(shutil.which(EXECUTAVEL))
    for c in candidatos:
        if c and Path(c).is_file():
            return str(c)
    return None


# ----------------------------------------------------------------------------------------
# Etapas
# ----------------------------------------------------------------------------------------

def extrair(video, destino, limite):
    """Áudio do vídeo em WAV mono de 48 kHz, já sem os graves abaixo de GRAVES_HZ."""
    comando = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(TAXA),
               "-af", f"highpass=f={GRAVES_HZ}", "-c:a", "pcm_s16le"]
    if limite:
        comando += ["-t", str(limite)]
    rodar(comando + [str(destino)])


def reduzir_ruido_deepfilter(executavel, entrada, destino, atenuacao):
    with tempfile.TemporaryDirectory() as pasta_tmp:
        comando = [executavel, "--output-dir", pasta_tmp, "--compensate-delay"]
        if atenuacao:
            comando += ["--atten-lim-db", str(atenuacao)]
        rodar(comando + [str(entrada)])
        resultado = Path(pasta_tmp) / Path(entrada).name
        if not resultado.is_file():
            raise RuntimeError("o deep-filter não gerou o arquivo de saída")
        shutil.move(str(resultado), destino)


def reduzir_ruido_ffmpeg(entrada, destino):
    rodar(["ffmpeg", "-y", "-v", "error", "-i", str(entrada), "-af", RUIDO_FFMPEG, "-c:a", "pcm_s16le", str(destino)])


def limpar_ruido(entrada, destino, args):
    """Redução de ruído escolhida em --ruido; sem o deep-filter instalado, usa a do ffmpeg."""
    ruido, executavel = args.ruido, None
    if ruido == "deepfilter":
        executavel = achar_deepfilter(args.deepfilter)
        if executavel is None:
            print("  [aviso] deep-filter não encontrado (veja o início deste script); usando o ffmpeg para o ruído.")
            ruido = "ffmpeg"
    print(f"  Redução de ruído: {ruido}" + (f" ({executavel})" if executavel else ""))
    if ruido == "deepfilter":
        reduzir_ruido_deepfilter(executavel, entrada, destino, args.atenuacao)
    elif ruido == "ffmpeg":
        reduzir_ruido_ffmpeg(entrada, destino)
    else:
        shutil.copy(entrada, destino)


def medir_volume(entrada, filtros, lufs, pico, lra):
    """Primeira passada do loudnorm: volume, pico e faixa dinâmica do áudio já filtrado."""
    r = rodar(["ffmpeg", "-y", "-v", "info", "-i", str(entrada), "-af",
               f"{filtros},loudnorm=I={lufs}:TP={pico}:LRA={lra}:print_format=json",
               "-f", "null", "-"])
    achados = re.findall(r"\{[^{}]*\}", r.stderr, re.DOTALL)
    if not achados:
        raise RuntimeError("não foi possível medir o volume (loudnorm não devolveu números)")
    return json.loads(achados[-1])


def medir_lufs_entrada(entrada):
    """Volume integrado (LUFS) da entrada antes da cadeia de EQ/compressão."""
    r = rodar(["ffmpeg", "-y", "-v", "info", "-i", str(entrada), "-af", "ebur128", "-f", "null", "-"])
    achados = re.findall(r"I:\s+(-?\d+\.\d+) LUFS", r.stderr)
    return float(achados[-1]) if achados else None


def filtros_com_pre_ganho(entrada, filtros):
    """Antepõe pré-ganho para ~PRE_GANHO_ALVO_LUFS antes do compressor de limiar fixo."""
    lufs_bruto = medir_lufs_entrada(entrada)
    if lufs_bruto is None or lufs_bruto <= -60.0:
        return filtros
    ganho = max(-12.0, min(18.0, PRE_GANHO_ALVO_LUFS - lufs_bruto))
    if abs(ganho) < 0.5:
        return filtros
    print(f"  Pré-ganho antes do compressor: {ganho:+.1f} dB (entrada a {lufs_bruto:.1f} LUFS)")
    return f"volume={ganho:+.2f}dB,{filtros}"


def tratar(entrada, destino, lufs, pico, timbre="padrao"):
    """Equalização, compressão e normalização de volume em duas passadas."""
    filtros_base, lra = TIMBRES[timbre]
    filtros = filtros_com_pre_ganho(entrada, filtros_base)
    m = medir_volume(entrada, filtros, lufs, pico, lra)
    print(f"  Volume medido: {float(m['input_i']):.1f} LUFS, pico {float(m['input_tp']):.1f} dBTP "
          f"-> alvo {lufs} LUFS")
    loudnorm = (f"loudnorm=I={lufs}:TP={pico}:LRA={lra}:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
                f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
                f":offset={m['target_offset']}:linear=true")
    # o loudnorm trabalha a 192 kHz por dentro; volta a 48 kHz depois.
    # level=false impede o alimiter de auto-normalizar o pico de volta para 0 dBFS.
    rodar(["ffmpeg", "-y", "-v", "error", "-i", str(entrada), "-af",
           f"{filtros},{loudnorm},aresample={TAXA},alimiter=limit=0.89:level=false", "-c:a", "pcm_s16le", str(destino)])


def equilibrio_da_voz(wav):
    """Quanto cada faixa da voz pesa, em dB, comparada com a faixa do meio."""
    import numpy as np
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", str(TAXA), "-"],
                           capture_output=True, check=True).stdout
    x, n = np.frombuffer(bruto, dtype=np.float32), 4096
    if len(x) < n:
        return "trecho curto demais para medir"
    quadros = x[:len(x) // n * n].reshape(-1, n)
    energia = (quadros ** 2).mean(axis=1)
    quadros = quadros[energia > energia.max() * 0.01]      # só onde há voz
    potencia = (np.abs(np.fft.rfft(quadros * np.hanning(n), axis=1)) ** 2).mean(axis=0)
    freq = np.fft.rfftfreq(n, 1 / TAXA)
    db = {nome: 10 * np.log10(potencia[(freq >= a) & (freq < b)].sum() + 1e-20) for nome, a, b in FAIXAS_DE_VOZ}
    return ", ".join(f"{nome} {v - db['meio']:+.1f}" for nome, v in db.items() if nome != "meio")


def comparar_timbres(video, args):
    """O mesmo trecho em todos os timbres, no mesmo volume, para escolher de ouvido."""
    inicio, duracao = args.comparar_timbres
    nome = pastas.nome_do_video(video)
    destino = Path(args.saida) if args.saida else pastas.pasta(nome, pastas.PROVAS)
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as pasta_tmp:
        tmp = Path(pasta_tmp)
        trecho, limpo = tmp / "trecho.wav", tmp / "limpo.wav"
        rodar(["ffmpeg", "-y", "-v", "error", "-ss", str(inicio), "-t", str(duracao), "-i", str(video), "-vn", "-ac", "1",
               "-ar", str(TAXA), "-af", f"highpass=f={GRAVES_HZ}", "-c:a", "pcm_s16le", str(trecho)])
        limpar_ruido(trecho, limpo, args)
        print(f"  Equilíbrio da voz limpa, em dB perto do meio: {equilibrio_da_voz(limpo)}")
        for timbre in TIMBRES:
            tratado, prova = tmp / f"{timbre}.wav", destino / f"timbre-{timbre}.m4a"
            tratar(limpo, tratado, args.lufs, args.pico, timbre)
            rodar(["ffmpeg", "-y", "-v", "error", "-i", str(tratado), "-c:a", "aac", "-b:a", "192k", str(prova)])
            print(f"  -> {prova}\n     {equilibrio_da_voz(tratado)}")


def juntar(video, audio, destino, limite, final=False):
    """Troca o áudio do vídeo pelo tratado; a imagem é copiada sem recodificar.

    Em etapas intermediárias grava em ALAC (sem perda, bit-exact com PCM); na entrega final
    (final=True, usado pelo 10) ou em prévia (--limite) grava em AAC 192k.
    """
    perfil = "previa" if limite else ("final" if final else "intermediario")
    comando = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
               "-c:v", "copy", *desempenho.flags_audio(perfil), "-shortest"]
    if limite:
        comando += ["-t", str(limite)]
    rodar(comando + ["-movflags", "+faststart", str(destino)])


# ----------------------------------------------------------------------------------------
# Execução
# ----------------------------------------------------------------------------------------

def caminho_de_saida(nome, args):
    if args.saida:
        return Path(args.saida) / (f"{nome}-previa-audio.mp4" if args.limite else f"{nome}.mp4")
    if args.limite:
        return pastas.pasta(nome, PASTA_PREVIAS) / NOME_PREVIA
    return pastas.pasta(nome, pastas.AUDIO_TRATADO) / f"{nome}.mp4"


def processar(video, args):
    if not tem_audio(video):
        raise ValueError("o vídeo não tem faixa de áudio")
    nome = pastas.nome_do_video(video)
    destino = caminho_de_saida(nome, args)
    destino.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as pasta_tmp:
        tmp = Path(pasta_tmp)
        bruto, limpo, final = tmp / "1-original.wav", tmp / "2-sem-ruido.wav", tmp / "3-tratado.wav"
        print("  Extraindo o áudio...")
        extrair(video, bruto, args.limite)
        print("  Reduzindo o ruído...")
        limpar_ruido(bruto, limpo, args)
        print("  Equalizando, comprimindo e normalizando o volume...")
        tratar(limpo, final, args.lufs, args.pico, args.timbre)
        print("  Colocando o áudio no vídeo...")
        juntar(video, final, destino, args.limite)
        if args.manter_audios:
            pasta_audios = (Path(args.saida) if args.saida else pastas.pasta(nome, pastas.AUDIO_TRATADO)) / PASTA_AUDIOS
            pasta_audios.mkdir(parents=True, exist_ok=True)
            for wav in (bruto, limpo, final):
                shutil.copy(wav, pasta_audios / wav.name)
            print(f"  WAVs de cada etapa em {pasta_audios}")
    print(f"  -> {destino}")


def main():
    parser = argparse.ArgumentParser(
        description="Trata o áudio do vídeo: ruído, equalização, compressão e normalização de volume."
    )
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou vídeo a tratar "
                                      "(com o nome: videos/<nome>/etapas/05-suavizados/<nome>.mp4)")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/etapas/06-audio-tratado)")
    parser.add_argument("--ruido", choices=RUIDOS, default="deepfilter",
                        help="Como reduzir o ruído (padrão: deepfilter; sem o executável, cai para ffmpeg)")
    parser.add_argument("--deepfilter", help="Caminho do executável deep-filter")
    parser.add_argument("--atenuacao", type=float,
                        help="Redução máxima de ruído do deepfilter, em dB (padrão: a do programa; "
                             "menor deixa o som mais natural)")
    parser.add_argument("--timbre", choices=TIMBRES, default="padrao", help="Caráter da voz (padrão: padrao)")
    parser.add_argument("--comparar-timbres", type=float, nargs=2, metavar=("INICIO", "DURACAO"),
                        help="Só gera o mesmo trecho em todos os timbres, em videos/<nome>/provas")
    parser.add_argument("--lufs", type=float, default=LUFS_PADRAO,
                        help=f"Volume alvo, em LUFS (padrão: {LUFS_PADRAO})")
    parser.add_argument("--pico", type=float, default=PICO_PADRAO,
                        help=f"Pico máximo, em dBTP (padrão: {PICO_PADRAO})")
    parser.add_argument("--limite", type=float,
                        help="Trata só os primeiros N segundos, em videos/<nome>/previas/previa-audio.mp4 (para testar)")
    parser.add_argument("--manter-audios", action="store_true",
                        help="Salva também os WAVs de cada etapa (original, sem ruído e tratado)")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")
    video = pastas.resolver(args.video, pastas.SUAVIZADOS)
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")

    print(f"Tratando o áudio de: {video.name} ({pastas.nome_do_video(video)})")
    try:
        if args.comparar_timbres:
            comparar_timbres(video, args)
        else:
            processar(video, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
