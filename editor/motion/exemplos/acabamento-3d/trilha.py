"""Trilha composta para o exemplo acabamento-3d, só com código (editor/motion/compor.py).

Exemplo de como compor a música de uma peça: progressão, timbres, arranjo e andamento escolhidos para ela.
128 BPM fixos (compasso = 1,875 s), F# menor, 32 compassos = 60 s. A edição cai na grade desta música;
a música não estica nem acelera para caber em nada.

Uso: python trilha.py  (ou 09-motion-graphics.py <nome> --trilha trilha.py) -> trilha.wav e grade.js aqui.

Mapa (compassos):
  0-4   intro: pad abrindo, arpejo baixo, batida de coração; riser no 3; impacto no 4
  4-8   A: bumbo reto, chimbal no contratempo, baixo, arpejo
  8-12  B: entra palma, shaker e acordes curtos
  12-16 C: cheio + melodia; virada no fim do 15
  16-18 pausa: bateria some, filtro fecha, gagueira no acorde, queda grave, riser
  18-22 drop: tudo, melodia uma oitava acima
  22-26 D: variação do drop
  26-30 recuo: só bumbo e chimbal, pad abre
  30-32 fim: acorde final com impacto e cauda
"""

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
for p in AQUI.parents:  # acha editor/motion/compor.py subindo as pastas (exemplo ou videos/<nome>/motion)
    for cand in (p / "motion", p / "editor" / "motion"):
        if (cand / "compor.py").is_file():
            sys.path.insert(0, str(cand))
            break
    else:
        continue
    break

import numpy as np  # noqa: E402
from compor import (Grade, por, filtro_movel, bumbo, palma, chimbal, shaker, baixo, pluck, pad, lead,  # noqa: E402
                    ruido_sobe, impacto, queda, sidechain, gagueira, energia, eco, reverb, salvar, semente)

semente(128)
g = Grade(bpm=128, compassos=32)
t, BAT, COMP = g.t, g.bat, g.comp

# ---------------------------------------------------------------- harmonia (F# menor: i VI III VII)
ACORDES = [  # notas MIDI do pad, raiz do baixo
    {"notas": [54, 57, 61, 64, 68], "baixo": 42},  # F#m9
    {"notas": [50, 54, 57, 61, 64], "baixo": 38},  # Dmaj9
    {"notas": [57, 61, 64, 68, 71], "baixo": 45},  # Amaj9
    {"notas": [52, 56, 59, 64, 66], "baixo": 40},  # Eadd9
]


def acorde(c):
    return ACORDES[0] if c >= 30 or 16 <= c < 18 else ACORDES[c % 4]


def ha(c, *faixas):
    return any(a <= c < b for a, b in faixas)


# ---------------------------------------------------------------- arranjo
bat, bai, harm, arp, mel, fx = (g.faixa() for _ in range(6))
bumbos = []

for c in range(g.compassos):
    A = acorde(c)
    if ha(c, (4, 16), (18, 30)):           # bumbo reto
        for b in range(4):
            if c == 15 and b == 3:
                continue
            por(bat, bumbo(), t(c, b), 0.95)
            bumbos.append(t(c, b))
    elif ha(c, (1, 4)):                     # coração: dois toques no 1
        por(bat, bumbo(0.6), t(c, 0), 0.5)
        por(bat, bumbo(0.5), t(c, 0.5), 0.35)
    if ha(c, (4, 16), (18, 30)):           # chimbal no contratempo
        for b in range(4):
            por(bat, chimbal(aberto=True), t(c, b + 0.5), 0.22, pan=0.2)
    if ha(c, (8, 16), (18, 26)):
        for b in (1, 3):
            por(bat, palma(), t(c, b), 0.55, pan=-0.05)
        for s in range(16):
            por(bat, shaker(), t(c, s / 4), 0.10 + 0.05 * (s % 2), pan=-0.35)
    if ha(c, (12, 16), (18, 30)):
        for s in range(16):
            if s % 4:
                por(bat, chimbal(), t(c, s / 4), 0.10, pan=0.4)
    if c in (15, 17):                       # viradas: palmas em semicolcheia crescendo
        for s in range(8):
            por(bat, palma(), t(c, 2 + s / 4), 0.18 + 0.06 * s)

    # baixo: colcheias com o grave saindo do caminho do bumbo
    if ha(c, (26, 30)):
        por(bai, baixo(A["baixo"], COMP - 0.05), t(c), 0.16)
    elif ha(c, (4, 16), (18, 26)):
        for k in range(8):
            if c == 15 and k >= 6:
                continue
            m = A["baixo"] + (12 if k in (3, 7) and ha(c, (18, 26)) else 0)
            por(bai, baixo(m, BAT / 2 * 0.92), t(c, k / 2), 0.30 if k % 2 else 0.18)
    elif c >= 30:
        por(bai, baixo(A["baixo"], COMP * 2 - 0.1), t(c), 0.35)

    # pad
    if c < 4:
        por(harm, pad(A["notas"], COMP + 0.3, abre=c / 4), t(c), 1.0)
    elif ha(c, (4, 16), (18, 30)):
        por(harm, pad(A["notas"], COMP + 0.3, abre=0.7 if c < 18 else 1.0), t(c), 0.8)
    elif ha(c, (16, 18)):
        por(harm, pad(A["notas"], COMP + 0.3, abre=0.25), t(c), 1.0)
    elif c == 30:
        por(harm, pad(A["notas"] + [73], COMP * 2 + 1.0, abre=1.0), t(c), 1.1)

    # arpejo em semicolcheias (desenho que sobe e desce duas oitavas)
    if ha(c, (1, 16), (18, 30)):
        ns = sorted(A["notas"][:4])
        desenho = [0, 1, 2, 3, 4, 3, 2, 1] * 2
        for s in range(16):
            i = desenho[s]
            m = ns[i % 4] + 12 * (i // 4) + 12
            por(arp, pluck(m, 0.35, brilho=0.6 + 0.4 * (c >= 8)), t(c, s / 4), 0.16 if c < 4 else 0.22,
                pan=0.3 * np.sin(s * 0.8))

    # acordes curtos no contratempo (parte B e drop)
    if ha(c, (8, 12), (22, 26)):
        for b in (0.5, 1.5, 2.75, 3.5):
            for m in A["notas"][:4]:
                por(harm, pluck(m + 12, 0.22, brilho=1.4), t(c, b), 0.10)

# melodia (motivo de 4 compassos; uma oitava acima no drop)
MOTIVO = [  # (batida no ciclo de 16, nota, duração em batidas)
    (0, 73, 1.5), (1.5, 76, 0.5), (2, 78, 1.0), (3, 76, 1.0),
    (4, 73, 1.0), (5, 71, 1.0), (6, 69, 2.0),
    (8, 73, 1.5), (9.5, 76, 0.5), (10, 81, 1.5), (11.5, 80, 0.5),
    (12, 78, 2.5), (14.5, 76, 0.5), (15, 73, 1.0),
]
for ini, oit, ganho in ((12, 0, 0.30), (18, 12, 0.26), (22, 12, 0.22)):
    for b, m, d in MOTIVO:
        por(mel, lead(m + oit, d * BAT * 0.95), t(ini, b), ganho, pan=0.05)

# efeitos de transição: cada um marca uma troca de cena da animação
por(fx, ruido_sobe(COMP), t(3), 0.9)
por(fx, ruido_sobe(COMP, 600, 12000), t(17), 1.0)
for c in (4, 18, 30):
    por(fx, impacto(), t(c), 0.75)
por(fx, queda(), t(16), 0.8)
por(fx, ruido_sobe(BAT * 2, 2000, 9000), t(11, 2), 0.5)   # antes do 3D do prato
por(fx, ruido_sobe(BAT * 2, 2000, 9000), t(25, 2), 0.5)   # antes do recuo

# ---------------------------------------------------------------- mix
sc = sidechain(g, bumbos)          # o bumbo abre espaço no baixo, pad e arpejo
# pausa (16-18): o filtro fecha e a harmonia gagueja nos dois últimos tempos
harm = filtro_movel(harm, lambda x: np.where((x > t(16)) & (x < t(18)),
                                             380 + 1800 * np.clip((x - t(17)) / COMP, 0, 1), 16000), ordem=2, res=0.8)
harm *= gagueira(g, t(17, 2), t(18))
# intro: o arpejo abre junto com o pad
arp = filtro_movel(arp, lambda x: np.where(x < t(4), 500 + 7000 * np.clip(x / t(4), 0, 1) ** 2, 16000))
arp = eco(arp, BAT * 0.75)
mel = eco(mel, BAT * 0.75, mix=0.2)
# energia por seção: A mais leve, cresce até o drop, o recuo baixa
sec = energia(g, [(0, 1), (t(4), 0.62), (t(8), 0.74), (t(12), 0.86), (t(16), 0.9), (t(18), 1.0),
                  (t(22), 1.0), (t(26), 0.95), (t(26.5), 0.7), (t(30), 0.75)])
musica = (bat * 0.85 + bai * sc) * sec + harm * sc * 0.8 + arp * sc + mel + fx
musica += reverb(harm * sc + arp * sc + mel + bat * 0.15)

salvar(g, musica, AQUI)
