"""Caixa de ferramentas para compor a trilha de uma peça em código (síntese em numpy, sem samples).

Regra: a trilha é composta para a peça. Progressão, timbres, arranjo e andamento são escolhidos para
ela, e a edição cai na grade da música. Nunca acelerar, esticar ou reaproveitar uma música pronta para
caber nos cortes (veja editor/docs/motion/som-e-musica.md).

Uso: cada peça tem o seu videos/<nome>/motion/trilha.py, que importa este módulo, escreve a harmonia e o
arranjo compasso a compasso e chama salvar(). Exemplo completo: editor/motion/exemplos/acabamento-3d/trilha.py

    import sys; from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "editor" / "motion"))
    from compor import *
    g = Grade(bpm=128, compassos=32)            # 60 s, compasso de 1,875 s
    bat = g.faixa()
    for c in range(4, 16):
        for b in range(4):
            por(bat, bumbo(), g.t(c, b))
    ...
    salvar(g, mix, Path(__file__).parent)        # trilha.wav + grade.js (batidas para as animações)

Instrumentos: bumbo, palma, chimbal, shaker, baixo, pluck (arpejo), pad (acorde largo), lead (melodia),
ruido_sobe (riser), impacto, queda. Mix: sidechain, filtro_movel (filtro que abre e fecha no tempo),
gagueira, eco, reverb, energia (ganho por seção) e salvar (limita, normaliza e grava).
"""

import json
import wave
from pathlib import Path

import numpy as np

SR = 48000
_rng = np.random.default_rng(128)


def semente(n):
    """Troca a semente do ruído (bateria, chimbal, fase dos osciladores)."""
    global _rng
    _rng = np.random.default_rng(n)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


class Grade:
    """Andamento fixo. t(compasso, batida) dá o instante em segundos; a peça inteira se marca por ele."""

    def __init__(self, bpm, compassos, cauda=1.0):
        self.bpm, self.compassos = bpm, compassos
        self.bat = 60 / bpm
        self.comp = 4 * self.bat
        self.dur = compassos * self.comp
        self.n = int((self.dur + cauda) * SR)

    def t(self, c, b=0.0):
        return c * self.comp + b * self.bat

    def faixa(self):
        return np.zeros((self.n, 2), np.float32)

    def tempos(self):
        return np.arange(self.n) / SR


def por(dest, som, t, ganho=1.0, pan=0.0):
    """Soma um som (mono ou estéreo) na faixa a partir do instante t."""
    i = int(round(t * SR))
    n = dest.shape[0]
    if i >= n:
        return
    som = som[: n - i]
    if som.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        dest[i:i + len(som), 0] += som * ganho * l * 1.414
        dest[i:i + len(som), 1] += som * ganho * r * 1.414
    else:
        dest[i:i + len(som)] += som * ganho


def tempo(seg):
    return np.arange(int(seg * SR)) / SR


def env(t, a, d):
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)


def serra(f, t, fase=0.0):
    """Dente-de-serra limitada em banda (soma aditiva até abaixo de Nyquist, sem aliasing)."""
    f_ref = float(np.max(f)) if np.ndim(f) else float(f)
    max_k = max(1, min(40, int((SR * 0.44) / max(f_ref, 20.0))))
    ang = 2 * np.pi * (f * t + fase)
    s = np.zeros_like(t, dtype=np.float64)
    for k in range(1, max_k + 1):
        s += ((-1) ** (k + 1)) * np.sin(k * ang) / k
    return (2.0 / np.pi) * s


def quadrada_fase(fase, f_ref):
    """Onda quadrada limitada em banda sobre uma fase acumulada (sem aliasing)."""
    max_k = max(1, min(39, int((SR * 0.44) / max(f_ref, 20.0))))
    ang = 2 * np.pi * fase
    s = np.zeros_like(fase, dtype=np.float64)
    for k in range(1, max_k + 1, 2):
        s += np.sin(k * ang) / k
    return (4.0 / np.pi) * s


def serra_fase(fase, f_ref):
    """Dente-de-serra limitada em banda sobre uma fase acumulada (sem aliasing)."""
    max_k = max(1, min(40, int((SR * 0.44) / max(f_ref, 20.0))))
    ang = 2 * np.pi * fase
    s = np.zeros_like(fase, dtype=np.float64)
    for k in range(1, max_k + 1):
        s += ((-1) ** (k + 1)) * np.sin(k * ang) / k
    return (2.0 / np.pi) * s


def filtro_fft(x, grave=None, agudo=None, ordem=2):
    """Filtro de fase zero: grave = passa-baixa (Hz), agudo = passa-alta (Hz)."""
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(x.shape[0], 1 / SR)
    h = np.ones_like(f)
    if grave:
        h /= np.sqrt(1 + (f / grave) ** (2 * ordem))
    if agudo:
        h /= np.sqrt(1 + (agudo / np.maximum(f, 1e-3)) ** (2 * ordem))
    if x.ndim == 2:
        h = h[:, None]
    return np.fft.irfft(X * h, n=x.shape[0], axis=0).astype(np.float32)


def filtro_movel(x, corte, ordem=2, res=0.0):
    """Passa-baixa com corte que muda no tempo (STFT). corte(t_array) -> Hz. res > 0 dá um pico no corte."""
    J, P = 2048, 512
    jan = np.hanning(J).astype(np.float32)
    f = np.fft.rfftfreq(J, 1 / SR)
    saida = np.zeros_like(x)
    soma = np.zeros(x.shape[0], np.float32)
    for i in range(0, x.shape[0] - J, P):
        c = float(np.asarray(corte(np.array([(i + J / 2) / SR])))[0])
        h = 1 / np.sqrt(1 + (f / c) ** (2 * ordem))
        if res:
            h = h * (1 + res * np.exp(-((f - c) / (0.25 * c)) ** 2))
        bloco = x[i:i + J] * jan[:, None]
        saida[i:i + J] += np.fft.irfft(np.fft.rfft(bloco, axis=0) * h[:, None], n=J, axis=0) * jan[:, None]
        soma[i:i + J] += jan ** 2
    return saida / np.maximum(soma, 1e-3)[:, None]


# ------------------------------------------------------------------ instrumentos
def bumbo(forte=1.0):
    t = tempo(0.45)
    f = 44 + 110 * np.exp(-t * 32)
    corpo = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(t, 0.001, 0.22)
    clique = _rng.standard_normal(len(t)) * np.exp(-t * 400) * 0.25
    return np.tanh((corpo + clique) * 1.6 * forte).astype(np.float32)


def palma():
    t = tempo(0.35)
    r = _rng.standard_normal(len(t))
    e = sum(np.exp(-np.maximum(0, t - d) * 90) * (t >= d) for d in (0, 0.011, 0.022)) + 0.6 * np.exp(-np.maximum(0, t - 0.03) * 14) * (t >= 0.03)
    return filtro_fft((r * e).astype(np.float32), grave=4200, agudo=900) * 0.9


def chimbal(aberto=False):
    t = tempo(0.25 if aberto else 0.05)
    r = _rng.standard_normal(len(t)).astype(np.float32)
    return (filtro_fft(r, agudo=7000, ordem=3) * env(t, 0.001, 0.09 if aberto else 0.014)).astype(np.float32)


def shaker():
    t = tempo(0.09)
    r = _rng.standard_normal(len(t)).astype(np.float32)
    return (filtro_fft(r, agudo=5000, grave=11000) * env(t, 0.02, 0.03)).astype(np.float32)


def baixo(m, dur):
    t = tempo(dur)
    f = hz(m)
    sub = np.sin(2 * np.pi * f / 2 * t)
    cor = filtro_fft((serra(f, t) * 0.35).astype(np.float32), grave=380)
    e = np.minimum(1, t / 0.006) * np.minimum(1, (dur - t) / 0.02)
    return ((sub * 0.8 + cor) * e).astype(np.float32)


def pluck(m, dur=0.4, brilho=1.0):
    """Nota curta: harmônicos que somem mais rápido no agudo (como um filtro que fecha)."""
    t = tempo(dur)
    f = hz(m)
    s = np.zeros(len(t))
    for k in range(1, 30):
        if f * k > 15000:
            break
        s += np.sin(2 * np.pi * f * k * t) / k * np.exp(-t * (6 + 9 * k ** 0.8 / brilho))
    return (s * env(t, 0.002, 0.5) * 0.5).astype(np.float32)


def pad(notas, dur, abre=1.0):
    """Acorde largo: 5 serras desafinadas por nota, abertas em estéreo. abre (0 a 1) clareia o timbre."""
    t = tempo(dur)
    l, r = np.zeros(len(t)), np.zeros(len(t))
    for m in notas:
        for k, d in enumerate((-0.11, -0.05, 0.0, 0.06, 0.12)):
            v = serra(hz(m) * 2 ** (d / 12), t, fase=_rng.random())
            if k % 2:
                l += v
            else:
                r += v
    e = np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.3)
    st = np.stack([l, r], 1).astype(np.float32) * e[:, None].astype(np.float32) * 0.05
    return filtro_fft(st, grave=900 + 3200 * abre)


def lead(m, dur):
    t = tempo(dur)
    f = hz(m)
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1, t / 0.25)
    fase = np.cumsum(f * vib) / SR
    s = serra_fase(fase, f) * 0.5 + quadrada_fase(fase, f) * 0.25
    s = filtro_fft(s.astype(np.float32), grave=3400)
    return (s * env(t, 0.008, 0.9) * np.minimum(1, (dur - t) / 0.03)).astype(np.float32)


def ruido_sobe(seg, f0=400, f1=9000):
    """Riser: ruído com filtro que sobe e volume que cresce até o fim."""
    t = tempo(seg)
    r = _rng.standard_normal((len(t), 2)).astype(np.float32)
    x = filtro_movel(r, lambda tt: f0 * (f1 / f0) ** np.clip(tt / seg, 0, 1), ordem=2, res=1.5)
    return x * ((t / seg) ** 2.2)[:, None].astype(np.float32) * 0.35


def impacto():
    t = tempo(2.2)
    sub = np.sin(2 * np.pi * np.cumsum(30 + 55 * np.exp(-t * 7)) / SR) * env(t, 0.002, 0.7)
    r = _rng.standard_normal(len(t)).astype(np.float32)
    prato = filtro_fft(r, agudo=3000) * env(t, 0.001, 0.6) * 0.35
    return (np.tanh(sub * 1.2) * 0.9 + prato).astype(np.float32)


def queda():
    t = tempo(1.6)
    return (np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 2.2)) / SR) * env(t, 0.01, 0.8) * 0.8).astype(np.float32)


# ------------------------------------------------------------------ mix
def sidechain(g, bumbos, forca=0.65, solta=0.11):
    """Ganho (n, 1) que abre espaço a cada bumbo: multiplique baixo, pad e arpejo por ele."""
    ganho = np.ones(g.n, np.float32)
    tt = g.tempos()
    for k in bumbos:
        i0 = int(k * SR)
        seg = tt[i0:i0 + int(0.35 * SR)] - k
        ganho[i0:i0 + len(seg)] = np.minimum(ganho[i0:i0 + len(seg)], 1 - forca * np.exp(-seg / solta))
    return ganho[:, None]


def gagueira(g, ini, fim, passo_batidas=0.25):
    """Ganho (n, 1) que corta metade de cada passo entre ini e fim (s): a harmonia gagueja."""
    gag = np.ones(g.n, np.float32)
    passo = int(g.bat * passo_batidas * SR)
    for i in range(int(ini * SR), int(fim * SR), passo):
        gag[i + passo // 2:i + passo] = 0.0
    return gag[:, None]


def energia(g, pontos):
    """Ganho (n, 1) por seção: pontos = [(segundos, ganho), ...], interpolado entre eles."""
    ts, gs = zip(*pontos)
    return np.interp(g.tempos(), ts, gs).astype(np.float32)[:, None]


def eco(x, atraso, fb=0.35, mix=0.25):
    """Eco pingue-pongue (alterna os lados a cada repetição)."""
    y = x.copy()
    d = int(atraso * SR)
    ganho = mix
    for k in range(1, 5):
        y[d * k:] += x[:-d * k][:, ::-1] * ganho
        ganho *= fb
    return y


def reverb(x, seg=2.4, mix=0.22):
    L = int(seg * SR)
    t = np.arange(L) / SR
    ir = _rng.standard_normal((L, 2)).astype(np.float32) * np.exp(-t * 3.0)[:, None]
    ir = filtro_fft(ir, grave=6000, agudo=200)
    n = 1 << int(np.ceil(np.log2(x.shape[0] + L)))
    y = np.fft.irfft(np.fft.rfft(x, n, axis=0) * np.fft.rfft(ir, n, axis=0), n, axis=0)[: x.shape[0]]
    y /= np.max(np.abs(y)) + 1e-9
    return (y * np.max(np.abs(x)) * mix).astype(np.float32)


def salvar(g, musica, pasta, apagar=0.6, estilo="composta"):
    """Limpa o grave, apaga nos últimos `apagar` s, satura de leve, normaliza e grava trilha.wav e grade.js."""
    pasta = Path(pasta)
    musica = filtro_fft(musica, agudo=28)
    fim = np.ones(g.n, np.float32)
    a, b = int((g.dur - apagar) * SR), int(g.dur * SR)
    fim[a:b] = np.linspace(1, 0, b - a)
    fim[b:] = 0
    musica = musica * fim[:, None]
    musica = np.tanh(musica * 0.9) / np.tanh(0.9)
    musica *= 0.89 / (np.max(np.abs(musica)) + 1e-9)
    pcm = (musica[: int(g.dur * SR)] * 32767).astype(np.int16)
    with wave.open(str(pasta / "trilha.wav"), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    batidas = [round(k * g.bat, 5) for k in range(g.compassos * 4 + 4)]
    (pasta / "grade.js").write_text(
        "// Batidas da trilha composta para esta peça (trilha.py): andamento fixo.\n"
        f"window.GRADE = {json.dumps({'bpm': g.bpm, 'estilo': estilo, 'batidas': batidas})};\n", encoding="utf-8")
    print(f"  trilha: {g.dur:.2f} s, {g.bpm} BPM, compasso {g.comp:.3f} s -> {pasta / 'trilha.wav'}")
