"""Libera espaço de um vídeo já finalizado, mandando os vídeos intermediários para a Lixeira.

Uso:
    python limpar.py meu-video               mostra o que sairia e quanto libera (não mexe em nada)
    python limpar.py meu-video --confirmar   manda esses arquivos para a Lixeira do Windows
    python limpar.py meu-video --tudo        inclui também o vídeo-base do 09 (veja abaixo)
    python limpar.py videos              todos os vídeos (só mostra; --confirmar para valer)

Por padrão só mostra a lista: nada sai sem --confirmar. E nada é apagado de vez: no Windows, tudo vai
para a Lixeira (esvaziá-la é com você); em outro sistema, para a pasta _lixeira/ na raiz do projeto.

O que sai:
  - os vídeos .mp4 das etapas 03 a 06 (os grandes, em 4K);
  - etapas/06-audio-tratado/audios/ e etapas/07-ritmo/comparacao/ (comparações e áudios de teste);
  - previas/;
  - pastas de sobra que começam com _ (testes descartados).
Com --tudo, sai também o vídeo-base do 09 (o da etapa 07, ou o da 06 se o 07 não foi aplicado). Sem
ele, refazer a legenda ou as animações exige rodar de novo as etapas 03 a 07.

O que fica sempre: o original, o áudio, as transcrições, os .json e relatórios de cada etapa (com eles a
cadeia pode ser refeita igual), as legendas, a pasta motion/ e todos os vídeos finais (FINAL*).

Só limpa vídeos que já têm um vídeo final. Um arquivo .nao-limpar na pasta do vídeo bloqueia a limpeza.
"""

import argparse
import subprocess
import sys
from pathlib import Path

import pastas

ETAPAS_INTERMEDIARIAS = [pastas.SEM_SILENCIO, pastas.SEM_ERROS, pastas.SUAVIZADOS, pastas.AUDIO_TRATADO]


def base_do_09(nome):
    """O vídeo que o 09 usa como base: o da etapa 07 (se aplicada) ou o da 06."""
    for etapa in (pastas.RITMO, pastas.AUDIO_TRATADO):
        video = pastas.arquivo_da_etapa(nome, etapa)
        if video and video.is_file():
            return video
    return None


def tamanho(caminho):
    if caminho.is_file():
        return caminho.stat().st_size
    return sum(f.stat().st_size for f in caminho.rglob("*") if f.is_file())


def candidatos(nome, tudo):
    """[(caminho, motivo)] do que sairia na limpeza do vídeo <nome>."""
    pasta = pastas.pasta_do_video(nome)
    base = base_do_09(nome)
    itens = []
    for etapa in ETAPAS_INTERMEDIARIAS + [pastas.RITMO]:
        for video in sorted(pastas.pasta(nome, etapa).glob("*.mp4")):
            if video == base:
                if tudo:
                    itens.append((video, "vídeo-base do 09 (--tudo)"))
            else:
                itens.append((video, f"vídeo intermediário ({etapa.split('/')[-1]})"))
    for sub, motivo in ((pastas.AUDIO_TRATADO + "/audios", "áudios de teste do 06"),
                        (pastas.RITMO + "/comparacao", "comparações do 07"),
                        ("previas", "prévias")):
        if pastas.pasta(nome, sub).is_dir():
            itens.append((pastas.pasta(nome, sub), motivo))
    for sobra in sorted(p for p in pasta.iterdir() if p.name.startswith("_")):
        itens.append((sobra, "sobra (pasta começando com _)"))
    return [(c, m) for c, m in itens if c.exists()]


def para_a_lixeira(caminho):
    """Manda um arquivo ou pasta para a Lixeira do Windows (ou para _lixeira/ fora do Windows)."""
    if sys.platform == "win32":
        metodo = "DeleteDirectory" if caminho.is_dir() else "DeleteFile"
        literal = str(caminho).replace("'", "''")
        comando = (f"Add-Type -AssemblyName Microsoft.VisualBasic; "
                   f"[Microsoft.VisualBasic.FileIO.FileSystem]::{metodo}('{literal}', 'OnlyErrorDialogs', 'SendToRecycleBin')")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando], capture_output=True, text=True)
        if r.returncode != 0 or caminho.exists():
            raise RuntimeError(f"não foi para a Lixeira: {caminho}\n{r.stderr.strip()}")
    else:
        destino = pastas.PASTA_PROJETO / "_lixeira" / caminho.relative_to(pastas.PASTA_VIDEOS)
        destino.parent.mkdir(parents=True, exist_ok=True)
        caminho.rename(destino)


def mb(n):
    return f"{n / 1024 ** 2:,.0f} MB".replace(",", ".") if n < 1024 ** 3 else f"{n / 1024 ** 3:.1f} GB".replace(".", ",")


def limpar(nome, args):
    pasta = pastas.pasta_do_video(nome)
    if (pasta / ".nao-limpar").exists():
        print(f"{nome}: protegido por .nao-limpar (pulado)")
        return 0
    if not pastas.finais(nome):
        print(f"{nome}: ainda sem vídeo final; os intermediários ainda servem (pulado)")
        return 0
    itens = candidatos(nome, args.tudo)
    if not itens:
        print(f"{nome}: nada a limpar")
        return 0
    total = 0
    print(f"{nome}:")
    for caminho, motivo in itens:
        n = tamanho(caminho)
        total += n
        print(f"  {mb(n):>9}  {caminho.relative_to(pasta).as_posix()}  ({motivo})")
    if not args.confirmar:
        print(f"  = {mb(total)} (só simulação; use --confirmar para mandar para a Lixeira)")
        return total
    for caminho, _ in itens:
        para_a_lixeira(caminho)
    destino = "a Lixeira (esvazie para liberar o espaço)" if sys.platform == "win32" else "_lixeira/"
    print(f"  = {mb(total)} enviados para {destino}")
    return total


def main():
    parser = argparse.ArgumentParser(description="Libera espaço de vídeos finalizados (manda os intermediários para a Lixeira).")
    parser.add_argument("videos", nargs="+", help="Nome do vídeo, pasta videos/<nome> ou a pasta videos (todos)")
    parser.add_argument("--confirmar", action="store_true", help="Manda os arquivos para a Lixeira (sem isso, só mostra)")
    parser.add_argument("--tudo", action="store_true", help="Inclui o vídeo-base do 09 (refazer legenda ou animação exige 03 a 07 de novo)")
    args = parser.parse_args()

    nomes = []
    for entrada in args.videos:
        caminho = Path(entrada)
        if caminho.is_dir() and caminho.resolve() == pastas.PASTA_VIDEOS:
            nomes += sorted(p.name for p in pastas.PASTA_VIDEOS.iterdir() if p.is_dir())
        else:
            nome = caminho.resolve().name if pastas.eh_pasta_de_video(caminho) else entrada
            if not pastas.pasta_do_video(nome).is_dir():
                sys.exit(f"Vídeo não encontrado: {pastas.pasta_do_video(nome)}")
            nomes.append(nome)
    total = 0
    try:
        for nome in nomes:
            total += limpar(nome, args)
    except Exception as erro:
        sys.exit(f"[erro] {erro}")
    if len(nomes) > 1:
        print(f"Total: {mb(total)}")


if __name__ == "__main__":
    main()
