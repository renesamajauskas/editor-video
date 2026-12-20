"""Medidas da fala, usadas por 00-montar-tomadas.py e analisar-ritmo.py: volume ao longo do tempo,
onde há voz, onde há pausa e quantas sílabas tem um texto. Tempos em segundos.

O limite entre silêncio e voz é o fundo da gravação mais 9 dB. Um limite mais alto come o começo e o
fim de palavras ditas baixo (aconteceu com +14 dB)."""

import importlib.util
import re
from pathlib import Path

import numpy as np

TAXA = 16000
PASSO = 0.01                # um valor de volume a cada 10 ms
FOLGA_SILENCIO_DB = 9.0     # acima do fundo: abaixo disso é silêncio
NUMEROS = ("zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis "
           "dezessete dezoito dezenove").split()
DEZENAS = ", , vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
CENTENAS = (", cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos").split()
VOGAIS = re.compile(r"[aeiouyáéíóúâêôãõàü]+", re.I)


def carregar_etapa(arquivo):
    """Importa uma etapa pelo nome do arquivo (os nomes com hífen não aceitam import comum)."""
    spec = importlib.util.spec_from_file_location(arquivo.replace("-", "_")[:-3], Path(__file__).with_name(arquivo))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def volume_db(audio):
    """Volume (dB) a cada 10 ms, em janelas de 20 ms."""
    h, j = int(PASSO * TAXA), int(0.02 * TAXA)
    return np.array([20 * np.log10(np.sqrt(np.mean(audio[i:i + j] ** 2)) + 1e-9)
                     for i in range(0, max(1, len(audio) - j), h)])


def tem_voz(db):
    """True em cada passo de 10 ms com voz."""
    return db > np.percentile(db, 10) + FOLGA_SILENCIO_DB


def pausas(voz, inicio=0.0, fim=None, minimo=0.12):
    """Pausas [(início, fim)] de pelo menos `minimo` segundos entre inicio e fim."""
    i, limite = int(inicio / PASSO), len(voz) if fim is None else min(len(voz), int(fim / PASSO))
    achadas = []
    while i < limite:
        if voz[i]:
            i += 1
            continue
        j = i
        while j < limite and not voz[j]:
            j += 1
        if (j - i) * PASSO >= minimo:
            achadas.append((round(i * PASSO, 3), round(j * PASSO, 3)))
        i = j
    return achadas


def por_extenso(n):
    if n < 20:
        return NUMEROS[n]
    if n == 100:
        return "cem"
    if n < 100:
        return DEZENAS[n // 10] + (f" e {NUMEROS[n % 10]}" if n % 10 else "")
    if n < 1000:
        return CENTENAS[n // 100] + (f" e {por_extenso(n % 100)}" if n % 100 else "")
    if n < 1_000_000:
        mil = "mil" if n // 1000 == 1 else f"{por_extenso(n // 1000)} mil"
        return mil + (f" e {por_extenso(n % 1000)}" if n % 1000 else "")
    return " ".join(NUMEROS[int(c)] for c in str(n))


def silabas(palavra):
    """Sílabas aproximadas (grupos de vogais); números por extenso e siglas letra a letra."""
    texto = re.sub(r"(?<=\d)\.(?=\d{3})", "", palavra.strip(".,?!…:;\"'"))
    texto = texto.replace("%", " por cento")
    texto = re.sub(r"\d+", lambda m: f" {por_extenso(int(m.group()))} ", texto)
    total = 0
    for parte in texto.split():
        sigla = len(parte) > 1 and parte.isupper()
        total += len(parte) if sigla else max(1, len(VOGAIS.findall(parte)))
    return max(1, total)
