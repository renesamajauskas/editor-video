"""Pastas do projeto. O editor fica em <projeto>/editor/ (etapas/, motion/, docs/); os assets em
<projeto>/assets/; programas de terceiros em <projeto>/ferramentas/; o que é deste projeto (vocabulário,
histórico de estilos) em <projeto>/projeto/. Cada vídeo tem a sua pasta, em <projeto>/videos/<nome>/:

    videos/<nome>/
        original.mp4                      vídeo gravado (qualquer extensão de vídeo)
        montagem.json                     00-montar-tomadas.py (opcional: gravação em várias tomadas)
        partes/                           00-montar-tomadas.py: audio/, transcricoes/ e transcricao.md das tomadas
        provas/                           00-montar-tomadas.py --ouvir e 06 --comparar-timbres (só áudio)
        audio/<nome>.mp3                  01-extrair-audio-do-video.py
        transcricoes/<nome>.json|.txt     02-transcrever-audio.py
        etapas/03-sem-silencio/           03-remover-silencios.py
        etapas/04-sem-erros/              04-remover-erros.py (e o analise-erros.json)
        etapas/05-suavizados/             05-suavizar-cortes.py
        etapas/06-audio-tratado/          06-tratar-audio.py (e audios/, com --manter-audios)
        etapas/07-ritmo/                  07-ajustar-ritmo.py (opcional; relatorio-ritmo.json e comparacao/)
        legendas/<nome>.srt               08-gerar-legenda.py
        FINAL-legenda.mp4                 09-adicionar-legendas.py
        FINAL-motion.mp4                  09-motion-graphics.py
        motion/                           09-motion-graphics.py: dados.js, roteiro.txt, cena.html, grade.js e trilha.wav
        FINAL-<legenda|motion>-com-musica.mp4   10-adicionar-musica.py (opcional)

Vídeos editados antes de 2026-10-25 têm FINAL.mp4 e FINAL-com-musica.mp4 (o 10 ainda os aceita).

O nome de um arquivo que está dentro de videos/<nome>/ é sempre <nome> (assim original.mp4 e
FINAL-legenda.mp4 também são do vídeo <nome>); fora dessa pasta, é o nome do arquivo sem extensão.
"""

from pathlib import Path

PASTA_PROJETO = Path(__file__).resolve().parent.parent.parent      # <projeto>/editor/etapas/pastas.py
PASTA_EDITOR = PASTA_PROJETO / "editor"                            # etapas/, motion/, docs/ e as dependências do Node
PASTA_MOTION = PASTA_EDITOR / "motion"                             # motor das animações
PASTA_ASSETS = PASTA_PROJETO / "assets"                            # soundtracks/ e sound-effects/
PASTA_FERRAMENTAS = PASTA_PROJETO / "ferramentas"                  # programas de terceiros (deep-filter.exe)
PASTA_CONFIG = PASTA_PROJETO / "projeto"                           # o que é deste projeto: vocabulario.md, historico-estilos.md
PASTA_VIDEOS = PASTA_PROJETO / "videos"
AUDIO = "audio"
TRANSCRICOES = "transcricoes"
PARTES = "partes"                         # tomadas de uma gravação em várias partes (00-montar-tomadas.py)
PROVAS = "provas"                         # provas só de áudio
NOME_MONTAGEM = "montagem.json"
SEM_SILENCIO = "etapas/03-sem-silencio"
SEM_ERROS = "etapas/04-sem-erros"
SUAVIZADOS = "etapas/05-suavizados"
AUDIO_TRATADO = "etapas/06-audio-tratado"
RITMO = "etapas/07-ritmo"
LEGENDAS = "legendas"
MOTION = "motion"
NOME_ORIGINAL = "original"
NOME_FINAL = "FINAL.mp4"                  # nome antigo, de vídeos editados antes de 2026-10-25
FINAL_LEGENDA = "FINAL-legenda.mp4"       # 09-adicionar-legendas.py
FINAL_MOTION = "FINAL-motion.mp4"         # 09-motion-graphics.py
SUFIXO_MUSICA = "-com-musica"             # 10-adicionar-musica.py: FINAL-legenda-com-musica.mp4
NOME_ANALISE_ERROS = "analise-erros.json"
NOME_RELATORIO_TRANSICOES = "relatorio-transicoes.json"
NOME_ANALISE_TRANSICOES = "analise-transicoes.json"
NOME_RELATORIO_RITMO = "relatorio-ritmo.json"
EXTENSOES_VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv", ".m4v"}


def nome_do_video(caminho):
    caminho = Path(caminho).resolve()
    for pai in caminho.parents:
        if pai.parent == PASTA_VIDEOS:
            return pai.name
    return caminho.stem


def pasta_do_video(nome):
    return PASTA_VIDEOS / nome


def pasta(nome, subpasta):
    return PASTA_VIDEOS / nome / subpasta


def original(nome):
    """O vídeo original de videos/<nome>/ (original.<extensão>), ou None."""
    candidatos = sorted(p for p in pasta_do_video(nome).glob(f"{NOME_ORIGINAL}.*")
                        if p.suffix.lower() in EXTENSOES_VIDEO)
    return candidatos[0] if candidatos else None


def eh_pasta_de_video(caminho):
    caminho = Path(caminho).resolve()
    return caminho.is_dir() and caminho.parent == PASTA_VIDEOS


def finais(nome):
    """Vídeos finais, sem música, do vídeo <nome> (legenda, motion ou o nome antigo), do mais novo ao mais antigo."""
    pasta = pasta_do_video(nome)
    existentes = [pasta / n for n in (FINAL_LEGENDA, FINAL_MOTION, NOME_FINAL) if (pasta / n).is_file()]
    return sorted(existentes, key=lambda p: p.stat().st_mtime, reverse=True)


def com_musica(final):
    """Nome da versão com música de um vídeo final: FINAL-motion.mp4 -> FINAL-motion-com-musica.mp4."""
    return final.with_name(final.stem + SUFIXO_MUSICA + final.suffix)


def arquivo_da_etapa(nome, subpasta, extensao=".mp4"):
    """videos/<nome>/<subpasta>/<nome><extensão>; com subpasta None, o vídeo original."""
    if subpasta is None:
        return original(nome)
    return pasta(nome, subpasta) / f"{nome}{extensao}"


def resolver(entrada, subpasta, extensao=".mp4"):
    """Aceita um caminho de arquivo ou só o nome do vídeo (ou a pasta videos/<nome>).

    Com o nome ou a pasta, devolve o arquivo da etapa indicada (subpasta None = original).
    """
    caminho = Path(entrada)
    if caminho.is_file():
        return caminho
    if eh_pasta_de_video(caminho):
        return arquivo_da_etapa(caminho.resolve().name, subpasta, extensao)
    if pasta_do_video(entrada).is_dir():
        return arquivo_da_etapa(str(entrada), subpasta, extensao)
    return caminho


def expandir(entradas, subpasta, extensoes, extensao=".mp4"):
    """Transforma arquivos, nomes de vídeo e pastas em uma lista de arquivos.

    A pasta videos/ vira o arquivo da etapa de cada vídeo; videos/<nome> (ou só <nome>) vira o
    arquivo da etapa daquele vídeo; outras pastas viram os arquivos com as extensões aceitas.
    """
    arquivos = []
    for entrada in entradas:
        caminho = Path(entrada)
        if caminho.is_dir() and caminho.resolve() == PASTA_VIDEOS:
            nomes = sorted(p.name for p in PASTA_VIDEOS.iterdir() if p.is_dir())
            arquivos.extend(a for a in (arquivo_da_etapa(n, subpasta, extensao) for n in nomes) if a and a.is_file())
            continue
        if eh_pasta_de_video(caminho) or (not caminho.exists() and pasta_do_video(entrada).is_dir()):
            arquivo = resolver(entrada, subpasta, extensao)
            if arquivo and arquivo.is_file():
                arquivos.append(arquivo)
            else:
                print(f"[aviso] Arquivo da etapa não encontrado para: {entrada}")
        elif caminho.is_dir():
            arquivos.extend(sorted(p for p in caminho.iterdir() if p.suffix.lower() in extensoes))
        elif caminho.is_file():
            arquivos.append(caminho)
        else:
            print(f"[aviso] Caminho não encontrado: {caminho}")
    return arquivos
