"""Identidade visual do consultório para o editor de vídeo.

Lê Contexto/design.md (cores e fontes) toda vez que é chamado. É usado pela legenda
(09-adicionar-legendas.py), pela animação (09-motion-graphics.py --preparar, que regrava
motor/estilos/consultorio.css) e pelo calibrar-editor-video.py.

Enquanto o design.md estiver com STATUS: PENDENTE_DE_SETUP, o editor usa os padrões neutros.

Fontes: arquivos .ttf/.otf em Contexto/marca/fontes/ têm prioridade. Sem eles, a animação usa o
pacote @fontsource (instalado pelo npm install) e a legenda usa a fonte instalada no computador.
"""

import functools
import json
import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path

PASTA_PROJETO = Path(__file__).resolve().parent.parent        # .../ferramentas/editor-video
# O editor roda dentro do Consultório OS (a marca fica em Contexto/) ou sozinho (a marca fica em marca/).
_CONSULTORIO = (list(PASTA_PROJETO.parents) + [PASTA_PROJETO] * 4)[3]
NO_CONSULTORIO = ((_CONSULTORIO / "Contexto").is_dir()
                  and PASTA_PROJETO == _CONSULTORIO / "Operacao" / "marketing" / "ferramentas" / "editor-video")
RAIZ = _CONSULTORIO if NO_CONSULTORIO else PASTA_PROJETO
PASTA_CONTEXTO = RAIZ / ("Contexto" if NO_CONSULTORIO else "marca")
DESIGN = PASTA_CONTEXTO / "design.md"
PASTA_FONTES = PASTA_CONTEXTO / ("marca/fontes" if NO_CONSULTORIO else "fontes")
CSS_MARCA = PASTA_PROJETO / "editor" / "motion" / "motor" / "estilos" / "consultorio.css"
ARQUIVO_LEGENDA_JS = PASTA_PROJETO / "editor" / "motion" / "motor" / "legenda.js"   # tem a tabela de faixas por formato

PACOTES_FONTE = {
    "plus jakarta sans": "@fontsource-variable/plus-jakarta-sans",
    "hanken grotesk": "@fontsource-variable/hanken-grotesk",
    "inter": "@fontsource-variable/inter",
    "montserrat": "@fontsource-variable/montserrat",
    "roboto": "@fontsource-variable/roboto",
    "space grotesk": "@fontsource-variable/space-grotesk",
    "archivo": "@fontsource-variable/archivo",
    "jetbrains mono": "@fontsource-variable/jetbrains-mono",
    "instrument serif": "@fontsource/instrument-serif",
}

CSS_NEUTRO = """/* Estilo do consultório. Enquanto Contexto/design.md não for preenchido, vale o estilo vibrante.
   Arquivo regravado por projeto/identidade.py: não editar à mão. */
@import url(vibrante.css);
"""


ANIMADAS = ("pilula", "palavra", "contorno", "karaoke", "chave", "discreta")
SIMPLES = ("destaque", "palavra", "karaoke", "revelacao", "tarja", "caixa", "palavras-chave", "classica", "faixa")


# ---------------------------------------------------------------------------------------
# Cores
# ---------------------------------------------------------------------------------------

def _rgb(cor):
    return tuple(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb):
    return "#" + "".join(f"{round(max(0, min(255, c))):02X}" for c in rgb)


def _luminancia(cor):
    def canal(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(c) for c in _rgb(cor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    claro, escuro = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (claro + 0.05) / (escuro + 0.05)


def legivel(cor, fundo, minimo=4.5):
    """A própria cor, se já dá leitura sobre o fundo; senão, clareada ou escurecida até dar."""
    alvo = (255, 255, 255) if contraste("#FFFFFF", fundo) > contraste("#000000", fundo) else (0, 0, 0)
    for passo in range(21):
        u = passo / 20
        nova = _hex(tuple(c + (t - c) * u for c, t in zip(_rgb(cor), alvo)))
        if contraste(nova, fundo) >= minimo:
            return nova
    return _hex(alvo)


def sobre(fundo):
    """Cor de texto (clara ou escura) para escrever em cima do fundo."""
    return "#FFFFFF" if contraste("#FFFFFF", fundo) >= contraste("#101010", fundo) else "#101010"


def _rgba(cor, alfa):
    return "rgba({},{},{},{})".format(*_rgb(cor), alfa)


# ---------------------------------------------------------------------------------------
# Leitura do design.md
# ---------------------------------------------------------------------------------------

def ler_tokens(caminho=DESIGN):
    """Cores e fontes da marca, ou None se o design ainda não foi definido."""
    caminho = Path(caminho)
    if not caminho.is_file():
        return None
    texto = caminho.read_text(encoding="utf-8")
    if "PENDENTE_DE_SETUP" in texto:
        return None
    cores = {}
    for linha in texto.splitlines():
        nome = re.search(r"--brand-([a-z-]+)", linha)
        cor = re.search(r"#[0-9A-Fa-f]{6}\b", linha)
        if nome and cor:
            cores.setdefault(nome.group(1).replace("-", "_"), cor.group(0).upper())
    faltam = [c for c in ("primary", "bg", "text") if c not in cores]
    if faltam:
        print(f"[aviso] {DESIGN} sem as cores {', '.join('--brand-' + c for c in faltam)}: "
              "usando o estilo neutro.", file=sys.stderr)
        return None
    cores.setdefault("secondary", cores["primary"])
    cores.setdefault("accent", cores["primary"])
    cores.setdefault("surface", cores["bg"])

    # Fontes: os nomes em negrito da seção de tipografia (os rótulos terminam em ":").
    secao = re.search(r"^##[^\n]*Tipogr[^\n]*\n(.*?)(?=^##\s|\Z)", texto, re.M | re.S | re.I)
    def negritos(linhas):
        achados = [n.strip() for l in linhas for n in re.findall(r"\*\*([^*\n]+)\*\*", l)]
        return [n for n in achados if not n.endswith(":") and not n.startswith("[")]

    linhas = secao.group(1).splitlines() if secao else []
    de_enfase = [l for l in linhas if re.search(r"[ÊE]nfase", l, re.I)]
    nomes = negritos(l for l in linhas if l not in de_enfase)
    escolhidas = [n for n in negritos(de_enfase) if not n.lower().startswith("tipografia")]
    enfase = escolhidas[-1] if escolhidas else "Instrument Serif"
    mono = next((n for n in nomes if "mono" in n.lower()), "JetBrains Mono")
    display = next((n for n in nomes if "mono" not in n.lower()), "Plus Jakarta Sans")
    if enfase.lower() == "mesma":
        enfase = display
    return {**cores, "font_display": display, "font_mono": mono, "font_enfase": enfase,
            "legenda_animada": _preferencia(texto, "legenda-animada", ANIMADAS, "pilula"),
            "legenda_simples": _preferencia(texto, "legenda-simples", SIMPLES, "destaque")}


def _preferencia(texto, chave, validos, padrao):
    m = re.search(rf"{chave}`?\**\s*:\s*\**`?([a-z-]+)", texto)
    if not m:
        return padrao
    if m.group(1) not in validos:
        print(f"[aviso] {chave}: o estilo '{m.group(1)}' não existe ({', '.join(validos)}). Usando {padrao}.",
              file=sys.stderr)
        return padrao
    return m.group(1)


def cor_viva(t):
    """Cor da palavra destacada sobre o vídeo. A de --brand-caption, se houver; senão, a primeira cor da marca
    clara o bastante para ler sobre o contorno escuro; se todas forem escuras, amarelo."""
    if "caption" in t:
        return t["caption"]
    for chave in ("accent", "secondary", "primary"):
        if contraste(t[chave], "#000000") >= 7:
            return t[chave]
    return "#FFE600"


def destaque_apagado():
    """True quando a cor de destaque da marca é escura demais para colorir a palavra sobre o vídeo."""
    t = ler_tokens()
    return bool(t) and "caption" not in t and contraste(t["accent"], "#000000") < 4.5


def estilo_preferido(tipo):
    """Estilo de legenda escolhido no design.md (tipo: 'animada' ou 'simples')."""
    t = ler_tokens()
    return t[f"legenda_{tipo}"] if t else ("pilula" if tipo == "animada" else "destaque")


# ---------------------------------------------------------------------------------------
# Fontes
# ---------------------------------------------------------------------------------------

def _chave(texto):
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", sem_acento.lower())


def arquivos_da_fonte(nome, pastas_busca=(PASTA_FONTES,)):
    chave = _chave(nome)
    return [a for p in pastas_busca if Path(p).is_dir() for a in sorted(Path(p).rglob("*"))
            if a.suffix.lower() in (".ttf", ".otf") and _chave(a.stem).startswith(chave)]


def _pastas_do_sistema():
    if os.name == "nt":
        return (Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts")
    return (Path("/Library/Fonts"), Path.home() / "Library" / "Fonts",
            Path("/usr/share/fonts"), Path.home() / ".fonts")


@functools.lru_cache(maxsize=None)
def arquivos_instalados(nome):
    """Arquivos de uma fonte instalada no computador, conferidos pelo nome de família gravado dentro deles."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return tuple(arquivos_da_fonte(nome, _pastas_do_sistema()))
    alvo, achados = _chave(nome), []
    for pasta in _pastas_do_sistema():
        for a in sorted(Path(pasta).rglob("*")) if Path(pasta).is_dir() else ():
            if a.suffix.lower() not in (".ttf", ".otf"):
                continue
            try:
                with TTFont(a, lazy=True) as fonte:
                    tabela = fonte["name"]
                    familias = {tabela.getDebugName(1), tabela.getDebugName(4), tabela.getDebugName(16)}
            except Exception:                        # arquivo de fonte ilegível: ignora
                continue
            if alvo in {_chave(n) for n in familias if n}:
                achados.append(a)
    return tuple(achados)


# ---------------------------------------------------------------------------------------
# Acentos: a fonte aguenta o português?
# ---------------------------------------------------------------------------------------

LETRAS_ACENTUADAS = "ÁÀÂÃÉÊÍÓÔÕÚÇáàâãéêíóôõúç"
SUGESTOES = "Plus Jakarta Sans, Hanken Grotesk, Inter ou Montserrat"


def conferir_acentos(arquivo):
    """(letras que faltam, letras com acento desenhado fora do padrão) de um arquivo de fonte."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont
    with TTFont(arquivo, fontNumber=0) as fonte:
        mapa, glifos, upm = fonte.getBestCmap() or {}, fonte.getGlyphSet(), fonte["head"].unitsPerEm

        def medida(letra):
            nome = mapa.get(ord(letra))
            if not nome or nome == ".notdef":
                return None
            caneta = BoundsPen(glifos)
            glifos[nome].draw(caneta)
            return (glifos[nome].width, caneta.bounds[1], caneta.bounds[3]) if caneta.bounds else None

        faltam, estranhas = [], []
        for letra in LETRAS_ACENTUADAS:
            base = unicodedata.normalize("NFD", letra)[0]
            com, sem = medida(letra), medida(base)
            if sem is None:                          # a fonte nem tem essa letra (ex.: só maiúsculas)
                continue
            if com is None:
                faltam.append(letra)
                continue
            folga = 0.3 if base in "Ii" else 0.08    # o í costuma ser um pouco mais largo, e isso é normal
            largura_difere = abs(com[0] - sem[0]) > max(folga * sem[0], 0.02 * upm)
            if letra in "Çç":
                encolhida = com[2] < 0.93 * sem[2]
                sem_sinal = com[1] > sem[1] - 0.05 * upm
            else:
                # o acento tem que ficar ACIMA da letra; se a altura quase não muda, a letra foi encolhida
                encolhida = letra not in "í" and com[2] < 1.08 * sem[2]
                sem_sinal = False
            if largura_difere or encolhida or sem_sinal:
                estranhas.append(letra)
    return faltam, estranhas


def relatorio_de_acentos(nome, arquivos):
    """Texto do aviso para o usuário, ou None se os arquivos passaram na conferência."""
    faltam, estranhas = set(), set()
    for a in arquivos:
        try:
            f, e = conferir_acentos(a)
        except ImportError:
            return f"Não deu para conferir os acentos da fonte {nome}. Instale: pip install fonttools"
        except Exception as erro:
            return f"Não deu para conferir os acentos de {Path(a).name}: {erro}"
        faltam.update(f)
        estranhas.update(e)
    if not faltam and not estranhas:
        return None
    ordem = lambda letras: " ".join(sorted(letras, key=LETRAS_ACENTUADAS.index))
    partes = [f"ATENÇÃO, a fonte {nome} não lida bem com o português."]
    if faltam:
        partes.append(f"Não tem: {ordem(faltam)}. Essas letras saem em outra fonte, com tamanho e desenho "
                      "diferentes das vizinhas.")
    if estranhas - faltam:
        partes.append(f"Acento fora do padrão em: {ordem(estranhas - faltam)}. A letra pode sair menor, mais "
                      "larga ou sem o sinal.")
    partes.append(f"Recomendado: trocar por uma fonte com português completo (por exemplo {SUGESTOES}) "
                  "ou pedir o arquivo completo a quem forneceu.")
    return " ".join(partes)


_JA_AVISADAS = set()


def avisar_acentos(nome):
    """Confere a fonte (pasta da marca ou instalada) e imprime o aviso uma vez por execução."""
    if nome in _JA_AVISADAS:
        return
    _JA_AVISADAS.add(nome)
    arquivos = arquivos_da_fonte(nome) or arquivos_instalados(nome)
    aviso = relatorio_de_acentos(nome, arquivos) if arquivos else None
    if aviso:
        print(f"[aviso de fonte] {aviso}", file=sys.stderr)


def fonte_da_legenda():
    """Fonte da marca, se a legenda consegue usá-la; senão None (fica a fonte padrão do estilo)."""
    tokens = ler_tokens()
    if not tokens:
        return None
    nome = tokens["font_display"]
    if arquivos_da_fonte(nome) or arquivos_instalados(nome):
        avisar_acentos(nome)
        return nome
    print(f"[aviso] A fonte da marca ({nome}) não está em {PASTA_FONTES} nem instalada no computador: "
          "a legenda sai na fonte padrão. Coloque o arquivo .ttf nessa pasta.", file=sys.stderr)
    return None


def copiar_fontes(destino):
    """Copia as fontes da marca para a pasta do .ass; devolve True se copiou alguma."""
    tokens = ler_tokens()
    arquivos = arquivos_da_fonte(tokens["font_display"]) if tokens else []
    if arquivos:
        Path(destino).mkdir(parents=True, exist_ok=True)
        if not any("bold" in a.stem.lower() and "italic" not in a.stem.lower() for a in arquivos):
            negrito = _negrito_da_variavel(arquivos, Path(destino))
            if negrito:
                return True
        for a in arquivos:
            shutil.copy(a, Path(destino) / a.name)
    return bool(arquivos)


def _negrito_da_variavel(arquivos, destino):
    """A legenda simples (libass) desenha uma fonte variável no peso fino. Gera dela uma versão em negrito.
    Devolve o arquivo criado, ou None (sem fonte variável ou sem o fonttools)."""
    variavel = next((a for a in arquivos if "italic" not in a.stem.lower()
                     and ("[" in a.stem or "variable" in a.stem.lower())), None)
    if not variavel:
        return None
    try:
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        fonte = TTFont(variavel)
        eixos = {e.axisTag: (e.defaultValue, e.maxValue) for e in fonte["fvar"].axes}
        if "wght" not in eixos:
            return None
        alvo = {tag: (min(800, maximo) if tag == "wght" else padrao) for tag, (padrao, maximo) in eixos.items()}
        fixa = instantiateVariableFont(fonte, alvo)
        fixa["OS/2"].usWeightClass = 700
        fixa["OS/2"].fsSelection = (fixa["OS/2"].fsSelection | 1 << 5) & ~(1 << 6)
        fixa["head"].macStyle |= 1
        saida = destino / "legenda-negrito.ttf"
        fixa.save(saida)
        return saida
    except ImportError:
        print("[aviso] Sem o fonttools a legenda simples sai fina com fonte variável. "
              "Instale: pip install fonttools", file=sys.stderr)
    except Exception as erro:                       # fonte fora do padrão: segue com o arquivo original
        print(f"[aviso] Não deu para gerar o negrito de {variavel.name}: {erro}", file=sys.stderr)
    return None


# ---------------------------------------------------------------------------------------
# Legenda
# ---------------------------------------------------------------------------------------

def padroes_legenda():
    """(padrões gerais, padrões por estilo) que substituem os neutros do 09-adicionar-legendas.py."""
    t = ler_tokens()
    if not t:
        return {}, {}
    contorno = "#000000"
    gerais = {"cor_texto": "#FFFFFF", "cor_contorno": contorno,
              "cor_destaque": cor_viva(t),
              "cor_tarja": legivel(t["text"], "#FFFFFF", 12)}
    por_estilo = {"caixa": {"cor_tarja": t["accent"], "cor_destaque": sobre(t["accent"])}}
    fonte = fonte_da_legenda()
    if fonte:
        gerais["fonte"] = fonte
        por_estilo["tarja"] = {"fonte": fonte}
        por_estilo["classica"] = {"fonte": fonte}
    return gerais, por_estilo


# ---------------------------------------------------------------------------------------
# Animação
# ---------------------------------------------------------------------------------------

def _fontes_css(nomes):
    """(linhas @import, blocos @font-face) para as fontes pedidas."""
    imports, faces = [], []
    for nome in nomes:
        arquivos = arquivos_da_fonte(nome)
        if arquivos:
            for a in arquivos:
                estilo = "italic" if "italic" in a.stem.lower() else "normal"
                peso = "100 900" if ("[" in a.stem or "variable" in a.stem.lower()) else (
                    "700" if "bold" in a.stem.lower() else "400")
                url = "/" + a.relative_to(RAIZ).as_posix()
                faces.append(f"@font-face {{ font-family: '{nome}'; font-style: {estilo}; font-weight: {peso}; "
                             f"src: url('{url}'); }}")
        elif nome.lower() in PACOTES_FONTE:
            pacote = PACOTES_FONTE[nome.lower()]
            folha = "400-italic" if pacote == "@fontsource/instrument-serif" else "index"
            imports.append(f"@import url(../../../node_modules/{pacote}/{folha}.css);")
        else:
            print(f"[aviso] Sem arquivo para a fonte {nome}: coloque o .ttf em {PASTA_FONTES}.",
                  file=sys.stderr)
    return imports, faces


def css_marca(t):
    imports, faces = _fontes_css(dict.fromkeys([t["font_display"], t["font_mono"], t["font_enfase"]]))
    caixa = legivel(t["text"], "#FFFFFF", 12)
    destaque = t["accent"]
    familia = lambda n, final: f"'{n}', '{n} Variable', {final}"
    return "\n".join([
        *imports,
        "/* Estilo do consultório, gerado a partir de Contexto/design.md por projeto/identidade.py.",
        "   Não editar à mão: mude o design.md. */",
        *faces,
        ":root {",
        f"  --papel: {t['bg']}; --pontos: {_rgba(t['text'], .09)}; --tinta: {t['text']}; --cartao: {_rgba(t['surface'], .97)};",
        f"  --destaque: {destaque}; --tinta-destaque: {sobre(destaque)};",
        f"  --acento: {legivel(t['secondary'], t['bg'], 3)}; --alerta: #D64541;",
        f"  --leg-fundo: {_rgba(caixa, .93)}; --leg-texto: #FFFFFF; --disp-largura: 100%;",
        f"  --fichas: {t['primary']}, {t['secondary']}, {destaque}, {t['text']}, #D64541, #00875A, #E0A100, #7A5AC8;",
        f"  --fonte-display: {familia(t['font_display'], 'sans-serif')};",
        f"  --fonte-mono: {familia(t['font_mono'], 'monospace')};",
        f"  --fonte-enfase: {familia(t['font_enfase'], 'serif')};",
        f"  --leg-cor: {cor_viva(t)}; --leg-estilo: {t['legenda_animada']};",
        "}",
        ".disp { font-family: var(--fonte-display); font-weight: 800; letter-spacing: -.01em; }",
        ".mono { font-family: var(--fonte-mono); }",
        "/* A legenda é montada depois deste arquivo: o 'html' na frente garante a prioridade. */",
        f"html .leg-p.enf {{ color: {legivel(destaque, caixa)}; }}",
        f"html .leg-p.enf.falada {{ color: {sobre(destaque)}; }}",
        "",
    ])


def gerar_estilo():
    """Regrava o consultorio.css com o design atual. Devolve os tokens (ou None, se ainda pendente)."""
    tokens = ler_tokens()
    if tokens:
        for nome in dict.fromkeys([tokens["font_display"], tokens["font_enfase"], tokens["font_mono"]]):
            avisar_acentos(nome)
    CSS_MARCA.write_text(css_marca(tokens) if tokens else CSS_NEUTRO, encoding="utf-8")
    return tokens


# ---------------------------------------------------------------------------------------
# Faixas que a interface de cada rede cobre
# ---------------------------------------------------------------------------------------

def zonas_do_formato(formato=None):
    """Faixas que a interface cobre, por formato (fonte única: o bloco ZONAS de motion/motor/legenda.js).
    Sem argumento, devolve a tabela inteira; com um formato, só a dele (ou None se não existir)."""
    texto = ARQUIVO_LEGENDA_JS.read_text(encoding="utf-8")
    ini = texto.index("const ZONAS = ") + len("const ZONAS = ")
    fim = texto.index("// ZONAS-FIM")
    tabela = json.loads(texto[ini:fim].strip().rstrip(";"))
    return tabela if formato is None else tabela.get(formato)
