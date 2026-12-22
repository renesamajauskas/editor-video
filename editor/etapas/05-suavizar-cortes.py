"""Suaviza os cortes secos de um vídeo já editado (punch-in/out, micro-crossfade de áudio,
J-cut/L-cut e creep-in) e gera um relatório com cada decisão tomada.

Uso:
    python 05-suavizar-cortes.py meu-video
    python 05-suavizar-cortes.py meu-video --simular
    python 05-suavizar-cortes.py video.mp4 -a analise-cenas.json -o minha_pasta

O vídeo pode ser informado pelo nome (usa videos/<nome>/etapas/04-sem-erros/<nome>.mp4), pela
pasta videos/<nome> ou pelo caminho (veja pastas.py).

Onde ficam as emendas: o vídeo recebido é, em geral, saída do 03-remover-silencios.py ou do
04-remover-erros.py. Cada um deles grava no JSON o campo "cortes_removidos"; este script
encadeia esses JSONs (etapas/03-sem-silencio -> etapas/04-sem-erros) para descobrir em que instante
do vídeo atual existe uma emenda. Use --cortes-json (repetível, na ordem das etapas) para
apontar outros arquivos. Sem nenhum JSON, só a análise (-a) pode informar emendas.

Análise prévia do vídeo (opcional, -a): sem ela, o script mede o vídeo (fundo, movimento e
luz antes/depois de cada emenda). Com ela, os valores informados substituem os medidos:
    {
      "rosto": {"x": 0.5, "y": 0.33},      # opcional: âncora manual dos olhos (desliga a detecção)
      "juncoes": [
        {"tempo": 12.3,                    # segundos, no vídeo recebido (tolerância de 0,25 s)
         "tipo_cena": "mesma_cena",        # "mesma_cena" | "mudanca_cena" | "broll"
         "broll": "entrada",               # só com "broll": "entrada" (L-cut) ou "saida" (J-cut)
         "variacao_fundo": 0.02,           # 0 a 1, diferença do fundo antes/depois da emenda
         "movimento": 0.01,                # 0 a 1, movimento do cenário
         "variacao_luz": 0.01,             # 0 a 1, mudança de iluminação
         "falante_em_tela": true}
      ]
    }
Emendas da análise que não coincidem com nenhuma emenda conhecida são adicionadas.

Árvore de decisão (cada emenda):
  1. Mudança de cena ou B-roll -> J-cut (áudio antecipado) ou L-cut (áudio prolongado), só
     quando as pontas descartadas estão em pausa; escala volta a 100%.
  2. Mesma cena -> micro-crossfade de áudio de 2 a 4 frames (potência constante) e
       a) Punch-in/out (100% <-> 115%, ancorado nos olhos), o padrão;
       b) Jump Cut seco rítmico (mesma escala) se o punch não for viável (trecho curto ou
          falante fora de quadro).
  3. Fundo variando, movimento excessivo ou luz mudando drasticamente: é proibido interpolar
     quadros ou fazer crossfade de imagem. Este script não implementa nenhum dos dois; a
     restrição apenas fica registrada e o resultado é limitado a punch ou jump cut seco.
  4. Trecho com mais de 15 s sem emenda -> Zoom Contínuo Lento linear de 100% a 105%,
     ancorado no rosto; o corte seguinte volta seco a 100%.

Como o vídeo recebido não guarda o material que foi cortado, o crossfade e o J/L-cut não
usam "sobras" (handles): eles consomem alguns frames da pausa junto à emenda, de modo que
imagem e som continuam sincronizados e o vídeo fica poucos frames mais curto por emenda.

São gerados, em videos/<nome>/etapas/05-suavizados (ou -o):
  - <nome>.mp4, o vídeo suavizado;
  - relatorio-transicoes.json, uma lista com tempo_inicio, tempo_fim, estilo_aplicado e motivo
    de cada transição (tempos em segundos do vídeo de saída; o campo "debug" traz os números
    usados na decisão);
  - analise-transicoes.json, as métricas por emenda (medidas ou informadas);
  - filtro-ffmpeg.txt, com --manter-filtro, o grafo de filtros usado.

Requer o FFmpeg no PATH e, para qualquer zoom, mediapipe ou opencv-python (pip install
opencv-python). Sem nenhum dos dois, todos os cortes saem como Jump Cut seco em 100%.

Ancoragem facial: no primeiro quadro de cada clipe (o trecho entre duas emendas; se falhar,
nos 5 seguintes) o rosto é detectado e a linha dos olhos vira o ponto fixo do zoom, então o
falante pode estar descentralizado. Se o rosto não for achado, ou sairia do quadro na escala
pedida, o clipe fica em 100% (Jump Cut seco). O resultado de cada detecção vai para o campo
"deteccao_facial" do relatório. Com --ancora X Y (ou "rosto" na análise) a detecção é
desligada e a âncora informada vale para todos os clipes.
"""

import argparse
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

import desempenho
import pastas

ETAPAS_ANTERIORES = tuple(Path(e).name for e in (pastas.SEM_SILENCIO, pastas.SEM_ERROS))   # ordem do pipeline
NOME_RELATORIO = pastas.NOME_RELATORIO_TRANSICOES
NOME_ANALISE = pastas.NOME_ANALISE_TRANSICOES

# --- escala (punch e creep) ---
ESCALA_PUNCH = 1.15            # escala "alta" da alternância 100% <-> 115%
ESCALA_CREEP = 1.05            # escala final do zoom contínuo
CREEP_MIN_SEGUNDOS = 15.0      # fala contínua acima disso ganha creep-in
PUNCH_DURACAO_MIN = 0.7        # segundos; trecho menor que isso não troca de escala (ritmo)
ANCORA_PADRAO = (0.5, 0.33)    # olhos no terço superior, centralizados
SUPERAMOSTRAGEM_MAX_LARGURA = 1920   # abaixo disso o creep é calculado em 2x (menos tremor)

# --- áudio ---
MICROFADE_MIN = 2              # frames
MICROFADE_MAX = 4
MICROFADE_JL = 2               # frames, na emenda de áudio do J/L-cut
JL_MIN = 3                     # frames; J/L-cut menor que isso não vale a pena
JL_MAX = 8
LIMIAR_FALA_DB = 6.0           # dB acima do ruído de fundo para contar como fala

# --- análise de imagem ---
ANALISE_FPS = 15
ANALISE_LARGURA = 64
ANALISE_JANELA = 0.5           # segundos antes/depois da emenda
BORDA_FUNDO = 0.20             # fração lateral do quadro tratada como "fundo"
LIMITE_FUNDO = 0.06            # variação de fundo acima disso = fundo mudou
LIMITE_MOVIMENTO = 0.03        # movimento do fundo acima disso = excessivo
LIMITE_LUZ = 0.08              # variação de luz acima disso = mudança drástica
LIMITE_CENA = 0.15             # estrutura do fundo e quadro inteiro mudaram acima disso = outra cena
TOLERANCIA_ANALISE = 0.25      # segundos para casar a análise do usuário com uma emenda
TOLERANCIA_BORDA = 0.05        # cortes colados no início/fim do vídeo não geram emenda

PROIBIDOS_COM_RESTRICAO = ("morph cut", "interpolação de quadros", "crossfade de imagem")


# ----------------------------------------------------------------------------------------
# Módulos do pipeline e mídia
# ----------------------------------------------------------------------------------------

def _carregar_modulo(arquivo, apelido):
    """Importa um script do pipeline (o nome tem hífen e começa com número, então não dá para usar import)."""
    caminho = Path(__file__).resolve().parent / arquivo
    spec = importlib.util.spec_from_file_location(apelido, caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


erros = _carregar_modulo("04-remover-erros.py", "remover_erros")   # energia do áudio

FPS_COMUNS = [Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001),
              Fraction(30), Fraction(50), Fraction(60000, 1001), Fraction(60)]


@dataclass
class Midia:
    largura: int
    altura: int
    fps: Fraction
    total_frames: int
    tem_audio: bool


def sondar(video, fps_forcado=None):
    """Lê largura, altura, fps e duração. Vídeos de celular são VFR: o fps é fixado em um valor comum."""
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,width,height,r_frame_rate:format=duration", "-of", "json", str(video)],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-500:])
    dados = json.loads(r.stdout)
    v = next(s for s in dados["streams"] if s["codec_type"] == "video")
    tem_audio = any(s["codec_type"] == "audio" for s in dados["streams"])
    if fps_forcado:
        fps = Fraction(fps_forcado).limit_denominator(1001)
    else:
        bruto = Fraction(v["r_frame_rate"])
        fps = min(FPS_COMUNS, key=lambda f: abs(f - bruto))
    duracao = float(dados["format"]["duration"])
    return Midia(int(v["width"]), int(v["height"]), fps, int(duracao * fps), tem_audio)


# ----------------------------------------------------------------------------------------
# Onde estão as emendas
# ----------------------------------------------------------------------------------------

def ler_cortes(caminho):
    """Lê "cortes_removidos" e "duracao_original" do JSON de uma etapa do pipeline."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    cortes = [(float(c["inicio"]), float(c["fim"])) for c in dados.get("cortes_removidos", [])]
    return cortes, float(dados.get("duracao_original") or 0)


def juncoes_da_etapa(cortes, duracao_original):
    """Emendas criadas por uma etapa, no tempo do vídeo que ela gerou."""
    tempos, removido = [], 0.0
    for inicio, fim in cortes:
        if inicio > TOLERANCIA_BORDA and fim < duracao_original - TOLERANCIA_BORDA:
            tempos.append(inicio - removido)
        removido += fim - inicio
    return tempos


def mapear_tempo(tempo, cortes):
    """Leva uma emenda de uma etapa anterior ao tempo da etapa seguinte (None se foi removida)."""
    removido = 0.0
    for inicio, fim in cortes:
        if inicio - TOLERANCIA_BORDA <= tempo <= fim + TOLERANCIA_BORDA:
            return None
        if fim < tempo:
            removido += fim - inicio
    return tempo - removido


def caminhos_das_etapas(video, explicitos):
    if explicitos:
        return [Path(c) for c in explicitos]
    pasta = video.parent
    if pasta.name in ETAPAS_ANTERIORES:
        nomes = ETAPAS_ANTERIORES[:ETAPAS_ANTERIORES.index(pasta.name) + 1]
        return [pasta.parent / n / f"{pastas.nome_do_video(video)}.json" for n in nomes]
    return [video.with_suffix(".json")]


def juncoes_do_pipeline(video, explicitos):
    """Tempos (s) das emendas do vídeo, encadeando os JSONs das etapas anteriores."""
    tempos = []
    for caminho in caminhos_das_etapas(video, explicitos):
        if not caminho.is_file():
            print(f"  [aviso] JSON de cortes não encontrado (ignorado): {caminho}")
            continue
        cortes, duracao_original = ler_cortes(caminho)
        tempos = [m for m in (mapear_tempo(t, cortes) for t in tempos) if m is not None]
        tempos += juncoes_da_etapa(cortes, duracao_original)
        print(f"  Cortes lidos de {caminho.parent.name}/{caminho.name}: {len(cortes)}")
    return sorted(tempos)


# ----------------------------------------------------------------------------------------
# Análise do vídeo (imagem)
# ----------------------------------------------------------------------------------------

def carregar_quadros_cinza(video, midia):
    """Quadros pequenos em tons de cinza (0 a 1) a ANALISE_FPS: (n, altura, largura)."""
    altura = max(2, int(round(ANALISE_LARGURA * midia.altura / midia.largura)))
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an",
         "-vf", f"fps={ANALISE_FPS},scale={ANALISE_LARGURA}:{altura}:flags=area,format=gray",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-500:])
    quadros = np.frombuffer(r.stdout, dtype=np.uint8)
    return quadros.reshape(-1, altura, ANALISE_LARGURA).astype(np.float32) / 255


def medir_juncao(quadros, tempo):
    """Compara os ~0,5 s antes e depois da emenda. Valores de 0 a 1."""
    k = int(round(tempo * ANALISE_FPS))
    j = max(2, int(ANALISE_JANELA * ANALISE_FPS))
    antes, depois = quadros[max(0, k - j):k], quadros[k:k + j]
    if len(antes) < 2 or len(depois) < 2:
        return {"variacao_fundo": 0.0, "variacao_estrutura": 0.0, "movimento": 0.0,
                "variacao_luz": 0.0, "variacao_total": 0.0}
    borda = max(1, int(quadros.shape[2] * BORDA_FUNDO))

    def fundo(q):
        return np.concatenate([q[:, :, :borda], q[:, :, -borda:]], axis=2)

    fa, fd = fundo(antes), fundo(depois)
    movimento = (np.abs(np.diff(fa, axis=0)).mean() + np.abs(np.diff(fd, axis=0)).mean()) / 2
    ma, md = np.median(fa, 0), np.median(fd, 0)
    return {
        "variacao_fundo": float(np.abs(ma - md).mean()),
        # como a anterior, mas sem a luz média: separa "outra cena" de "mesma cena que escureceu"
        "variacao_estrutura": float(np.abs((ma - ma.mean()) - (md - md.mean())).mean()),
        "movimento": float(movimento),
        "variacao_luz": float(abs(fa.mean() - fd.mean())),
        "variacao_total": float(np.abs(np.median(antes, 0) - np.median(depois, 0)).mean()),
    }


def classificar_cena(metricas):
    """Muda de cena quando a estrutura do fundo e o quadro inteiro mudaram muito (luz sozinha não basta)."""
    if metricas["variacao_estrutura"] > LIMITE_CENA and metricas["variacao_total"] > LIMITE_CENA:
        return "mudanca_cena"
    return "mesma_cena"


def analisar_juncoes(video, midia, tempos):
    """Métricas e classificação de cada emenda, medidas no próprio vídeo."""
    if not tempos:
        return []
    quadros = carregar_quadros_cinza(video, midia)
    analises = []
    for tempo in tempos:
        metricas = medir_juncao(quadros, tempo)
        analises.append({
            "tempo": round(tempo, 3),
            "tipo_cena": classificar_cena(metricas),
            "falante_em_tela": True,
            "fonte": "medido",
            **{k: round(v, 4) for k, v in metricas.items()},
        })
    return analises


def aplicar_analise_externa(analises, dados, tempos_conhecidos):
    """Mistura a análise do usuário: sobrescreve valores e acrescenta emendas desconhecidas."""
    for item in dados.get("juncoes", []):
        tempo = float(item["tempo"])
        alvo = min(analises, key=lambda a: abs(a["tempo"] - tempo), default=None)
        if alvo is None or abs(alvo["tempo"] - tempo) > TOLERANCIA_ANALISE:
            alvo = {"tempo": round(tempo, 3), "tipo_cena": "mesma_cena", "falante_em_tela": True,
                    "variacao_fundo": 0.0, "movimento": 0.0, "variacao_luz": 0.0,
                    "variacao_total": 0.0, "fonte": "analise"}
            analises.append(alvo)
        alvo.update({k: v for k, v in item.items() if k != "tempo"})
        alvo["fonte"] = "analise"
    analises.sort(key=lambda a: a["tempo"])
    return analises


@dataclass
class Deteccao:
    """Resultado da busca do rosto no começo de um clipe (âncora do punch e do creep)."""
    sucesso: bool
    backend: str = ""
    frame: int = -1                    # frame (do vídeo de entrada) em que o rosto foi achado
    ancora: tuple = None               # (x, y) dos olhos, fração do quadro
    caixa: tuple = None                # (x0, y0, x1, y1), fração do quadro
    motivo: str = ""                   # por que falhou (ou observação)

    def como_dict(self):
        return {
            "sucesso": self.sucesso,
            "biblioteca": self.backend,
            "frame_analisado": self.frame,
            "ancora": None if not self.ancora else {"x": round(self.ancora[0], 4), "y": round(self.ancora[1], 4)},
            "caixa_rosto": None if not self.caixa else dict(zip(("x0", "y0", "x1", "y1"), (round(c, 4) for c in self.caixa))),
            "motivo": self.motivo,
        }


def rosto_cabe(rosto, escala):
    """O rosto inteiro continua visível depois do zoom ancorado nos olhos?"""
    if escala <= 1.0:
        return True
    ax, ay = rosto.ancora
    x0, y0 = ax * (1 - 1 / escala), ay * (1 - 1 / escala)
    cx0, cy0, cx1, cy1 = rosto.caixa
    folga = 0.005
    return cx0 >= x0 + folga and cy0 >= y0 + folga and cx1 <= x0 + 1 / escala - folga and cy1 <= y0 + 1 / escala - folga


class DetectorFacial:
    """Acha o rosto em poucos quadros do início de um clipe, com mediapipe ou OpenCV.

    mediapipe (se instalado) dá a linha dos olhos direto; o OpenCV usa cascatas Haar de rosto
    de frente e de perfil (também espelhado) e estima os olhos a 40% da altura da caixa.
    """
    LARGURA = 640
    QUADROS_TENTADOS = 6   # o primeiro quadro do clipe e os seguintes, se ele falhar (piscada, borrão)

    def __init__(self, video, midia, manual=None):
        self.video, self.midia, self.manual = video, midia, manual
        self.backend, self._mp, self._cv, self._cascatas = None, None, None, []
        if manual:
            self.backend = "manual"
            return
        try:
            import mediapipe as mp
            self._mp = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.5)
            self.backend = "mediapipe"
            return
        except Exception:
            self._mp = None
        try:
            import cv2
        except ImportError:
            return
        if not hasattr(cv2, "CascadeClassifier"):   # OpenCV 5 não traz mais as cascatas Haar
            return
        self._cv = cv2
        for nome in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
            c = cv2.CascadeClassifier(cv2.data.haarcascades + nome)
            if not c.empty():
                self._cascatas.append((nome.split("_")[1].replace(".xml", ""), c))
        self.backend = "opencv-haar" if self._cascatas else None

    @property
    def disponivel(self):
        return self.backend is not None

    def _quadros(self, frame):
        m = self.midia
        altura = int(round(self.LARGURA * m.altura / m.largura / 2)) * 2
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{float(frame / m.fps):.4f}", "-i", str(self.video), "-an",
             "-frames:v", str(self.QUADROS_TENTADOS), "-vf", f"scale={self.LARGURA}:{altura},format=rgb24",
             "-f", "rawvideo", "-"],
            capture_output=True,
        )
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
        return np.frombuffer(r.stdout, dtype=np.uint8).reshape(-1, altura, self.LARGURA, 3)

    def _achar(self, quadro):
        """(ancora, caixa, rotulo) no quadro RGB, ou None."""
        h, w = quadro.shape[:2]
        if self._mp is not None:
            res = self._mp.process(quadro)
            if not res.detections:
                return None
            d = max(res.detections, key=lambda x: x.score[0])
            b = d.location_data.relative_bounding_box
            olhos = d.location_data.relative_keypoints[:2]
            ancora = (float(np.mean([k.x for k in olhos])), float(np.mean([k.y for k in olhos])))
            return ancora, (b.xmin, b.ymin, b.xmin + b.width, b.ymin + b.height), "mediapipe"
        cv2 = self._cv
        cinza = cv2.cvtColor(quadro, cv2.COLOR_RGB2GRAY)
        tamanho = (w // 8, w // 8)
        for rotulo, cascata in self._cascatas:
            for espelhar in ((False, True) if rotulo == "profileface" else (False,)):
                img = cv2.flip(cinza, 1) if espelhar else cinza
                rostos = cascata.detectMultiScale(img, 1.1, 5, minSize=tamanho)
                if len(rostos):
                    x, y, rw, rh = max(rostos, key=lambda f: f[2] * f[3])
                    if espelhar:
                        x = w - x - rw
                    ancora = ((x + rw / 2) / w, (y + 0.40 * rh) / h)
                    return ancora, (x / w, y / h, (x + rw) / w, (y + rh) / h), f"opencv-haar-{rotulo}"
        return None

    def detectar(self, frame):
        if self.manual:
            return Deteccao(True, "manual", frame, self.manual, None, "âncora informada pelo usuário")
        if not self.disponivel:
            return Deteccao(False, "", frame, motivo="nenhuma biblioteca de visão instalada (mediapipe ou opencv-python)")
        try:
            quadros = self._quadros(frame)
        except Exception as erro:
            return Deteccao(False, self.backend, frame, motivo=f"falha ao ler o quadro: {erro}")
        for i, quadro in enumerate(quadros):
            achado = self._achar(quadro)
            if achado:
                ancora, caixa, rotulo = achado
                caixa = tuple(float(np.clip(c, 0, 1)) for c in caixa)
                ancora = (float(np.clip(ancora[0], 0, 1)), float(np.clip(ancora[1], 0, 1)))
                obs = "" if i == 0 else f"rosto achado só no {i + 1}º quadro do clipe"
                return Deteccao(True, rotulo, frame + i, ancora, caixa, obs)
        return Deteccao(False, self.backend, frame, motivo=f"rosto não detectado nos {len(quadros)} primeiros quadros do clipe")


# ----------------------------------------------------------------------------------------
# Decisão
# ----------------------------------------------------------------------------------------

@dataclass
class Decisao:
    """Escolha para uma emenda (sem a escala, que depende da sequência de emendas)."""
    modo: str                  # "fala" (mesma cena) ou "cena" (mudança de cena / B-roll)
    corte: str = "seco"        # "seco", "jcut" ou "lcut"
    n: int = 0                 # frames de deslocamento áudio/vídeo (J/L-cut)
    d: int = 0                 # frames de crossfade de áudio
    visual: str = "punch"      # "punch", "jump" ou "reset" (volta a 100% em cena nova)
    restricoes: list = field(default_factory=list)
    motivos: list = field(default_factory=list)


@dataclass
class Emenda:
    indice: int
    frame: int                 # posição no vídeo de entrada
    analise: dict
    decisao: Decisao = None
    escala_antes: float = 1.0
    escala_depois: float = 1.0
    pontos: dict = field(default_factory=dict)   # aae, abs, vae, vbs (frames do vídeo de entrada)
    fallback: str = ""         # preenchido quando o rosto não foi achado e a escala voltou a 100%


def restricoes_da_cena(a):
    """Rótulos das condições que proíbem interpolação e crossfade de imagem."""
    rest = []
    if a["variacao_fundo"] > LIMITE_FUNDO:
        rest.append(f"variação de fundo ({a['variacao_fundo']:.3f})")
    if a["movimento"] > LIMITE_MOVIMENTO:
        rest.append(f"movimento excessivo no cenário ({a['movimento']:.3f})")
    if a["variacao_luz"] > LIMITE_LUZ:
        rest.append(f"mudança drástica de iluminação ({a['variacao_luz']:.3f})")
    return rest


class Audio:
    """Consultas ao volume do áudio (dB por 10 ms) em torno das emendas."""

    def __init__(self, energia, limiar):
        self.energia, self.limiar = energia, limiar

    def nivel(self, t0, t1):
        passo = erros.PASSO_ENERGIA
        a = max(0, int(t0 / passo))
        b = min(len(self.energia), max(a + 1, int(math.ceil(t1 / passo))))
        if a >= len(self.energia):
            return -120.0
        return float(np.percentile(self.energia[a:b], 90))

    def quieto(self, t0, t1):
        return self.nivel(t0, t1) <= self.limiar


def maior_pausa(audio, tempo, fps, lado):
    """Maior n (JL_MIN a JL_MAX) tal que n frames ao lado da emenda estão em pausa; 0 se nenhum."""
    for n in range(JL_MAX, JL_MIN - 1, -1):
        dt = n / fps
        t0, t1 = (tempo - dt, tempo) if lado == "antes" else (tempo, tempo + dt)
        if audio.quieto(t0, t1):
            return n
    return 0


def decidir_cena(emenda, audio, fps):
    """J-cut ou L-cut em mudança de cena/B-roll, se o áudio permitir."""
    a, tempo = emenda.analise, float(emenda.frame / fps)
    dec = Decisao(modo="cena", visual="reset", d=MICROFADE_JL)
    n_j = maior_pausa(audio, tempo, fps, "antes")    # J-cut descarta o final do áudio anterior
    n_l = maior_pausa(audio, tempo, fps, "depois")   # L-cut descarta o começo do áudio seguinte
    desejo = {"entrada": "lcut", "saida": "jcut"}.get(a.get("broll"))
    viaveis = {"jcut": n_j, "lcut": n_l}
    if desejo and viaveis[desejo]:
        dec.corte = desejo
        origem = f"B-roll ({a['broll']}) pede {'L' if desejo == 'lcut' else 'J'}-cut"
    elif max(viaveis.values()) >= JL_MIN:
        dec.corte = "jcut" if n_j >= n_l else "lcut"
        origem = f"mudança de cena; {'J' if dec.corte == 'jcut' else 'L'}-cut tem a pausa mais longa"
    else:
        dec.corte = "seco"
        dec.motivos.append(
            "Mudança de cena, mas não há pausa no áudio junto à emenda para separar som e imagem "
            "sem cortar fala: mantido corte seco com microfade de áudio"
        )
        return dec
    dec.n = viaveis[dec.corte]
    if dec.corte == "jcut":
        dec.motivos.append(
            f"{origem}: o áudio da cena nova entra {dec.n} frames antes da imagem "
            f"(os {dec.n} frames finais do áudio anterior estavam em pausa)"
        )
    else:
        dec.motivos.append(
            f"{origem}: o áudio da cena anterior segue {dec.n} frames sobre a imagem nova "
            f"(os {dec.n} frames iniciais do áudio seguinte estavam em pausa)"
        )
    return dec


def decidir_fala(emenda, audio, fps, frames_depois):
    """Micro-crossfade de áudio + punch (ou jump cut) em corte de fala na mesma cena."""
    a, tempo = emenda.analise, float(emenda.frame / fps)
    dec = Decisao(modo="fala")
    dt = MICROFADE_MAX / fps
    quieto_a, quieto_b = audio.quieto(tempo - dt, tempo), audio.quieto(tempo, tempo + dt)
    dec.d = MICROFADE_MAX if quieto_a and quieto_b else MICROFADE_MAX - 1 if quieto_a or quieto_b else MICROFADE_MIN
    dec.motivos.append(
        f"Microfade de áudio de {dec.d} frames (potência constante) para remover o clique da emenda "
        f"({'pausa dos dois lados' if dec.d == MICROFADE_MAX else 'pausa em um dos lados' if dec.d > MICROFADE_MIN else 'emenda no meio da fala'})"
    )
    dec.restricoes = restricoes_da_cena(a)
    motivo_jump = None
    if not a.get("falante_em_tela", True):
        motivo_jump = "falante fora de quadro (sem rosto para ancorar o reenquadramento)"
    elif frames_depois / fps < PUNCH_DURACAO_MIN:
        motivo_jump = f"trecho seguinte de {frames_depois / fps:.2f}s é curto demais para trocar de escala sem parecer defeito"
    if motivo_jump:
        dec.visual = "jump"
        dec.motivos.insert(0, f"Punch descartado: {motivo_jump}; mantido Jump Cut seco rítmico na escala atual")
    else:
        dec.visual = "punch"
        dec.motivos.insert(0, "Corte seco de fala na mesma cena com falante em tela e câmera fixa: "
                              "alternância de escala mascara o salto temporal")
    if dec.restricoes:
        dec.motivos.append(
            "Evitado crossfade/interpolação de imagem por " + ", ".join(dec.restricoes)
            + "; usado estritamente " + ("Punch-in/out" if dec.visual == "punch" else "Jump Cut seco")
        )
    return dec


def limitar_ao_orcamento(dec, orcamento):
    """Reduz crossfade e deslocamento J/L para caber nos trechos vizinhos (curtos)."""
    if dec.n + dec.d <= orcamento:
        return
    antes = (dec.corte, dec.n, dec.d)
    while dec.n + dec.d > orcamento and dec.d > 0:
        dec.d -= 1
        if dec.d < MICROFADE_MIN:
            dec.d = 0
    if dec.n + dec.d > orcamento:
        dec.n = max(0, orcamento - dec.d)
        if dec.n < JL_MIN:
            dec.n, dec.corte = 0, "seco"
    dec.motivos.append(
        f"Parâmetros reduzidos ({antes[0]} n={antes[1]} d={antes[2]} -> {dec.corte} n={dec.n} d={dec.d}) "
        "porque o trecho vizinho é curto"
    )


def pontos_da_emenda(frame, corte, n, d):
    """Frames de entrada onde terminam/começam áudio e vídeo de cada lado da emenda.

    Sincronia: o que se descarta do vídeo (vbs - vae) é igual ao que se descarta do áudio
    (abs - aae + d, pois o crossfade sobrepõe d frames).
    """
    if corte == "lcut":
        return {"aae": frame, "abs": frame + n, "vae": frame - n - d, "vbs": frame}
    if corte == "jcut":
        return {"aae": frame - n, "abs": frame, "vae": frame, "vbs": frame + n + d}
    return {"aae": frame, "abs": frame, "vae": frame - d, "vbs": frame}


# ----------------------------------------------------------------------------------------
# Plano
# ----------------------------------------------------------------------------------------

@dataclass
class Segmento:
    indice: int
    v_ini: int                 # frames do vídeo de entrada
    v_fim: int
    a_ini: int
    a_fim: int
    escala_ini: float = 1.0
    escala_fim: float = 1.0
    tempo_saida: float = 0.0   # início no vídeo de saída (s)
    rosto: Deteccao = None     # rosto achado no primeiro quadro do clipe
    fallback: str = ""         # escala desejada (punch ou creep) cancelada, com o motivo
    fallback_creep: bool = False

    @property
    def ancora(self):
        return self.rosto.ancora if self.rosto and self.rosto.sucesso else None

    @property
    def creep(self):
        return self.escala_fim != self.escala_ini

    @property
    def frames(self):
        return self.v_fim - self.v_ini


@dataclass
class Plano:
    midia: Midia
    emendas: list
    segmentos: list
    detector: str
    parametros: dict


def planejar(midia, analises, audio, detector, parametros):
    """Decide cada emenda, atribui escalas e calcula os pontos de corte de áudio e vídeo."""
    fps, total = midia.fps, midia.total_frames
    frames = [int(round(a["tempo"] * fps)) for a in analises]
    emendas = [Emenda(i, f, a) for i, (f, a) in enumerate(zip(frames, analises))]
    limites = [0] + frames + [total]
    comprimento = [limites[i + 1] - limites[i] for i in range(len(limites) - 1)]
    creep_frames = parametros["creep_segundos"] * fps

    for e in emendas:
        e.decisao = (decidir_cena(e, audio, fps) if e.analise["tipo_cena"] in ("mudanca_cena", "broll")
                     else decidir_fala(e, audio, fps, comprimento[e.indice + 1]))
        orcamento = max(0, min(comprimento[e.indice], comprimento[e.indice + 1]) // 2 - 1)
        limitar_ao_orcamento(e.decisao, orcamento)
        d = e.decisao
        e.pontos = pontos_da_emenda(e.frame, d.corte, d.n, d.d)

    segmentos = []
    for k in range(len(emendas) + 1):
        v_ini = 0 if k == 0 else emendas[k - 1].pontos["vbs"]
        v_fim = total if k == len(emendas) else emendas[k].pontos["vae"]
        a_ini = 0 if k == 0 else emendas[k - 1].pontos["abs"]
        a_fim = total if k == len(emendas) else emendas[k].pontos["aae"]
        segmentos.append(Segmento(k, v_ini, v_fim, a_ini, a_fim))

    for s in segmentos:
        s.rosto = detector.detectar(s.v_ini)
    atribuir_escalas(segmentos, emendas, creep_frames, parametros)
    tempo = 0
    for s in segmentos:
        s.tempo_saida = float(Fraction(tempo) / fps)
        tempo += s.frames
    return Plano(midia, emendas, segmentos, detector.backend or "nenhum", parametros)


def atribuir_escalas(segmentos, emendas, creep_frames, parametros):
    """Alternância 100% <-> 115% nos punches; creep em blocos longos; retorno seco a 100%.

    Toda escala acima de 100% exige o rosto achado no primeiro quadro do clipe e inteiro dentro do
    enquadramento ampliado; senão o clipe fica em 100% (Jump Cut seco).
    """
    alta, creep = parametros["escala_punch"], parametros["escala_creep"]
    ultima_fixa = 1.0          # escala "fixa" que a alternância usa como referência
    apos_creep = False
    for s in segmentos:
        if s.indice == 0:
            e = None
            escala = 1.0
        else:
            e = emendas[s.indice - 1]
            dec = e.decisao
            if dec.visual == "reset" or apos_creep:
                escala = 1.0
            elif dec.visual == "punch":
                escala = alta if ultima_fixa == 1.0 else 1.0
            else:
                escala = ultima_fixa
        if s.frames >= creep_frames:
            motivo = motivo_sem_rosto(s, creep)
            if motivo:
                s.fallback, s.fallback_creep = motivo, True
                s.escala_ini = s.escala_fim = 1.0
            else:
                s.escala_ini, s.escala_fim = 1.0, creep
            ultima_fixa, apos_creep = 1.0, True
        else:
            if escala > 1.0:
                motivo = motivo_sem_rosto(s, escala)
                if motivo:
                    s.fallback, escala = motivo, 1.0
            s.escala_ini = s.escala_fim = escala
            ultima_fixa, apos_creep = escala, False
        if e:
            e.escala_antes = segmentos[s.indice - 1].escala_fim
            e.escala_depois = s.escala_ini
            e.fallback = s.fallback


def motivo_sem_rosto(segmento, escala):
    """Por que o clipe não pode ser ampliado até `escala` (string vazia se pode)."""
    r = segmento.rosto
    if not r.sucesso:
        return r.motivo
    if r.caixa and not rosto_cabe(r, escala):
        return f"o rosto sairia do quadro com {round(escala * 100)}% (muito perto da borda)"
    return ""


def garantir_regra_restricao(plano):
    """Confere que nenhuma emenda restrita usa método fora de punch/jump seco/J-L."""
    for e in plano.emendas:
        estilo = estilo_visual(e).lower()
        for proibido in PROIBIDOS_COM_RESTRICAO:
            if e.decisao.restricoes and proibido in estilo:
                raise AssertionError(f"Emenda {e.indice}: '{proibido}' é proibido com restrição de cena")


# ----------------------------------------------------------------------------------------
# Relatório
# ----------------------------------------------------------------------------------------

def pct(escala):
    return f"{round(escala * 100)}%"


def estilo_visual(e):
    d = e.decisao
    if d.modo == "cena":
        base = {"jcut": f"J-Cut ({d.n} frames)", "lcut": f"L-Cut ({d.n} frames)",
                "seco": "Corte Seco"}[d.corte]
        return base + (f" com retorno a {pct(e.escala_depois)}" if e.escala_antes != e.escala_depois else "")
    if e.fallback and not e.decisao.visual == "reset":
        return "Jump Cut Seco em 100% (fallback: rosto não detectado)"
    if e.escala_depois > e.escala_antes:
        return f"Punch-in {pct(e.escala_depois)}"
    if e.escala_depois < e.escala_antes:
        return f"Punch-out {pct(e.escala_depois)}"
    return "Jump Cut Seco"


def montar_relatorio(plano):
    fps, segmentos = plano.midia.fps, plano.segmentos
    quadro = float(1 / fps)
    entradas = []
    audio_fim = 0          # frames de áudio já colocados na linha do tempo (descontando crossfades)
    for s in segmentos:
        audio_fim += s.a_fim - s.a_ini
        if s.indice == len(segmentos) - 1:
            break
        e = plano.emendas[s.indice]
        d = e.decisao
        v_emenda = float(Fraction(segmentos[s.indice + 1].tempo_saida).limit_denominator(10**6))
        a_ini = float((audio_fim - d.d) / fps)
        a_fim = float(audio_fim / fps)
        audio_fim -= d.d
        inicio = min(v_emenda, a_ini if d.d else v_emenda)
        fim = max(v_emenda, a_fim if d.d else v_emenda)
        if d.corte == "jcut":
            inicio = min(inicio, v_emenda - d.n / fps)
        elif d.corte == "lcut":
            fim = max(fim, v_emenda + d.n / fps)
        if fim - inicio < quadro:
            fim = inicio + quadro
        estilo = estilo_visual(e)
        if d.d:
            estilo += f" + Microfade de Áudio ({d.d} frames, potência constante)"
        motivo = ". ".join(d.motivos)
        if segmentos[s.indice].creep and e.escala_depois == 1.0:
            motivo += ". Regra do Zoom Contínuo Lento: o corte seguinte volta seco a 100%"
        seg_depois = segmentos[s.indice + 1]
        if seg_depois.fallback:
            cancelado = ("Zoom Contínuo Lento (100-105%)" if seg_depois.fallback_creep
                         else f"Punch-in {pct(plano.parametros['escala_punch'])}")
            motivo += f". {cancelado} cancelado: {seg_depois.fallback}; fallback para Jump Cut seco em 100%"
        entradas.append({
            "tempo_inicio": round(inicio, 3),
            "tempo_fim": round(fim, 3),
            "estilo_aplicado": estilo,
            "motivo": motivo,
            "deteccao_facial": seg_depois.rosto.como_dict(),
            "debug": {
                "emenda": e.indice,
                "tempo_emenda_entrada": e.analise["tempo"],
                "tempo_emenda_saida": round(v_emenda, 3),
                "tipo_cena": e.analise["tipo_cena"],
                "metricas": {k: e.analise[k] for k in
                             ("variacao_fundo", "movimento", "variacao_luz", "variacao_total") if k in e.analise},
                "fonte_da_analise": e.analise.get("fonte"),
                "restricoes": d.restricoes,
                "proibidos": list(PROIBIDOS_COM_RESTRICAO) if d.restricoes else [],
                "escala_antes": e.escala_antes,
                "escala_depois": e.escala_depois,
                "corte": d.corte,
                "frames_deslocamento": d.n,
                "frames_crossfade": d.d,
                "pontos_entrada_frames": e.pontos,
            },
        })
    for s in segmentos:
        if s.creep:
            fim = s.tempo_saida + float(s.frames / fps)
            entradas.append({
                "tempo_inicio": round(s.tempo_saida, 3),
                "tempo_fim": round(fim, 3),
                "estilo_aplicado": f"Zoom Contínuo Lento ({round(s.escala_ini * 100)}-{pct(s.escala_fim)})",
                "motivo": (f"Bloco de fala contínua de {s.frames / fps:.1f}s sem cortes secos (limite "
                           f"{plano.parametros['creep_segundos']:.0f}s): zoom linear quase imperceptível "
                           "para manter o dinamismo, ancorado no rosto; o corte seguinte volta seco a 100%"),
                "deteccao_facial": s.rosto.como_dict(),
                "debug": {"segmento": s.indice, "frames": s.frames},
            })
    entradas.sort(key=lambda x: (x["tempo_inicio"], x["tempo_fim"]))
    return entradas


def imprimir_tabela(entradas):
    for x in entradas:
        print(f"  {x['tempo_inicio']:8.3f}s -> {x['tempo_fim']:8.3f}s  {x['estilo_aplicado']}")
        print(f"      {x['motivo']}")


# ----------------------------------------------------------------------------------------
# Renderização (FFmpeg)
# ----------------------------------------------------------------------------------------

def par(valor):
    """Arredonda para número par (exigência do yuv420p)."""
    return max(2, int(round(valor / 2)) * 2)


def filtro_zoom(s, plano):
    """Filtro de escala de um segmento, ancorado nos olhos (a âncora não se mexe na tela)."""
    m = plano.midia
    ax, ay = s.ancora or (0.5, 0.5)   # sem âncora o segmento nunca é ampliado
    w, h = m.largura, m.altura
    if not s.creep and s.escala_ini == 1.0:
        return "null"
    if not s.creep:
        cw, ch = par(w / s.escala_ini), par(h / s.escala_ini)
        x0, y0 = round(ax * (w - cw)), round(ay * (h - ch))
        return f"crop={cw}:{ch}:{x0}:{y0},scale={w}:{h}:flags=lanczos"
    # creep: a escala cresce linearmente com o tempo do segmento
    k = 2 if w <= SUPERAMOSTRAGEM_MAX_LARGURA else 1
    kw, kh = w * k, h * k
    duracao = float(s.frames / m.fps)
    ganho = s.escala_fim - s.escala_ini
    z = f"({s.escala_ini}+{ganho}*t/{duracao:.6f})"
    partes = []
    if k > 1:
        partes.append(f"scale={kw}:{kh}:flags=bicubic")
    partes.append(
        f"scale=w='trunc({kw}*{z}/2)*2':h='trunc({kh}*{z}/2)*2':eval=frame:flags=bicubic"
    )
    partes.append(f"crop={kw}:{kh}:x='{ax}*(in_w-{kw})':y='{ay}*(in_h-{kh})'")
    if k > 1:
        partes.append(f"scale={w}:{h}:flags=lanczos")
    return ",".join(partes)


def montar_filtro(plano):
    fps, segs, emendas = plano.midia.fps, plano.segmentos, plano.emendas
    n = len(segs)
    fps_txt = f"{fps.numerator}/{fps.denominator}"
    divisao = f",split={n}" if n > 1 else ""
    linhas = [f"[0:v]fps={fps_txt},setpts=PTS-STARTPTS{divisao}" + "".join(f"[s{i}]" for i in range(n))]
    for s in segs:
        linhas.append(
            f"[s{s.indice}]trim=start_frame={s.v_ini}:end_frame={s.v_fim},setpts=PTS-STARTPTS,"
            f"{filtro_zoom(s, plano)},setsar=1[v{s.indice}]"
        )
    linhas.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vc];[vc]{desempenho.FILTRO_COR_BT709}[v]")

    if plano.midia.tem_audio:
        linhas.append(f"[0:a]asplit={n}" + "".join(f"[b{i}]" for i in range(n)) if n > 1
                      else "[0:a]anull[b0]")
        for s in segs:
            t_ini, t_fim = float(s.a_ini / fps), float(s.a_fim / fps)
            dur = max(0.0, t_fim - t_ini)
            # Microfade nas pontas quando a emenda vizinha caiu para d=0 (evita estalo no concat puro).
            precisa_in = s.indice > 0 and emendas[s.indice - 1].decisao.d == 0
            precisa_out = s.indice < len(emendas) and emendas[s.indice].decisao.d == 0
            fades = ""
            if precisa_in and dur > 0.004:
                fades += f",afade=t=in:d={min(0.008, dur / 3):.4f}"
            if precisa_out and dur > 0.004:
                fd = min(0.008, dur / 3)
                fades += f",afade=t=out:st={max(0.0, dur - fd):.4f}:d={fd:.4f}"
            linhas.append(
                f"[b{s.indice}]atrim=start={t_ini:.6f}:end={t_fim:.6f},"
                f"asetpts=PTS-STARTPTS{fades}[a{s.indice}]"
            )
        atual = "a0"
        for e in emendas:
            prox, saida = f"a{e.indice + 1}", f"x{e.indice}"
            d = e.decisao.d
            if d:
                linhas.append(f"[{atual}][{prox}]acrossfade=d={float(d / fps):.6f}:c1=qsin:c2=qsin[{saida}]")
            else:
                linhas.append(f"[{atual}][{prox}]concat=n=2:v=0:a=1[{saida}]")
            atual = saida
        linhas.append(f"[{atual}]anull[a]")
    return ";\n".join(linhas)


def renderizar(video, plano, destino, args):
    filtro = montar_filtro(plano)
    with tempfile.TemporaryDirectory() as pasta_tmp:
        script = Path(pasta_tmp) / "filtro.txt"
        script.write_text(filtro, encoding="utf-8")
        if args.manter_filtro:
            (destino.parent / "filtro-ffmpeg.txt").write_text(filtro, encoding="utf-8")
        comando = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(video),
                   "-/filter_complex", str(script), "-map", "[v]"]
        if plano.midia.tem_audio:
            comando += ["-map", "[a]"]
        comando += desempenho.flags_video("intermediario", crf=args.crf)
        if plano.midia.tem_audio:
            comando += desempenho.flags_audio("intermediario")
        if args.limite:
            comando += ["-t", str(args.limite)]
        comando += ["-movflags", "+faststart", str(destino)]
        return subprocess.run(comando).returncode == 0


# ----------------------------------------------------------------------------------------
# Execução
# ----------------------------------------------------------------------------------------

def processar(video, args, pasta_saida):
    midia = sondar(video, args.fps)
    print(f"  {midia.largura}x{midia.altura} a {float(midia.fps):.3f} fps, {midia.total_frames} frames")

    externa = json.loads(Path(args.analise).read_text(encoding="utf-8")) if args.analise else {}
    tempos = juncoes_do_pipeline(video, args.cortes_json)
    tempos = [t for t in tempos if t < midia.total_frames / midia.fps - 0.05]
    analises = analisar_juncoes(video, midia, tempos)
    analises = aplicar_analise_externa(analises, externa, tempos)
    print(f"  {len(analises)} emenda(s) a suavizar")

    energia = erros.carregar_energia(video) if midia.tem_audio else np.full(1, -120.0)
    audio = Audio(energia, erros.limiar_de_som(energia, LIMIAR_FALA_DB))

    manual = tuple(args.ancora) if args.ancora else (
        (float(externa["rosto"]["x"]), float(externa["rosto"]["y"])) if "rosto" in externa else None)
    detector = DetectorFacial(video, midia, manual)
    if manual:
        print(f"  Âncora manual (olhos): x={manual[0]:.2f} y={manual[1]:.2f}; detecção facial desligada")
    elif detector.disponivel:
        print(f"  Detecção facial: {detector.backend}")
    else:
        print("  [aviso] Nem mediapipe nem opencv-python instalados: sem rosto não há punch nem zoom, "
              "e todos os cortes saem como Jump Cut seco em 100%.\n"
              "          Instale com: pip install opencv-python  (ou mediapipe)")

    parametros = {"escala_punch": args.escala_punch, "escala_creep": args.escala_creep,
                  "creep_segundos": args.creep_segundos}
    plano = planejar(midia, analises, audio, detector, parametros)
    garantir_regra_restricao(plano)
    relatorio = montar_relatorio(plano)

    frames_saida = sum(s.frames for s in plano.segmentos)
    print(f"  Duração: {midia.total_frames / midia.fps:.2f}s -> {frames_saida / midia.fps:.2f}s")
    imprimir_tabela(relatorio)

    pasta_saida.mkdir(parents=True, exist_ok=True)
    (pasta_saida / NOME_RELATORIO).write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    (pasta_saida / NOME_ANALISE).write_text(json.dumps(analises, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  -> {pasta_saida / NOME_RELATORIO}")
    if args.simular:
        print("  [simulação] o vídeo não foi gerado.")
        return True

    destino = pasta_saida / f"{pastas.nome_do_video(video)}.mp4"
    if not renderizar(video, plano, destino, args):
        raise RuntimeError("O FFmpeg falhou ao gerar o vídeo (use --manter-filtro para depurar o filtro).")
    print(f"  -> {destino}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Suaviza os cortes secos de um vídeo (punch-in/out, microfade, J/L-cut, creep-in)."
    )
    parser.add_argument(
        "video", help="Nome do vídeo, pasta videos/<nome> ou vídeo já cortado "
                      "(com o nome: videos/<nome>/etapas/04-sem-erros/<nome>.mp4)",
    )
    parser.add_argument("-a", "--analise", help="JSON com a análise prévia do vídeo (opcional)")
    parser.add_argument(
        "--cortes-json", action="append",
        help="JSON com 'cortes_removidos' de uma etapa; repita na ordem das etapas (padrão: encadeia "
             "etapas/03-sem-silencio e etapas/04-sem-erros)",
    )
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/<nome>/etapas/05-suavizados)")
    parser.add_argument("--simular", action="store_true",
                        help="Só decide e grava o relatório; não gera o vídeo")
    parser.add_argument("--fps", type=float, help="Força o fps (padrão: valor comum mais próximo do vídeo)")
    parser.add_argument("--ancora", type=float, nargs=2, metavar=("X", "Y"),
                        help="Posição dos olhos como fração do quadro (ex.: 0.78 0.34); desliga a "
                             "detecção facial e vale para todos os clipes")
    parser.add_argument("--escala-punch", type=float, default=ESCALA_PUNCH,
                        help=f"Escala do punch-in (padrão: {ESCALA_PUNCH})")
    parser.add_argument("--escala-creep", type=float, default=ESCALA_CREEP,
                        help=f"Escala final do creep-in (padrão: {ESCALA_CREEP})")
    parser.add_argument("--creep-segundos", type=float, default=CREEP_MIN_SEGUNDOS,
                        help=f"Fala contínua mínima para o creep-in (padrão: {CREEP_MIN_SEGUNDOS})")
    parser.add_argument("--crf", type=int, default=17, help="Qualidade do vídeo intermediário (padrão: 17)")
    parser.add_argument("--limite", type=float, help="Gera só os primeiros N segundos (para testar)")
    parser.add_argument("--manter-filtro", action="store_true",
                        help="Salva o grafo de filtros do FFmpeg na pasta de saída")
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")
    video = pastas.resolver(args.video, pastas.SEM_ERROS)
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")
    if args.analise and not Path(args.analise).is_file():
        sys.exit(f"Análise não encontrada: {args.analise}")
    nome = pastas.nome_do_video(video)
    pasta_saida = Path(args.saida) if args.saida else pastas.pasta(nome, pastas.SUAVIZADOS)

    print(f"Suavizando cortes de: {video.name} ({nome})")
    try:
        processar(video, args, pasta_saida)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
