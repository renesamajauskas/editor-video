"""Arruma a pasta de um post que foi ao ar: o dia no nome, o que foi postado em final/ e o resto em versoes/.

Uso:
    python arquivar-post.py organico/reels/AAAA-MM-tema --data DD/MM/AAAA --final v2/tema-v2.mp4 legenda.md
    python arquivar-post.py organico/carrosseis/AAAA-MM-tema --data DD/MM/AAAA --final "v3/*.png"
    python arquivar-post.py entregas/AAAA-MM-tema --data DD/MM/AAAA --final v2/tema-v2.mp4      (editor sozinho)
    ... --confirmar        faz de verdade (sem isso, só mostra)

O que faz:
  - a pasta passa de AAAA-MM-tema para AAAA-MM-DD-tema, com o dia em que o post foi ao ar;
  - o que está em --final vai para final/ (uma pasta em --final entrega o conteúdo dela). Com --copiar, copia em
    vez de mover: para arquivo que a própria versão ainda usa, como slide citado por um HTML;
  - as pastas v1, v2... vão para versoes/, e também as de --versoes;
  - corrige os caminhos nos textos e códigos: em Operacao/marketing/ no Consultório OS; com o editor sozinho, só
    em entregas/ e projeto/;
  - escreve "- Postagem: DD/MM/AAAA" no andamento.md, se houver.

Nada é apagado nem sobrescrito. Só mexe em pasta de post, dentro de organico/ (ou de entregas/, com o editor sozinho).
Enquanto o post não vai ao ar, a pasta fica AAAA-MM-tema com as versões na raiz.
"""

import argparse
import os
import re
import shutil
import stat
import sys
from datetime import datetime
from pathlib import Path

import pastas

sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402  (projeto/identidade.py: diz se o editor está dentro do Consultório OS)

BASE = pastas.PASTA_PROJETO.parent.parent if identidade.NO_CONSULTORIO else pastas.PASTA_PROJETO
POSTS = BASE / ("organico" if identidade.NO_CONSULTORIO else "entregas")
ONDE_CORRIGIR = [BASE] if identidade.NO_CONSULTORIO else [POSTS, pastas.PASTA_CONFIG]
TEXTO = {".md", ".py", ".html", ".js", ".mjs", ".css", ".json", ".txt", ".srt"}
COM_LINKS = {".md", ".html", ".css", ".js", ".mjs"}
FORA = {"node_modules", "__pycache__", ".cache-render", ".git", "metricas", "_lixeira"}
ANTES = r"(?<![\w./-])"        # começo de um caminho relativo à pasta do post
LINK = re.compile(r"(?<=[\"'(`])([^\"'()`\s<>?#]{1,300})(?=[\"')`?#])")


def textos():
    for raiz in ONDE_CORRIGIR:
        for pasta, subpastas, nomes in os.walk(raiz):
            subpastas[:] = [s for s in subpastas if s not in FORA]
            for nome in nomes:
                f = Path(pasta) / nome
                if f.suffix.lower() in TEXTO and f.stat().st_size < 5e6:
                    yield f


def apagar_vazia(pasta):
    """Apaga uma pasta que ficou vazia. Se o sistema recusar (só leitura ou em uso), avisa e segue: não perde nada."""
    try:
        pasta.chmod(stat.S_IRWXU)
        pasta.rmdir()
    except OSError:
        print(f"  [aviso] a pasta vazia {pasta.name} não pôde ser apagada: {pasta}")


def achar_pasta(informada):
    for p in (Path(informada), BASE / informada):
        if p.is_dir():
            p = p.resolve()
            if POSTS in p.parents:
                return p
    raise ValueError(f"preciso de uma pasta de post dentro de {POSTS}")


def planejar(pasta, args):
    """(o que vai para final/, versões que vão para versoes/, pastas entregues inteiras): [(origem, destino)] relativos."""
    final, inteiras = [], []
    for item in args.final:
        achados = sorted(pasta.glob(item)) if any(c in item for c in "*?") else [pasta / item]
        if not achados or not all(a.exists() for a in achados):
            raise FileNotFoundError(f"não existe: {pasta / item}")
        for origem in achados:
            r = Path(os.path.normpath(origem)).relative_to(pasta).as_posix()      # fora da pasta do post, dá erro
            if r == ".":
                raise ValueError("--final precisa ser um arquivo ou pasta de dentro do post")
            if origem.is_dir():
                inteiras.append(r)
                final += [(f"{r}/{f.name}", f"final/{f.name}") for f in sorted(origem.iterdir())]
            else:
                final.append((r, f"final/{origem.name}"))
    destinos = [d.lower() for _, d in final]
    repetidos = sorted({d for d in destinos if destinos.count(d) > 1})
    if not final or repetidos:
        raise ValueError(f"dois arquivos iriam para o mesmo lugar: {', '.join(repetidos)}" if repetidos else "--final está vazio")
    versoes = [p.name for p in sorted(pasta.iterdir()) if p.is_dir() and re.match(r"v\d", p.name)]
    for v in args.versoes or []:
        if not (pasta / v).is_dir() or Path(v).name != v:
            raise FileNotFoundError(f"não é uma pasta do post: {v}")
        versoes.append(v)
    if not args.copiar:
        versoes = [v for v in versoes if v not in inteiras]      # foi inteira para final/
    return final, [(v, f"versoes/{v}") for v in dict.fromkeys(versoes)], inteiras


def trocas(antigo, novo, final, versoes, inteiras, dentro):
    """Pares (regex, texto) para corrigir os caminhos. Dentro da pasta do post, vale também o caminho curto."""
    pares = []
    nome_antigo = r"(?<![\w-])" + re.escape(antigo)
    for prefixo_velho, prefixo_novo in [(nome_antigo + "/", novo + "/")] + ([(ANTES, "")] if dentro else []):
        for origem, destino in final:
            pares.append((prefixo_velho + re.escape(origem) + r"(?![\w-])", prefixo_novo + destino))
        for p in inteiras:
            pares.append((prefixo_velho + re.escape(p) + r"(?=[/`\s)])", prefixo_novo + "final"))
        for origem, destino in versoes:
            fim = r"(?=/)" if prefixo_velho == ANTES else r"(?![\w-])"     # "v2" solto no texto é a palavra, não a pasta
            pares.append((prefixo_velho + re.escape(origem) + fim, prefixo_novo + destino))
    pares.append((nome_antigo + r"(?![\w-])", novo))
    return [(re.compile(a), b) for a, b in pares]


def destino_de(caminho, pasta, novo, movidos):
    """Onde um arquivo de dentro do post vai parar."""
    r = caminho.relative_to(pasta).as_posix()
    for origem, destino in movidos:
        if r == origem or r.startswith(origem + "/"):
            return novo / (destino + r[len(origem):])
    return novo / r


def corrigir_links(texto, f, pasta, novo, movidos):
    """Refaz os links relativos de um arquivo do post quando ele, ou o que ele cita, muda de lugar."""
    casa_nova = destino_de(f, pasta, novo, movidos).parent

    def trocar(m):
        link = m[1]
        if ":" in link or link.startswith("/"):
            return link
        try:
            alvo = Path(os.path.normpath(f.parent / link))
            if not alvo.exists() or alvo == pasta:
                return link
        except (OSError, ValueError):
            return link
        alvo_novo = destino_de(alvo, pasta, novo, movidos) if pasta in alvo.parents else alvo
        certo = Path(os.path.relpath(alvo_novo, casa_nova)).as_posix()
        if certo == Path(os.path.relpath(alvo, f.parent)).as_posix():
            return link
        return ("./" if link.startswith("./") and not certo.startswith(".") else "") + certo + ("/" if link.endswith("/") else "")

    return LINK.sub(trocar, texto)


def main():
    parser = argparse.ArgumentParser(description="Arruma a pasta de um post que foi ao ar.")
    parser.add_argument("pasta")
    parser.add_argument("--data", required=True, help="Dia da postagem, DD/MM/AAAA")
    parser.add_argument("--final", nargs="+", required=True, help="O que foi ao ar, a partir da pasta do post")
    parser.add_argument("--versoes", nargs="+", help="Outras pastas que vão para versoes/, além de v1, v2...")
    parser.add_argument("--copiar", action="store_true", help="Copia para final/ em vez de mover")
    parser.add_argument("--confirmar", action="store_true", help="Faz de verdade (sem isso, só mostra)")
    args = parser.parse_args()
    try:
        pasta = achar_pasta(args.pasta)
        nome = re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?-(.+)", pasta.name)
        if not nome:
            raise ValueError(f"o nome da pasta precisa ser AAAA-MM-tema: {pasta.name}")
        args.final = [f.replace("\\", "/").rstrip("/") for f in args.final]
        dia = datetime.strptime(args.data, "%d/%m/%Y")
        novo = pasta.with_name(f"{dia:%Y-%m-%d}-{nome[1]}")
        if (pasta / "final").exists() or (pasta / "versoes").exists():
            raise FileExistsError(f"este post já foi arquivado: {pasta}")
        if novo != pasta and novo.exists():
            raise FileExistsError(f"já existe: {novo}")
        final, versoes, inteiras = planejar(pasta, args)
        no_texto = [] if args.copiar else final
        inteiras = [] if args.copiar else inteiras
        movidos = no_texto + versoes

        print(f"{pasta.name}  ->  {novo.name}")
        for o, d in final + versoes:
            print(f"  {'copia' if args.copiar and (o, d) in final else 'move '}  {o}  ->  {d}")
        mudancas = {}
        for f in textos():
            original = f.read_bytes()
            try:
                texto = original.decode("utf-8")
            except UnicodeDecodeError:
                continue
            do_post = pasta in f.parents and "bancada" not in f.parts
            if do_post and f.suffix.lower() in COM_LINKS:
                texto = corrigir_links(texto, f, pasta, novo, movidos)
            for regex, por in trocas(pasta.name, novo.name, no_texto, versoes, inteiras, do_post and f.suffix.lower() == ".md"):
                texto = regex.sub(por.replace("\\", r"\\"), texto)
            if texto.encode("utf-8") != original:
                mudancas[f] = texto
        for f in mudancas:
            print(f"  corrige caminhos em {f.relative_to(BASE).as_posix()}")
        if not args.confirmar:
            print("Só simulação: nada foi mexido. Rode de novo com --confirmar.")
            return 0

        if novo != pasta:
            pasta.rename(novo)          # primeiro: se algum arquivo estiver em uso, falha aqui, sem ter mexido em nada
        for f, texto in mudancas.items():
            f = novo / f.relative_to(pasta) if pasta in f.parents else f
            f.write_bytes(texto.encode("utf-8"))
        (novo / "final").mkdir()
        for o, d in final:
            if args.copiar:
                shutil.copy2(novo / o, novo / d) if (novo / o).is_file() else shutil.copytree(novo / o, novo / d)
            else:
                (novo / o).rename(novo / d)
        for p in inteiras:
            apagar_vazia(novo / p)
        if versoes:
            (novo / "versoes").mkdir()
        for o, d in versoes:
            (novo / o).rename(novo / d)
            if not any((novo / d).iterdir()):
                apagar_vazia(novo / d)
        andamento = novo / "andamento.md"
        if andamento.is_file():
            texto = andamento.read_bytes().decode("utf-8").replace("\r\n", "\n")
            linha = f"- Postagem: {dia:%d/%m/%Y}"
            texto = re.sub(r"^- Postagem:.*$", linha, texto, flags=re.M) if re.search(r"^- Postagem:", texto, re.M) \
                else re.sub(r"^(- Tipo:.*)$", rf"\1\n{linha}", texto, count=1, flags=re.M)
            andamento.write_bytes(texto.encode("utf-8"))
        print("Pronto.")
        return 0
    except (OSError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8")
    sys.exit(main())
