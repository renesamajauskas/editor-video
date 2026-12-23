"""Último passo de um vídeo: confere se tudo o que importa está na pasta do conteúdo e tira a bancada do disco.

Uso:
    python limpar.py                              panorama: cada bancada, o tamanho e a pasta do conteúdo
    python limpar.py <nome>                       confere e mostra o que sairia (não mexe em nada)
    python limpar.py <nome> --confirmar           guarda as gravações e os arquivos leves e descarta a bancada
    python limpar.py <nome> --bancadas a b        diz quais bancadas são deste vídeo (padrão: <nome> e <nome>-a, -b...)
    python limpar.py --teste <bancada>            bancada de teste (o nome começa com "teste-"), sem pasta de conteúdo
    python limpar.py --reabrir <nome>             traz a bancada de volta, a partir da pasta do conteúdo

A pasta do conteúdo é organico/reels/AAAA-MM-<nome>/ no Consultório OS e entregas/AAAA-MM-<nome>/ com o editor sozinho
(com o dia no nome, depois de postado).

O que fica nela: as gravações (gravacoes/), o vídeo final e as versões, video/sem-animacao.mp4, voz, música, transcrições,
documentos, efeitos.md e edicao/bancada/, com o código, os cortes, os tempos e as imagens que o código usa. Animação
guarda o código, não os quadros: com ele se refaz igual.

As gravações moram na bancada até aqui. Antes de descartar, o original e todas as tomadas usadas pelo 00 são copiados para
gravacoes/ e cada cópia é comparada com a de origem. Se faltar alguma, nada sai.

O que sai: a bancada inteira (vídeos das etapas, montagens antigas, quadros soltos, prévias, finais repetidos) e
os temporários de renders interrompidos há mais de um dia.

Tudo sai em uma pasta só, VIDEO-AAAA-MM-DD-<nome>, com a data da linha "- Postagem: DD/MM/AAAA" do andamento.md (sem ela,
a data da limpeza). No Windows ela vai para a Lixeira; no Mac e no Linux, para _lixeira/, na pasta do editor. Dentro
dela, o LEIA-ME.txt explica como recuperar e o VOLTAR-AO-LUGAR devolve tudo. O espaço só volta quando a pessoa esvazia
a Lixeira (ou apaga a pasta de _lixeira/).

Não limpa se faltar algo na pasta do conteúdo, se um arquivo não abrir, se o acabamento não estiver aprovado no
andamento.md, se a bancada foi mexida há menos de 30 minutos ou se houver .nao-limpar nela.
"""

import argparse
import filecmp
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pastas

CODIGO = {".json", ".html", ".js", ".mjs", ".css", ".py", ".sh", ".md", ".txt", ".srt", ".ass", ".ipynb", ".glsl"}
CENA = {".html", ".js", ".mjs", ".css"}
ATIVOS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".glb", ".gltf", ".bin", ".hdr", ".ttf", ".otf", ".woff", ".woff2"}
MIDIA = {".mp4", ".mov", ".webm", ".wav", ".mp3", ".m4a"}
IGNORADAS = {"__pycache__", "node_modules", ".cache-render"}
# Pastas que as etapas geram: vídeo dentro delas não é gravação
GERADAS = {"etapas", "previas", pastas.PARTES, pastas.PROVAS, pastas.AUDIO, pastas.TRANSCRICOES, pastas.LEGENDAS, pastas.MOTION}
MAXIMO_CODIGO = 5 * 1024 ** 2
MAXIMO_ATIVO = 30 * 1024 ** 2
MAXIMO_NA_PASTA = 60            # pasta com mais imagens que isto é sequência de quadros, não material da cena
FOLGA_NO_DISCO = 500 * 1024 ** 2
MINUTOS_PARADA = 30
TEMPORARIOS = "temporarios-do-render"
HORAS_TEMPORARIO = 24
DO_RENDER = re.compile(r"^(v_\d+\.jpg|q_\d+\.png|parte_\d+\.mp4|partes\.txt|video_concat\.mp4|sfx\.wav|mix_cru\.wav|loop_\w+\.png)$")
OUTRA_BANCADA = re.compile(r"(?<![\w.-])videos/([^/\"'`\s<>$]+)/([^\"'`\s)?<>$]+)")
CAMINHO_ACIMA = re.compile(r"((?:\.\./)+[^\"'`\s)?<>$]+)")
NO_WINDOWS = sys.platform == "win32"


def _entregar():
    spec = importlib.util.spec_from_file_location("entregar", Path(__file__).resolve().parent / "11-entregar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


entregar = _entregar()


def mb(n):
    return f"{n / 1024 ** 2:,.0f} MB".replace(",", ".") if n < 1024 ** 3 else f"{n / 1024 ** 3:.1f} GB".replace(".", ",")


def arquivos(caminho):
    return [f for f in caminho.rglob("*") if f.is_file()]


def tamanho(caminho):
    return sum(f.stat().st_size for f in arquivos(caminho))


# ---------------------------------------------------------------- gravações

def eh_video(f):
    return f.is_file() and f.suffix.lower() in pastas.EXTENSOES_VIDEO


def gravacoes_da_bancada(bancada):
    """(gravações, o que impede, avisos). Vídeo fora das pastas geradas conta como gravação: na dúvida, guarda."""
    achadas, faltas, avisos = [], [], []
    for f in arquivos(bancada):
        partes = f.relative_to(bancada).parts
        if not eh_video(f) or partes[0] in GERADAS or partes[0].startswith("_") or IGNORADAS & set(partes):
            continue
        if len(partes) == 1 and f.name.startswith("FINAL"):
            continue
        achadas.append(f)
    montagem = bancada / pastas.NOME_MONTAGEM
    if not montagem.is_file():
        return achadas, faltas, avisos
    try:
        dados = json.loads(montagem.read_text(encoding="utf-8"))
    except ValueError:
        return achadas, [f"{bancada.name}/{montagem.name} não abre: não dá para saber quais são as tomadas"], avisos
    usadas = {str(t["fonte"]) for t in dados.get("trechos", []) if "fonte" in t}
    preparadas = {p.stem for p in (Path(dados.get("partes") or bancada / pastas.PARTES) / pastas.AUDIO).glob("*.mp3")}
    origem = Path(dados["originais"]) if dados.get("originais") else None
    por_nome = {}
    for pasta in [origem] if origem and origem.is_dir() else []:
        por_nome = {p.stem: p for p in sorted(pasta.iterdir()) if eh_video(p)}
    for tomada in sorted(usadas | preparadas):
        if tomada in por_nome:
            achadas.append(por_nome[tomada])
        elif tomada in usadas:
            faltas.append(f"tomada {tomada}")
        else:
            avisos.append(f"a tomada {tomada}, que não entrou no vídeo, não está mais em {origem}")
    return achadas, faltas, avisos


def mesmo_conteudo(a, b):
    return a.stat().st_size == b.stat().st_size and filecmp.cmp(a, b, shallow=False)


def planejar_gravacoes(reel, bancadas):
    """([(origem, destino)] do que falta copiar para gravacoes/, o que impede, avisos)."""
    pasta = reel / "gravacoes"
    guardadas = [f for f in arquivos(pasta) if eh_video(f)] if pasta.is_dir() else []
    copiar, faltas, avisos, ocupados = [], [], [], {f.name.lower() for f in guardadas}
    for b in bancadas:
        achadas, sem_origem, recados = gravacoes_da_bancada(b)
        avisos += recados
        for falta in sem_origem:
            tomada = falta.removeprefix("tomada ")
            if not any(g.stem == tomada for g in guardadas):
                faltas.append(f"{b.name}: não achei a gravação da {falta}: copie para gravacoes/, na pasta do conteúdo" if falta != tomada else falta)
        for f in achadas:
            if any(mesmo_conteudo(f, g) for g in guardadas) or any(mesmo_conteudo(f, o) for o, _ in copiar):
                continue
            base = f"{b.name}-{f.stem}" if len(bancadas) > 1 and b in f.parents else f.stem
            nome, n = f"{base}{f.suffix}", 2
            while nome.lower() in ocupados:
                nome, n = f"{base}-{n}{f.suffix}", n + 1
            ocupados.add(nome.lower())
            copiar.append((f, pasta / nome))
    return copiar, faltas, avisos


def guardar_gravacao(origem, destino):
    """Copia, compara byte a byte e só então dá o nome definitivo: cópia pela metade nunca passa por gravação."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    shutil.copy2(origem, parcial)
    if not mesmo_conteudo(origem, parcial):
        raise RuntimeError(f"a cópia da gravação {origem.name} saiu diferente; a bancada não foi mexida")
    parcial.rename(destino)


# ---------------------------------------------------------------- o que guardar

def leves(bancada):
    """(arquivos que vão para edicao/bancada/, mídias citadas que vão sair, pastas de quadros citadas que vão sair)."""
    todos = [f for f in arquivos(bancada) if not IGNORADAS & set(f.relative_to(bancada).parts)]
    codigo = [f for f in todos if f.suffix.lower() in CODIGO and f.stat().st_size <= MAXIMO_CODIGO]
    texto = "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in codigo if f.suffix != ".json")
    por_pasta = {}
    for f in todos:
        por_pasta[f.parent] = por_pasta.get(f.parent, 0) + 1
    guardar, citadas, sequencias = list(codigo), [], set()
    for f in todos:
        tipo = f.suffix.lower()
        if tipo in ATIVOS:
            pasta_citada = f.parent != bancada and f.parent.name != pastas.MOTION and f"{f.parent.name}/" in texto
            if f.name not in texto and not pasta_citada:
                continue
            if por_pasta[f.parent] > MAXIMO_NA_PASTA and f.name not in texto:
                sequencias.add(f.parent)
            elif f.stat().st_size <= MAXIMO_ATIVO:
                guardar.append(f)
            else:
                citadas.append(f)
        elif tipo in MIDIA and pastas.MOTION in f.relative_to(bancada).parts and f.name in texto:
            citadas.append(f)
    return guardar, citadas, sorted(sequencias)


def citados(arquivo):
    """Caminhos dentro de videos/ que um arquivo de cena cita: (bancada, caminho completo)."""
    texto = arquivo.read_text(encoding="utf-8", errors="replace").replace("\\", "/")
    alvos = [pastas.PASTA_VIDEOS / nome / resto for nome, resto in OUTRA_BANCADA.findall(texto)]
    alvos += [Path(os.path.normpath(arquivo.parent / c)) for c in CAMINHO_ACIMA.findall(texto)]
    for alvo in alvos:
        if pastas.PASTA_VIDEOS in alvo.parents and alvo.parent != pastas.PASTA_VIDEOS:
            yield alvo.relative_to(pastas.PASTA_VIDEOS).parts[0], alvo


def de_outras_bancadas(guardar, nomes):
    """Arquivos de bancadas de outros vídeos que o código deste usa: (vão junto, grandes demais, não existem mais)."""
    achados, grandes, faltando = set(), set(), set()
    for f in guardar:
        if f.suffix.lower() not in CENA:
            continue
        for nome, alvo in citados(f):
            if nome in nomes:
                continue
            if alvo.is_file():
                (achados if alvo.stat().st_size <= MAXIMO_ATIVO else grandes).add(alvo)
            elif not alvo.exists():
                faltando.add(alvo)
    return sorted(achados), sorted(grandes), sorted(faltando)


def quem_usa(nomes):
    """Outras bancadas, ainda abertas, cujo código usa arquivo das que vão sair."""
    donos = set()
    for b in pastas.PASTA_VIDEOS.iterdir():
        if not b.is_dir() or b.name in nomes or not (b / pastas.MOTION).is_dir():
            continue
        for f in arquivos(b / pastas.MOTION):
            if f.suffix.lower() in CENA and f.stat().st_size <= MAXIMO_CODIGO and any(n in nomes and a.exists() for n, a in citados(f)):
                donos.add(b.name)
    return sorted(donos)


# ---------------------------------------------------------------- conferência

def abre(arquivo):
    """Lê os últimos segundos do arquivo: pega arquivo vazio, cortado no meio ou corrompido."""
    try:
        if entregar.duracao(arquivo) < 0.5:
            return False
        r = subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-2", "-i", str(arquivo), "-map", "0:v:0?", "-map", "0:a:0?", "-f", "null", "-"],
                           capture_output=True, text=True, errors="replace")
        return r.returncode == 0 and not re.search(r"partial file|Invalid data|moov atom|Truncat", r.stderr)
    except (subprocess.CalledProcessError, ValueError):
        return False


def videos_da_versao(reel, versao):
    """Os vídeos de uma versão: na raiz, no que foi ao ar (final/) ou já arquivada (versoes/)."""
    for pasta in (reel / versao if versao else None, reel / "final", reel / "versoes" / versao if versao else None):
        prontos = sorted(pasta.glob("*.mp4"), key=lambda p: p.stat().st_mtime) if pasta else []
        if prontos:
            return prontos
    return []


def aprovacao(reel):
    """(tipo da peça, acabamento aprovado?, vídeo aprovado) lidos do andamento.md."""
    arquivo = reel / "andamento.md"
    if not arquivo.is_file():
        return "", False, None
    texto = arquivo.read_text(encoding="utf-8")
    tipo = re.search(r"^- Tipo:[ \t]*(.+)$", texto, re.M)
    tipo = tipo[1].strip().lower() if tipo else ""
    linha = re.search(r"^\|[ \t]*Acabamento[ \t]*\|(.*)$", texto, re.M)
    if not linha:
        return tipo, False, None
    celulas = [c.strip().strip("`") for c in linha[1].strip().rstrip("|").split("|")] + ["", "", ""]
    aprovado, versao = celulas[0].lower().startswith("aprovad"), celulas[2]
    if versao.endswith(".mp4") and (reel / versao).is_file():
        return tipo, aprovado, reel / versao
    numero = re.search(r"\bv\d+\w*", versao)
    prontos = videos_da_versao(reel, numero[0] if numero else None)
    return tipo, aprovado, prontos[-1] if prontos else None


def data_da_postagem(reel):
    """Data da linha "- Postagem: DD/MM/AAAA" do andamento.md, ou None."""
    arquivo = reel / "andamento.md"
    achado = re.search(r"^- Postagem:[ \t]*(\d{2})/(\d{2})/(\d{4})", arquivo.read_text(encoding="utf-8"), re.M) if arquivo.is_file() else None
    try:
        return date(int(achado[3]), int(achado[2]), int(achado[1])) if achado else None
    except ValueError:
        return None


def conferir(reel, bancadas, gravacoes):
    """(o que impede a limpeza, avisos). gravacoes: [(origem, destino)] que ainda serão copiadas."""
    faltas, avisos = [], []
    tipo, aprovado, final = aprovacao(reel)
    com_voz = not tipo.startswith("só animação")
    if not (reel / "andamento.md").is_file():
        faltas.append("falta o andamento.md na pasta do conteúdo (modelo em editor/docs/FASES.md)")
    elif not aprovado:
        faltas.append("o Acabamento não está como aprovado no andamento.md")
    if final is None:
        faltas.append("não achei o vídeo aprovado: preencher 'Versão aprovada' no andamento.md (ex.: v2)")
    for r in entregar.obrigatorios("final", com_voz, final.parent.relative_to(reel).as_posix() if final else None):
        if not any(reel.glob(r)):
            faltas.append(f"falta {r} na pasta do conteúdo (rodar o 11-entregar.py)")
    guardadas = [p for p in sorted((reel / "gravacoes").glob("*")) if eh_video(p)]
    if com_voz and not guardadas and not gravacoes:
        faltas.append("não achei a gravação original, nem na bancada nem em gravacoes/")
    if not tipo.startswith("só legenda") and not (reel / "efeitos.md").is_file():
        faltas.append("falta efeitos.md, o histórico dos efeitos (formato em efeitos.py)")
    if not (reel / "audio" / "musica.wav").is_file():
        avisos.append("sem audio/musica.wav: certo só se o vídeo não tem música")
    if data_da_postagem(reel) is None:
        avisos.append("sem '- Postagem: DD/MM/AAAA' no andamento.md: a pasta descartada sai com a data de hoje")
    guardados = [final, reel / "video" / "sem-animacao.mp4", *sorted(reel.glob("audio/*.wav")), *guardadas, *(o for o, _ in gravacoes)]
    guardados = [f for f in guardados if f and f.is_file()]
    with ThreadPoolExecutor(max_workers=4) as fila:
        abriram = list(fila.map(abre, guardados))
    for f, abriu in zip(guardados, abriram):
        if not abriu:
            faltas.append(f"{f.relative_to(reel).as_posix() if reel in f.parents else f} não abre até o fim")
    for b in bancadas:
        if (b / ".nao-limpar").exists():
            faltas.append(f"{b.name} está protegida por .nao-limpar")
        recente = max((f.stat().st_mtime for f in arquivos(b)), default=0)
        if time.time() - recente < MINUTOS_PARADA * 60:
            faltas.append(f"{b.name} foi mexida há menos de {MINUTOS_PARADA} minutos: esperar e rodar de novo")
    return faltas, avisos


def temporarios():
    """Pastas motion-* que o render deixou ao ser interrompido. Só as paradas há mais de um dia."""
    achados = []
    for p in Path(tempfile.gettempdir()).glob("motion-*"):
        try:
            conteudo = list(p.iterdir()) if p.is_dir() else []
            if not conteudo or not all(DO_RENDER.match(f.name) for f in conteudo):
                continue
            if time.time() - max(f.stat().st_mtime for f in [p, *conteudo]) <= HORAS_TEMPORARIO * 3600:
                continue
            if p.stat().st_dev == pastas.PASTA_VIDEOS.stat().st_dev:       # em outro disco, mover viraria copiar
                achados.append(p)
        except OSError:
            continue
    return achados


# ---------------------------------------------------------------- descarte

def powershell(comando):
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", comando],
                          capture_output=True, text=True, errors="replace")


def limite_da_lixeira():
    """Tamanho máximo da Lixeira do disco dos vídeos, em bytes. Acima dele o Windows apagaria de vez."""
    letra = pastas.PASTA_VIDEOS.drive[:1]
    r = powershell(f"$g=[regex]::Match((Get-Volume -DriveLetter '{letra}').UniqueId,'\\{{.*\\}}').Value; "
                   "$p=Get-ItemProperty \"HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\BitBucket\\Volume\\$g\"; "
                   "\"$($p.MaxCapacity) $($p.NukeOnDelete)\"")
    partes = r.stdout.split()
    if len(partes) != 2 or not partes[0].isdigit() or partes[1] != "0":
        raise RuntimeError(f"não consegui confirmar que a Lixeira está ligada no disco {letra}:. Na área de trabalho, botão direito "
                           "na Lixeira, Propriedades, escolher esse disco, marcar 'Tamanho personalizado' e dar OK. Nada foi mexido")
    return int(partes[0]) * 1024 ** 2


def conferir_lixeira(itens):
    if not NO_WINDOWS:
        return
    total = sum(tamanho(o) for o, _ in itens)
    if total > limite_da_lixeira() * 0.9:
        raise RuntimeError(f"{mb(total)} não cabem na Lixeira, e o Windows apagaria de vez. Aumente o tamanho dela "
                           "(botão direito na Lixeira, Propriedades) e rode de novo. Nada foi mexido")


def para_a_lixeira(pasta):
    literal = str(pasta).replace("'", "''")
    r = powershell("Add-Type -AssemblyName Microsoft.VisualBasic; "
                   f"[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory('{literal}', 'OnlyErrorDialogs', 'SendToRecycleBin')")
    if r.returncode != 0 or pasta.exists():
        raise RuntimeError(f"não foi para a Lixeira, e continua em {pasta}\n{r.stderr.strip()}")
    nome = pasta.name.replace("'", "''")
    r = powershell(f"@((New-Object -ComObject Shell.Application).Namespace(10).Items() | Where-Object {{ $_.Name -eq '{nome}' }}).Count")
    if r.stdout.strip() in ("", "0"):
        print("  [aviso] não achei a pasta na Lixeira: conferir antes de limpar outro vídeo")


def nome_do_script():
    return "VOLTAR-AO-LUGAR.cmd" if NO_WINDOWS else "VOLTAR-AO-LUGAR.command" if sys.platform == "darwin" else "VOLTAR-AO-LUGAR.sh"


def script_de_volta(itens):
    """Script que devolve cada bancada para onde estava, sem escrever por cima de nada."""
    return _volta_windows(itens) if NO_WINDOWS else _volta_unix(itens)


def _volta_windows(itens):
    linhas = ["@echo off", "chcp 65001 >nul", "echo Devolvendo a edicao para o lugar...", "echo."]
    for origem, destino in itens:
        if destino.startswith(TEMPORARIOS):
            continue
        dentro = destino.replace("/", "\\").replace("%", "%%")
        de, para = f"%~dp0{dentro}", str(origem).replace("%", "%%")
        linhas += [f'if not exist "{de}" (echo JA FOI: "{dentro}") else if exist "{para}" (echo NAO MOVI: ja existe "{para}") '
                   f'else (move "{de}" "{para}" >nul && echo VOLTOU: "{para}" || echo NAO DEU: feche os programas que usam "{dentro}")']
    linhas += ["echo.", "echo Pronto. Se tudo voltou, o que sobrou nesta pasta pode ser apagado.", 'if not "%~1"=="direto" pause']
    return "\r\n".join(linhas) + "\r\n"


def _volta_unix(itens):
    linhas = ["#!/bin/sh", 'cd "$(dirname "$0")" || exit 1', "echo 'Devolvendo a edição para o lugar...'"]
    for origem, destino in itens:
        if destino.startswith(TEMPORARIOS):
            continue
        de, para = shlex.quote("./" + destino), shlex.quote(Path(origem).as_posix())
        linhas += [f"if [ ! -e {de} ]; then printf 'Já foi: %s\\n' {de}",
                   f"elif [ -e {para} ]; then printf 'Não movi, já existe: %s\\n' {para}",
                   f"elif mv {de} {para}; then printf 'Voltou: %s\\n' {para}",
                   f"else printf 'Não deu, feche os programas que usam: %s\\n' {de}; fi"]
    return "\n".join([*linhas, "echo 'Pronto. Se tudo voltou, o que sobrou nesta pasta pode ser apagado.'"]) + "\n"


def juntar_e_descartar(nome, itens, leiame, quando=None):
    """Move tudo para uma pasta com nome reconhecível e descarta essa pasta. itens: [(origem, destino)]."""
    conferir_lixeira(itens)
    total = sum(tamanho(o) for o, _ in itens)
    onde = pastas.PASTA_VIDEOS if NO_WINDOWS else pastas.PASTA_PROJETO / "_lixeira"
    onde.mkdir(exist_ok=True)
    base = onde / f"VIDEO-{quando or date.today():%Y-%m-%d}-{nome}"
    pacote, n = base, 2
    while pacote.exists():
        pacote, n = base.with_name(f"{base.name}-{n}"), n + 1
    pacote.mkdir()
    feitos = []
    script = pacote / nome_do_script()
    try:
        # O jeito de voltar é escrito antes de mover: se a luz cair no meio, ele já está lá
        (pacote / "LEIA-ME.txt").write_text(leiame, encoding="utf-8-sig" if NO_WINDOWS else "utf-8")
        script.write_bytes(script_de_volta(itens).encode("utf-8"))
        script.chmod(0o755)
        for origem, destino in itens:
            alvo = pacote / destino
            alvo.parent.mkdir(parents=True, exist_ok=True)
            os.rename(origem, alvo)
            feitos.append((origem, alvo))
    except OSError as erro:
        for origem, alvo in reversed(feitos):
            os.rename(alvo, origem)
        shutil.rmtree(pacote, ignore_errors=True)       # só tem pastas vazias, o LEIA-ME e o script: tudo voltou ao lugar
        raise RuntimeError(f"algum arquivo está em uso ({erro}); tudo voltou ao lugar") from erro
    if NO_WINDOWS:
        para_a_lixeira(pacote)
        print(f"\n{mb(total)} na Lixeira, na pasta {pacote.name}.\nO espaço volta quando a Lixeira for esvaziada.")
    else:
        print(f"\n{mb(total)} em {pacote}.\nO espaço volta quando a pessoa apagar essa pasta.")
    return pacote


def texto_leiame(nome, reel, itens):
    linhas = [f"Vídeo: {nome}", f"Limpo em: {date.today():%d/%m/%Y}",
              f"O que importa ficou em: {reel}" if reel else "Bancada de teste, sem pasta de conteúdo.", "", "Para recuperar:"]
    if NO_WINDOWS:
        linhas += ["  1. Na Lixeira, botão direito nesta pasta e Restaurar. Ela volta para", f"     {pastas.PASTA_VIDEOS}",
                   f"  2. Abra a pasta e dê dois cliques em {nome_do_script()}."]
    else:
        linhas += [f"  Dê dois cliques em {nome_do_script()} (ou, no terminal: sh {nome_do_script()})."]
    linhas += ["", "O que há aqui:"]
    linhas += [f"  {mb(tamanho(origem)):>9}  {destino}   (estava em {origem})" for origem, destino in itens]
    return "\n".join(linhas) + "\n"


# ---------------------------------------------------------------- comandos

def reels():
    return [r for r in entregar.REELS.iterdir() if r.is_dir()] if entregar.REELS.is_dir() else []


def bancadas_existentes():
    return [p for p in sorted(pastas.PASTA_VIDEOS.iterdir()) if p.is_dir()] if pastas.PASTA_VIDEOS.is_dir() else []


def eh_do_video(bancada, nome):
    """<nome>, ou <nome>-a, <nome>-b... quando essa bancada não é de um vídeo com pasta própria."""
    if bancada.name == nome:
        return True
    return bool(re.fullmatch(re.escape(nome) + r"-[a-z]", bancada.name)) and not any(entregar.eh_o_reel(r, bancada.name) for r in reels())


def panorama():
    print("Bancadas em videos/:")
    for b in sorted(bancadas_existentes(), key=tamanho, reverse=True):
        dono = [r.name for r in reels() if eh_do_video(b, entregar.nome_do_reel(r)) or entregar.eh_o_reel(r, b.name)]
        print(f"  {mb(tamanho(b)):>9}  {b.name}  ({'conteúdo: ' + dono[0] if dono else 'sem pasta de conteúdo'})")
    print(f"Temporários de render parados: {mb(sum(tamanho(t) for t in temporarios()))}")
    print(f"Livre no disco: {mb(shutil.disk_usage(pastas.PASTA_PROJETO).free)}")


def achar_bancadas(nome, informadas):
    if informadas:
        achadas = [pastas.PASTA_VIDEOS / n for n in informadas]
        for b in achadas:
            if b.parent != pastas.PASTA_VIDEOS or b.name in ("", "..") or not b.is_dir():
                raise FileNotFoundError(f"bancada não encontrada: {b}")
        return achadas
    return [p for p in bancadas_existentes() if eh_do_video(p, nome)]


def maiores(bancada):
    """Resumo do que sai: os itens de primeiro e segundo nível, do maior para o menor."""
    grupos = {}
    for f in arquivos(bancada):
        chave = "/".join(f.relative_to(bancada).parts[:2])
        grupos[chave] = grupos.get(chave, 0) + f.stat().st_size
    return sorted(grupos.items(), key=lambda x: -x[1])


def limpar(nome, args):
    reel = entregar.achar_reel(nome, args.reel)
    bancadas = achar_bancadas(nome, args.bancadas)
    if not bancadas:
        if not reel.is_dir():
            raise FileNotFoundError(f"não achei o vídeo {nome}, nem em videos/ nem em {entregar.REELS}")
        print(f"{nome}: nenhuma bancada em videos/, já está limpo")
        return 0
    if not reel.is_dir():
        print(f"{nome}: ainda sem pasta de conteúdo. Nada foi mexido: entregar primeiro, com 11-entregar.py {nome} --fase final")
        return 1
    print(f"{nome}: conferindo {reel.name}...")
    gravacoes, sem_gravacao, avisos = planejar_gravacoes(reel, bancadas)
    faltas, outros = conferir(reel, bancadas, gravacoes)
    faltas, avisos = sem_gravacao + faltas, avisos + outros
    nomes = {b.name for b in bancadas}

    def curto(f):
        return f.relative_to(pastas.PASTA_VIDEOS).as_posix()

    copias = []                                      # (origem, destino em edicao/bancada)
    for b in bancadas:
        guardar, citadas, sequencias = leves(b)
        externos, grandes, faltando = de_outras_bancadas(guardar, nomes)
        copias += [(f, f.relative_to(pastas.PASTA_VIDEOS)) for f in [*guardar, *externos]]
        avisos += [f"o código usa um arquivo de outro vídeo, que vai junto: {curto(f)}" for f in externos]
        avisos += [f"o código usa um arquivo grande de outro vídeo, que não vai junto: {curto(f)} ({mb(f.stat().st_size)})" for f in grandes]
        avisos += [f"o código cita um arquivo que não existe mais: {curto(f)}" for f in faltando]
        avisos += [f"o código cita este arquivo, que sai: {curto(f)} ({mb(f.stat().st_size)})" for f in citadas]
        avisos += [f"o código usa os quadros soltos de {curto(p)}/, que saem: se levaram horas para gerar, guardar antes como MP4" for p in sequencias]
    avisos += [f"o vídeo {b}, ainda aberto, usa arquivo desta bancada: copiar para lá antes" for b in quem_usa(nomes)]
    copias = sorted(set(copias))
    itens = [(b, b.name) for b in bancadas] + [(t, f"{TEMPORARIOS}/{t.name}") for t in temporarios()]
    a_copiar = sum(o.stat().st_size for o, _ in [*gravacoes, *copias])
    if shutil.disk_usage(reel).free < a_copiar + FOLGA_NO_DISCO:
        faltas.append(f"faltam uns {mb(a_copiar + FOLGA_NO_DISCO)} livres no disco para copiar as gravações antes de limpar")
    try:
        conferir_lixeira(itens)
    except RuntimeError as erro:
        faltas.append(str(erro))

    print("\nFica na pasta do conteúdo:")
    for sub in sorted(p for p in reel.iterdir() if p.is_dir()):
        print(f"  {mb(tamanho(sub)):>9}  {sub.name}/")
    for origem, destino in gravacoes:
        print(f"  {mb(origem.stat().st_size):>9}  gravacoes/{destino.name}  (gravação, copiada na limpeza)")
    print(f"  {mb(sum(f.stat().st_size for f, _ in copias)):>9}  edicao/bancada/  ({len(copias)} arquivos leves, copiados na limpeza)")
    print("\nVai para a Lixeira:" if NO_WINDOWS else "\nVai para _lixeira/:")
    for origem, destino in itens:
        print(f"  {mb(tamanho(origem)):>9}  {destino}")
        for chave, n in maiores(origem)[:12] if origem in bancadas else []:
            if n > 10 * 1024 ** 2:
                print(f"             {mb(n):>9}  {chave}")
    print(f"  Total: {mb(sum(tamanho(o) for o, _ in itens))}")
    for a in dict.fromkeys(avisos):
        print(f"  [aviso] {a}")
    if faltas:
        print("\nNão dá para limpar ainda:\n  - " + "\n  - ".join(dict.fromkeys(faltas)))
        return 1
    if not args.confirmar:
        print("\nSó simulação: nada foi mexido. Com o ok da pessoa, rode de novo com --confirmar.")
        return 0

    for origem, destino in gravacoes:
        print(f"  Guardando a gravação {destino.name}...")
        guardar_gravacao(origem, destino)
    for origem, relativo in copias:
        destino = reel / "edicao" / "bancada" / relativo
        entregar.copiar(origem, destino)
        if destino.read_bytes() != origem.read_bytes():
            raise RuntimeError(f"a cópia de {relativo} saiu diferente; a bancada não foi mexida")
    juntar_e_descartar(nome, itens, texto_leiame(nome, reel, itens), data_da_postagem(reel))
    entregar.escrever_indice(nome, reel, aprovacao(reel)[2])
    return 0


def limpar_teste(nome, confirmar):
    if not nome.startswith("teste-"):
        raise ValueError("--teste só vale para bancada com nome começando em teste-")
    bancada = achar_bancadas(nome, [nome])[0]
    print(f"{nome}: {mb(tamanho(bancada))}, bancada de teste, sairia inteira")
    if (bancada / ".nao-limpar").exists():
        raise ValueError(f"{nome} está protegida por .nao-limpar")
    if confirmar:
        itens = [(bancada, nome)]
        juntar_e_descartar(nome, itens, texto_leiame(nome, None, itens))
    else:
        print("Só simulação: nada foi mexido.")
    return 0


def reabrir(nome, informado):
    """Volta a bancada a partir de edicao/bancada/. Nunca escreve por cima do que já existe."""
    reel = entregar.achar_reel(nome, informado)
    guardado = reel / "edicao" / "bancada"
    if not guardado.is_dir():
        raise FileNotFoundError(f"{guardado} não existe: este vídeo não passou pela limpeza nova")
    copiados = 0

    def trazer(origem, destino):
        nonlocal copiados
        if origem.is_file() and not destino.exists():
            entregar.copiar(origem, destino)
            copiados += 1

    for f in arquivos(guardado):
        trazer(f, pastas.PASTA_VIDEOS / f.relative_to(guardado))
    for dados in guardado.glob(f"*/{pastas.MOTION}/dados.js"):
        texto = dados.read_text(encoding="utf-8")
        try:
            video = json.loads(texto[texto.index("=") + 1:].strip().rstrip(";")).get("video")
        except ValueError:
            video = None
        if video and pastas.PASTA_VIDEOS in Path(video).resolve().parents:
            trazer(reel / "video" / "sem-animacao.mp4", Path(video))
        elif video:
            print(f"  [aviso] o editor mudou de pasta: rode o 09-motion-graphics.py {nome} --preparar para refazer os caminhos")
        trazer(reel / "audio" / "musica.wav", pastas.PASTA_VIDEOS / dados.relative_to(guardado).parent / "trilha.wav")
    print(f"{copiados} arquivo(s) de volta em {pastas.PASTA_VIDEOS}. Para mudar cortes, partir de {reel / 'gravacoes'}.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Último passo de um vídeo: confere a pasta do conteúdo e limpa a bancada.")
    parser.add_argument("nome", nargs="?", help="Nome do vídeo, o mesmo da pasta do conteúdo sem a data")
    parser.add_argument("--bancadas", nargs="+", help="Bancadas deste vídeo, se os nomes forem diferentes")
    parser.add_argument("--reel", help="Pasta do conteúdo (padrão: AAAA-MM-<nome>)")
    parser.add_argument("--confirmar", action="store_true", help="Limpa de verdade (sem isso, só mostra)")
    parser.add_argument("--teste", action="store_true", help="Bancada de teste, sem pasta de conteúdo")
    parser.add_argument("--reabrir", action="store_true", help="Traz a bancada de volta a partir da pasta do conteúdo")
    args = parser.parse_args()
    try:
        if not args.nome:
            panorama()
            return 0
        if args.reabrir:
            return reabrir(args.nome, args.reel)
        if args.teste:
            return limpar_teste(args.nome, args.confirmar)
        return limpar(args.nome, args)
    except (FileNotFoundError, ValueError, RuntimeError, OSError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8")
    sys.exit(main())
