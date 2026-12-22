"""Grava as legendas no vídeo (burn-in), sincronizadas palavra a palavra com a fala, em vários estilos.

Uso:
    python 09-adicionar-legendas.py meu-video
    python 09-adicionar-legendas.py meu-video --estilo karaoke --limite 8
    python 09-adicionar-legendas.py meu-video --estilo palavra --animacao pop --cor-destaque "#00FF66"
    python 09-adicionar-legendas.py meu-video --estilo palavras-chave --palavras-chave "inteligência artificial, teste"
    python 09-adicionar-legendas.py video.mp4 -t pasta_transcricoes -o minha_pasta
    python 09-adicionar-legendas.py --listar-estilos

O vídeo pode ser informado pelo nome (usa videos/<nome>/etapas/06-audio-tratado/<nome>.mp4, ou o de
etapas/07-ritmo se o 07-ajustar-ritmo.py foi aplicado; --sem-ritmo usa sempre o do 06), pela pasta
videos/<nome> ou pelo caminho (veja pastas.py).

Estilos (--estilo; veja todos, com os padrões de cada um, em --listar-estilos):
    destaque        bloco de texto com a palavra falada colorida (padrão)
    palavra         uma palavra por vez (ou --palavras-por-vez), grande e no centro
    karaoke         a cor vai preenchendo cada palavra durante a fala dela
    revelacao       as palavras surgem à medida que são faladas
    tarja           caixa de fundo atrás das linhas, palavra falada colorida
    caixa           caixa colorida só atrás da palavra falada
    palavras-chave  texto fixo, só as palavras-chave em destaque (--palavras-chave)
    classica        legenda de TV/cinema: menor, embaixo, sem destaque
    faixa           não grava na imagem: o SRT entra como faixa de legenda que o player liga e desliga

Cada estilo tem seus próprios padrões de fonte, tamanho, posição, cores, linhas e animação; qualquer
opção informada na linha de comando substitui o padrão do estilo.

Animações de entrada de cada bloco (--animacao): nenhuma, fade, pop, deslizar.

A transcrição é lida de videos/<nome>/etapas/04-sem-erros/<nome>.json (saída do
04-remover-erros.py); use --transcricoes para apontar outra pasta. Se a pasta do vídeo (ou a
etapas/05-suavizados) tiver um relatorio-transicoes.json (saída do 05-suavizar-cortes.py), os tempos das palavras são
remapeados para o vídeo suavizado, como no 08-gerar-legenda.py. Use --relatorio para apontar
outro relatório ou --sem-suavizacao para manter os tempos da transcrição.

As palavras são agrupadas em blocos com as mesmas regras do 08-gerar-legenda.py (frases,
pausas, limite de caracteres e de duração). Cada bloco fica na tela do início da primeira
palavra até o fim da última (mais a folga); dentro dele, a palavra falada fica em destaque do
seu início até o início da palavra seguinte.

Posição (--altura): o centro da legenda, em fração da altura do vídeo (0 = topo, 1 = rodapé).
Com --altura auto, a legenda vai logo abaixo do rosto (ou acima, se o rosto estiver muito
embaixo), usando as caixas de rosto do relatorio-transicoes.json ou, sem ele, detectando o
rosto com opencv-python em alguns quadros.

Tamanho da fonte, limite de caracteres por linha e posição são calculados a partir da
resolução do vídeo, então servem tanto para vídeo vertical quanto horizontal. Uma linha que
ainda assim não caiba na largura (uma palavra muito longa, por exemplo) é reduzida.

É gerado videos/<nome>/FINAL-legenda.mp4. Com --limite, que renderiza só os primeiros segundos para
testar o visual, é gerado videos/<nome>/previas/previa-<estilo>.mp4. Com -o, os arquivos vão
para a pasta informada como <nome>.mp4 ou <nome>-previa-<estilo>.mp4. Com --manter-ass, também
o .ass usado, ao lado do vídeo. Os tempos estão em segundos.

Requer o FFmpeg (compilado com libass, o que é o padrão) instalado e disponível no PATH.
"""

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import desempenho
import pastas

sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402  (projeto/identidade.py: cores e fonte de Contexto/design.md)

NOME_RELATORIO = pastas.NOME_RELATORIO_TRANSICOES
PASTA_PREVIAS = "previas"
LARGURA_UTIL = 0.84            # fração da largura que o texto pode ocupar
LARGURA_CARACTERE = 0.40       # largura média de um caractere, em fração do tamanho da fonte (medido no Arial Black)
LARGURA_MAIUSCULA = 0.52       # o mesmo, para texto todo em maiúsculas
FOLGA_TARJA = 0.15             # margem da tarja em volta do texto, em fração do tamanho da fonte
ALTURA_LINHA = 1.2             # altura de uma linha, em fração do tamanho da fonte
CRF_PADRAO = 18
ANIMACOES = ("nenhuma", "fade", "pop", "deslizar")
DURACAO_ANIMACAO = 0.15        # segundos da animação de entrada
DESLIZAMENTO = 0.03            # quanto (fração da altura) o bloco sobe ao "deslizar"
FADE_PALAVRA = 0.08            # segundos para cada palavra surgir no estilo "revelacao"
CAIXA_PALAVRA = 0.22           # espessura da caixa do estilo "caixa", em fração do tamanho da fonte
ESCALA_POP = (0.80, 1.08)      # escala inicial e de pico da animação "pop"
DISTANCIA_ROSTO = 0.04         # espaço entre o rosto e a legenda na posição automática, em fração da altura
TAMANHO_MINIMO_PALAVRA_CHAVE = 7   # letras de uma palavra para entrar no --palavras-chave auto
PALAVRAS_COMUNS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "da", "do", "das", "dos", "em", "na", "no",
    "nas", "nos", "por", "pra", "para", "com", "sem", "que", "e", "ou", "mas", "se", "eu", "ele", "ela",
    "eles", "elas", "gente", "isso", "esse", "essa", "este", "esta", "aqui", "ali", "muito", "mais",
    "também", "porque", "quando", "então", "realmente", "conseguir", "consegue", "alguma", "alguém",
}

# Padrões gerais; cada estilo substitui o que precisar e a linha de comando substitui tudo.
PADROES = {
    "fonte": "Arial Black",
    "tamanho": 0.085,          # tamanho da fonte (ASS), em fração do lado menor do vídeo
    "altura": "0.64",
    "linhas": 2,
    "maiusculas": False,
    "animacao": "fade",
    "cor_texto": "#FFFFFF",
    "cor_destaque": "#FFE600",
    "cor_contorno": "#000000",
    "cor_tarja": "#000000",
    "opacidade_tarja": 0.65,
    "contorno": 0.09,          # espessura do contorno, em fração do tamanho da fonte
    "sombra": 0.04,
}

ESTILOS = {
    "destaque": {
        "descricao": "Bloco de texto com a palavra falada colorida.",
        "padroes": {},
    },
    "palavra": {
        "descricao": "Uma palavra por vez (ou --palavras-por-vez), grande e no centro, estilo Hormozi.",
        "padroes": {"tamanho": 0.13, "altura": "0.62", "linhas": 1, "maiusculas": True, "animacao": "pop",
                    "contorno": 0.10},
    },
    "karaoke": {
        "descricao": "A cor vai preenchendo cada palavra, da esquerda para a direita, enquanto ela é falada.",
        "padroes": {},
    },
    "revelacao": {
        "descricao": "As palavras do bloco surgem à medida que são faladas; a palavra falada fica colorida.",
        "padroes": {"animacao": "nenhuma"},
    },
    "tarja": {
        "descricao": "Caixa de fundo (--cor-tarja, --opacidade-tarja) atrás das linhas; palavra falada colorida.",
        "padroes": {"fonte": "Arial", "tamanho": 0.075, "sombra": 0.0},
    },
    "caixa": {
        "descricao": "Caixa colorida (--cor-tarja) só atrás da palavra falada, que fica com --cor-destaque.",
        "padroes": {"cor_tarja": "#7C3AED", "cor_destaque": "#FFFFFF", "opacidade_tarja": 1.0, "animacao": "pop"},
    },
    "palavras-chave": {
        "descricao": "Texto fixo; só as palavras-chave (--palavras-chave) ficam coloridas e em maiúsculas.",
        "padroes": {},
    },
    "classica": {
        "descricao": "Legenda de TV/cinema: menor, embaixo, sem destaque.",
        "padroes": {"fonte": "Arial", "tamanho": 0.06, "altura": "0.66", "animacao": "nenhuma",
                    "contorno": 0.07, "sombra": 0.05},
    },
    "faixa": {
        "descricao": "Não grava na imagem: o SRT vira uma faixa de legenda que o player liga e desliga "
                     "(rápido, sem recodificar; Instagram e TikTok ignoram).",
        "padroes": {},
    },
}


def _carregar_modulo_legenda():
    """Importa o 08-gerar-legenda.py (o nome tem hífen e começa com número, então não dá para usar import)."""
    caminho = Path(__file__).resolve().parent / "08-gerar-legenda.py"
    spec = importlib.util.spec_from_file_location("gerar_legenda", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


legenda = _carregar_modulo_legenda()


def sondar(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
         "-of", "json", str(video)],
        capture_output=True, text=True, check=True,
    )
    s = json.loads(r.stdout)["streams"][0]
    return int(s["width"]), int(s["height"])


def tem_audio(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
         str(video)],
        capture_output=True, text=True,
    )
    return bool(r.stdout.strip())


def aplicar_padroes(args):
    """Preenche as opções não informadas com os padrões do estilo e, depois, os gerais."""
    da_marca, da_marca_por_estilo = identidade.padroes_legenda()
    padroes_estilo = {**ESTILOS[args.estilo]["padroes"], **da_marca_por_estilo.get(args.estilo, {})}
    for chave, valor in {**PADROES, **da_marca}.items():
        if getattr(args, chave) is None:
            setattr(args, chave, padroes_estilo.get(chave, valor))


# ----------------------------------------------------------------------------------------
# Posição
# ----------------------------------------------------------------------------------------

def rostos_do_relatorio(relatorio):
    if not relatorio:
        return []
    entradas = json.loads(Path(relatorio).read_text(encoding="utf-8"))
    return [e["deteccao_facial"]["caixa_rosto"] for e in entradas
            if e.get("deteccao_facial", {}).get("sucesso") and e["deteccao_facial"].get("caixa_rosto")]


def rostos_detectados(video, amostras=6):
    """Procura o rosto em alguns quadros com o detector Haar do opencv-python, se instalado."""
    try:
        import cv2
    except ImportError:
        return []
    detector = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    captura = cv2.VideoCapture(str(video))
    total = int(captura.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    caixas = []
    for n in range(amostras):
        captura.set(cv2.CAP_PROP_POS_FRAMES, int(total * (n + 0.5) / amostras))
        ok, quadro = captura.read()
        if not ok:
            continue
        escala = 480 / max(quadro.shape[:2])
        cinza = cv2.cvtColor(cv2.resize(quadro, None, fx=escala, fy=escala), cv2.COLOR_BGR2GRAY)
        alt, larg = cinza.shape
        rostos = detector.detectMultiScale(cinza, 1.1, 5, minSize=(larg // 12, larg // 12))
        if len(rostos):
            x, y, w, h = max(rostos, key=lambda r: r[2] * r[3])
            caixas.append({"x0": x / larg, "y0": y / alt, "x1": (x + w) / larg, "y1": (y + h) / alt})
    captura.release()
    return caixas


def altura_automatica(video, relatorio, altura, args):
    """Centro vertical da legenda logo abaixo do rosto (ou acima, se não couber embaixo)."""
    rostos = rostos_do_relatorio(relatorio) or rostos_detectados(video)
    if not rostos:
        print("  [aviso] Rosto não encontrado para --altura auto; usando 0.70")
        return 0.70
    meia_legenda = args.linhas * args.tamanho * ALTURA_LINHA * args.lado_menor / altura / 2
    baixo = max(r["y1"] for r in rostos) + DISTANCIA_ROSTO + meia_legenda
    if baixo + meia_legenda <= 0.92:
        return baixo
    return max(0.08, min(r["y0"] for r in rostos) - DISTANCIA_ROSTO - meia_legenda)


# ----------------------------------------------------------------------------------------
# Palavras-chave
# ----------------------------------------------------------------------------------------

def normalizar(texto):
    return re.sub(r"[^\w]", "", texto.lower())


def marcar_palavras_chave(palavras, chaves):
    """Conjunto de índices das palavras que fazem parte de alguma palavra-chave (aceita expressões)."""
    if chaves == "auto":
        return {i for i, p in enumerate(palavras)
                if len(normalizar(p["palavra"])) >= TAMANHO_MINIMO_PALAVRA_CHAVE
                and normalizar(p["palavra"]) not in PALAVRAS_COMUNS}
    expressoes = [[normalizar(t) for t in c.split()] for c in chaves.split(",") if c.strip()]
    normais = [normalizar(p["palavra"]) for p in palavras]
    marcadas = set()
    for expressao in expressoes:
        n = len(expressao)
        for i in range(len(normais) - n + 1):
            if normais[i:i + n] == expressao:
                marcadas.update(range(i, i + n))
    return marcadas


def ler_palavras_chave(args):
    if args.palavras_chave and Path(args.palavras_chave).is_file():
        caminho = Path(args.palavras_chave)
        texto = caminho.read_text(encoding="utf-8")
        if caminho.suffix.lower() == ".json":
            return ",".join(json.loads(texto))
        return ",".join(linha for linha in texto.splitlines() if linha.strip())
    return args.palavras_chave or "auto"


# ----------------------------------------------------------------------------------------
# ASS
# ----------------------------------------------------------------------------------------

def cor_ass(hexa, opacidade=1.0):
    """#RRGGBB -> &HAABBGGRR (o ASS guarda as cores ao contrário, e AA é a transparência)."""
    h = hexa.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"cor inválida: {hexa} (use #RRGGBB)")
    alfa = round((1 - max(0.0, min(1.0, opacidade))) * 255)
    return f"&H{alfa:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def cor_tag(hexa):
    return cor_ass(hexa)[:2] + cor_ass(hexa)[4:] + "&"


def tempo_ass(segundos):
    cs = max(0, round(segundos * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def escapar(texto):
    return texto.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def cabecalho(largura, altura, args):
    # Na tarja, BorderStyle 4 (do libass) desenha uma única caixa por bloco com a BackColour; o
    # BorderStyle 3 desenharia uma caixa por trecho de cor, com emendas visíveis se transparente.
    # A espessura do contorno vira a margem da caixa; ele recebe a cor da tarja para se fundir a ela.
    tamanho = round(args.tamanho * args.lado_menor)
    tarja = args.estilo == "tarja"
    fundo = cor_ass(args.cor_tarja, args.opacidade_tarja) if tarja else "&H80000000"
    contorno = fundo if tarja else cor_ass(args.cor_contorno)
    estilo = ",".join(str(v) for v in [
        "Legenda", args.fonte, tamanho,
        cor_ass(args.cor_texto), cor_ass(args.cor_destaque), contorno, fundo,
        -1, 0, 0, 0, 100, 100, 0, 0, 4 if tarja else 1,
        round(tamanho * (FOLGA_TARJA if tarja else args.contorno)), 0 if tarja else round(tamanho * args.sombra),
        5, 0, 0, 0, 1,
    ])
    return (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {largura}\nPlayResY: {altura}\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: {estilo}\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def prefixo_animacao(largura, altura, duracao_ms, escala, args):
    """Tags do início do bloco: posição, animação de entrada e redução para caber na largura."""
    x, y = round(largura / 2), round(args.altura_final * altura)
    anim = min(round(DURACAO_ANIMACAO * 1000), max(1, duracao_ms // 2))
    tags = ""
    if args.animacao == "deslizar":
        tags += f"\\move({x},{y + round(DESLIZAMENTO * altura)},{x},{y},0,{anim})\\fad({anim},0)"
    else:
        tags += f"\\pos({x},{y})"
    if args.animacao == "fade":
        tags += f"\\fad({anim},{min(80, anim)})"
    if args.animacao == "pop":
        inicio, pico = (round(escala * f) for f in ESCALA_POP)
        meio = anim * 3 // 5
        tags += (f"\\fscx{inicio}\\fscy{inicio}\\t(0,{meio},\\fscx{pico}\\fscy{pico})"
                 f"\\t({meio},{anim},\\fscx{escala}\\fscy{escala})")
    elif escala < 100:
        tags += f"\\fscx{escala}\\fscy{escala}"
    return "\\an5" + tags


def tags_da_palavra(i, bloco, rel, args, chaves):
    """Tags antes da palavra i do bloco. rel(t) dá o tempo em ms relativo ao início do evento.

    Cada palavra começa repondo o próprio estado (cor, transparência...): um \\t de uma
    palavra anterior que ainda não disparou levaria o valor atual dela para as seguintes.
    """
    texto, destaque = cor_tag(args.cor_texto), cor_tag(args.cor_destaque)
    estilo = args.estilo
    if estilo == "classica":
        return ""
    if estilo == "palavras-chave":
        return f"\\c{destaque}" if i in chaves else f"\\c{texto}"
    if estilo == "karaoke":
        fim = bloco[i + 1]["inicio"] if i + 1 < len(bloco) else bloco[i]["fim"]
        inicio = bloco[0]["inicio"] if i == 0 else bloco[i]["inicio"]
        return f"\\kf{max(1, round((fim - inicio) * 100))}"
    if estilo == "palavra" and len(bloco) == 1:
        return ""

    a = 0 if i == 0 else rel(bloco[i]["inicio"])
    b = rel(bloco[i + 1]["inicio"]) if i + 1 < len(bloco) else None
    if estilo == "caixa":
        normal = f"\\c{texto}\\3c{cor_tag(args.cor_contorno)}\\bord{args.bord}\\shad{args.shad}"
        ativo = f"\\c{destaque}\\3c{cor_tag(args.cor_tarja)}\\bord{args.bord_caixa}\\shad0"
    else:
        normal, ativo = f"\\c{texto}", f"\\c{destaque}"
    tags = ativo if a == 0 else f"{normal}\\t({a},{a + 1},{ativo})"
    if b is not None:
        tags += f"\\t({b},{b + 1},{normal})"
    if estilo == "revelacao" and a > 0:
        tags += f"\\alpha&HFF&\\t({a},{a + round(FADE_PALAVRA * 1000)},\\alpha&H00&)"
    elif estilo == "revelacao":
        tags += "\\alpha&H00&"
    return tags


def evento(bloco, leg, indices, largura, altura, args, chaves):
    inicio_cs = round(leg["inicio"] * 100)
    fim_cs = round(leg["fim"] * 100)

    def rel(t):
        return max(0, round(t * 1000) - inicio_cs * 10)

    linhas_texto = leg["texto"].split("\n")
    fim_de_linha, contador = set(), 0
    for linha in linhas_texto[:-1]:
        contador += len(linha.split(" "))
        fim_de_linha.add(contador - 1)

    maior_linha = max(len(linha) for linha in linhas_texto)
    escala = min(100, int(100 * args.max_caracteres / maior_linha)) if maior_linha else 100
    partes = [prefixo_animacao(largura, altura, (fim_cs - inicio_cs) * 10, escala, args)]
    if args.estilo == "karaoke":
        partes[0] += f"\\1c{cor_tag(args.cor_destaque)}\\2c{cor_tag(args.cor_texto)}"
    texto = "{" + partes[0] + "}"
    chaves_do_bloco = {i for i, k in enumerate(indices) if k in chaves}
    for i, p in enumerate(bloco):
        palavra = p["palavra"]
        if args.maiusculas or i in chaves_do_bloco:
            palavra = palavra.upper()
        tags = tags_da_palavra(i, bloco, rel, args, chaves_do_bloco)
        texto += ("{" + tags + "}" if tags else "") + escapar(palavra)
        texto += "\\N" if i in fim_de_linha else " " if i < len(bloco) - 1 else ""
    return f"Dialogue: 0,{tempo_ass(inicio_cs / 100)},{tempo_ass(fim_cs / 100)},Legenda,,0,0,0,,{texto}"


def caracteres_por_linha(largura, args):
    if args.max_caracteres:
        return args.max_caracteres
    tamanho = args.tamanho * args.lado_menor
    caractere = LARGURA_MAIUSCULA if args.maiusculas else LARGURA_CARACTERE
    return max(8, int(largura * LARGURA_UTIL / (tamanho * caractere)))


def agrupar_por_palavras(palavras, n, max_caracteres, pausa_quebra):
    """Blocos de até n palavras que caibam em max_caracteres, sem atravessar fim de frase nem pausa."""
    blocos = []
    for frase in legenda.separar_frases(palavras, pausa_quebra):
        atual = []
        for p in frase:
            if atual and (len(atual) == n or len(legenda.juntar(atual + [p])) > max_caracteres):
                blocos.append(atual)
                atual = []
            atual.append(p)
        blocos.append(atual)
    return blocos


# ----------------------------------------------------------------------------------------
# Execução
# ----------------------------------------------------------------------------------------

def escolher_relatorio(video, args):
    if args.sem_suavizacao:
        return None
    if args.relatorio:
        return Path(args.relatorio)
    nome = pastas.nome_do_video(video)
    if (video.parent / NOME_RELATORIO).is_file():
        return video.parent / NOME_RELATORIO
    suavizados = pastas.pasta(nome, pastas.SUAVIZADOS)
    if (suavizados / f"{nome}.mp4").is_file() and (suavizados / NOME_RELATORIO).is_file():
        return suavizados / NOME_RELATORIO
    return None


def codec_audio(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name",
         "-of", "csv=p=0", str(video)],
        capture_output=True, text=True,
    )
    return r.stdout.strip().lower()


def renderizar(video, ass, destino, args):
    # O filtro "ass" recebe um caminho dentro da string do filtro, onde ":" e "\" do Windows
    # precisariam de escape; rodar o FFmpeg na pasta do .ass evita isso.
    filtro = f"ass={ass.name}"
    if identidade.copiar_fontes(ass.parent / "_fontes"):     # fonte da marca, sem precisar instalar
        filtro += ":fontsdir=_fontes"
    filtro += f",{desempenho.FILTRO_COR_BT709}"
    perfil = "previa" if args.limite else "final"
    comando = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(video.resolve()),
               "-vf", filtro, *desempenho.flags_video(perfil, crf=args.crf, preset=args.preset)]
    if tem_audio(video):
        # Intermediários vêm em ALAC/PCM sem perda: codifica para AAC 192k pela primeira e única vez no final.
        comando += ["-c:a", "copy"] if codec_audio(video) == "aac" else desempenho.flags_audio(perfil)
    if args.limite:
        comando += ["-t", str(args.limite)]
    comando += ["-movflags", "+faststart", str(destino.resolve())]
    return subprocess.run(comando, cwd=ass.parent).returncode == 0


def embutir_faixa(video, srt, destino, args):
    """Coloca o SRT como faixa de legenda (mov_text) no MP4, sem recodificar o vídeo."""
    comando = ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(srt),
               "-map", "0", "-map", "1", "-c", "copy", "-c:s", "mov_text",
               "-metadata:s:s:0", "language=por", "-disposition:s:0", "default"]
    if args.limite:
        comando += ["-t", str(args.limite)]
    comando += ["-movflags", "+faststart", str(destino)]
    return subprocess.run(comando).returncode == 0


def caminho_de_saida(nome, args):
    if args.saida:
        sufixo = f"-previa-{args.estilo}" if args.limite else ""
        return Path(args.saida) / f"{nome}{sufixo}.mp4"
    if args.limite:
        return pastas.pasta(nome, PASTA_PREVIAS) / f"previa-{args.estilo}.mp4"
    return pastas.pasta_do_video(nome) / pastas.FINAL_LEGENDA


def processar(video, args):
    largura, altura = sondar(video)
    args.lado_menor = min(largura, altura)
    print(f"  {largura}x{altura}, estilo {args.estilo}, animação {args.animacao}")

    nome = pastas.nome_do_video(video)
    transcricao = Path(args.transcricoes or pastas.pasta(nome, pastas.SEM_ERROS)) / f"{nome}.json"
    if not transcricao.is_file():
        raise FileNotFoundError(f"transcrição não encontrada: {transcricao}")
    palavras = legenda.carregar_palavras(transcricao)
    if not palavras:
        raise ValueError("a transcrição não tem palavras com tempo")
    print(f"  {len(palavras)} palavras em {transcricao}")

    relatorio = escolher_relatorio(video, args)
    if relatorio:
        emendas = legenda.ler_emendas(relatorio)
        palavras = legenda.remapear(palavras, emendas)
        print(f"  Tempos remapeados para o vídeo suavizado ({len(emendas)} emenda(s), {relatorio})")
    if not args.sem_ritmo and video.parent == pastas.pasta(nome, pastas.RITMO):
        relatorio_ritmo = video.parent / pastas.NOME_RELATORIO_RITMO
        if relatorio_ritmo.is_file():
            palavras = legenda.remapear_ritmo(palavras, relatorio_ritmo)
            print(f"  Tempos remapeados para o ritmo ajustado ({relatorio_ritmo})")
    for i, p in enumerate(palavras):
        p["indice"] = i

    destino = caminho_de_saida(nome, args)
    destino.parent.mkdir(parents=True, exist_ok=True)

    if args.estilo == "faixa":
        args.max_caracteres = args.max_caracteres or legenda.MAX_CARACTERES_PADRAO
        blocos = legenda.agrupar(palavras, args.max_caracteres * args.linhas, args.max_duracao, args.pausa_quebra)
        legendas = legenda.montar_legendas(blocos, args)
        print(f"  {len(legendas)} blocos de legenda")
        with tempfile.TemporaryDirectory() as pasta_tmp:
            srt = Path(pasta_tmp) / "legenda.srt"
            srt.write_text(legenda.gerar_srt(legendas), encoding="utf-8")
            if not embutir_faixa(video, srt, destino, args):
                raise RuntimeError("o FFmpeg falhou ao embutir a faixa de legenda")
        print(f"  -> {destino}")
        return

    args.max_caracteres = caracteres_por_linha(largura, args)
    if args.altura == "auto":
        args.altura_final = altura_automatica(video, relatorio, altura, args)
        print(f"  Posição automática: centro da legenda a {args.altura_final:.2f} da altura")
    else:
        args.altura_final = float(args.altura)
    if args.formato:
        z = identidade.zonas_do_formato(args.formato)
        meia = args.linhas * args.tamanho * ALTURA_LINHA * args.lado_menor / altura / 2
        limitada = min(max(args.altura_final, z["topo"] + meia), 1 - z["base"] - meia)
        if abs(limitada - args.altura_final) > 1e-3:
            print(f"  [formato {args.formato}] Legenda movida de {args.altura_final:.2f} para {limitada:.2f} da altura "
                  f"(a interface cobre {z['topo']:.0%} em cima e {z['base']:.0%} embaixo).")
        args.altura_final = limitada
        if not z["confirmado"]:
            print(f"  [formato {args.formato}] Faixa ainda não confirmada na fonte oficial: {z['nota']}")
    else:
        z = identidade.zonas_do_formato("reels-organico")
        if args.altura_final + 0.02 > 1 - z["base"]:
            print(f"  [aviso] Sem --formato: a legenda (centro a {args.altura_final:.2f} da altura) invade a faixa de baixo que a "
                  f"interface do Reels cobre (a partir de {1 - z['base']:.2f}). Em Reels, anúncio ou Stories, passe --formato.")
    tamanho = args.tamanho * args.lado_menor
    args.bord = round(tamanho * args.contorno)
    args.shad = round(tamanho * args.sombra)
    args.bord_caixa = round(tamanho * CAIXA_PALAVRA)

    if args.estilo == "palavra":
        blocos = agrupar_por_palavras(palavras, args.palavras_por_vez, args.max_caracteres, args.pausa_quebra)
    else:
        blocos = legenda.agrupar(palavras, args.max_caracteres * args.linhas, args.max_duracao, args.pausa_quebra)
    legendas = legenda.montar_legendas(blocos, args)
    chaves = marcar_palavras_chave(palavras, ler_palavras_chave(args)) if args.estilo == "palavras-chave" else set()
    if args.estilo == "palavras-chave":
        print(f"  Palavras-chave: {', '.join(sorted({palavras[i]['palavra'] for i in chaves})) or '(nenhuma)'}")
    print(f"  {len(legendas)} blocos de legenda ({args.max_caracteres} caracteres x {args.linhas} linha(s))")

    eventos = [evento(b, leg, [p["indice"] for p in b], largura, altura, args, chaves)
               for b, leg in zip(blocos, legendas)]
    conteudo = cabecalho(largura, altura, args) + "\n".join(eventos) + "\n"
    if args.manter_ass:
        destino.with_suffix(".ass").write_text(conteudo, encoding="utf-8-sig")

    with tempfile.TemporaryDirectory() as pasta_tmp:
        ass = Path(pasta_tmp) / "legenda.ass"
        ass.write_text(conteudo, encoding="utf-8-sig")
        print("  Renderizando...")
        if not renderizar(video, ass, destino, args):
            raise RuntimeError("o FFmpeg falhou ao gravar as legendas")
    print(f"  -> {destino}")


def listar_estilos():
    print("Estilos (--estilo):")
    for nome, estilo in ESTILOS.items():
        padroes = {**PADROES, **estilo["padroes"]}
        resumo = (f"fonte {padroes['fonte']}, tamanho {padroes['tamanho']}, altura {padroes['altura']}, "
                  f"{padroes['linhas']} linha(s), animação {padroes['animacao']}, "
                  f"destaque {padroes['cor_destaque']}" + (", maiúsculas" if padroes["maiusculas"] else ""))
        print(f"  {nome:<15} {estilo['descricao']}")
        if nome != "faixa":
            print(f"  {'':<15} padrões: {resumo}")
    print(f"\nAnimações de entrada (--animacao): {', '.join(ANIMACOES)}")
    print("Posição (--altura): número de 0 (topo) a 1 (rodapé) para o centro da legenda, ou auto (abaixo do rosto)")


def main():
    parser = argparse.ArgumentParser(
        description="Grava as legendas no vídeo, sincronizadas palavra a palavra, em vários estilos."
    )
    parser.add_argument(
        "video", nargs="?",
        help="Nome do vídeo, pasta videos/<nome> ou vídeo a legendar "
             "(com o nome: videos/<nome>/etapas/06-audio-tratado/<nome>.mp4)",
    )
    parser.add_argument("--listar-estilos", action="store_true", help="Lista os estilos e animações e sai")
    parser.add_argument("--estilo", choices=list(ESTILOS), help="Tipo de legenda (padrão: o do design.md, ou destaque)")
    parser.add_argument("--formato", choices=list(identidade.zonas_do_formato()),
                        help="Onde o vídeo será publicado: a legenda fica fora das faixas que a interface cobre "
                             "(sem esta opção, a posição não é conferida)")
    parser.add_argument("--animacao", choices=ANIMACOES, help="Animação de entrada de cada bloco (padrão: do estilo)")
    parser.add_argument(
        "-o", "--saida",
        help="Pasta de saída (padrão: videos/<nome>/FINAL-legenda.mp4, ou videos/<nome>/previas com --limite)",
    )
    parser.add_argument(
        "-t", "--transcricoes",
        help="Pasta com o JSON de transcrição do vídeo (padrão: videos/<nome>/etapas/04-sem-erros)",
    )
    parser.add_argument("--relatorio", help="relatorio-transicoes.json do 05 (padrão: o da pasta do vídeo, se houver)")
    parser.add_argument(
        "--sem-ritmo", action="store_true",
        help="Usa o vídeo do 06, ignorando o ajuste de velocidade do 07-ajustar-ritmo.py",
    )
    parser.add_argument(
        "--sem-suavizacao", action="store_true",
        help="Mantém os tempos da transcrição, sem remapear para o vídeo suavizado",
    )
    parser.add_argument("--fonte", help="Fonte instalada no sistema (padrão: do estilo)")
    parser.add_argument("--tamanho", type=float, help="Tamanho da fonte em fração do lado menor do vídeo (padrão: do estilo)")
    parser.add_argument(
        "--altura",
        help="Centro da legenda em fração da altura (0 = topo, 1 = rodapé) ou auto, abaixo do rosto (padrão: do estilo)",
    )
    parser.add_argument("--cor-texto", help="Cor do texto, #RRGGBB (padrão: do estilo)")
    parser.add_argument("--cor-destaque", help="Cor da palavra falada ou das palavras-chave (padrão: do estilo)")
    parser.add_argument("--cor-contorno", help="Cor do contorno (padrão: do estilo)")
    parser.add_argument("--cor-tarja", help="Cor da caixa dos estilos tarja e caixa (padrão: do estilo)")
    parser.add_argument("--opacidade-tarja", type=float, help="Opacidade da tarja, de 0 a 1 (padrão: do estilo)")
    parser.add_argument("--contorno", type=float, help="Espessura do contorno em fração do tamanho da fonte (padrão: do estilo)")
    parser.add_argument("--sombra", type=float, help="Distância da sombra em fração do tamanho da fonte (padrão: do estilo)")
    parser.add_argument(
        "--maiusculas", action=argparse.BooleanOptionalAction,
        help="Escreve a legenda toda em maiúsculas (--no-maiusculas desliga; padrão: do estilo)",
    )
    parser.add_argument(
        "--palavras-chave",
        help="Estilo palavras-chave: lista separada por vírgula (aceita expressões), arquivo .txt "
             "(uma por linha) ou .json (lista), ou auto (padrão: auto, palavras longas e pouco comuns)",
    )
    parser.add_argument("--palavras-por-vez", type=int, default=1, help="Estilo palavra: palavras por bloco (padrão: 1)")
    parser.add_argument(
        "--max-caracteres", type=int, default=0,
        help="Máximo de caracteres por linha (padrão: calculado pela largura do vídeo e o tamanho da fonte)",
    )
    parser.add_argument("--linhas", type=int, choices=(1, 2, 3), help="Linhas por bloco (padrão: do estilo)")
    parser.add_argument(
        "--max-duracao", type=float, default=legenda.MAX_DURACAO_PADRAO,
        help=f"Duração máxima de um bloco, em segundos (padrão: {legenda.MAX_DURACAO_PADRAO})",
    )
    parser.add_argument(
        "--pausa-quebra", type=float, default=legenda.PAUSA_QUEBRA_PADRAO,
        help=f"Pausa entre palavras, em segundos, que inicia um novo bloco (padrão: {legenda.PAUSA_QUEBRA_PADRAO})",
    )
    parser.add_argument(
        "--duracao-minima", type=float, default=legenda.DURACAO_MINIMA_PADRAO,
        help=f"Duração mínima de um bloco na tela, se houver espaço (padrão: {legenda.DURACAO_MINIMA_PADRAO})",
    )
    parser.add_argument(
        "--folga", type=float, default=legenda.FOLGA_PADRAO,
        help=f"Segundos que o bloco continua na tela depois da última palavra (padrão: {legenda.FOLGA_PADRAO})",
    )
    parser.add_argument("--crf", type=int, default=CRF_PADRAO, help=f"Qualidade do x264 (padrão: {CRF_PADRAO})")
    parser.add_argument("--preset", help="Força um preset do x264 na CPU (padrão: automático pelo computador)")
    parser.add_argument(
        "--limite", type=float,
        help="Renderiza só os primeiros N segundos, em videos/<nome>/previas/previa-<estilo>.mp4 (para testar o visual)",
    )
    parser.add_argument("--manter-ass", action="store_true", help="Salva também o .ass usado ao lado do vídeo")
    args = parser.parse_args()

    if args.listar_estilos:
        listar_estilos()
        return
    if not args.video:
        parser.error("informe o vídeo (ou use --listar-estilos)")
    if not args.estilo:
        args.estilo = identidade.estilo_preferido("simples")
    if args.estilo == "destaque" and not args.cor_destaque and identidade.destaque_apagado():
        print("  [contraste] A cor de destaque da marca some sobre o vídeo: usando o estilo 'caixa' "
              "(a cor vai atrás da palavra). Para insistir no 'destaque', passe --cor-destaque.")
        args.estilo = "caixa"
    aplicar_padroes(args)
    if args.altura != "auto":
        try:
            float(args.altura)
        except ValueError:
            parser.error(f"--altura deve ser um número de 0 a 1 ou auto, não {args.altura}")
    if args.palavras_por_vez < 1:
        parser.error("--palavras-por-vez deve ser pelo menos 1")

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    video = pastas.resolver(args.video, pastas.AUDIO_TRATADO)
    if not Path(args.video).is_file() and not args.sem_ritmo:
        ritmo = legenda.video_do_ritmo(pastas.nome_do_video(video))
        if ritmo:
            video = ritmo[0]
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")
    if args.relatorio and not Path(args.relatorio).is_file():
        sys.exit(f"Relatório não encontrado: {args.relatorio}")

    print(f"Adicionando legendas em: {video.name} ({pastas.nome_do_video(video)})")
    try:
        processar(video, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
