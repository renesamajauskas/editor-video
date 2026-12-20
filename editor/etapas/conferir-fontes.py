"""Confere se uma fonte aguenta o português (acentos e cedilha) antes de usá-la nos vídeos.

    python conferir-fontes.py                      # as fontes do design.md
    python conferir-fontes.py "Nome da Fonte"      # pelo nome (pasta da marca ou instalada)
    python conferir-fontes.py caminho/fonte.ttf    # pelo arquivo

Sai com código 1 se alguma fonte tiver problema ou não puder ser conferida.
"""

import sys
from pathlib import Path

import pastas

sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pedidos = sys.argv[1:]
    if not pedidos:
        t = identidade.ler_tokens()
        if not t:
            sys.exit(f"O {identidade.DESIGN} ainda não foi preenchido. Informe o nome ou o arquivo da fonte.")
        pedidos = list(dict.fromkeys([t["font_display"], t["font_enfase"], t["font_mono"]]))
    problemas = 0
    for pedido in pedidos:
        if Path(pedido).is_file():
            nome, arquivos = Path(pedido).name, [Path(pedido)]
        else:
            nome = pedido
            arquivos = identidade.arquivos_da_fonte(nome) or identidade.arquivos_instalados(nome)
        if arquivos:
            aviso = identidade.relatorio_de_acentos(nome, arquivos)
            print(aviso or f"{nome}: acentos e cedilha conferidos, tudo certo.")
        elif nome.lower() in identidade.PACOTES_FONTE:
            aviso = None
            print(f"{nome}: vem com o editor (pacote @fontsource, Google Fonts com alfabeto latino).")
        else:
            aviso = True
            print(f"{nome}: não achei o arquivo, então não conferi. Coloque o .ttf em {identidade.PASTA_FONTES}.")
        problemas += bool(aviso)
    sys.exit(1 if problemas else 0)


if __name__ == "__main__":
    main()
