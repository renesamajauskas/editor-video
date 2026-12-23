"""Histórico dos efeitos: monta uma folha de quadros de cada efeito e refaz o catálogo de todos os vídeos.

Uso:
    python efeitos.py <nome>        lê efeitos.md da pasta do conteúdo, monta as folhas e atualiza o catálogo
    python efeitos.py --catalogo    só refaz o catálogo

É o que permite pedir "faz igual ao que fizemos no vídeo X". O efeitos.md é escrito por quem fez o vídeo, na pasta
do conteúdo, com uma tabela neste formato (os tempos são os do vídeo final, em segundos):

    | Nº | Nome | Tempo | O que acontece | Como refazer | Som |
    |---|---|---|---|---|---|
    | 1 | Contador que sobe | 12,5 a 15,0 | O número sobe de zero na palavra falada | `cenaContador` em cena.html | nenhum |

Se a entrega tem mais de um vídeo, uma linha "- Vídeo: `v2/arquivo.mp4`" antes de cada tabela diz de qual ela é.
O nome é o que a pessoa diria para pedir de novo. "Como refazer" aponta a função e o arquivo, em edicao/bancada/.
Cada folha tem 8 quadros do trecho, em ordem, da esquerda para a direita e de cima para baixo: mostra o efeito
acontecendo. Vão para efeitos/, na pasta do conteúdo, e o catálogo, para projeto/catalogo-efeitos.md.
"""

import argparse
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import limpar
import pastas

CATALOGO = pastas.PASTA_CONFIG / "catalogo-efeitos.md"
COLUNAS, LINHAS = 4, 2     # quadros por folha
LARGURA = 300              # de cada quadro, em pixels


def ler(reel):
    """[{numero, nome, inicio, fim, tempo, acontece, refazer, som, video}] da tabela do efeitos.md."""
    arquivo = reel / "efeitos.md"
    if not arquivo.is_file():
        raise FileNotFoundError(f"falta {arquivo} (o formato está no começo do efeitos.py)")
    linhas, video = [], None
    for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
        de_qual = re.match(r"^- Vídeo: `([^`]+)`", linha)
        video = reel / de_qual[1] if de_qual else video
        if not re.match(r"^\|\s*\d+\s*\|", linha):
            continue
        celulas = [c.strip() for c in linha.strip().strip("|").split("|")]
        tempo = re.fullmatch(r"(\d+(?:[,.]\d+)?) a (\d+(?:[,.]\d+)?)", celulas[2]) if len(celulas) == 6 else None
        if not tempo:
            raise ValueError(f"{arquivo}, linha {n}: são 6 colunas, com o tempo como '12,5 a 15,0'")
        inicio, fim = (float(x.replace(",", ".")) for x in tempo.groups())
        linhas.append(dict(numero=int(celulas[0]), nome=celulas[1], inicio=inicio, fim=fim, tempo=celulas[2],
                           acontece=celulas[3], refazer=celulas[4], som=celulas[5], video=video))
    if not linhas:
        raise ValueError(f"{arquivo} sem nenhum efeito na tabela")
    return linhas


def folha(reel, efeito):
    nome = unicodedata.normalize("NFKD", efeito["nome"]).encode("ascii", "ignore").decode().lower()
    nome = re.sub(r"[^a-z0-9]+", "-", nome).strip("-")
    return reel / "efeitos" / f"{efeito['numero']:02d}-{nome}.jpg"


def montar_folhas(reel):
    aprovado = limpar.aprovacao(reel)[2]
    if aprovado is None:
        raise FileNotFoundError("não achei o vídeo aprovado: preencher 'Versão aprovada' no andamento.md")
    efeitos = ler(reel)
    duracoes = {v: limpar.entregar.duracao(v) for v in {e["video"] or aprovado for e in efeitos}}
    (reel / "efeitos").mkdir(exist_ok=True)
    for e in efeitos:
        video = e["video"] or aprovado
        duracao = duracoes[video]
        if not e["inicio"] < e["fim"] <= duracao + 0.1:
            raise ValueError(f"efeito {e['numero']}: tempo fora do vídeo ({duracao:.1f} s)")
        trecho, quadros = min(e["fim"], duracao) - e["inicio"], COLUNAS * LINHAS
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{e['inicio']:.2f}", "-t", f"{trecho:.2f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"fps={quadros / trecho:.5f},scale={LARGURA}:-2,"
                        f"tile={COLUNAS}x{LINHAS}:padding=6:color=white", "-q:v", "4", str(folha(reel, e))], check=True)
    print(f"{len(efeitos)} folha(s) de quadros em {reel / 'efeitos'}")


def catalogar():
    linhas = ["# Catálogo de efeitos", "",
              "Todos os efeitos já usados, por vídeo. Refeito por `efeitos.py`: não editar à mão, mudar o `efeitos.md` do vídeo.",
              "Para usar de novo: ler \"Como refazer\" no `efeitos.md` do vídeo, olhar a folha de quadros e abrir o código em `edicao/`.", ""]
    raiz = Path(os.path.relpath(limpar.entregar.REELS, CATALOGO.parent)).as_posix()
    for reel in sorted((r for r in limpar.reels() if (r / "efeitos.md").is_file()), reverse=True):
        try:
            efeitos = ler(reel)
        except ValueError as erro:
            print(f"  [aviso] fora do catálogo até corrigir: {erro}")
            continue
        linhas += [f"## {limpar.entregar.nome_do_reel(reel)}", "", f"[Como refazer cada um](<{raiz}/{reel.name}/efeitos.md>)", "",
                   "| Efeito | O que acontece | Segundo | Quadros |", "|---|---|---|---|"]
        for e in efeitos:
            f = folha(reel, e)
            link = f"[ver](<{raiz}/{f.relative_to(reel.parent).as_posix()}>)" if f.is_file() else ""
            linhas.append(f"| {e['nome']} | {e['acontece']} | {e['tempo']} | {link} |")
        linhas.append("")
    CATALOGO.write_text("\n".join(linhas), encoding="utf-8")
    print(f"Catálogo: {CATALOGO}")


def main():
    parser = argparse.ArgumentParser(description="Folhas de quadros dos efeitos e catálogo de todos os vídeos.")
    parser.add_argument("nome", nargs="?")
    parser.add_argument("--reel", help="Pasta do conteúdo (padrão: AAAA-MM-<nome>)")
    parser.add_argument("--catalogo", action="store_true", help="Só refaz o catálogo")
    args = parser.parse_args()
    if not args.nome and not args.catalogo:
        parser.error("informe o nome do vídeo ou --catalogo")
    try:
        if args.nome:
            montar_folhas(limpar.entregar.achar_reel(args.nome, args.reel))
        catalogar()
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8")
    sys.exit(main())
