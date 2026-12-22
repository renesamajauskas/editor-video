"""Ajusta a velocidade de trechos da fala (imagem e áudio juntos) para um ritmo mais natural: acelera
o que está arrastado e desacelera o que está atropelado. Etapa opcional, logo depois do 06-tratar-audio.py.

Uso:
    python 07-ajustar-ritmo.py meu-video              # analisa e gera os trechos para comparar
    python 07-ajustar-ritmo.py meu-video --simular    # só o relatório, sem gerar vídeo nenhum
    python 07-ajustar-ritmo.py meu-video --aplicar    # gera o vídeo inteiro com os ajustes
    python 07-ajustar-ritmo.py meu-video --maximo 1.08 --lento 10

O vídeo pode ser informado pelo nome (usa videos/<nome>/etapas/06-audio-tratado/<nome>.mp4), pela
pasta videos/<nome> ou pelo caminho (veja pastas.py).

Como decide: a fala é dividida em trechos de pelo menos ~2,5 s (cortados nas pausas). Para cada um
mede-se o ritmo em letras por segundo, sem contar as pausas. Dentro da faixa confortável
(--lento a --rapido) o trecho não é tocado. Fora dela, o trecho caminha --forca (60%) do caminho até a
borda da faixa, limitado a --minimo e --maximo, e diferenças pequenas (menos de 3%) são ignoradas. A
velocidade só muda nas pausas entre trechos, e trechos vizinhos não podem diferir em mais de 8%.
O tom da voz é preservado (atempo). Os tempos das palavras vêm da transcrição, então um trecho com
tempos mal marcados pode ser mal medido: por isso confira os comparativos antes de usar --aplicar.

O que é gerado, em videos/<nome>/etapas/07-ritmo:
  - relatorio-ritmo.json: primeiro as "recomendacoes" (só os trechos a ajustar, com o ajuste e o motivo),
    depois a "analise_geral" (todos os trechos, com o ritmo medido) e o "mapa" (tempo na entrada ->
    tempo na saída) que as legendas usam para se sincronizar;
  - comparacao/trecho-NN.mp4: para cada trecho alterado (os --max-trechos mais mexidos), o trecho
    ORIGINAL seguido do AJUSTADO, com um rótulo no canto, para comparar;
  - <nome>.mp4: o vídeo inteiro ajustado, só com --aplicar.

Os scripts de legenda (08 e 09) usam o vídeo ajustado e o mapa do relatório quando existe o <nome>.mp4 desta
etapa (feito com --aplicar) e ele é mais novo que o do 06; --sem-ritmo nos dois os faz ignorá-la.

Requer o FFmpeg no PATH.
"""

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import desempenho
import fala
import pastas

RITMO = pastas.RITMO
NOME_RELATORIO = pastas.NOME_RELATORIO_RITMO
PASTA_COMPARACAO = "comparacao"

PAUSA_TRECHO = 0.30            # s; pausa que pode separar dois trechos
PAUSA_FOLEGO = 0.25            # s; pausas a partir daqui não contam como tempo de fala
DURACAO_MIN = 2.5              # s; trecho menor que isso é unido ao seguinte
PALAVRAS_MIN = 6
LENTO = 11.0                   # letras/s; abaixo disso o trecho é acelerado
RAPIDO = 17.0                  # letras/s; acima disso o trecho é desacelerado
FORCA = 0.6
MAXIMO = 1.12
MINIMO = 0.92
IGNORAR = 0.03                 # diferenças de velocidade menores que isso não valem a pena
DIFERENCA_VIZINHOS = 0.08
CONTEXTO = 0.8                 # s de imagem antes e depois do trecho nos comparativos
FONTE = next((f.replace(":", "\\:") for f in (
    os.environ.get("WINDIR", "C:/Windows").replace("\\", "/") + "/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if Path(f).is_file()), "")      # rótulo dos comparativos


def _carregar(arquivo, apelido):
    """Importa um script do pipeline (o nome tem hífen e começa com número, então não dá para usar import)."""
    spec = importlib.util.spec_from_file_location(apelido, Path(__file__).resolve().parent / arquivo)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


legenda = _carregar("08-gerar-legenda.py", "gerar_legenda")
audio = _carregar("06-tratar-audio.py", "tratar_audio")


# ----------------------------------------------------------------------------------------
# Análise
# ----------------------------------------------------------------------------------------

def letras(palavra):
    """Conta letras faladas, expandindo números e '%' por extenso em vez de contar cada dígito como 1 letra."""
    texto = re.sub(r"(?<=\d)\.(?=\d{3})", "", palavra)
    texto = texto.replace("%", " por cento")
    texto = re.sub(r"\d+", lambda m: f" {fala.por_extenso(int(m.group()))} ", texto)
    return len(re.sub(r"[\W_\d]", "", texto))


def montar_trechos(palavras):
    """Grupos de palavras seguidas, cortados em pausas ou fim de frase, com pelo menos DURACAO_MIN."""
    grupos, atual = [], []
    for i, p in enumerate(palavras):
        atual.append(p)
        proxima = palavras[i + 1] if i + 1 < len(palavras) else None
        if proxima is None:
            break
        fecha = proxima["inicio"] - p["fim"] >= PAUSA_TRECHO or re.search(r"[.!?…]$", p["palavra"])
        if fecha and atual[-1]["fim"] - atual[0]["inicio"] >= DURACAO_MIN and len(atual) >= PALAVRAS_MIN:
            grupos.append(atual)
            atual = []
    if atual:
        if grupos and (atual[-1]["fim"] - atual[0]["inicio"] < DURACAO_MIN or len(atual) < PALAVRAS_MIN):
            grupos[-1].extend(atual)
        else:
            grupos.append(atual)
    return grupos


def ritmo_do_trecho(grupo):
    """Letras por segundo de fala (sem as pausas de fôlego) e o tempo de fala."""
    total = grupo[-1]["fim"] - grupo[0]["inicio"]
    pausas = sum(b["inicio"] - a["fim"] for a, b in zip(grupo, grupo[1:]) if b["inicio"] - a["fim"] >= PAUSA_FOLEGO)
    fala = max(0.5, total - pausas)
    return sum(letras(p["palavra"]) for p in grupo) / fala, fala


def decidir(taxa, args):
    """(fator, motivo) para um trecho com `taxa` letras/s."""
    if taxa < args.lento:
        alvo, rotulo = args.lento, "arrastado"
    elif taxa > args.rapido:
        alvo, rotulo = args.rapido, "atropelado"
    else:
        return 1.0, "ritmo dentro da faixa confortável"
    fator = 1 + args.forca * (alvo / taxa - 1)
    fator = round(min(args.maximo, max(args.minimo, fator)), 3)
    if abs(fator - 1) < IGNORAR:
        return 1.0, f"{rotulo}, mas a diferença ({fator:.2f}x) é pequena demais para valer a pena"
    verbo = "acelerado" if fator > 1 else "desacelerado"
    return fator, f"trecho {rotulo} ({taxa:.1f} letras/s, faixa {args.lento:g} a {args.rapido:g}): {verbo} para {fator:.2f}x"


def suavizar(fatores):
    """Trechos vizinhos não podem diferir demais; vai da esquerda para a direita."""
    saida = []
    for f in fatores:
        if saida and abs(f - saida[-1]) > DIFERENCA_VIZINHOS:
            f = round(saida[-1] + DIFERENCA_VIZINHOS * (1 if f > saida[-1] else -1), 3)
        saida.append(f)
    return saida


def planejar(palavras, duracao, args):
    """Trechos analisados e as peças (inicio, fim, fator) que cobrem o vídeo inteiro."""
    grupos = montar_trechos(palavras)
    medidas = [ritmo_do_trecho(g) for g in grupos]
    decisoes = [decidir(taxa, args) for taxa, _ in medidas]
    fatores = suavizar([f for f, _ in decisoes])
    trechos = []
    for g, (taxa, fala), (f0, motivo), f in zip(grupos, medidas, decisoes, fatores):
        if f != f0 and f0 == 1.0:
            motivo = (f"o ritmo está dentro da faixa, mas o trecho anterior foi acelerado bastante: {f:.2f}x "
                      "evita um salto brusco de velocidade entre os dois")
        elif f != f0 and f != 1.0:
            motivo += f" (limitado a {f:.2f}x para não destoar do trecho vizinho)"
        elif f != f0:
            motivo += " (mantido em 1.00x para não destoar do trecho vizinho)"
        trechos.append({"inicio": round(g[0]["inicio"], 3), "fim": round(g[-1]["fim"], 3), "texto": legenda.juntar(g),
                        "letras_por_segundo": round(taxa, 2), "fator": f, "motivo": motivo})
    cortes = [0.0] + [(a[-1]["fim"] + b[0]["inicio"]) / 2 for a, b in zip(grupos, grupos[1:])] + [duracao]
    pecas = []
    for i, t in enumerate(trechos):
        ini, fim = cortes[i], cortes[i + 1]
        if pecas and pecas[-1][2] == t["fator"]:
            pecas[-1] = (pecas[-1][0], fim, t["fator"])
        else:
            pecas.append((ini, fim, t["fator"]))
    return trechos, pecas


def mapa_de_tempos(pecas):
    """Para cada peça: tempo na entrada e na saída (o que as legendas precisam para remapear)."""
    mapa, saida = [], 0.0
    for ini, fim, f in pecas:
        mapa.append({"entrada_inicio": round(ini, 3), "entrada_fim": round(fim, 3),
                     "saida_inicio": round(saida, 3), "fator": f})
        saida += (fim - ini) / f
    return mapa, saida


# ----------------------------------------------------------------------------------------
# Renderização
# ----------------------------------------------------------------------------------------

def sondar_fps(video):
    r = audio.rodar(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                     "-of", "csv=p=0", str(video)])
    # alguns vídeos saem com vírgula no fim ("30/1,"), por causa de dados extras do stream
    return Fraction(r.stdout.strip().split(",")[0])


def duracao(video):
    r = audio.rodar(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)])
    return float(r.stdout.strip())


def recortar(pecas, janela):
    """Peças limitadas à janela (inicio, fim); sem janela, todas."""
    if not janela:
        return list(pecas)
    a, b = janela
    return [(max(ini, a), min(fim, b), f) for ini, fim, f in pecas if min(fim, b) - max(ini, a) > 0.02]


def filtro(pecas, fps, rotulo):
    n = len(pecas)
    linhas = [f"[0:v]fps={fps.numerator}/{fps.denominator},setpts=PTS-STARTPTS,split={n}" + "".join(f"[s{i}]" for i in range(n)),
              f"[0:a]asplit={n}" + "".join(f"[b{i}]" for i in range(n))] if n > 1 else \
             [f"[0:v]fps={fps.numerator}/{fps.denominator},setpts=PTS-STARTPTS[s0]", "[0:a]anull[b0]"]
    for i, (ini, fim, f) in enumerate(pecas):
        linhas.append(f"[s{i}]trim=start={ini:.4f}:end={fim:.4f},setpts=(PTS-STARTPTS)/{f}[v{i}]")
        atempo = f",atempo={f}" if f != 1.0 else ""
        linhas.append(f"[b{i}]atrim=start={ini:.4f}:end={fim:.4f},asetpts=PTS-STARTPTS{atempo}[a{i}]")
    junta = "".join(f"[v{i}][a{i}]" for i in range(n))
    texto = f"concat=n={n}:v=1:a=1[v][a]"
    if rotulo:
        texto = (f"concat=n={n}:v=1:a=1[vc][a];[vc]drawtext=fontfile='{FONTE}':text='{rotulo}':fontsize=h/20:"
                 f"fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=14:x=w*0.04:y=h*0.04[v]")
    linhas.append(junta + texto)
    linhas.append(f"[v]{desempenho.FILTRO_COR_BT709}[vf]")
    return ";\n".join(linhas)


def renderizar(video, pecas, janela, destino, fps, rotulo, crf):
    pecas = recortar(pecas, janela)
    with tempfile.TemporaryDirectory() as pasta_tmp:
        script = Path(pasta_tmp) / "filtro.txt"
        script.write_text(filtro(pecas, fps, rotulo), encoding="utf-8")
        audio.rodar(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-/filter_complex", str(script),
                     "-map", "[vf]", "-map", "[a]", *desempenho.flags_video("intermediario", crf=crf),
                     *desempenho.flags_audio("intermediario"), "-shortest",
                     "-movflags", "+faststart", str(destino)])


def gerar_comparacoes(video, trechos, pecas, duracao_video, fps, pasta, args):
    alterados = sorted((t for t in trechos if t["fator"] != 1.0), key=lambda t: -abs(t["fator"] - 1))
    escolhidos = sorted(alterados[:args.max_trechos], key=lambda t: t["inicio"])
    pasta.mkdir(parents=True, exist_ok=True)
    for antigo in pasta.glob("trecho-*.mp4"):
        antigo.unlink()
    arquivos = []
    for n, t in enumerate(escolhidos, 1):
        janela = (max(0.0, t["inicio"] - CONTEXTO), min(duracao_video, t["fim"] + CONTEXTO))
        with tempfile.TemporaryDirectory() as pasta_tmp:
            a, b = Path(pasta_tmp) / "a.mp4", Path(pasta_tmp) / "b.mp4"
            renderizar(video, [(0.0, duracao_video, 1.0)], janela, a, fps, "ORIGINAL", args.crf)
            renderizar(video, pecas, janela, b, fps, "AJUSTADO", args.crf)
            lista = Path(pasta_tmp) / "lista.txt"
            lista.write_text(f"file '{a.as_posix()}'\nfile '{b.as_posix()}'\n", encoding="utf-8")
            destino = pasta / f"trecho-{n:02d}.mp4"
            audio.rodar(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista),
                         "-c", "copy", "-movflags", "+faststart", str(destino)])
        print(f"  trecho {n:02d} ({t['inicio']:.1f}s a {t['fim']:.1f}s, {t['fator']:.2f}x): {t['texto'][:60]}")
        arquivos.append(destino)
    return arquivos


# ----------------------------------------------------------------------------------------
# Execução
# ----------------------------------------------------------------------------------------

def processar(video, args):
    nome = pastas.nome_do_video(video)
    transcricao = pastas.pasta(nome, pastas.SEM_ERROS) / f"{nome}.json"
    palavras = legenda.carregar_palavras(transcricao)
    relatorio = pastas.pasta(nome, pastas.SUAVIZADOS) / pastas.NOME_RELATORIO_TRANSICOES
    if relatorio.is_file():
        palavras = legenda.remapear(palavras, legenda.ler_emendas(relatorio))
    if not palavras:
        raise ValueError("a transcrição não tem palavras com tempo")

    total = duracao(video)
    trechos, pecas = planejar(palavras, total, args)
    mapa, duracao_saida = mapa_de_tempos(pecas)
    alterados = [t for t in trechos if t["fator"] != 1.0]
    recomendacoes = [{"inicio": t["inicio"], "fim": t["fim"], "texto": t["texto"],
                      "ajuste": f"{'acelerar' if t['fator'] > 1 else 'desacelerar'} para {t['fator']:.2f}x",
                      "fator": t["fator"], "motivo": t["motivo"]} for t in alterados]
    print(f"  Recomendações ({len(recomendacoes)}; {total:.1f}s -> {duracao_saida:.1f}s):")
    for r in recomendacoes:
        print(f"  {r['inicio']:6.1f}s-{r['fim']:6.1f}s  {r['ajuste']}: {r['motivo']}")
        print(f"      \"{r['texto'][:70]}\"")
    print(f"  Análise geral ({len(palavras)} palavras em {len(trechos)} trechos):")
    for t in trechos:
        marca = f"{t['fator']:.2f}x" if t["fator"] != 1.0 else "  -  "
        print(f"  {t['inicio']:6.1f}s-{t['fim']:6.1f}s {t['letras_por_segundo']:5.1f} l/s  {marca}  {t['texto'][:50]}")

    pasta = Path(args.saida) if args.saida else pastas.pasta(nome, RITMO)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / NOME_RELATORIO).write_text(json.dumps({
        "duracao_entrada": round(total, 3), "duracao_saida": round(duracao_saida, 3),
        "parametros": {k: getattr(args, k) for k in ("lento", "rapido", "forca", "maximo", "minimo")},
        "recomendacoes": recomendacoes, "analise_geral": trechos, "mapa": mapa},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {pasta / NOME_RELATORIO}")
    if args.simular:
        print("  [simulação] nenhum vídeo foi gerado.")
        return
    if not alterados:
        print("  Nenhum trecho precisa de ajuste; nada a comparar.")
        return

    fps = sondar_fps(video)
    if args.aplicar:
        destino = pasta / f"{nome}.mp4"
        print("  Gerando o vídeo inteiro ajustado...")
        renderizar(video, pecas, None, destino, fps, None, args.crf)
        print(f"  -> {destino}")
    else:
        print("  Gerando os trechos para comparar (ORIGINAL e depois AJUSTADO)...")
        gerar_comparacoes(video, trechos, pecas, total, fps, pasta / PASTA_COMPARACAO, args)
        print(f"  -> {pasta / PASTA_COMPARACAO}")


def main():
    parser = argparse.ArgumentParser(description="Ajusta a velocidade de trechos da fala para um ritmo mais natural.")
    parser.add_argument("video", help="Nome do vídeo, pasta videos/<nome> ou vídeo "
                                      "(com o nome: videos/<nome>/etapas/06-audio-tratado/<nome>.mp4)")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/etapas/07-ritmo)")
    parser.add_argument("--simular", action="store_true", help="Só analisa e grava o relatório; não gera vídeo")
    parser.add_argument("--aplicar", action="store_true", help="Gera o vídeo inteiro ajustado (em vez dos comparativos)")
    parser.add_argument("--max-trechos", type=int, default=4, help="Quantos trechos alterados mostrar nos comparativos (padrão: 4)")
    parser.add_argument("--lento", type=float, default=LENTO, help=f"Abaixo disto (letras/s) o trecho é acelerado (padrão: {LENTO})")
    parser.add_argument("--rapido", type=float, default=RAPIDO, help=f"Acima disto (letras/s) o trecho é desacelerado (padrão: {RAPIDO})")
    parser.add_argument("--forca", type=float, default=FORCA, help=f"Quanto do caminho até a faixa confortável percorrer, de 0 a 1 (padrão: {FORCA})")
    parser.add_argument("--maximo", type=float, default=MAXIMO, help=f"Velocidade máxima (padrão: {MAXIMO})")
    parser.add_argument("--minimo", type=float, default=MINIMO, help=f"Velocidade mínima (padrão: {MINIMO})")
    parser.add_argument("--crf", type=int, default=17, help="Qualidade do vídeo intermediário (padrão: 17)")
    parser.add_argument("--depurar", action="store_true", help="Mostra o erro completo em caso de falha")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")
    video = pastas.resolver(args.video, pastas.AUDIO_TRATADO)
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video} (rode antes o 06-tratar-audio.py)")

    print(f"Analisando o ritmo de: {video.name} ({pastas.nome_do_video(video)})")
    try:
        processar(video, args)
    except Exception as erro:
        if args.depurar:
            raise
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
