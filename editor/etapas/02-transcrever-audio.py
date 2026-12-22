"""Transcreve áudios com o Parakeet TDT 0.6B v3 (onnx_asr) e gera o tempo de cada palavra.

Uso:
    python 02-transcrever-audio.py meu-video
    python 02-transcrever-audio.py "videos/meu-video/audio/meu-video.mp3"
    python 02-transcrever-audio.py videos
    python 02-transcrever-audio.py audio1.mp3 audio2.wav -o minha_pasta

A entrada pode ser o nome do vídeo (usa videos/<nome>/audio/<nome>.mp3), a pasta
videos/<nome>, a pasta videos (todos os vídeos), um arquivo de áudio ou uma pasta qualquer
com áudios (veja pastas.py).

Gravação em várias tomadas: os áudios de videos/<nome>/partes/audio/ são transcritos um a um para
videos/<nome>/partes/transcricoes/, cada um com o nome da tomada (veja 00-montar-tomadas.py).

O áudio vai para o modelo em pedaços de até 6 s (--trecho-maximo), cortados nas pausas. Em pedaço
longo o Parakeet às vezes troca de idioma no meio e traduz a fala para o inglês.

Para cada áudio são gerados dois arquivos em videos/<nome>/transcricoes (ou -o):
  - <nome>.json, com o formato:
    {
      "arquivo": "meu-video.mp3",
      "duracao": 12.34,
      "palavras": [{"palavra": "Olá", "inicio": 0.32, "fim": 0.64}, ...]
    }
  - <nome>.txt, com o texto completo da transcrição.
Os tempos estão em segundos.

Observação: o modelo TDT informa o instante em que cada token começa. O início da
palavra é o início do seu primeiro token; o fim é o instante em que o último token
começa somado a um frame (80 ms), limitado ao início da próxima palavra.

Requer o FFmpeg no PATH e os pacotes: onnx-asr[hub], onnxruntime, numpy.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

import pastas

EXTENSOES_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"}
MODELO = "nemo-parakeet-tdt-0.6b-v3"
TAXA_AMOSTRAGEM = 16000
DURACAO_FRAME = 0.08       # cada frame do encoder do Parakeet dura 80 ms
TRECHO_MAXIMO = 6.0        # segundos por pedaço enviado ao modelo (pedaço longo troca de idioma)
TRECHO_MINIMO = 2.5        # ao dividir uma fala longa, nenhum pedaço fica menor que isto
PAUSA_DE_CORTE = 0.4       # pausa que separa um pedaço do outro
PASSO_VOLUME = 0.05        # janela para medir o volume ao procurar as pausas
MARGEM_TRECHO = 0.2        # folga em volta de cada pedaço, para não comer o começo da palavra


def listar_audios(entradas):
    """Expande os nomes de vídeo, arquivos e pastas recebidos em uma lista de áudios."""
    return pastas.expandir(entradas, pastas.AUDIO, EXTENSOES_AUDIO, ".mp3")


def carregar_audio(caminho):
    """Decodifica o áudio com o FFmpeg para mono, 16 kHz, float32."""
    comando = [
        "ffmpeg", "-v", "error",
        "-i", str(caminho),
        "-f", "f32le", "-ac", "1", "-ar", str(TAXA_AMOSTRAGEM),
        "-",
    ]
    resultado = subprocess.run(comando, capture_output=True)
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr.decode(errors="replace")[-500:])
    return np.frombuffer(resultado.stdout, dtype=np.float32)


def tokens_para_palavras(tokens, tempos, deslocamento):
    """Agrupa tokens SentencePiece em palavras. Um token iniciado por espaço abre nova palavra.

    O primeiro token do trecho sempre abre uma palavra nova, para que trechos
    consecutivos não se colem (ex.: "tranquilamente.Às").
    """
    palavras = []
    for token, tempo in zip(tokens, tempos):
        inicio_palavra = token.startswith(" ") or token.startswith("▁")
        texto = token.replace("▁", " ").strip()
        tempo = tempo + deslocamento
        # o modelo às vezes omite o espaço depois do ponto final (ex.: "tranquilamente.Às")
        apos_pontuacao = palavras and palavras[-1]["palavra"][-1] in ".!?" and texto[:1].isupper()
        if inicio_palavra or not palavras or apos_pontuacao:
            if not texto:
                continue
            palavras.append({"palavra": texto, "inicio": tempo, "ultimo_token": tempo})
        else:
            palavras[-1]["palavra"] += texto
            palavras[-1]["ultimo_token"] = tempo
    return palavras


def calcular_fins(palavras, limite):
    """Define o fim de cada palavra a partir do último token, sem passar da próxima palavra."""
    for i, p in enumerate(palavras):
        fim = p.pop("ultimo_token") + DURACAO_FRAME
        proximo = palavras[i + 1]["inicio"] if i + 1 < len(palavras) else limite
        p["fim"] = min(fim, proximo)
        p["inicio"] = round(p["inicio"], 3)
        p["fim"] = round(max(p["fim"], p["inicio"]), 3)
    return palavras


def dividir_em_trechos(audio, maximo=TRECHO_MAXIMO):
    """Pedaços [(início, fim)] em amostras, cortados nas pausas.

    Fala sem pausa por mais de `maximo` segundos é dividida no instante de menor volume.
    """
    janela = int(PASSO_VOLUME * TAXA_AMOSTRAGEM)
    volume = np.array([np.sqrt(np.mean(audio[i:i + janela] ** 2)) for i in range(0, len(audio), janela)])
    if not len(volume):
        return []
    # Piso de ruído pelo 10º percentil + 9 dB (como em fala.py): um pico isolado (tosse/batida)
    # não eleva o limiar nem apaga falas mais baixas.
    db = 20.0 * np.log10(volume + 1e-9)
    limiar_db = max(float(np.percentile(db, 10)) + 9.0, -55.0)
    voz = db > limiar_db
    pausa = round(PAUSA_DE_CORTE / PASSO_VOLUME)
    falas, inicio, silencio = [], None, 0
    for i, falando in enumerate(voz):
        if falando:
            inicio, silencio = (i if inicio is None else inicio), 0
        elif inicio is not None:
            silencio += 1
            if silencio >= pausa:
                falas.append((inicio, i - silencio + 1))
                inicio, silencio = None, 0
    if inicio is not None:
        falas.append((inicio, len(voz)))

    trechos, margem = [], int(MARGEM_TRECHO * TAXA_AMOSTRAGEM)
    minimo = min(TRECHO_MINIMO, maximo / 2)
    for a, b in falas:
        while (b - a) * PASSO_VOLUME > maximo:
            de, ate = a + int(minimo / PASSO_VOLUME), a + int(maximo / PASSO_VOLUME)
            corte = de + int(np.argmin(volume[de:ate]))
            trechos.append((a, corte))
            a = corte
        trechos.append((a, b))

    amostras = []
    for a, b in trechos:
        if b - a < 4:      # menos de 0,2 s: estalo ou respiração
            continue
        de, ate = max(0, a * janela - margem), min(len(audio), b * janela + margem)
        if amostras:
            de = max(de, amostras[-1][1])
        amostras.append((de, ate))
    return amostras


def transcrever(modelo, audio, maximo=TRECHO_MAXIMO):
    """Transcreve em pedaços cortados nas pausas e devolve a lista de palavras."""
    palavras = []
    for de, ate in dividir_em_trechos(audio, maximo):
        if ate - de < TAXA_AMOSTRAGEM * 0.1:
            continue
        resultado = modelo.recognize(audio[de:ate], sample_rate=TAXA_AMOSTRAGEM)
        if resultado.tokens:
            palavras.extend(tokens_para_palavras(resultado.tokens, resultado.timestamps, de / TAXA_AMOSTRAGEM))
    return calcular_fins(palavras, len(audio) / TAXA_AMOSTRAGEM)


def destino_da_transcricao(audio, saida=None):
    """(pasta, nome) da transcrição: a do vídeo, ou a da tomada quando o áudio é de partes/audio/."""
    nome, caminho = pastas.nome_do_video(audio), Path(audio).resolve()
    if pastas.PASTA_VIDEOS in caminho.parents and caminho.parent.parent.name == pastas.PARTES:
        nome = caminho.stem
        padrao = caminho.parent.parent / pastas.TRANSCRICOES
    else:
        padrao = pastas.pasta(nome, pastas.TRANSCRICOES)
    return (Path(saida) if saida else padrao), nome


def main():
    parser = argparse.ArgumentParser(
        description="Transcreve áudios com Parakeet TDT 0.6B v3 e gera o tempo de cada palavra."
    )
    parser.add_argument(
        "entradas", nargs="+",
        help="Nomes de vídeo, arquivos de áudio ou pastas (videos, videos/<nome> ou outra pasta com áudios)",
    )
    parser.add_argument(
        "-o", "--saida",
        help="Pasta de saída dos JSON (padrão: videos/<nome>/transcricoes)",
    )
    parser.add_argument(
        "--trecho-maximo", type=float, default=TRECHO_MAXIMO,
        help=f"Segundos por pedaço enviado ao modelo (padrão: {TRECHO_MAXIMO:g})",
    )
    args = parser.parse_args()
    if args.trecho_maximo < 1:
        parser.error("--trecho-maximo precisa ser de pelo menos 1 segundo")

    if shutil.which("ffmpeg") is None:
        sys.exit("FFmpeg não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    audios = listar_audios(args.entradas)
    if not audios:
        sys.exit("Nenhum áudio encontrado.")

    import onnx_asr

    print(f"Carregando modelo {MODELO} (o primeiro uso baixa os arquivos)...")
    modelo = onnx_asr.load_model(MODELO).with_timestamps()

    sucessos = 0
    for caminho in audios:
        pasta_saida, nome = destino_da_transcricao(caminho, args.saida)
        pasta_saida.mkdir(parents=True, exist_ok=True)
        print(f"Transcrevendo: {caminho.name}")
        try:
            audio = carregar_audio(caminho)
            palavras = transcrever(modelo, audio, args.trecho_maximo)
        except Exception as erro:
            print(f"[erro] Falha ao processar {caminho.name}:\n{erro}")
            continue

        dados = {
            "arquivo": caminho.name,
            "duracao": round(len(audio) / TAXA_AMOSTRAGEM, 3),
            "palavras": palavras,
        }
        destino = pasta_saida / f"{nome}.json"
        destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        destino_texto = pasta_saida / f"{nome}.txt"
        destino_texto.write_text(" ".join(p["palavra"] for p in palavras), encoding="utf-8")
        print(f"  -> {destino} ({len(palavras)} palavras)")
        print(f"  -> {destino_texto}")
        sucessos += 1

    print(f"\nConcluído: {sucessos}/{len(audios)} arquivo(s) transcrito(s).")


if __name__ == "__main__":
    main()
