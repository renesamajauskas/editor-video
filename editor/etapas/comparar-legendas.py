"""Compara estilos de legenda no próprio vídeo: gera uma imagem com um quadro de cada estilo, lado a lado.

    python comparar-legendas.py <nome> --tipo simples --instante 4
    python comparar-legendas.py <nome> --tipo animada --estilos pilula,contorno,karaoke --instante 4

Escolha um instante em que haja fala. Saída: videos/<nome>/previas/comparar-<tipo>.jpg
O tipo animada precisa do 09-motion-graphics.py <nome> --preparar antes.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pastas

sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402

ETAPAS = Path(__file__).resolve().parent
RENDER = pastas.PASTA_EDITOR / "motion" / "render.mjs"
PADRAO = {"simples": ["destaque", "caixa", "palavra"], "animada": ["pilula", "contorno", "karaoke"]}


def rodar(comando, **extra):
    r = subprocess.run([str(c) for c in comando], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", **extra)
    if r.returncode != 0:
        sys.exit(f"[erro] {' '.join(str(c) for c in comando[:3])}:\n{(r.stderr or r.stdout)[-1500:]}")


def quadro_simples(nome, estilo, instante, destino, tmp):
    rodar([sys.executable, ETAPAS / "09-adicionar-legendas.py", nome, "--estilo", estilo,
           "--limite", instante + 1, "-o", tmp / estilo])
    video = next((tmp / estilo).rglob("*.mp4"))
    rodar(["ffmpeg", "-v", "error", "-y", "-ss", instante, "-i", video, "-frames:v", "1", destino])


def quadro_animado(nome, estilo, instante, destino):
    motion = pastas.pasta(nome, pastas.MOTION)
    cena = motion / "cena.html"
    if not cena.is_file():
        sys.exit(f"Rode antes: python 09-motion-graphics.py {nome} --preparar")
    # a cópia força o estilo pedido, sem mexer na cena da pessoa
    forcar = ("<script>{ const original = montar; montar = (o) => original({ ...o, legenda: "
              f"{{ ...(o.legenda || {{}}), estilo: '{estilo}' }} }}); }}</script>\n")
    texto = cena.read_text(encoding="utf-8")
    alvo = re.search(r"<script>\s*montar\(", texto)
    if not alvo:
        sys.exit(f"{cena} precisa chamar montar({{...}}) num <script> próprio")
    texto = texto[:alvo.start()] + forcar + texto[alvo.start():]
    copia = motion / f"_comparar-{estilo}.html"
    copia.write_text(texto, encoding="utf-8")
    try:
        rodar(["node", RENDER, copia, "--quadros", instante, "--colunas", "1", "--sem-numero", "--saida", destino])
    finally:
        copia.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description="Um quadro de cada estilo de legenda, lado a lado.")
    p.add_argument("video")
    p.add_argument("--tipo", choices=("simples", "animada"), required=True)
    p.add_argument("--estilos", help="Separados por vírgula (padrão: o do design.md e mais dois)")
    p.add_argument("--instante", type=float, default=3.0, help="Segundo do vídeo, com fala (padrão: 3)")
    a = p.parse_args()
    validos = identidade.ANIMADAS if a.tipo == "animada" else tuple(e for e in identidade.SIMPLES if e != "faixa")
    if a.estilos:
        estilos = [e.strip() for e in a.estilos.split(",") if e.strip()]
    else:
        estilos = list(dict.fromkeys([identidade.estilo_preferido(a.tipo), *PADRAO[a.tipo]]))[:3]
    ruins = [e for e in estilos if e not in validos]
    if ruins:
        sys.exit(f"Estilo desconhecido: {', '.join(ruins)}. Opções: {', '.join(validos)}")
    if a.tipo == "simples" and "destaque" in estilos and identidade.destaque_apagado():
        print("  [contraste] A cor de destaque da marca some sobre o vídeo: no lugar de 'destaque' vai 'caixa'.")
        estilos = list(dict.fromkeys("caixa" if e == "destaque" else e for e in estilos))
        if not a.estilos and len(estilos) < 3:
            estilos.append("tarja")
    if a.tipo == "animada":
        identidade.gerar_estilo()
    nome = Path(a.video).name
    previas = pastas.pasta(nome, "previas")
    previas.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        quadros = []
        for n, estilo in enumerate(estilos, 1):
            print(f"  {n} = {estilo}")
            q = tmp / f"{n}.jpg"
            if a.tipo == "simples":
                quadro_simples(nome, estilo, a.instante, q, tmp)
            else:
                quadro_animado(nome, estilo, a.instante, q)
            quadros.append(q)
        entradas = [x for q in quadros for x in ("-i", q)]
        filtros = ";".join(f"[{i}]scale=-2:960,pad=iw+12:ih:6:0:white[q{i}]" for i in range(len(quadros)))
        juntar = "".join(f"[q{i}]" for i in range(len(quadros)))
        juntar += f"hstack=inputs={len(quadros)}" if len(quadros) > 1 else "null"
        saida = previas / f"comparar-{a.tipo}.jpg"
        rodar(["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", f"{filtros};{juntar}",
               "-frames:v", "1", saida])
    print(f"  -> {saida}  (da esquerda para a direita, na ordem acima)")


if __name__ == "__main__":
    main()
