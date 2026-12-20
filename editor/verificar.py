"""Confere se o computador tem tudo o que o editor usa e, com --instalar, instala o que dá para instalar.

Uso:
    python editor/verificar.py               uma linha se estiver tudo certo; a lista do que falta, se não
    python editor/verificar.py --instalar    instala o que falta (pacotes Python, Node, Chromium, efeitos)
    python editor/verificar.py --completo    mostra cada item e testa também a placa de vídeo
    python editor/verificar.py --se-preciso  instantâneo se este computador já foi verificado; senão, verifica

Quando rodar: no começo de cada sessão de edição, com --se-preciso. Ele lê editor/.ambiente.json (o
resultado da última verificação, com a "impressão digital" do computador: nome, usuário, pasta do projeto e
onde estão o Python, o Node e o FFmpeg, guardada só como hash SHA-256 com sal, sem nenhum desses dados em
texto) e, se for o mesmo computador, com tudo no lugar e verificado há
menos de 30 dias, responde numa linha sem verificar nada. Se a pasta foi copiada para outro computador,
mudou de lugar, algum programa sumiu ou faz mais de 30 dias, faz a verificação completa. Rode também
quando uma etapa falhar por falta de algum programa.

O registro também deixa de valer quando o editor é atualizado e passa a pedir outros pacotes ou versões.

O que é conferido:
  obrigatório  Python 3.10+ e 64 bits, pacotes de editor/requirements.txt (na versão pedida e abrindo de
               verdade), FFmpeg 7+ e ffprobe no PATH (com os codificadores e filtros que o editor usa),
               Node.js 22+ com npm, dependências de editor/package.json (na versão pedida), Chromium do
               Playwright
  opcional     DeepFilterNet (redução de ruído do 06; sem ele, o 06 usa o FFmpeg), conversão de vídeo HDR,
               efeitos sonoros sintetizados exportados, modelo de transcrição já baixado (é baixado na 1ª
               transcrição), espaço livre em disco, pasta sincronizada com a nuvem, placa de vídeo para o 3D
               e perfil de desempenho (estes dois só com --completo)

O --instalar roda: pip install -r editor/requirements.txt, npm install, npm run chromium e a exportação dos
efeitos sonoros. FFmpeg, Node.js e DeepFilterNet são programas do sistema: ele mostra como instalar.
"""

import argparse
import getpass
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import sysconfig
from datetime import datetime
from pathlib import Path

EDITOR = Path(__file__).resolve().parent
RAIZ = EDITOR.parent
REGISTRO = EDITOR / ".ambiente.json"
REQUISITOS = EDITOR / "requirements.txt"
PACOTE_NODE = EDITOR / "package.json"
MODULOS = ["onnxruntime", "onnx_asr", "numpy", "cv2", "fontTools", "PIL"]      # o que cada etapa importa
FFMPEG_MINIMO = 7          # as etapas leem o filtro de um arquivo com "-/filter_complex", que existe desde o 7.0
CODIFICADORES = ["libx264", "aac", "libmp3lame"]
FILTROS = ["ass", "drawtext", "loudnorm", "afftdn", "acompressor", "alimiter", "atempo", "highpass", "highshelf",
           "deesser", "aexciter", "sidechaincompress", "acrossfade", "tpad", "tile"]
FILTROS_HDR = ["zscale", "tonemap"]
GB_MODELO, GB_FOLGA = 2.5, 3       # modelo de transcrição; Chromium, pacotes e vídeos do meio da edição
NUVENS = ("onedrive", "google drive", "googledrive", "meu drive", "my drive", "dropbox", "icloud", "mobile documents")
MODELO_TRANSCRICAO = "models--istupakov--parakeet-tdt-0.6b-v3-onnx"
VALIDADE_DIAS = 30


def hash_das_dependencias():
    """Muda quando uma atualização do editor pede outros pacotes, versões ou checagens."""
    soma = hashlib.sha256()
    for f in (REQUISITOS, PACOTE_NODE, Path(__file__)):
        soma.update(f.read_bytes().replace(b"\r\n", b"\n"))
    return soma.hexdigest()


def impressao_digital():
    """O que identifica este computador e esta instalação (muda se a pasta for para outro lugar ou máquina)."""
    return {"computador": platform.node(), "usuario": getpass.getuser(), "pasta": str(RAIZ),
            "python": sys.executable, "versao_python": platform.python_version(),
            "dependencias": hash_das_dependencias(), "node": shutil.which("node"), "ffmpeg": shutil.which("ffmpeg")}


def hash_da_maquina(sal):
    """Hash (SHA-256, com sal) da impressão digital: dá para comparar, não para ler de volta."""
    return hashlib.sha256((sal + json.dumps(impressao_digital(), sort_keys=True)).encode()).hexdigest()


def ja_verificado():
    """Data da última verificação ok neste mesmo computador e instalação (há menos de 30 dias), ou None."""
    try:
        r = json.loads(REGISTRO.read_text(encoding="utf-8"))
        quando = datetime.fromisoformat(r["verificado_em"])
    except (OSError, ValueError, KeyError):
        return None
    atual = impressao_digital()
    no_lugar = all(atual[k] and Path(atual[k]).exists() for k in ("pasta", "python", "node", "ffmpeg"))
    mesmos = r.get("ok") and r.get("maquina") == hash_da_maquina(r.get("sal", "")) and no_lugar
    return quando if mesmos and (datetime.now() - quando).days < VALIDADE_DIAS and (EDITOR / "node_modules" / "playwright").is_dir() else None


def rodar(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    except FileNotFoundError:
        return None


def versao(texto, padrao=r"(\d+(?:\.\d+)+)"):
    m = re.search(padrao, texto or "")
    return m.group(1) if m else "?"


# Cada checagem devolve (ok, resumo curto, como resolver).

def por_sistema(windows, mac, linux):
    return windows if sys.platform == "win32" else mac if sys.platform == "darwin" else linux


def numeros(v):
    return tuple(int(n) for n in re.findall(r"\d+", v.split("+")[0])[:3])


def python():
    v = sys.version_info
    bits = "" if sys.maxsize > 2 ** 32 else " de 32 bits"
    return v >= (3, 10) and not bits, f"Python {v.major}.{v.minor}.{v.micro}{bits}", \
        "instale o Python 3.10 ou mais novo, de 64 bits (python.org)"


def exigidos_python():
    """[(pacote, versão mínima)] do requirements.txt. O [hub] do onnx-asr traz o huggingface-hub, que baixa o modelo."""
    lista = []
    for linha in REQUISITOS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"([A-Za-z0-9._-]+)(\[[^\]]*\])?\s*>=\s*([\d.]+)", linha)
        if m:
            lista.append((m.group(1), m.group(3)))
            if "hub" in (m.group(2) or ""):
                lista.append(("huggingface-hub", "0"))
    return lista


def pacotes_python():
    como = "python editor/verificar.py --instalar"
    if sys.prefix == sys.base_prefix and (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").is_file():
        como = "este Python é do sistema e não aceita pacotes: instale o Python de python.org e use ele"
    problemas = []
    for p, minima in exigidos_python():
        try:
            v = importlib.metadata.version(p)
        except importlib.metadata.PackageNotFoundError:
            problemas.append(f"falta {p}")
            continue
        if numeros(v) < numeros(minima):
            problemas.append(f"{p} {v} é antigo (precisa do {minima})")
    if problemas:
        return False, "pacotes Python: " + ", ".join(problemas), como
    # Instalado não é o mesmo que funcionando: no Windows, o onnxruntime não abre sem o Visual C++.
    r = rodar([sys.executable, "-c", "import " + ", ".join(MODULOS)])
    if r.returncode:
        erro = (r.stderr.strip().splitlines() or ["erro desconhecido"])[-1]
        if "DLL" in erro:
            como = "winget install -e --id Microsoft.VCRedist.2015+.x64 (Visual C++, da Microsoft) e reinicie o computador"
        else:
            como = "python -m pip install --force-reinstall -r editor/requirements.txt"
        return False, f"pacotes Python instalados, mas não abrem ({erro[:140]})", como
    return True, "pacotes Python", ""


def instalar_ffmpeg():
    return por_sistema("winget install -e --id Gyan.FFmpeg (ou winget upgrade, se já tem)",
                       "brew install ffmpeg-full && brew link --force ffmpeg-full (o \"ffmpeg\" comum do Homebrew vem sem legendas)",
                       "instale o FFmpeg 7 ou mais novo, completo (com libx264, libass e zimg)")


def listados(opcao):
    """Nomes de filtros ou codificadores do FFmpeg (segunda coluna da listagem)."""
    r = rodar(["ffmpeg", "-hide_banner", opcao])
    return {c[1] for c in (linha.split() for linha in (r.stdout if r else "").splitlines()) if len(c) > 1}


def ffmpeg():
    faltam = [p for p in ("ffmpeg", "ffprobe") if not shutil.which(p)]
    if faltam:
        return False, f"{' e '.join(faltam)} fora do PATH", instalar_ffmpeg()
    texto = rodar(["ffmpeg", "-hide_banner", "-version"]).stdout
    v = versao(texto, r"ffmpeg version n?(\d+(?:\.\d+)*)")       # versão de desenvolvimento (N-12345) fica "?" e passa
    if v != "?" and numeros(v)[0] < FFMPEG_MINIMO:
        return False, f"FFmpeg {v} é antigo (precisa do {FFMPEG_MINIMO} ou mais novo)", instalar_ffmpeg()
    tem_cod, tem_fil = listados("-encoders"), listados("-filters")
    falta = [c for c in CODIFICADORES if c not in tem_cod] + [f for f in FILTROS if f not in tem_fil]
    if falta:
        return False, f"FFmpeg {v} sem {', '.join(falta)}", instalar_ffmpeg()
    return True, f"FFmpeg {v}", ""


def hdr():
    if not shutil.which("ffmpeg"):
        return False, "conversão de vídeo HDR (sem o FFmpeg)", instalar_ffmpeg()
    falta = [f for f in FILTROS_HDR if f not in listados("-filters")]
    return not falta, "vídeo HDR" if not falta else f"vídeo HDR (FFmpeg sem {', '.join(falta)})", \
        "só afeta juntar tomadas gravadas em HDR (00): desligue o HDR na câmera ou " + instalar_ffmpeg()


def node():
    r = rodar(["node", "--version"])
    como = por_sistema("winget install -e --id OpenJS.NodeJS.LTS (ou winget upgrade, se já tem)", "brew install node",
                       "instale o Node.js 22 ou mais novo (nodejs.org)")
    if not r or r.returncode:
        return False, "Node.js ausente", como
    v = versao(r.stdout)
    if int(v.split(".")[0]) < 22:
        return False, f"Node {v} é antigo (precisa do 22 ou mais novo)", como
    return bool(shutil.which("npm")), f"Node {v}" if shutil.which("npm") else f"Node {v} sem o npm", como


def pacotes_node():
    pedido = json.loads(PACOTE_NODE.read_text(encoding="utf-8"))
    problemas = []
    for p, faixa in {**pedido.get("dependencies", {}), **pedido.get("devDependencies", {})}.items():
        try:
            v = json.loads((EDITOR / "node_modules" / p / "package.json").read_text(encoding="utf-8"))["version"]
        except (OSError, ValueError, KeyError):
            problemas.append(f"falta {p}")
            continue
        # "^1.64.1" aceita 1.64.1 até antes do 2; em "^0.186.1", só muda o último número
        minima, atual = numeros(faixa), numeros(v)
        fixos = 1 if minima[0] else 2
        if atual < minima or atual[:fixos] != minima[:fixos]:
            problemas.append(f"{p} {v} (precisa do {faixa.lstrip('^')})")
    return not problemas, "dependências do Node" + (": " + ", ".join(problemas) if problemas else ""), \
        "python editor/verificar.py --instalar"


def chromium():
    if not (EDITOR / "node_modules" / "playwright").is_dir():
        return False, "Chromium (sem o Playwright)", "python editor/verificar.py --instalar"
    r = rodar(["node", "--input-type=module", "-e",
               "import { chromium } from 'playwright'; import { existsSync } from 'node:fs'; console.log(existsSync(chromium.executablePath()) ? 'ok' : 'falta')"],
              cwd=EDITOR)
    return bool(r) and r.stdout.strip() == "ok", "Chromium", "python editor/verificar.py --instalar"


def deepfilter():
    na_pasta = [f for f in sorted((RAIZ / "ferramentas").glob("deep-filter*"))
                if (f.suffix.lower() == ".exe") == (os.name == "nt") and os.access(f, os.X_OK)]
    candidatos = na_pasta + [Path(p) for p in (os.environ.get("DEEPFILTER"), shutil.which("deep-filter")) if p]
    ok = any(Path(c).is_file() for c in candidatos)
    arquivo = por_sistema("x86_64-pc-windows-msvc.exe",
                          "aarch64-apple-darwin" if platform.machine() == "arm64" else "x86_64-apple-darwin",
                          "aarch64-unknown-linux-gnu" if platform.machine() == "aarch64" else "x86_64-unknown-linux-musl")
    destino = por_sistema("ferramentas/deep-filter.exe", "ferramentas/deep-filter (e rode chmod +x nele)",
                          "ferramentas/deep-filter (e rode chmod +x nele)")
    return ok, "DeepFilterNet", (f"opcional, sem ele a limpeza de ruído usa o FFmpeg: baixe o deep-filter-<versão>-{arquivo} em "
                                 f"https://github.com/Rikorose/DeepFilterNet/releases e salve como {destino}")


def efeitos():
    n = len(list((RAIZ / "assets" / "sound-effects" / "codigo").glob("*.wav")))
    return n > 1, "efeitos sonoros", "node editor/motion/sfx.mjs --exportar"


def modelo():
    cache = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    return (cache / MODELO_TRANSCRICAO).is_dir(), "modelo de transcrição", "é baixado sozinho na primeira transcrição (02)"


def espaco():
    livre = shutil.disk_usage(RAIZ).free / 1024 ** 3
    preciso = GB_FOLGA + (0 if modelo()[0] else GB_MODELO)
    return livre >= preciso, f"espaço em disco ({livre:.0f} GB livres)", \
        f"libere espaço: o editor precisa de uns {preciso:.0f} GB (python editor/etapas/limpar.py <nome> limpa vídeos antigos)"


def nuvem():
    dentro = next((n for n in NUVENS if n in str(RAIZ).lower()), None)
    return not dentro, "pasta fora da nuvem" if not dentro else f"pasta sincronizada com a nuvem ({dentro})", \
        "mova o consultório para uma pasta comum do computador: a sincronização trava vídeos e dependências"


def placa():
    if not (EDITOR / "node_modules" / "playwright").is_dir():
        return False, "placa de vídeo (não testada, falta o Playwright)", "python editor/verificar.py --instalar"
    angulo = por_sistema("'--use-angle=d3d11', ", "'--use-angle=metal', ", "")
    r = rodar(["node", "--input-type=module", "-e",
               "import { chromium } from 'playwright'; const b = await chromium.launch({ args: [" + angulo + "'--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });"
               "const p = await b.newPage(); console.log(await p.evaluate(() => { const g = document.createElement('canvas').getContext('webgl2'); "
               "const d = g?.getExtension('WEBGL_debug_renderer_info'); return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'sem WebGL'; })); await b.close();"],
              cwd=EDITOR, timeout=60)
    nome = (r.stdout.strip() if r else "") or "sem WebGL"
    soft = "SwiftShader" in nome or "sem WebGL" in nome
    curto = nome.split(",")[1].strip() if nome.count(",") >= 1 else nome
    return not soft, f"placa de vídeo ({curto})" if not soft else "sem placa de vídeo (3D por software, mais lento)", "opcional: o render funciona sem a placa"


def perfil_desempenho():
    sys.path.insert(0, str(EDITOR / "etapas"))
    import desempenho
    return True, f"desempenho ({desempenho.resumo()})", ""


OBRIGATORIOS = [python, pacotes_python, ffmpeg, node, pacotes_node, chromium]
OPCIONAIS = [deepfilter, hdr, efeitos, modelo, espaco, nuvem]

INSTALAR = [
    (pacotes_python, [sys.executable, "-m", "pip", "install", "-r", str(REQUISITOS)], None),
    (pacotes_node, ["npm", "install", "--no-audit", "--no-fund"], EDITOR),
    (chromium, ["npm", "run", "chromium"], EDITOR),
    (efeitos, ["node", str(EDITOR / "motion" / "sfx.mjs"), "--exportar"], RAIZ),
]


def main():
    parser = argparse.ArgumentParser(description="Confere (e instala) o que o editor de vídeo precisa.")
    parser.add_argument("--instalar", action="store_true", help="Instala o que falta e dá para instalar sozinho")
    parser.add_argument("--completo", action="store_true", help="Mostra cada item e testa a placa de vídeo")
    parser.add_argument("--se-preciso", action="store_true", help="Não verifica se este computador já foi verificado há menos de 30 dias")
    args = parser.parse_args()
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")

    if args.se_preciso and not (args.instalar or args.completo):
        quando = ja_verificado()
        if quando:
            print(f"Ambiente ok (verificado neste computador em {quando:%d/%m/%Y})")
            return
        print("Computador ou instalação diferente da última verificação (ou nenhuma ainda): verificando...")

    if args.instalar:
        for checar, cmd, pasta in INSTALAR:
            if not checar()[0]:
                print(f"Instalando: {' '.join(Path(c).name if i == 0 else c for i, c in enumerate(cmd))}")
                npm = shutil.which(cmd[0]) or cmd[0]          # npm é um .cmd no Windows
                try:
                    codigo = subprocess.run([npm, *cmd[1:]], cwd=pasta).returncode
                except OSError as erro:                       # sem o Node.js, por exemplo
                    codigo = erro
                if codigo:
                    print(f"  [aviso] este passo falhou ({codigo}); a lista abaixo diz o que falta")

    checagens = OBRIGATORIOS + OPCIONAIS + ([perfil_desempenho, placa] if args.completo else [])
    resultados = [(c in OBRIGATORIOS, *c()) for c in checagens]
    problemas = [(obr, resumo, como) for obr, ok, resumo, como in resultados if not ok]
    falta_obrigatorio = any(obr for obr, *_ in problemas)

    REGISTRO.write_text(json.dumps({
        "verificado_em": datetime.now().isoformat(timespec="seconds"),
        "ok": not falta_obrigatorio,
        "sal": (sal := secrets.token_hex(16)),
        "maquina": hash_da_maquina(sal),
        "itens": {resumo: ok for _, ok, resumo, _ in resultados},
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    if args.completo:
        for obr, ok, resumo, como in resultados:
            print(f"  {'ok ' if ok else ('FALTA' if obr else 'aviso')}  {resumo}" + ("" if ok else f"  ->  {como}"))
    elif not problemas:
        print("Ambiente ok: " + ", ".join(resumo for _, ok, resumo, _ in resultados if ok))
    else:
        print("Ambiente ok, com avisos:" if not falta_obrigatorio else "Falta instalar:")
        for obr, resumo, como in problemas:
            print(f"  {'FALTA' if obr else 'aviso'}  {resumo}  ->  {como}")
        if falta_obrigatorio:
            print("Rode: python editor/verificar.py --instalar (e instale à mão o que for programa do sistema)")
    sys.exit(1 if falta_obrigatorio else 0)


if __name__ == "__main__":
    main()
