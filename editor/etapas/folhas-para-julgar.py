"""Transforma um vídeo em folhas de quadros com o tempo e a fala de cada instante, para os julgadores
(editor/docs/julgadores/). A IA não vê vídeo tocando: vê quadros em sequência.

Uso:
    python folhas-para-julgar.py video.mp4 --dados motion/dados.js --saida pasta              a cada 0,5 s
    python folhas-para-julgar.py video.mp4 --saida pasta --de 12.2 --ate 13.4 --passo 0       todos os quadros

Embaixo de cada quadro: o segundo no vídeo e as palavras ditas em volta dele, com a palavra do instante entre
[colchetes]. Uma palavra depois dos colchetes ainda não foi dita: elemento que a mostra entrou antes da fala.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _tenta(caminho):
    try:
        ImageFont.truetype(caminho, 15)
        return True
    except OSError:
        return False


def ler_palavras(arquivo):
    if not arquivo:
        return []
    texto = Path(arquivo).read_text(encoding="utf-8")
    return json.loads(texto[texto.index("=") + 1:].strip().rstrip(";")).get("palavras", [])


def fala_em(palavras, t):
    ditas = [i for i, p in enumerate(palavras) if p["i"] <= t + 0.001]
    if not ditas:
        return "", "(antes da fala)"
    k = ditas[-1]
    antes = " ".join(p["p"] for p in palavras[max(0, k - 2):k])
    pausa = t > max(palavras[k]["f"], palavras[k]["i"] + 0.5)
    atual = f"[{palavras[k]['p']}]" + (" (pausa)" if pausa else "")
    depois = " ".join(p["p"] for p in palavras[k + 1:k + 3])
    return antes, f"{atual} {depois}"


def main():
    p = argparse.ArgumentParser(description="Folhas de quadros com tempo e fala, para os julgadores.")
    p.add_argument("video")
    p.add_argument("--dados", help="dados.js do vídeo, para escrever a fala embaixo de cada quadro")
    p.add_argument("--saida", required=True, help="Pasta das folhas")
    p.add_argument("--de", type=float, default=0.0)
    p.add_argument("--ate", type=float)
    p.add_argument("--passo", type=float, default=0.5, help="Segundos entre quadros; 0 = todos os quadros (padrão: 0,5)")
    p.add_argument("--colunas", type=int, default=6)
    p.add_argument("--linhas", type=int, default=3)
    p.add_argument("--largura", type=int, default=250, help="Largura de cada quadro (padrão: 250)")
    args = p.parse_args()

    video = cv2.VideoCapture(args.video)
    if not video.isOpened():
        print(f"Erro: não abri {args.video}", file=sys.stderr)
        return 1
    fps = video.get(cv2.CAP_PROP_FPS)
    total = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    fim = min(int(round(args.ate * fps)) if args.ate else total - 1, total - 1)
    inicio = int(round(args.de * fps))
    salto = max(1, int(round(args.passo * fps)))
    alvos = set(range(inicio, fim + 1, salto))
    palavras = ler_palavras(args.dados)
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)
    fonte = ImageFont.load_default(size=15)
    try:
        fonte = next(ImageFont.truetype(c, 15) for c in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf")
                     if _tenta(c))
    except StopIteration:
        pass

    altura = round(args.largura * video.get(cv2.CAP_PROP_FRAME_HEIGHT) / video.get(cv2.CAP_PROP_FRAME_WIDTH))
    rodape, quadros, feitas = 58, [], []

    def fechar():
        if not quadros:
            return
        linhas = -(-len(quadros) // args.colunas)
        folha = Image.new("RGB", (args.colunas * (args.largura + 6), linhas * (altura + rodape)), "white")
        for n, (_, q) in enumerate(quadros):
            folha.paste(q, ((n % args.colunas) * (args.largura + 6), (n // args.colunas) * (altura + rodape)))
        destino = saida / f"folha-{len(feitas) + 1:02d}_{quadros[0][0]:.2f}-{quadros[-1][0]:.2f}s.jpg"
        folha.save(destino, quality=85)
        feitas.append(destino)
        quadros.clear()

    if inicio:
        video.set(cv2.CAP_PROP_POS_FRAMES, inicio)
    for n in range(inicio, fim + 1):
        if not video.grab():
            break
        if n not in alvos:
            continue
        ok, imagem = video.retrieve()
        if not ok:
            break
        t = n / fps
        imagem = cv2.resize(imagem, (args.largura, altura), interpolation=cv2.INTER_AREA)
        ficha = Image.new("RGB", (args.largura, altura + rodape), "white")
        ficha.paste(Image.fromarray(np.ascontiguousarray(imagem[:, :, ::-1])), (0, 0))
        d = ImageDraw.Draw(ficha)
        antes, agora = fala_em(palavras, t) if palavras else ("", "")
        d.text((4, altura + 2), f"{t:.2f} s", fill="black", font=fonte)
        d.text((4, altura + 20), antes[-34:], fill="gray", font=fonte)
        d.text((4, altura + 37), agora[:34], fill="black", font=fonte)
        quadros.append((t, ficha))
        if len(quadros) == args.colunas * args.linhas:
            fechar()
    fechar()
    print(f"{len(feitas)} folha(s) em {saida}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
