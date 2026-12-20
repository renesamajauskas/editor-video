"""Lê a fala sílaba por sílaba e pausa por pausa: duração, intensidade, altura e timbre. Aponta o que soa
como hesitação e o que soa como firmeza, para decidir cortes, pausas e velocidade. Só mede: não muda nada.

Uso:
    python analisar-ritmo.py <nome>                     (transcrição e vídeo do 04-sem-erros)
    python analisar-ritmo.py --audio tomada.mp3 --transcricao tomada.json
    python analisar-ritmo.py <nome> --silabas 12.5 18   (a tabela de sílabas desse trecho)

As sílabas são achadas no som (cada vogal é um pico de energia), não na transcrição, que não registra "ãh"
nem vogal esticada. Tudo é comparado com a própria pessoa, nunca com uma voz ideal.

Sinais de hesitação, cada um com o instante:
  vogal sustentada    sílaba longa e com a altura parada, no meio da ideia ("que...", "ééé")
  som sem palavra     voz entre duas pausas que a transcrição não reconheceu ("ãh", começo falso)
  pausa de procura    pausa depois de palavra de ligação (que, de, e, com...): a ideia ficou no ar
  repetição           a mesma palavra duas vezes seguidas
  palavra de apoio    "aí", "né": ocupam o lugar da ideia seguinte
Sinais de firmeza ou de falta dela, por frase:
  final               a altura desce no fim (afirma) ou sobe sem ser pergunta (soa inseguro)
  sustentação         a intensidade chega até a última sílaba ou morre antes
  variação            quanto a voz sobe e desce; pouca variação soa lida
  ênfase              sílabas bem mais fortes que o resto da frase

Meça a gravação crua, antes da etapa 06: o compressor iguala o volume e esconde a intensidade.
Como transformar a leitura em edição: editor/docs/RITMO.md.

São pistas para decidir onde escutar, não um veredito: quem decide é a pessoa, de ouvido. Nem tudo que é
longo é hesitação: sílaba longa no fim da frase é normal, e palavra importante pode ser esticada de propósito.

Com o nome, grava também videos/<nome>/provas/ritmo-fino.json, com todas as sílabas e pausas.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

import fala
import pastas

PAUSA_MINIMA = 0.10
PAUSA_FIM_DE_FRASE = 0.45
PAUSA_DE_PROCURA = 0.25      # pausa depois de palavra de ligação
QUEDA_ENTRE_SILABAS = 2.0    # dB que a energia cai entre duas vogais
SILABA_MINIMA = 0.06
FATOR_LONGA = 1.9            # vezes a sílaba mediana da pessoa
FATOR_LONGA_LIGACAO = 1.6    # palavra de ligação é curta por natureza: estica menos e já soa arrastada
DURACAO_LONGA = 0.28
DISTANCIA_PALAVRA = 0.35     # a transcrição erra o tempo: só é "som sem palavra" longe de qualquer palavra
ALTURA_PARADA = 1.5          # semitons: menos que isto dentro da sílaba é voz parada
SALTO_IMPOSSIVEL = 10.0      # a voz não salta isto numa sílaba: é rouquidão, comum em "ééé"
FINAL_FIRME, FINAL_SOBE = -1.5, 1.5      # semitons do fim contra a frase
FIM_MORRE = -8.0             # dB das últimas sílabas contra a frase
ENFASE = 5.0                 # dB acima da frase
VOZ_PLANA = 0.75             # vezes a variação mediana da pessoa
APOIO = {"aí", "né"}
LIGACAO = set("que de do da dos das e a o os as em no na nos nas com para pra por um uma mas ou se como é ao à".split())


def normalizar(palavra):
    return re.sub(r"[^\w]", "", palavra.lower())


def semitons(a, b):
    return float(12 * np.log2(a / b))


def altura_da_voz(audio, db, voz):
    """Frequência da voz (Hz) a cada 10 ms, por autocorrelação; NaN onde não há voz clara."""
    alturas, h, janela = np.full(len(db), np.nan), int(fala.PASSO * fala.TAXA), 640
    grave, agudo = fala.TAXA // 70, fala.TAXA // 300
    for i in np.flatnonzero(voz):
        x = audio[i * h:i * h + janela]
        if len(x) < janela:
            continue
        x = x - x.mean()
        c = np.correlate(x, x, "full")[janela - 1:]
        k = agudo + int(np.argmax(c[agudo:grave]))
        if c[k] > 0.45 * c[0]:
            alturas[i] = fala.TAXA / k
    # mediana de 5 pontos: tira saltos de oitava
    janelas = np.lib.stride_tricks.sliding_window_view(np.pad(alturas, 2, constant_values=np.nan), 5)
    validas = (~np.isnan(janelas)).sum(axis=1) >= 3
    suave = np.full(len(alturas), np.nan)
    if validas.any():
        suave[validas] = np.nanmedian(janelas[validas], axis=1)
    return suave


def espectro(audio, n):
    """(energia das vogais em dB, brilho em dB) a cada 10 ms. Brilho: 1 a 4 kHz contra 100 a 1000 Hz."""
    h, janela = int(fala.PASSO * fala.TAXA), 512
    x = np.pad(audio, (0, janela))
    quadros = np.lib.stride_tricks.sliding_window_view(x, janela)[::h][:n]
    f = np.fft.rfftfreq(janela, 1 / fala.TAXA)
    vogais, brilho, peso = np.empty(len(quadros)), np.empty(len(quadros)), np.hanning(janela)
    for i in range(0, len(quadros), 4000):           # em blocos, para não encher a memória
        p = np.abs(np.fft.rfft(quadros[i:i + 4000] * peso, axis=1)) ** 2
        faixa = lambda a, b: 10 * np.log10(p[:, (f >= a) & (f < b)].sum(axis=1) + 1e-9)
        vogais[i:i + 4000] = faixa(250, 3000)
        brilho[i:i + 4000] = faixa(1000, 4000) - faixa(100, 1000)
    return vogais, brilho


def achar_silabas(vogais, voz):
    """Sílabas [(início, fim)] em passos de 10 ms: um pico de energia por vogal, separado pelos vales."""
    suave = np.convolve(vogais, np.ones(5) / 5, "same")
    silabas, i = [], 0
    while i < len(voz):
        if not voz[i]:
            i += 1
            continue
        j = i
        while j < len(voz) and voz[j]:
            j += 1
        cortes, pico, vale, pos_vale = [i], suave[i], suave[i], i
        subindo = True
        for k in range(i, j):
            if subindo:
                pico = max(pico, suave[k])
                if suave[k] < pico - QUEDA_ENTRE_SILABAS:
                    subindo, vale, pos_vale = False, suave[k], k
            elif suave[k] < vale:
                vale, pos_vale = suave[k], k
            elif suave[k] > vale + QUEDA_ENTRE_SILABAS:
                cortes.append(pos_vale)
                subindo, pico = True, suave[k]
        cortes.append(j)
        silabas += [(a, b) for a, b in zip(cortes, cortes[1:]) if (b - a) * fala.PASSO >= SILABA_MINIMA]
        i = j
    return silabas


def medir_silabas(audio, db, voz):
    alturas = altura_da_voz(audio, db, voz)
    vogais, brilho = espectro(audio, len(db))
    silabas = []
    for a, b in achar_silabas(vogais, voz[:len(vogais)]):
        tons = alturas[a:b][~np.isnan(alturas[a:b])]
        silabas.append({
            "inicio": round(a * fala.PASSO, 2), "duracao": round((b - a) * fala.PASSO, 2),
            "intensidade_db": round(float(db[a:b].max()), 1),
            "altura_hz": round(float(np.median(tons))) if len(tons) >= 3 else None,
            "oscilacao_semitons": round(semitons(np.percentile(tons, 90), np.percentile(tons, 10)), 1)
            if len(tons) >= 5 else None,
            "brilho_db": round(float(np.median(brilho[a:b])), 1), "palavra": None})
    return silabas


def ligar_palavras(palavras, silabas, pausas):
    """Corrige o desvio da transcrição pelas pausas claras e diz a que palavra cada sílaba pertence."""
    desvios = [f - p["inicio"] for p in palavras for s, f in pausas if f - s >= 0.15 and abs(p["inicio"] - f) < 0.4]
    desvio = float(np.median(desvios)) if desvios else 0.0
    itens = [{"texto": p["palavra"], "i": p["inicio"] + desvio, "silabas": []} for p in palavras]
    inicios = np.array([p["i"] for p in itens])
    for s in silabas:
        k = int(np.searchsorted(inicios, s["inicio"] + s["duracao"] / 2, "right")) - 1
        if k >= 0:
            itens[k]["silabas"].append(s)
            s["palavra"] = itens[k]["texto"]
    return itens, desvio


def separar_frases(itens):
    frases, grupo = [], []
    for k, p in enumerate(itens):
        grupo.append(p)
        seguinte = next((q["silabas"][0]["inicio"] for q in itens[k + 1:] if q["silabas"]), None)
        fim = p["silabas"][-1]["inicio"] + p["silabas"][-1]["duracao"] if p["silabas"] else p["i"]
        p["pausa"] = max(0.0, seguinte - fim) if seguinte is not None and p["silabas"] else 0.0
        if p["texto"][-1] in ".?!" or p["pausa"] >= PAUSA_FIM_DE_FRASE or k + 1 == len(itens):
            if any(q["silabas"] for q in grupo):
                frases.append(grupo)
            grupo = []
    return frases


def achar_hesitacoes(itens, frases, silabas, pausas, mediana):
    achados = []

    def marcar(tipo, tempo, duracao, palavra, forca):
        achados.append({"tipo": tipo, "tempo": round(tempo, 2), "duracao": round(duracao, 2), "palavra": palavra,
                        "forca": forca})

    finais = {id(s) for f in frases if f[-1]["texto"][-1] in ".?!" for s in [s for p in f for s in p["silabas"]][-2:]}
    for s in silabas:
        if id(s) in finais:
            continue
        ligacao = normalizar(s["palavra"] or "") in LIGACAO | APOIO
        fator = FATOR_LONGA_LIGACAO if ligacao else FATOR_LONGA
        oscilacao = s["oscilacao_semitons"]
        parada = oscilacao is not None and (oscilacao < ALTURA_PARADA or oscilacao > SALTO_IMPOSSIVEL)
        if s["duracao"] >= max(0.0 if ligacao else DURACAO_LONGA, fator * mediana) and (parada or ligacao):
            muito = s["duracao"] >= 2.5 * mediana
            marcar("vogal sustentada", s["inicio"], s["duracao"], s["palavra"], "forte" if ligacao and (parada or muito) else "média")

    # voz entre duas pausas sem nenhuma palavra começando perto
    limites = [0.0] + [t for p in pausas for t in p] + [silabas[-1]["inicio"] + silabas[-1]["duracao"]]
    for a, b in zip(limites[::2], limites[1::2]):
        if 0.08 <= b - a <= 1.2 and not any(a - DISTANCIA_PALAVRA <= p["i"] <= b + DISTANCIA_PALAVRA for p in itens):
            marcar("som sem palavra", a, b - a, None, "forte" if b - a >= 0.2 else "média")

    for k, p in enumerate(itens):
        palavra = normalizar(p["texto"])
        if k and palavra and palavra == normalizar(itens[k - 1]["texto"]):
            marcar("repetição", itens[k - 1]["i"], p["i"] - itens[k - 1]["i"], p["texto"], "média")
        if palavra in APOIO and p["silabas"]:
            duracao = sum(x["duracao"] for x in p["silabas"])
            marcar("palavra de apoio", p["silabas"][0]["inicio"], duracao, p["texto"], "forte" if duracao >= 0.4 else "média")
        if p["silabas"] and p["pausa"] >= PAUSA_DE_PROCURA and palavra in LIGACAO and p["texto"][-1] not in ".?!":
            fim = p["silabas"][-1]["inicio"] + p["silabas"][-1]["duracao"]
            marcar("pausa de procura", fim, p["pausa"], p["texto"], "forte" if p["pausa"] >= 0.45 else "média")
    return sorted(achados, key=lambda h: h["tempo"])


def ler_frase(n, grupo, hesitacoes):
    silabas = [s for p in grupo for s in p["silabas"]]
    inicio, fim = silabas[0]["inicio"], silabas[-1]["inicio"] + silabas[-1]["duracao"]
    texto = " ".join(p["texto"] for p in grupo)
    falado = sum(s["duracao"] for s in silabas)
    intensidades = np.array([s["intensidade_db"] for s in silabas])
    base = float(np.median(intensidades))
    tons = np.array([s["altura_hz"] for s in silabas if s["altura_hz"]], dtype=float)
    variacao = final = None
    if len(tons) >= 5:
        variacao = round(semitons(np.percentile(tons, 90), np.percentile(tons, 10)), 1)
        ultimos = [s["altura_hz"] for s in silabas[-3:] if s["altura_hz"]]
        if ultimos:
            final = round(semitons(float(np.median(ultimos)), float(np.median(tons))), 1)
    enfases = {}
    for s in silabas:
        ganho = round(s["intensidade_db"] - base, 1)
        if ganho >= ENFASE and ganho > enfases.get(s["palavra"], {"db": 0})["db"]:
            enfases[s["palavra"]] = {"palavra": s["palavra"], "tempo": s["inicio"], "db": ganho}
    return {
        "n": n, "inicio": round(inicio, 2), "fim": round(fim, 2), "texto": texto,
        "silabas_por_segundo": round(sum(fala.silabas(p["texto"]) for p in grupo) / max(0.1, falado), 1),
        "pausa_depois": round(grupo[-1]["pausa"], 2),
        "intensidade_db": round(base, 1),
        "sustentacao_db": round(float(intensidades[-3:].max()) - base, 1) if len(silabas) >= 6 else None,
        "altura_hz": round(float(np.median(tons))) if len(tons) else None,
        "variacao_semitons": variacao, "final_semitons": final,
        "brilho_db": round(float(np.median([s["brilho_db"] for s in silabas])), 1),
        "enfases": sorted(enfases.values(), key=lambda e: -e["db"])[:3],
        "hesitacoes": [h for h in hesitacoes if inicio - 0.05 <= h["tempo"] < fim + 0.05],
    }


def interpretar(frases):
    """Escreve a leitura de cada frase, comparando com a própria pessoa."""
    def mediana(campo):
        valores = [f[campo] for f in frases if f[campo] is not None]
        return float(np.median(valores)) if valores else None
    ritmo, variacao, volume = mediana("silabas_por_segundo"), mediana("variacao_semitons"), mediana("intensidade_db")
    for f in frases:
        bons, ruins, pergunta = [], [], f["texto"].endswith("?")
        if f["final_semitons"] is not None:
            if f["final_semitons"] <= FINAL_FIRME:
                bons.append("final desce")
            elif f["final_semitons"] >= FINAL_SOBE and not pergunta:
                ruins.append("final sobe sem ser pergunta")
        if f["sustentacao_db"] is not None:
            if f["sustentacao_db"] >= 0:
                bons.append("sustenta a voz até o fim")
            elif f["sustentacao_db"] <= FIM_MORRE:
                ruins.append("a voz morre no fim")
        if variacao and f["variacao_semitons"] is not None and f["variacao_semitons"] < VOZ_PLANA * variacao:
            ruins.append("voz plana")
        if f["intensidade_db"] <= volume - 3:
            ruins.append("mais fraca que o resto")
        if f["silabas_por_segundo"] < 0.82 * ritmo:
            ruins.append("lenta")
        elif f["silabas_por_segundo"] > 1.25 * ritmo:
            ruins.append("atropelada")
        fortes = [h for h in f["hesitacoes"] if h["forca"] == "forte"]
        if fortes or len(f["hesitacoes"]) >= 2:
            f["leitura"] = "hesitante"
        elif bons and not f["hesitacoes"] and not ruins:
            f["leitura"] = "firme"
        else:
            f["leitura"] = "neutra"
        f["a_favor"], f["contra"] = bons, ruins


def medir(audio, palavras):
    db = fala.volume_db(audio)
    voz = fala.tem_voz(db)
    pausas = fala.pausas(voz, minimo=PAUSA_MINIMA)
    silabas = medir_silabas(audio, db, voz)
    if not silabas:
        raise ValueError("não achei voz neste áudio")
    itens, desvio = ligar_palavras(palavras, silabas, pausas)
    grupos = separar_frases(itens)
    mediana = float(np.median([s["duracao"] for s in silabas]))
    hesitacoes = achar_hesitacoes(itens, grupos, silabas, pausas, mediana)
    frases = [ler_frase(n, g, hesitacoes) for n, g in enumerate(grupos, 1)]
    interpretar(frases)
    return {"desvio_da_transcricao": round(desvio, 3), "silaba_mediana": round(mediana, 2),
            "pausas": [{"inicio": s, "duracao": round(f - s, 2)} for s, f in pausas],
            "hesitacoes": hesitacoes, "frases": frases, "silabas": silabas}


def mostrar(r):
    frases, duracoes = r["frases"], [p["duracao"] for p in r["pausas"]]
    print(f"{len(r['silabas'])} sílabas (mediana {r['silaba_mediana']:.2f} s), {len(duracoes)} pausas"
          + (f" (mediana {np.median(duracoes):.2f} s)" if duracoes else ""))
    curtas = [d for d in duracoes if d < 1]
    if len(curtas) >= 8 and np.median(curtas) >= 0.2 and np.percentile(curtas, 75) - np.percentile(curtas, 25) < 0.12:
        print("Pausas quase todas iguais: soa como leitura. Encurte as de dentro da ideia e alongue a da revelação.")
    if len(frases) >= 8:
        parte = len(frases) // 4
        queda = np.median([f["intensidade_db"] for f in frases[-parte:]]) - np.median([f["intensidade_db"] for f in frases[:parte]])
        if queda <= -2:
            print(f"O final perde energia: {queda:.1f} dB contra o começo.")
    for f in frases:
        print(f"\n{f['n']:3d}. {f['inicio']:.1f} a {f['fim']:.1f} s  [{f['leitura']}]  {f['texto']}")
        print(f"     {f['silabas_por_segundo']} síl/s, intensidade {f['intensidade_db']} dB, voz {f['altura_hz'] or '-'} Hz, "
              f"variação {f['variacao_semitons'] if f['variacao_semitons'] is not None else '-'} st, pausa depois {f['pausa_depois']:.2f} s")
        if f["a_favor"] or f["contra"]:
            print("     " + "; ".join(["+ " + x for x in f["a_favor"]] + ["- " + x for x in f["contra"]]))
        if f["enfases"]:
            print("     ênfase: " + ", ".join(f"{e['palavra']} (+{e['db']:.0f} dB)" for e in f["enfases"]))
        for h in f["hesitacoes"]:
            print(f"     hesitação {h['forca']}: {h['tipo']} em {h['tempo']:.2f} s, {h['duracao']:.2f} s"
                  + (f", \"{h['palavra']}\"" if h["palavra"] else ""))
    fora = [h for h in r["hesitacoes"] if not any(h in f["hesitacoes"] for f in frases)]
    if fora:
        print("\nEntre frases: " + ", ".join(f"{h['tipo']} em {h['tempo']:.2f} s" for h in fora))


def mostrar_silabas(r, de, ate):
    print("tempo   duração  intensidade  altura  oscilação  brilho  palavra")
    for s in r["silabas"]:
        if de <= s["inicio"] < ate:
            oscilacao = "-" if s["oscilacao_semitons"] is None else f"{s['oscilacao_semitons']:.1f} st"
            print(f"{s['inicio']:6.2f}  {s['duracao']:5.2f} s  {s['intensidade_db']:7.1f} dB  {s['altura_hz'] or '-':>4} Hz  "
                  f"{oscilacao:>8}  {s['brilho_db']:6.1f}  {s['palavra'] or ''}")


def main():
    parser = argparse.ArgumentParser(description="Lê a fala sílaba por sílaba e pausa por pausa.")
    parser.add_argument("nome", nargs="?", help="Nome do vídeo (usa o 04-sem-erros)")
    parser.add_argument("--audio", help="Áudio ou vídeo a medir, no lugar do nome")
    parser.add_argument("--transcricao", help="JSON da transcrição desse áudio")
    parser.add_argument("--silabas", type=float, nargs=2, metavar=("DE", "ATE"), help="Mostra cada sílaba deste trecho")
    args = parser.parse_args()
    if args.nome:
        audio = pastas.arquivo_da_etapa(args.nome, pastas.SEM_ERROS)
        transcricao = pastas.arquivo_da_etapa(args.nome, pastas.SEM_ERROS, ".json")
    elif args.audio and args.transcricao:
        audio, transcricao = Path(args.audio), Path(args.transcricao)
    else:
        parser.error("informe o nome do vídeo, ou --audio e --transcricao")
    for arquivo in (audio, transcricao):
        if not arquivo.is_file():
            sys.exit(f"Arquivo não encontrado: {arquivo}")
    palavras = json.loads(transcricao.read_text(encoding="utf-8"))["palavras"]
    if not palavras:
        sys.exit("A transcrição está vazia.")
    try:
        r = medir(fala.carregar_etapa("02-transcrever-audio.py").carregar_audio(audio), palavras)
    except ValueError as erro:
        sys.exit(f"[erro] {erro}")
    mostrar_silabas(r, *args.silabas) if args.silabas else mostrar(r)
    if args.nome:
        destino = pastas.pasta(args.nome, pastas.PROVAS) / "ritmo-fino.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n  -> {destino}")


if __name__ == "__main__":
    main()
