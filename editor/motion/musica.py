"""Cria uma música de fundo em código (sintetizada, sem samples), no ritmo da edição de motion graphics.

Usado pelo editor/etapas/09-motion-graphics.py --musica. Serve de fundo rápido sob a voz (lo-fi, calmo,
vibrante). Peça em que a música conta (vídeo só de motion, showreel, abertura) ganha trilha composta para
ela com o editor/motion/compor.py e entra pelo --trilha.

Regra: a música nunca é acelerada, desacelerada ou esticada para caber na edição. O andamento é fixo e
a edição cai na grade da música. Recebe o info.json exportado pela cena
(render.mjs --info): a duração, os efeitos sonoros (CUES) e window.MUSICA = {bpm, estilo, tom,
secoes: [[t, energia]], fortes: [t, ...]}.

Como a música acompanha a edição:
  - Grade de batidas com andamento fixo (o bpm_fixo da cena ou o do estilo), alinhada ao primeiro momento forte.
    Um momento forte (troca de cena, impacto) que caia fora da batida vira só um impacto, no tempo
    exato; para cair na batida, a cena usa window.GRADE e posiciona a animação na grade.
  - Seções: a energia (0 = só teclado e pad, 1 = + bateria leve e baixo, 2 = cheia) muda no compasso
    mais próximo de cada mudança da cena; a bateria para na batida anterior a uma subida (respiro).
  - Em cada momento forte, um impacto grave; antes de cada troca de cena, um "riser" de uma batida.
A grade vai para grade.js (window.GRADE = {bpm, batidas}), que as animações usam para cair na batida.

Estilos (ESTILOS): lofi (padrão), calmo, vibrante. A semente muda as variações (bateria, humanização).
"""

import json
import wave
from pathlib import Path

import numpy as np

SR = 48000
NOTAS = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6,
         "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}

# Acordes em semitons a partir de C3 (48); "baixo" a partir de C2 (36). Transpostos pelo tom.
PROGRESSOES = {
    "ii-V-I-vi": [  # Dm9, G13, Cmaj9, Am9
        {"baixo": 2, "notas": [5, 9, 12, 16]}, {"baixo": -5, "notas": [5, 11, 16, 21]},
        {"baixo": 0, "notas": [4, 7, 11, 14]}, {"baixo": -3, "notas": [7, 11, 12, 16]}],
    "IV-I-vi-V": [  # Fmaj9, Cmaj9, Am9, Gsus
        {"baixo": -7, "notas": [9, 12, 16, 19]}, {"baixo": 0, "notas": [4, 7, 11, 14]},
        {"baixo": -3, "notas": [7, 11, 12, 16]}, {"baixo": -5, "notas": [2, 7, 9, 12]}],
    "vi-IV-I-V": [  # Am(add9), Fmaj7, C(add9), G
        {"baixo": -3, "notas": [4, 9, 11, 12]}, {"baixo": -7, "notas": [5, 9, 12, 16]},
        {"baixo": 0, "notas": [4, 7, 12, 14]}, {"baixo": -5, "notas": [2, 7, 11, 14]}],
}

ESTILOS = {
    "lofi": {"bpm": 86, "tom": "F", "progressao": "ii-V-I-vi", "swing": 0.58, "caixa": "snare",
             "brilho": 1.0, "pad": 0.035, "vinil": 1.0, "chimbal": 0.38},
    "calmo": {"bpm": 74, "tom": "D", "progressao": "IV-I-vi-V", "swing": 0.55, "caixa": "aro",
              "brilho": 0.8, "pad": 0.035, "vinil": 0.7, "chimbal": 0.26},
    "vibrante": {"bpm": 100, "tom": "Eb", "progressao": "vi-IV-I-V", "swing": 0.52, "caixa": "palma",
                 "brilho": 1.3, "pad": 0.04, "vinil": 0.4, "chimbal": 0.45},
}
VARIACAO_MAXIMA = 0        # andamento fixo: a música não estica para caber na edição (a edição cai na grade)
DISTANCIA_ANCORA = 3.5     # segundos mínimos entre dois momentos fortes usados para ajustar a grade


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def filtrar(x, grave=None, agudo=None, ordem=2):
    """Filtro de fase zero no domínio da frequência: grave = passa-baixa (Hz), agudo = passa-alta (Hz)."""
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


# ------------------------------------------------------------------------------------------
# Grade de batidas
# ------------------------------------------------------------------------------------------

def montar_grade(fortes, duracao, bpm):
    """Batidas (s) com andamento ajustado para cair nos momentos fortes. A lista começa num 1º tempo
    de compasso (pode começar antes do zero) e vai além do fim do vídeo."""
    p = 60.0 / bpm
    ancoras = []
    for t in sorted(fortes):
        if t < 0.8 or t > duracao - 0.5:
            continue
        if not ancoras or t - ancoras[-1] >= DISTANCIA_ANCORA:
            ancoras.append(t)
    if not ancoras:
        ancoras = [0.0]

    # Antes da primeira âncora: período constante, com a âncora num 1º tempo de compasso.
    a0 = ancoras[0]
    antes = int(np.ceil(a0 / p / 4)) * 4
    batidas = [a0 - k * p for k in range(antes, 0, -1)]
    ultima = a0
    for a in ancoras[1:]:
        gap = a - ultima
        melhor = None
        for n in range(max(1, int(gap / p * 0.85)), int(gap / p * 1.15) + 2):
            desvio = abs(gap / n - p) / p
            if desvio > VARIACAO_MAXIMA + 1e-6:
                continue
            custo = desvio + (0 if n % 4 == 0 else 0.03 if n % 2 == 0 else 0.06)
            if melhor is None or custo < melhor[0]:
                melhor = (custo, n)
        if melhor is None:      # não cabe sem distorcer o andamento: ignora esta âncora
            continue
        n = melhor[1]
        batidas += [ultima + gap * k / n for k in range(n)]
        ultima = a
    k = 0
    while ultima + k * p < duracao + 4 * p:
        batidas.append(ultima + k * p)
        k += 1
    while len(batidas) % 4:
        batidas.append(batidas[-1] + p)
    return np.array(batidas)


# ------------------------------------------------------------------------------------------
# Instrumentos (cada um devolve um trecho mono float32, somado depois no lugar)
# ------------------------------------------------------------------------------------------

class Sons:
    def __init__(self, r, estilo):
        self.r, self.e = r, estilo
        self.cache = {}

    def ruido(self, seg):
        return self.r.standard_normal(int(seg * SR)).astype(np.float32)

    def bumbo(self):
        if "bumbo" not in self.cache:
            t = np.arange(int(0.5 * SR)) / SR
            f = 46 + 110 * np.exp(-t / 0.032)
            corpo = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.17)
            clique = filtrar(self.ruido(0.5), grave=3000) * np.exp(-t / 0.003) * 0.4
            self.cache["bumbo"] = np.tanh(1.4 * (corpo + clique)).astype(np.float32)
        return self.cache["bumbo"]

    def caixa(self):
        tipo = self.e["caixa"]
        if tipo not in self.cache:
            t = np.arange(int(0.45 * SR)) / SR
            if tipo == "aro":       # aro (rimshot) curto e seco
                som = np.sin(2 * np.pi * 1650 * t) * np.exp(-t / 0.012) * 0.7 + filtrar(self.ruido(0.45), 9000, 2500) * np.exp(-t / 0.008)
            elif tipo == "palma":   # palma: três estalos de ruído quase juntos
                env = sum(np.exp(-np.maximum(t - d, 0) / 0.009) * (t >= d) for d in (0, 0.011, 0.022)) + np.exp(-t / 0.12) * 0.5
                som = filtrar(self.ruido(0.45), 7000, 900) * env
            else:                   # caixa de lo-fi: tom + ruído, abafada
                som = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05) * 0.6 + filtrar(self.ruido(0.45), 6500, 1200) * np.exp(-t / 0.10)
            self.cache[tipo] = (som / np.max(np.abs(som))).astype(np.float32)
        return self.cache[tipo]

    def chimbal(self, aberto=False):
        chave = "aberto" if aberto else "chimbal"
        if chave not in self.cache:
            t = np.arange(int(0.4 * SR)) / SR
            som = filtrar(self.ruido(0.4), 11000, 4500) * np.exp(-t / (0.16 if aberto else 0.024))
            self.cache[chave] = (som / np.max(np.abs(som))).astype(np.float32)
        return self.cache[chave]

    def impacto(self):
        if "impacto" not in self.cache:
            t = np.arange(int(1.8 * SR)) / SR
            sub = np.sin(2 * np.pi * np.cumsum(38 + 30 * np.exp(-t / 0.15)) / SR) * np.exp(-t / 0.45)
            corpo = filtrar(self.ruido(1.8), 1100) * np.exp(-t / 0.30) * 0.35
            self.cache["impacto"] = np.tanh(1.2 * (sub + corpo)).astype(np.float32)
        return self.cache["impacto"]

    def riser(self, dur):
        """Ruído que sobe e clareia até o momento forte (termina exatamente no fim)."""
        n = int(dur * SR)
        u = np.linspace(0, 1, n, dtype=np.float32)
        escuro, claro = filtrar(self.ruido(dur), 900), filtrar(self.ruido(dur), 9000, 2500)
        return ((escuro * (1 - u) + claro * u) * u ** 2.2).astype(np.float32)

    def teclado(self, f, dur, vel):
        """Piano elétrico (FM): ataque com brilho que decai, corpo que some devagar."""
        n = int((dur + 0.7) * SR)
        t = np.arange(n) / SR
        indice = (1.8 * self.e["brilho"] * vel) * np.exp(-t / 0.25) + 0.4 * self.e["brilho"]
        som = np.sin(2 * np.pi * f * t + indice * np.sin(2 * np.pi * f * t)) + 0.18 * np.sin(4 * np.pi * f * t) * np.exp(-t / 0.6)
        som += 0.12 * vel * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t / 0.025)     # "tine" do ataque
        env = (1 - np.exp(-t / 0.004)) * np.exp(-t / 1.7)
        env *= np.where(t > dur, np.exp(-(t - dur) / 0.16), 1.0)
        return (som * env * vel).astype(np.float32)

    def pad(self, f, dur):
        n = int((dur + 1.0) * SR)
        t = np.arange(n) / SR
        som = sum(np.sin(2 * np.pi * f * k * t * (1 + 0.0015 * (k % 3 - 1))) / k ** 1.8 for k in range(1, 7))
        env = np.minimum(1, t / 0.7) * np.where(t > dur, np.exp(-(t - dur) / 0.5), 1.0)
        return (som * env).astype(np.float32)

    def baixo(self, f, dur, vel):
        n = int((dur + 0.15) * SR)
        t = np.arange(n) / SR
        som = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
        env = (1 - np.exp(-t / 0.008)) * np.exp(-t / 1.1) * np.where(t > dur, np.exp(-(t - dur) / 0.04), 1.0)
        return (np.tanh(1.6 * som) / np.tanh(1.6) * env * vel).astype(np.float32)


def somar(buf, som, t, ganho=1.0, pan=0.0):
    """Soma um som mono no buffer estéreo a partir de t (s), com pan (-1 esquerda, 1 direita)."""
    i = int(round(t * SR))
    if i >= len(buf) or i + len(som) <= 0:
        return
    a, b = max(0, i), min(len(buf), i + len(som))
    trecho = som[a - i:b - i] * ganho
    buf[a:b, 0] += trecho * np.sqrt((1 - pan) / 2) * 1.414
    buf[a:b, 1] += trecho * np.sqrt((1 + pan) / 2) * 1.414


# ------------------------------------------------------------------------------------------
# Arranjo
# ------------------------------------------------------------------------------------------

def gerar(info, destino_wav, destino_grade, estilo="lofi", semente=7):
    info = json.loads(Path(info).read_text(encoding="utf-8"))
    cena = info.get("MUSICA") or {}
    est = dict(ESTILOS[estilo if estilo in ESTILOS else "lofi"])
    if cena.get("tom"):
        est["tom"] = cena["tom"]
    bpm = float(cena.get("bpm_fixo") or est["bpm"])
    duracao = float(info["duracao"])
    r = np.random.default_rng(semente)
    sons = Sons(r, est)

    cues = info.get("CUES", [])
    fortes = sorted({round(c["t"], 3) for c in cues if c.get("forte")} | set(cena.get("fortes", [])))
    tipos_fortes = {round(c["t"], 3): c["tipo"] for c in cues if c.get("forte")}
    if cena.get("bpm_fixo"):
        # Andamento fixo (vídeo só de motion): a cena já foi desenhada em compassos a partir do zero,
        # então a grade é regular desde o zero, sem se ajustar aos momentos fortes.
        p = 60.0 / bpm
        batidas = np.arange(0, duracao + 4 * p, p)
        batidas = np.append(batidas, batidas[-1] + p * np.arange(1, (-len(batidas)) % 4 + 1))
    else:
        batidas = montar_grade(fortes, duracao, bpm)
    nb = len(batidas)
    compassos = [batidas[i:i + 5] if i + 4 < nb else np.append(batidas[i:i + 4], batidas[i + 3] + 60 / bpm) for i in range(0, nb - 3, 4)]

    # Energia por compasso: cada mudança da cena vai para o compasso que começa mais perto dela.
    secoes = cena.get("secoes") or [[0, 1]]
    inicios = np.array([c[0] for c in compassos])
    energia = np.full(len(compassos), secoes[0][1], dtype=int)
    for t, e in secoes:
        k = int(np.argmin(np.abs(inicios - t)))
        energia[k:] = e
    subidas = {k for k in range(1, len(energia)) if energia[k] > energia[k - 1]}

    total = int((duracao + 1.0) * SR)
    bateria = np.zeros((total, 2), np.float32)
    harmonia = np.zeros((total, 2), np.float32)
    efeitos = np.zeros((total, 2), np.float32)
    tom = NOTAS.get(est["tom"], 5)
    prog = PROGRESSOES[est["progressao"]]
    jit = lambda: r.normal(0, 0.005)          # humanização: ±5 ms
    bumbos = []

    for k, c in enumerate(compassos):
        e = energia[k]
        b = lambda x: c[0] + (c[1] - c[0]) * x if x < 1 else np.interp(x, np.arange(5), c)   # tempo da batida x (fracionária)
        oitavo = lambda j: b(j // 2 + (est["swing"] if j % 2 else 0))                       # colcheia com swing
        acorde = prog[k % len(prog)]
        dur_comp = c[4] - c[0]

        # Pad e teclado
        if est["pad"] > 0:
            for nt in acorde["notas"][:3]:
                somar(harmonia, sons.pad(hz(48 + tom + nt - 12), dur_comp), c[0], est["pad"] * (1.3 if e == 0 else 1.0), pan=0.3 * (nt % 2 * 2 - 1))
        ritmo = {0: [(0, 4.0, 0.55)], 1: [(0, 2.4, 0.6), (2.5, 1.4, 0.42)], 2: [(0, 1.4, 0.65), (1.5, 0.9, 0.45), (2.5, 1.4, 0.5)]}[min(e, 2)]
        for x, dur, vel in ritmo:
            for j, nt in enumerate(acorde["notas"]):
                f = hz(48 + tom + nt)
                somar(harmonia, sons.teclado(f, dur * dur_comp / 4, vel * r.uniform(0.85, 1.0)), b(x) + j * 0.011 + jit(), 0.3, pan=-0.35 + 0.23 * j)
        if e >= 2 and k % 4 == 3:   # fim de frase: arpejo subindo
            for j, nt in enumerate(acorde["notas"]):
                somar(harmonia, sons.teclado(hz(48 + tom + nt + 12), 0.3, 0.35), oitavo(4 + j) + jit(), 0.3, pan=0.3)

        # Baixo
        if e >= 1:
            fb = hz(36 + tom + acorde["baixo"])
            somar(harmonia, sons.baixo(fb, dur_comp * 0.36, 0.9), b(0) + jit(), 0.32)
            somar(harmonia, sons.baixo(fb, dur_comp * 0.2, 0.7), oitavo(5) + jit(), 0.27)
            if e >= 2:
                somar(harmonia, sons.baixo(fb * 2, dur_comp * 0.1, 0.5), oitavo(7) + jit(), 0.16)

        # Bateria (pausa na última batida antes de uma subida de energia: respiro)
        if e >= 1:
            corta = (k + 1) in subidas
            for x, v in [(0, 1.0), (2.5, 0.8)] + ([(1.75, 0.45)] if e >= 2 and r.random() < 0.5 else []):
                if not (corta and x >= 3):
                    tb = b(x) + jit()
                    somar(bateria, sons.bumbo(), tb, 0.62 * v)
                    bumbos.append(tb)
            for x in (1, 3):
                if not (corta and x >= 3):
                    somar(bateria, sons.caixa(), b(x) + jit(), (0.42 if e >= 2 else 0.32), pan=0.05)
            for j in range(8):
                if corta and j >= 6:
                    continue
                vel = (1.0 if j % 2 == 0 else 0.6) * r.uniform(0.75, 1.0) * (1.0 if e >= 2 else 0.7)
                somar(bateria, sons.chimbal(aberto=(e >= 2 and j == 7 and k % 2 == 1)), oitavo(j) + jit(), est["chimbal"] * vel, pan=0.35)
                if e >= 2 and r.random() < 0.25:   # semicolcheia fantasma
                    somar(bateria, sons.chimbal(), (oitavo(j) + oitavo(j + 1)) / 2 if j < 7 else oitavo(j) + 0.08, est["chimbal"] * 0.35, pan=0.4)

    # Momentos fortes: impacto no tempo exato e riser de uma batida antes das trocas de cena.
    for t in fortes:
        if t > duracao:
            continue
        tipo = tipos_fortes.get(round(t, 3), "")
        suave = tipo.startswith("troca_") or tipo == "conclusao"   # já têm o próprio som: impacto discreto
        somar(efeitos, sons.impacto(), t, 0.12 if suave else 0.4)
        if tipo == "whoosh":   # só quando a cena pede o whoosh à mão
            i = int(np.searchsorted(batidas, t))
            dur = float(np.clip(t - batidas[i - 1] if i > 0 else 0.6, 0.35, 0.9))
            somar(efeitos, sons.riser(dur), t - dur, 0.3)

    # Vinil: chiado e estalos bem baixos, contínuos.
    if est["vinil"] > 0:
        chiado = filtrar(r.standard_normal(total).astype(np.float32), 7000, 300) * 0.0035 * est["vinil"]
        harmonia += chiado[:, None]
        estalo = filtrar(np.pad(sons.ruido(0.004) * np.exp(-np.arange(int(0.004 * SR)) / 40), (0, 2048)), 4000)
        for t in np.cumsum(r.exponential(0.18, int(duracao / 0.18 * 1.2))):
            if t < duracao:
                somar(efeitos, estalo, t, 0.03 * est["vinil"] * r.uniform(0.2, 1), pan=r.uniform(-0.6, 0.6))

    # "Bombeamento" leve da harmonia a cada bumbo (sidechain), mistura, tom de fita e limite.
    tt = np.arange(total) / SR
    bomba = np.ones(total, np.float32)
    for tb in bumbos:
        i = int(tb * SR)
        if 0 <= i < total:
            n = min(int(0.35 * SR), total - i)
            bomba[i:i + n] = np.minimum(bomba[i:i + n], 1 - 0.28 * np.exp(-np.arange(n) / SR / 0.11))
    mix = bateria + harmonia * bomba[:, None] + efeitos
    mix = filtrar(mix, grave=7500, agudo=40)   # tom de fita: agudos abafados como num lo-fi
    mix = np.tanh(1.1 * mix / max(1e-6, np.percentile(np.abs(mix), 99.9))) * 0.7
    mix *= 0.89 / max(1e-6, np.max(np.abs(mix)))
    mix = mix[: int((duracao + 0.5) * SR)]

    with wave.open(str(destino_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    Path(destino_grade).write_text(
        "// Batidas da música gerada (editor/motion/musica.py): as animações usam para cair na batida.\n"
        f"window.GRADE = {json.dumps({'bpm': bpm, 'estilo': estilo, 'batidas': [round(float(x), 4) for x in batidas]})};\n",
        encoding="utf-8")
    usadas = sum(1 for t in fortes if np.min(np.abs(batidas - t)) < 0.005)
    print(f"  Música: {estilo}, ~{bpm:.0f} BPM, tom {est['tom']}, {len(compassos)} compassos, energia por seção "
          f"{[int(x) for x in energia[:: max(1, len(energia) // 12)]]}; {usadas}/{len(fortes)} momentos fortes na batida "
          f"-> {destino_wav}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 4:
        sys.exit("Uso: python editor/motion/musica.py info.json trilha.wav grade.js [estilo] [semente]")
    gerar(sys.argv[1], sys.argv[2], sys.argv[3], *(sys.argv[4:5] or ["lofi"]), *(int(x) for x in sys.argv[5:6]))
