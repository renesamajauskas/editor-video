"""Gera a legenda em SRT a partir da transcrição já ajustada, agrupando as palavras em blocos.

Uso:
    python 08-gerar-legenda.py meu-video
    python 08-gerar-legenda.py videos/meu-video/etapas/05-suavizados/meu-video.mp4
    python 08-gerar-legenda.py videos/meu-video/etapas/04-sem-erros/meu-video.json --linhas 2
    python 08-gerar-legenda.py meu-video --sem-suavizacao -o minha_pasta

A entrada pode ser o JSON da transcrição, um vídeo, a pasta videos/<nome> ou só o nome (veja
pastas.py). Quando não é um JSON, a transcrição é lida de
videos/<nome>/etapas/04-sem-erros/<nome>.json (saída do 04-remover-erros.py); use
--transcricoes para apontar outra pasta. O formato é o do 02-transcrever-audio.py:
    {"palavras": [{"palavra": "Eu", "inicio": 0.27, "fim": 0.35}, ...]}

O 05-suavizar-cortes.py deixa o vídeo alguns frames mais curto em cada emenda (crossfade e
J/L-cut consomem a pausa junto ao corte). Se existir videos/<nome>/etapas/05-suavizados/<nome>.mp4,
os tempos são remapeados para esse vídeo com o relatorio-transicoes.json da mesma pasta (os
campos "tempo_emenda_entrada" e "tempo_emenda_saida" de cada emenda). Use --relatorio para
apontar outro relatório ou --sem-suavizacao para manter os tempos da transcrição.

Se o 07-ajustar-ritmo.py foi aplicado (existe etapas/07-ritmo/<nome>.mp4, mais novo que o vídeo
do 06), os tempos são remapeados também pelo "mapa" do relatorio-ritmo.json; --sem-ritmo ignora isso.

Como os blocos são formados:
  - a fala é separada em frases nos fins de frase (. ! ? …) e nas pausas maiores que
    --pausa-quebra; um bloco nunca junta duas frases;
  - a frase que não cabe em --max-caracteres (por linha, vezes --linhas) ou --max-duracao
    é dividida no menor número de blocos possível, com tamanhos parecidos (sem deixar uma
    palavra solta no fim) e preferindo quebrar depois de vírgula (ou ; :).
Cada bloco começa no início da primeira palavra e termina no fim da última, mais uma folga
(--folga) e, se preciso, esticado até --duracao-minima, sem nunca encostar no bloco seguinte.

É gerado videos/<nome>/legendas/<nome>.srt (ou -o), em UTF-8. Os tempos estão em segundos.
"""

import argparse
import json
import sys
from pathlib import Path

import pastas

NOME_RELATORIO = pastas.NOME_RELATORIO_TRANSICOES
MAX_CARACTERES_PADRAO = 42     # por linha
LINHAS_PADRAO = 1
MAX_DURACAO_PADRAO = 5.0       # segundos por bloco
PAUSA_QUEBRA_PADRAO = 0.5      # pausa entre palavras que força um novo bloco
DURACAO_MINIMA_PADRAO = 1.0
FOLGA_PADRAO = 0.15            # segundos que o bloco fica na tela depois da última palavra
INTERVALO_MINIMO = 0.04        # espaço mínimo entre o fim de um bloco e o início do seguinte
FIM_DE_FRASE = (".", "!", "?", "…")
PAUSA_DE_FRASE = (",", ";", ":")
BONUS_VIRGULA = 0.5            # quanto (fração do tamanho médio) vale quebrar logo depois de uma vírgula


def nome_da_entrada(entrada):
    """Nome do vídeo a partir de um nome, da pasta videos/<nome> ou de um arquivo."""
    if pastas.pasta_do_video(entrada).is_dir():
        return str(entrada)
    if pastas.eh_pasta_de_video(entrada):
        return Path(entrada).resolve().name
    return pastas.nome_do_video(entrada)


def localizar_transcricao(entrada, pasta_transcricoes=None):
    caminho = Path(entrada)
    if caminho.suffix.lower() == ".json":
        return caminho
    nome = nome_da_entrada(entrada)
    return Path(pasta_transcricoes or pastas.pasta(nome, pastas.SEM_ERROS)) / f"{nome}.json"


def carregar_palavras(caminho):
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    palavras = []
    for p in dados.get("palavras", []):
        texto = str(p.get("palavra", "")).strip()
        if texto and p.get("inicio") is not None and p.get("fim") is not None:
            palavras.append({"palavra": texto, "inicio": float(p["inicio"]), "fim": float(p["fim"])})
    palavras.sort(key=lambda p: p["inicio"])
    return palavras


# ----------------------------------------------------------------------------------------
# Remapeamento para o vídeo suavizado
# ----------------------------------------------------------------------------------------

def ler_emendas(relatorio):
    """Lista (tempo na entrada, tempo na saída) de cada emenda, em ordem."""
    entradas = json.loads(Path(relatorio).read_text(encoding="utf-8"))
    emendas = [(float(e["debug"]["tempo_emenda_entrada"]), float(e["debug"]["tempo_emenda_saida"]))
               for e in entradas if "tempo_emenda_entrada" in e.get("debug", {})]
    return sorted(emendas)


def remapear(palavras, emendas):
    """Desloca cada palavra pelo encurtamento acumulado até a emenda anterior a ela.

    As palavras de um trecho ficam presas entre o início desse trecho e o início do seguinte
    no vídeo de saída (frames de pausa junto à emenda foram descartados pelo 05).
    """
    if not emendas:
        return palavras
    resultado = []
    for p in palavras:
        meio = (p["inicio"] + p["fim"]) / 2
        k = sum(1 for entrada, _ in emendas if entrada <= meio)
        deslocamento = emendas[k - 1][0] - emendas[k - 1][1] if k else 0.0
        piso = emendas[k - 1][1] if k else 0.0
        teto = emendas[k][1] if k < len(emendas) else float("inf")
        inicio = min(max(p["inicio"] - deslocamento, piso), teto)
        fim = min(max(p["fim"] - deslocamento, inicio), teto)
        resultado.append({**p, "inicio": round(inicio, 3), "fim": round(fim, 3)})
    return resultado


def video_do_ritmo(nome):
    """(vídeo, relatório) da etapa 07-ajustar-ritmo.py, se ela foi aplicada e não está desatualizada."""
    pasta = pastas.pasta(nome, pastas.RITMO)
    video, relatorio = pasta / f"{nome}.mp4", pasta / pastas.NOME_RELATORIO_RITMO
    if not (video.is_file() and relatorio.is_file()):
        return None
    anterior = pastas.arquivo_da_etapa(nome, pastas.AUDIO_TRATADO)
    if anterior and anterior.is_file() and video.stat().st_mtime < anterior.stat().st_mtime:
        print("  [aviso] O vídeo de etapas/07-ritmo é mais antigo que o do 06; ignorado (rode o 07 de novo com --aplicar).")
        return None
    return video, relatorio


def remapear_ritmo(palavras, relatorio):
    """Leva os tempos do vídeo de entrada do 07-ajustar-ritmo.py para o vídeo com a velocidade ajustada."""
    mapa = json.loads(Path(relatorio).read_text(encoding="utf-8"))["mapa"]

    def saida(t):
        peca = next((p for p in mapa if t < p["entrada_fim"]), mapa[-1])
        return peca["saida_inicio"] + (t - peca["entrada_inicio"]) / peca["fator"]

    return [{**p, "inicio": round(saida(p["inicio"]), 3), "fim": round(saida(p["fim"]), 3)} for p in palavras]


# ----------------------------------------------------------------------------------------
# Blocos
# ----------------------------------------------------------------------------------------

def juntar(palavras):
    return " ".join(p["palavra"] for p in palavras)


def separar_frases(palavras, pausa_quebra):
    """Corta a fala nos fins de frase e nas pausas maiores que pausa_quebra."""
    frases, atual = [], []
    for p in palavras:
        if atual and p["inicio"] - atual[-1]["fim"] > pausa_quebra:
            frases.append(atual)
            atual = []
        atual.append(p)
        if p["palavra"].endswith(FIM_DE_FRASE):
            frases.append(atual)
            atual = []
    if atual:
        frases.append(atual)
    return frases


def dividir_frase(frase, max_caracteres, max_duracao):
    """Divide a frase no menor número de blocos possível, com blocos de tamanho parecido.

    Programação dinâmica: cada bloco custa uma penalidade fixa (menos blocos vencem) mais o
    quadrado da distância ao tamanho médio; quebrar logo depois de uma vírgula dá um bônus.
    Um bloco que estoura o limite só é aceito se tiver uma palavra só.
    """
    n = len(frase)
    total = len(juntar(frase))
    duracao = frase[-1]["fim"] - frase[0]["inicio"]
    if total <= max_caracteres and duracao <= max_duracao:
        return [frase]
    partes = max(-(-total // max_caracteres), int(duracao // max_duracao) + 1)
    alvo = total / partes
    penalidade_bloco = max_caracteres ** 2
    bonus_virgula = (alvo * BONUS_VIRGULA) ** 2

    melhor = [0.0] + [float("inf")] * n
    anterior = [0] * (n + 1)
    for fim in range(1, n + 1):
        for ini in range(fim - 1, -1, -1):
            bloco = frase[ini:fim]
            tamanho = len(juntar(bloco))
            cabe = tamanho <= max_caracteres and bloco[-1]["fim"] - bloco[0]["inicio"] <= max_duracao
            if not cabe and len(bloco) > 1:
                break
            custo = melhor[ini] + penalidade_bloco + (tamanho - alvo) ** 2
            if fim < n and bloco[-1]["palavra"].endswith(PAUSA_DE_FRASE):
                custo -= bonus_virgula
            if custo < melhor[fim]:
                melhor[fim], anterior[fim] = custo, ini
    blocos, fim = [], n
    while fim:
        blocos.append(frase[anterior[fim]:fim])
        fim = anterior[fim]
    return blocos[::-1]


def agrupar(palavras, max_caracteres, max_duracao, pausa_quebra):
    return [bloco for frase in separar_frases(palavras, pausa_quebra)
            for bloco in dividir_frase(frase, max_caracteres, max_duracao)]


def quebrar_linhas(texto, linhas, max_caracteres):
    """Divide o texto em até `linhas` linhas, quebrando no espaço mais perto do meio."""
    if linhas < 2 or len(texto) <= max_caracteres:
        return texto
    espacos = [i for i, c in enumerate(texto) if c == " "]
    if not espacos:
        return texto
    meio = len(texto) / 2
    i = min(espacos, key=lambda e: abs(e - meio))
    return texto[:i] + "\n" + quebrar_linhas(texto[i + 1:], linhas - 1, max_caracteres)


def montar_legendas(blocos, args):
    legendas = []
    for n, bloco in enumerate(blocos):
        inicio = bloco[0]["inicio"]
        fim = bloco[-1]["fim"] + args.folga
        fim = max(fim, inicio + args.duracao_minima)
        if n + 1 < len(blocos):
            fim = min(fim, blocos[n + 1][0]["inicio"] - INTERVALO_MINIMO)
        fim = max(fim, bloco[-1]["fim"], inicio + 0.001)
        texto = quebrar_linhas(juntar(bloco), args.linhas, args.max_caracteres)
        legendas.append({"inicio": inicio, "fim": fim, "texto": texto})
    return legendas


def formatar_tempo(segundos):
    ms = max(0, round(segundos * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def gerar_srt(legendas):
    partes = [f"{i}\n{formatar_tempo(l['inicio'])} --> {formatar_tempo(l['fim'])}\n{l['texto']}\n"
              for i, l in enumerate(legendas, 1)]
    return "\n".join(partes)


# ----------------------------------------------------------------------------------------

def escolher_relatorio(nome, args):
    if args.sem_suavizacao:
        return None
    if args.relatorio:
        return Path(args.relatorio)
    suavizados = pastas.pasta(nome, pastas.SUAVIZADOS)
    relatorio = suavizados / NOME_RELATORIO
    if (suavizados / f"{nome}.mp4").is_file() and relatorio.is_file():
        return relatorio
    return None


def processar(transcricao, args):
    nome = pastas.nome_do_video(transcricao)
    palavras = carregar_palavras(transcricao)
    if not palavras:
        raise ValueError("a transcrição não tem palavras com tempo")
    print(f"  {len(palavras)} palavras em {transcricao}")

    relatorio = escolher_relatorio(nome, args)
    if relatorio:
        emendas = ler_emendas(relatorio)
        palavras = remapear(palavras, emendas)
        print(f"  Tempos remapeados para o vídeo suavizado ({len(emendas)} emenda(s), {relatorio})")
        ritmo = None if args.sem_ritmo else video_do_ritmo(nome)
        if ritmo:
            palavras = remapear_ritmo(palavras, ritmo[1])
            print(f"  Tempos remapeados para o ritmo ajustado ({ritmo[1]})")

    limite = args.max_caracteres * args.linhas
    blocos = agrupar(palavras, limite, args.max_duracao, args.pausa_quebra)
    legendas = montar_legendas(blocos, args)
    print(f"  {len(legendas)} blocos de legenda")

    pasta_saida = Path(args.saida) if args.saida else pastas.pasta(nome, pastas.LEGENDAS)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / f"{nome}.srt"
    destino.write_text(gerar_srt(legendas), encoding="utf-8")
    print(f"  -> {destino}")


def main():
    parser = argparse.ArgumentParser(
        description="Gera a legenda SRT da transcrição ajustada, agrupando as palavras em blocos."
    )
    parser.add_argument("entrada", help="Nome do vídeo, pasta videos/<nome>, JSON da transcrição ou vídeo")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/legendas)")
    parser.add_argument(
        "-t", "--transcricoes",
        help="Pasta com o JSON de transcrição, quando a entrada não é um JSON "
             "(padrão: videos/<nome>/etapas/04-sem-erros)",
    )
    parser.add_argument(
        "--relatorio",
        help="relatorio-transicoes.json do 05 para remapear os tempos "
             "(padrão: o de videos/<nome>/etapas/05-suavizados, se houver o vídeo)",
    )
    parser.add_argument(
        "--sem-suavizacao", action="store_true",
        help="Mantém os tempos da transcrição, sem remapear para o vídeo suavizado",
    )
    parser.add_argument(
        "--sem-ritmo", action="store_true",
        help="Ignora o ajuste de velocidade do 07-ajustar-ritmo.py, mesmo que ele tenha sido aplicado",
    )
    parser.add_argument(
        "--max-caracteres", type=int, default=MAX_CARACTERES_PADRAO,
        help=f"Máximo de caracteres por linha (padrão: {MAX_CARACTERES_PADRAO})",
    )
    parser.add_argument(
        "--linhas", type=int, default=LINHAS_PADRAO, choices=(1, 2, 3),
        help=f"Linhas por bloco (padrão: {LINHAS_PADRAO})",
    )
    parser.add_argument(
        "--max-duracao", type=float, default=MAX_DURACAO_PADRAO,
        help=f"Duração máxima de um bloco, em segundos (padrão: {MAX_DURACAO_PADRAO})",
    )
    parser.add_argument(
        "--pausa-quebra", type=float, default=PAUSA_QUEBRA_PADRAO,
        help=f"Pausa entre palavras, em segundos, que inicia um novo bloco (padrão: {PAUSA_QUEBRA_PADRAO})",
    )
    parser.add_argument(
        "--duracao-minima", type=float, default=DURACAO_MINIMA_PADRAO,
        help=f"Duração mínima de um bloco na tela, se houver espaço (padrão: {DURACAO_MINIMA_PADRAO})",
    )
    parser.add_argument(
        "--folga", type=float, default=FOLGA_PADRAO,
        help=f"Segundos que o bloco continua na tela depois da última palavra (padrão: {FOLGA_PADRAO})",
    )
    args = parser.parse_args()

    transcricao = localizar_transcricao(args.entrada, args.transcricoes)
    if not transcricao.is_file():
        sys.exit(f"Transcrição não encontrada: {transcricao}")
    if args.relatorio and not Path(args.relatorio).is_file():
        sys.exit(f"Relatório não encontrado: {args.relatorio}")

    nome = pastas.nome_do_video(transcricao)
    print(f"Gerando legenda de: {nome}")
    try:
        processar(transcricao, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao gerar a legenda de {nome}:\n{erro}")


if __name__ == "__main__":
    main()
