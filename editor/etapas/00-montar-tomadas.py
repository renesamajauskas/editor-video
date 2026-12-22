"""Monta o original.mp4 de um vídeo gravado em várias tomadas. Substitui as etapas 03 e 04: depois
dela, siga direto para a 05.

Uso:
    python 00-montar-tomadas.py <nome> --preparar "C:/pasta/das/gravacoes"
    python 00-montar-tomadas.py <nome> --simular
    python 00-montar-tomadas.py <nome> --ouvir
    python 00-montar-tomadas.py <nome>

  --preparar PASTA  tira o áudio de cada gravação, transcreve e escreve partes/transcricao.md, com as
                    falas numeradas e os tempos, para escolher os trechos. Não copia as gravações.
  --simular         só mostra os pontos de corte e a duração
  --ouvir           gera provas/montagem.m4a (só o som, em segundos), transcreve a prova e avisa as
                    palavras que sumiram. Conferir SEMPRE antes de montar o vídeo, que é demorado.
  (sem opção)       monta o vídeo

A IA escreve videos/<nome>/montagem.json:
    {
      "originais": "C:/pasta/das/gravacoes",      # gravado pelo --preparar
      "trechos": [
        {"fonte": "IMG_01", "inicio": 0.7, "fim": 12.85, "texto": "Aquele meu paciente..."},
        {"fonte": "IMG_02", "inicio": 4.1, "fim": 9.0, "exato": "fim", "velocidade": 1.05},
        {"pausa": 0.4}                             # último quadro parado e silêncio
      ],
      "ritmo": {                                   # opcional; "ritmo": {} já usa os valores padrão
        "pausa_ideia": 0.14, "pausa_frase": 0.26, "pausa_emenda": 0.22,
        "cortes": [["IMG_01", 7.19, 7.45, "aí"]],             # tirar de dentro de um trecho
        "impacto": [["IMG_01", 7.3, 0.5, "antes da revelação"]],  # pausa que fica maior de propósito
        "inserir": [["IMG_02", 5.12, 0.45, "antes de 'mas sim'"]], # pausa onde a pessoa não fez
        "velocidades": [["IMG_01", 0.6, 7.0, 1.10]]           # voz no mesmo tom
      }
    }
Os tempos são sempre os da gravação de origem. "exato" ("inicio", "fim" ou "ambos") usa o tempo como
está; sem ele, o corte vai para o ponto mais silencioso do vão entre as palavras e nunca entra numa.

Com "ritmo", as pausas dentro dos trechos são encurtadas (nunca esticadas) para os valores acima; as de
"impacto" ficam com a duração pedida. Só troca de tomada e palavra cortada contam como emenda para a
etapa 05: encurtar uma pausa não ganha zoom.

Saídas: original.mp4 (1080x1920, 30 qps, cor SDR; HDR de celular é convertido),
etapas/00-montagem.json (as peças e as emendas) e, em etapas/04-sem-erros/, o vídeo e a transcrição
que as etapas 05 a 09 esperam. Uma montagem que já existe não é apagada: original.mp4 vira
original-anterior.mp4.

Requer o FFmpeg no PATH (com zscale, para HDR) e os pacotes da etapa 02.
"""

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

import fala
import pastas

FPS = 30
LARGURA, ALTURA = 1080, 1920
TAXA_VIDEO = 48000
RAIO_AJUSTE = 0.2             # quanto o ponto de corte pode andar, em segundos
MICROFADE = 0.012             # evita estalo na emenda
PAUSAS_PADRAO = {"pausa_ideia": 0.14, "pausa_frase": 0.26, "pausa_emenda": 0.22}
TOLERANCIA_PAUSA = 0.03       # diferença menor que isto não compensa um corte
ALCANCE_IMPACTO = 0.3         # distância entre o tempo informado e a pausa de verdade
PECA_MINIMA = 0.2             # silêncio menor que isto viraria um pulo de poucos quadros
DISTANCIA_EMENDAS = 0.6       # emendas mais juntas que isto contam como uma só para a etapa 05
TRANSFERENCIAS_HDR = {"arib-std-b67", "smpte2084"}
HDR_PARA_SDR = (f"zscale=w={LARGURA}:h={ALTURA}:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
QUALIDADE = ["-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p"]


def rodar(comando, texto=True):
    r = subprocess.run(comando, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(comando[0]).name} falhou:\n{r.stderr.decode(errors='replace')[-800:]}")
    return r.stdout.decode(errors="replace") if texto else r.stdout


class Tomadas:
    """Áudio, voz e transcrição de cada gravação, carregados uma vez."""

    def __init__(self, pasta_partes, originais):
        self.partes, self.originais = Path(pasta_partes), Path(originais) if originais else None
        self.transcrever = fala.carregar_etapa("02-transcrever-audio.py")
        self._audios, self._vozes, self._palavras = {}, {}, {}

    def caminho_audio(self, fonte):
        return self.partes / pastas.AUDIO / f"{fonte}.mp3"

    def audio(self, fonte):
        if fonte not in self._audios:
            if not self.caminho_audio(fonte).is_file():
                raise ValueError(f"não achei o áudio da tomada {fonte} em {self.partes / pastas.AUDIO} (rode --preparar)")
            self._audios[fonte] = self.transcrever.carregar_audio(self.caminho_audio(fonte))
        return self._audios[fonte]

    def voz(self, fonte):
        if fonte not in self._vozes:
            self._vozes[fonte] = fala.tem_voz(fala.volume_db(self.audio(fonte)))
        return self._vozes[fonte]

    def palavras(self, fonte):
        if fonte not in self._palavras:
            arquivo = self.partes / pastas.TRANSCRICOES / f"{fonte}.json"
            if not arquivo.is_file():
                raise ValueError(f"não achei a transcrição da tomada {fonte} (rode --preparar)")
            self._palavras[fonte] = json.loads(arquivo.read_text(encoding="utf-8"))["palavras"]
        return self._palavras[fonte]

    def video(self, fonte):
        achados = [p for p in sorted(self.originais.glob(f"{fonte}.*")) if p.suffix.lower() in pastas.EXTENSOES_VIDEO] \
            if self.originais else []
        if not achados:
            raise ValueError(f"não achei o vídeo da tomada {fonte} em {self.originais}")
        return achados[0]


# ----------------------------------------------------------------------------------------
# Preparação: áudio e transcrição das tomadas
# ----------------------------------------------------------------------------------------

def preparar(nome, originais):
    videos = sorted(p for p in originais.iterdir() if p.suffix.lower() in pastas.EXTENSOES_VIDEO)
    if not videos:
        raise ValueError(f"nenhum vídeo em {originais}")
    repetidos = {v.stem for v in videos if sum(o.stem == v.stem for o in videos) > 1}
    if repetidos:
        raise ValueError(f"há gravações com o mesmo nome: {', '.join(sorted(repetidos))}")
    partes = pastas.pasta(nome, pastas.PARTES)
    audios = partes / pastas.AUDIO
    audios.mkdir(parents=True, exist_ok=True)
    for v in videos:
        print(f"  Áudio de {v.name}")
        rodar(["ffmpeg", "-y", "-v", "error", "-i", str(v), "-vn", "-af", "aresample=async=1:first_pts=0",
               "-acodec", "libmp3lame", "-q:a", "2", str(audios / f"{v.stem}.mp3")])
    etapa02 = Path(__file__).with_name("02-transcrever-audio.py")
    subprocess.run([sys.executable, str(etapa02)] + [str(audios / f"{v.stem}.mp3") for v in videos], check=True)

    linhas, n = ["# Falas das tomadas", "", "Tempos em segundos, na gravação de origem.", ""], 0
    for v in videos:
        arquivo = partes / pastas.TRANSCRICOES / f"{v.stem}.json"
        if not arquivo.is_file():
            raise RuntimeError(f"a tomada {v.stem} não foi transcrita (veja o erro acima)")
        linhas += [f"## {v.stem}", ""]
        for frase in frases(json.loads(arquivo.read_text(encoding="utf-8"))["palavras"]):
            n += 1
            linhas.append(f"{n}. [{frase[0]['inicio']:.2f} a {frase[-1]['fim']:.2f}] "
                          + " ".join(p["palavra"] for p in frase))
        linhas.append("")
    (partes / "transcricao.md").write_text("\n".join(linhas), encoding="utf-8")

    montagem = pastas.pasta_do_video(nome) / pastas.NOME_MONTAGEM
    dados = json.loads(montagem.read_text(encoding="utf-8")) if montagem.is_file() else {"trechos": []}
    dados = {**dados, "originais": originais.resolve().as_posix()}
    montagem.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(videos)} tomada(s), {n} fala(s): {partes / 'transcricao.md'}\nEscreva os trechos em {montagem}")


def frases(palavras):
    """Agrupa as palavras em falas: fim de frase ou pausa de 0,6 s."""
    grupo, grupos = [], []
    for i, p in enumerate(palavras):
        grupo.append(p)
        seguinte = palavras[i + 1]["inicio"] if i + 1 < len(palavras) else None
        if p["palavra"][-1] in ".?!" or seguinte is None or seguinte - p["fim"] >= 0.6:
            grupos.append(grupo)
            grupo = []
    return grupos


# ----------------------------------------------------------------------------------------
# Pontos de corte
# ----------------------------------------------------------------------------------------

def janela_de_ajuste(palavras, t, no_inicio):
    """Limita o ajuste ao vão entre palavras, para o corte nunca entrar numa palavra."""
    de, ate = t - RAIO_AJUSTE, t + RAIO_AJUSTE
    if no_inicio:
        i = next((i for i, p in enumerate(palavras) if p["inicio"] >= t - 0.05), None)
        if i is not None:
            ate = min(ate, palavras[i]["inicio"])
            if i > 0:
                de = max(de, palavras[i - 1]["fim"])
    else:
        anteriores = [i for i, p in enumerate(palavras) if p["fim"] <= t + 0.05]
        if anteriores:
            i = anteriores[-1]
            de = max(de, palavras[i]["fim"])
            if i + 1 < len(palavras):
                ate = min(ate, palavras[i + 1]["inicio"])
    return de, ate


def ponto_silencioso(tomadas, fonte, t, no_inicio):
    de, ate = janela_de_ajuste(tomadas.palavras(fonte), t, no_inicio)
    if ate - de < 0.03:
        return round(t, 3)
    audio, largura = tomadas.audio(fonte), int(0.02 * fala.TAXA)
    melhor, menor = t - 0.01, float("inf")
    for k in np.arange(max(0, de), ate, 0.01):
        i = int(k * fala.TAXA)
        if i + largura > len(audio):
            break
        energia = float(np.sqrt(np.mean(audio[i:i + largura] ** 2)))
        if energia < menor - 1e-6 or (abs(energia - menor) < 1e-6 and abs(k - t) < abs(melhor - t)):
            menor, melhor = energia, float(k)
    return round(melhor + 0.01, 3)


def peca(fonte, a, b, texto="", velocidade=1.0, emenda=True):
    return {"fonte": fonte, "inicio": round(a, 3), "fim": round(b, 3), "texto": texto,
            "velocidade": velocidade, "emenda": emenda}


def ler_trechos(dados, tomadas):
    """Trechos do montagem.json já com o ponto de corte definitivo."""
    pecas = []
    for n, t in enumerate(dados.get("trechos", []), 1):
        if "pausa" in t:
            if not pecas:
                raise ValueError("a montagem não pode começar com uma pausa")
            pecas.append({"pausa": float(t["pausa"]), "emenda": True})
            continue
        fonte, a, b, exato = t["fonte"], float(t["inicio"]), float(t["fim"]), t.get("exato", "")
        if exato not in ("", "inicio", "fim", "ambos"):
            raise ValueError(f'trecho {n}: "exato" aceita "inicio", "fim" ou "ambos"')
        duracao = len(tomadas.audio(fonte)) / fala.TAXA
        if not 0 <= a < b <= duracao + 0.05:
            raise ValueError(f"trecho {n}: {a} a {b} não cabe em {fonte} ({duracao:.2f} s)")
        if exato not in ("inicio", "ambos"):
            a = ponto_silencioso(tomadas, fonte, a, True)
        if exato not in ("fim", "ambos"):
            b = ponto_silencioso(tomadas, fonte, b, False)
        if b - a < 1 / FPS:
            raise ValueError(f"trecho {n}: ficou sem duração depois do ajuste ({a} a {b})")
        pecas.append(peca(fonte, a, b, t.get("texto", ""), float(t.get("velocidade", 1.0))))
    if not pecas:
        raise ValueError('montagem.json sem "trechos"')
    return pecas


# ----------------------------------------------------------------------------------------
# Ritmo: pausas com intenção e velocidade por trecho
# ----------------------------------------------------------------------------------------

def aplicar_ritmo(pecas, ritmo, tomadas):
    alvos = {**PAUSAS_PADRAO, **{k: v for k, v in ritmo.items() if k in PAUSAS_PADRAO}}
    cortes, inserir = ritmo.get("cortes", []), ritmo.get("inserir", [])
    impactos, velocidades = ritmo.get("impacto", []), ritmo.get("velocidades", [])
    usados = set()

    def impacto(fonte, a, b):
        for i, (f, t, duracao, *_) in enumerate(impactos):
            if f == fonte and a - ALCANCE_IMPACTO <= t <= b + ALCANCE_IMPACTO:
                usados.add(("impacto", i))
                return duracao
        return None

    def velocidade(p, t):
        return next((v for f, a, b, v, *_ in velocidades if f == p["fonte"] and a <= t < b), p["velocidade"])

    def fim_de_frase(fonte, t):
        antes = [w for w in tomadas.palavras(fonte) if w["fim"] <= t + 0.3 and w["inicio"] < t]
        return bool(antes) and antes[-1]["palavra"][-1] in ".?!"

    novas = []
    for p in pecas:
        if "pausa" in p:
            novas.append(p)
            continue
        fonte, faixas = p["fonte"], [(p["inicio"], p["fim"])]
        for i, (f, x, y, *_) in enumerate(cortes):
            if f == fonte:
                for a, b in list(faixas):
                    if a < x < y < b:
                        usados.add(("cortes", i))
                        k = faixas.index((a, b))
                        faixas[k:k + 1] = [(a, x), (y, b)]
        for i, (f, t, duracao, *_) in enumerate(inserir):
            if f == fonte:
                for faixa in list(faixas):
                    if faixa[0] != "pausa" and faixa[0] < t < faixa[1]:
                        usados.add(("inserir", i))
                        k = faixas.index(faixa)
                        faixas[k:k + 1] = [(faixa[0], t), ("pausa", duracao), (t, faixa[1])]
        emenda = p["emenda"]
        anterior = None
        for faixa in faixas:
            if faixa[0] == "pausa":
                novas.append({"pausa": faixa[1], "emenda": True})
                anterior = faixa
                continue
            a, b = faixa
            if anterior:          # palavra cortada ou volta de uma pausa inserida: troca de imagem de verdade
                emenda = True
            inicio = a
            for s, f in fala.pausas(tomadas.voz(fonte), a + 0.05, b - 0.05):
                alvo = impacto(fonte, s, f) or (alvos["pausa_frase"] if fim_de_frase(fonte, s) else alvos["pausa_ideia"])
                if f - s > alvo + TOLERANCIA_PAUSA:
                    corte = s + alvo / 2
                    novas.append(peca(fonte, inicio, corte, p["texto"], velocidade(p, (inicio + corte) / 2), emenda))
                    emenda, inicio = False, f - alvo / 2
            novas.append(peca(fonte, inicio, b, p["texto"], velocidade(p, (inicio + b) / 2), emenda))
            emenda, anterior = False, faixa

    for chave, lista in (("cortes", cortes), ("inserir", inserir)):
        for i, item in enumerate(lista):
            if (chave, i) not in usados:
                print(f"  [aviso] ritmo.{chave}: {item} não cai dentro de nenhum trecho e foi ignorado")
    aparar_emendas(novas, alvos["pausa_emenda"], impacto, tomadas)
    for i, item in enumerate(impactos):
        if ("impacto", i) not in usados:
            print(f"  [aviso] ritmo.impacto: não há pausa perto de {item}; use \"inserir\" se quiser criar uma")
    return descartar_migalhas(novas, tomadas)


def aparar_emendas(pecas, alvo_padrao, impacto, tomadas):
    """Na troca de trecho, o fim de um e o começo do outro somam a pausa alvo."""
    for antes, depois in zip(pecas, pecas[1:]):
        if not depois["emenda"] or "pausa" in antes or "pausa" in depois:
            continue
        voz = tomadas.voz(antes["fonte"])[int(antes["inicio"] / fala.PASSO):int(antes["fim"] / fala.PASSO)]
        cauda = (len(voz) if not voz.any() else int(np.argmax(voz[::-1]))) * fala.PASSO
        voz = tomadas.voz(depois["fonte"])[int(depois["inicio"] / fala.PASSO):int(depois["fim"] / fala.PASSO)]
        cabeca = (len(voz) if not voz.any() else int(np.argmax(voz))) * fala.PASSO
        alvo = (impacto(antes["fonte"], antes["fim"] - 0.1, antes["fim"] + 0.1)
                or impacto(depois["fonte"], depois["inicio"] - 0.1, depois["inicio"] + 0.1) or alvo_padrao)
        excesso = cauda + cabeca - alvo
        if excesso > TOLERANCIA_PAUSA:
            tira = min(max(0.0, cauda - alvo / 2), excesso)
            antes["fim"] = round(antes["fim"] - tira, 3)
            depois["inicio"] = round(depois["inicio"] + min(max(0.0, cabeca - alvo / 2), excesso - tira), 3)


def descartar_migalhas(pecas, tomadas):
    """Tira silêncios curtíssimos; a peça seguinte herda a marca de emenda."""
    restantes, herda = [], False
    for p in pecas:
        if "pausa" not in p:
            voz = tomadas.voz(p["fonte"])[int(p["inicio"] / fala.PASSO):int(p["fim"] / fala.PASSO)]
            duracao = p["fim"] - p["inicio"]
            if duracao <= 0.05 or (duracao < PECA_MINIMA and not voz.any()):
                herda = herda or p["emenda"]
                continue
        if herda:
            p["emenda"], herda = True, False
        restantes.append(p)
    return restantes


# ----------------------------------------------------------------------------------------
# Som e imagem
# ----------------------------------------------------------------------------------------

def na_grade(segundos):
    """Duração em quadros inteiros: som e imagem de cada peça ficam iguais e nada dessincroniza."""
    return max(1, round(segundos * FPS)) / FPS


def duracao_da_peca(p):
    return na_grade(p["pausa"] if "pausa" in p else (p["fim"] - p["inicio"]) / p["velocidade"])


def filtro_de_som(p):
    # Calcula o fade-out sobre a duração já alinhada à grade de quadros (duracao_da_peca),
    # garantindo que o -t nunca trunque o afade=t=out antes de terminar.
    duracao = duracao_da_peca(p)
    fade = min(MICROFADE, duracao / 2)
    tempo = f"atempo={p['velocidade']:.4f}," if abs(p["velocidade"] - 1) > 1e-3 else ""
    return f"{tempo}afade=t=in:d={fade:.4f},afade=t=out:st={max(0, duracao - fade):.4f}:d={fade:.4f}"


def som_da_montagem(pecas, tomadas):
    pedacos = []
    for p in pecas:
        d = duracao_da_peca(p)
        if "pausa" in p:
            pedacos.append(np.zeros(round(d * fala.TAXA), dtype=np.float32))
            continue
        bruto = rodar(["ffmpeg", "-v", "error", "-ss", str(p["inicio"]), "-to", str(p["fim"]),
                       "-i", str(tomadas.caminho_audio(p["fonte"])), "-af", f"{filtro_de_som(p)},apad",
                       "-t", f"{d:.6f}", "-f", "f32le", "-ac", "1", "-ar", str(fala.TAXA), "-"], texto=False)
        pedacos.append(np.frombuffer(bruto, dtype=np.float32))
    return np.concatenate(pedacos)


def filtro_de_imagem(video):
    """Corta para 9:16 no centro, converte HDR para SDR quando precisa e deixa em 1080x1920."""
    transferencia = rodar(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=color_transfer", "-of", "csv=p=0", str(video)]).strip().strip(",")
    recorte = (f"crop=w='min(iw,ih*{LARGURA}/{ALTURA})':h='min(ih,iw*{ALTURA}/{LARGURA})'")
    if transferencia in TRANSFERENCIAS_HDR:
        return f"{recorte},{HDR_PARA_SDR},setsar=1"
    return f"{recorte},scale={LARGURA}:{ALTURA}:flags=lanczos,setsar=1,format=yuv420p"


def montar_video(pecas, tomadas, destino):
    filtros = {}
    with tempfile.TemporaryDirectory() as pasta_tmp:
        tmp, lista = Path(pasta_tmp), []
        for i, p in enumerate(pecas):
            saida, d = tmp / f"{i:03d}.mp4", duracao_da_peca(p)
            if "pausa" in p:
                quadro = tmp / f"{i:03d}.png"
                rodar(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.2", "-i", str(lista[-1]), "-update", "1", str(quadro)])
                rodar(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(quadro),
                       "-f", "lavfi", "-i", f"anullsrc=r={TAXA_VIDEO}:cl=stereo", "-t", f"{d:.6f}",
                       *QUALIDADE, "-c:a", "pcm_s16le", "-f", "mov", str(saida)])
            else:
                video = tomadas.video(p["fonte"])
                if video not in filtros:
                    filtros[video] = filtro_de_imagem(video)
                imagem = f"{filtros[video]},setpts=(PTS-STARTPTS)/{p['velocidade']:.4f},fps={FPS},tpad=stop=-1:stop_mode=clone"
                rodar(["ffmpeg", "-v", "error", "-y", "-ss", str(p["inicio"]), "-to", str(p["fim"]), "-i", str(video),
                       "-vf", imagem, "-af", f"{filtro_de_som(p)},aresample={TAXA_VIDEO},apad", "-t", f"{d:.6f}",
                       *QUALIDADE, "-c:a", "pcm_s16le", "-ar", str(TAXA_VIDEO), "-ac", "2", "-f", "mov", str(saida)])
            lista.append(saida)
            print(f"  {i + 1}/{len(pecas)} peças", end="\r", flush=True)
        print()
        arquivo_lista = tmp / "lista.txt"
        arquivo_lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in lista), encoding="utf-8")
        # recodifica a junção: com cópia direta, a pausa (imagem parada) quebrava a etapa 05
        provisorio = destino.with_name("montando.mp4")
        rodar(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(arquivo_lista), *QUALIDADE,
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
               "-c:a", "alac", "-movflags", "+faststart", str(provisorio)])
    if destino.is_file():
        destino.replace(destino.with_name("original-anterior.mp4"))
    provisorio.replace(destino)


# ----------------------------------------------------------------------------------------
# Conferência e saída
# ----------------------------------------------------------------------------------------

def transcrever_som(audio, tomadas):
    import onnx_asr
    modelo = onnx_asr.load_model(tomadas.transcrever.MODELO).with_timestamps()
    return tomadas.transcrever.transcrever(modelo, audio)


def normalizar(palavra):
    return re.sub(r"[^\w]", "", palavra.lower())


def conferir_palavras(pecas, palavras, tomadas):
    """Compara o que deveria ser dito (transcrição das tomadas) com o que se ouve na montagem.

    Palavra sumida ou trocada vem primeiro. Palavra a mais quase sempre é só a vizinha do corte, porque
    o tempo da transcrição erra até uns 0,2 s; por isso sai numa linha à parte.
    """
    esperadas = []
    for p in pecas:
        if "pausa" not in p:
            esperadas += [normalizar(w["palavra"]) for w in tomadas.palavras(p["fonte"])
                          if p["inicio"] <= (w["inicio"] + w["fim"]) / 2 < p["fim"]]
    ouvidas = [normalizar(w["palavra"]) for w in palavras]
    problemas, sobras = [], []
    for tipo, a, b, c, d in difflib.SequenceMatcher(None, esperadas, ouvidas, autojunk=False).get_opcodes():
        if tipo == "equal" or "".join(esperadas[a:b]) == "".join(ouvidas[c:d]):
            continue
        t = palavras[min(c, len(palavras) - 1)]["inicio"] if palavras else 0
        if a == b:
            sobras.append(f"{t:.1f} s \"{' '.join(ouvidas[c:d])}\"")
        else:
            problemas.append(f"  {t:6.1f} s  ...{' '.join(esperadas[max(0, a - 2):a])} "
                             f"[{' '.join(esperadas[a:b])}] -> [{' '.join(ouvidas[c:d]) or 'sumiu'}]")
    if problemas:
        print(f"Conferência: {len(problemas)} trecho(s) com palavra sumida ou trocada. Escute estes pontos:")
        print("\n".join(problemas))
    else:
        print("Conferência: nenhuma palavra esperada sumiu.")
    if sobras:
        print("Palavras a mais perto de cortes (em geral é só imprecisão; confira se alguma devia ter saído): "
              + ", ".join(sobras))


def emendas_de_verdade(pecas):
    """Instantes das trocas de imagem, para a etapa 05, sem as muito próximas."""
    tempos, t = [], 0.0
    for i, p in enumerate(pecas):
        if i and p["emenda"] and (not tempos or t - tempos[-1] >= DISTANCIA_EMENDAS):
            tempos.append(round(t, 3))
        t += duracao_da_peca(p)
    return [x for x in tempos if t - x >= DISTANCIA_EMENDAS], round(t, 3)


def gravar_wav(audio, destino):
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fala.TAXA)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def entregar(nome, pecas, palavras, emendas, duracao):
    """Deixa o vídeo e a transcrição onde as etapas 05 a 09 procuram."""
    base = pastas.pasta_do_video(nome)
    destino = pastas.pasta(nome, pastas.SEM_ERROS)
    destino.mkdir(parents=True, exist_ok=True)
    cortes = [{"inicio": t, "fim": t} for t in emendas]
    (base / "etapas" / "00-montagem.json").write_text(json.dumps(
        {"cortes_removidos": cortes, "duracao_original": duracao, "pecas": pecas}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (destino / f"{nome}.json").write_text(json.dumps(
        {"arquivo": "original.mp4", "duracao": duracao, "duracao_original": duracao, "cortes_removidos": cortes,
         "palavras": palavras}, ensure_ascii=False, indent=1), encoding="utf-8")
    copia = destino / f"{nome}.mp4"
    copia.unlink(missing_ok=True)
    try:
        os.link(base / "original.mp4", copia)      # mesmo arquivo em dois lugares, sem gastar disco
    except OSError:
        shutil.copy(base / "original.mp4", copia)
    antigo = pastas.pasta(nome, pastas.SEM_SILENCIO) / f"{nome}.json"
    if antigo.is_file():
        print(f"[aviso] {antigo} é de outra edição e confundiria a etapa 05. Tire-o dali antes de seguir.")


def main():
    parser = argparse.ArgumentParser(description="Monta um vídeo gravado em várias tomadas.")
    parser.add_argument("nome", help="Nome do vídeo (pasta videos/<nome>)")
    parser.add_argument("--originais", help="Pasta das gravações (padrão: a do montagem.json)")
    parser.add_argument("--partes", help="Pasta com audio/ e transcricoes/ das tomadas (padrão: videos/<nome>/partes)")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--preparar", metavar="PASTA", help="Extrai e transcreve as gravações desta pasta")
    modo.add_argument("--simular", action="store_true", help="Só mostra os pontos de corte")
    modo.add_argument("--ouvir", action="store_true", help="Gera e confere a prova só de áudio")
    args = parser.parse_args()
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    try:
        if args.preparar:
            if not Path(args.preparar).is_dir():
                raise ValueError(f"pasta não encontrada: {args.preparar}")
            return preparar(args.nome, Path(args.preparar))
        base = pastas.pasta_do_video(args.nome)
        arquivo = base / pastas.NOME_MONTAGEM
        if not arquivo.is_file():
            raise ValueError(f"não achei {arquivo} (comece com --preparar)")
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        tomadas = Tomadas(args.partes or dados.get("partes") or base / pastas.PARTES,
                          args.originais or dados.get("originais"))
        pecas = ler_trechos(dados, tomadas)
        if "ritmo" in dados:
            pecas = aplicar_ritmo(pecas, dados["ritmo"], tomadas)
        pecas[0]["emenda"] = False
        emendas, duracao = emendas_de_verdade(pecas)
        if args.simular:
            t = 0.0
            for p in pecas:
                descricao = f"pausa inserida {p['pausa']:.2f} s" if "pausa" in p else \
                    f"{p['fonte']} {p['inicio']:.2f} a {p['fim']:.2f} x{p['velocidade']:.2f}  {p['texto'][:50]}"
                print(f"  {t:7.2f}  {'emenda' if p['emenda'] else '      '}  {descricao}")
                t += duracao_da_peca(p)
        print(f"{len(pecas)} peças, {len(emendas)} emendas, {duracao:.2f} s")
        if args.simular:
            return None
        if not args.ouvir:
            for p in pecas:
                if "pausa" not in p:
                    tomadas.video(p["fonte"])      # falta de arquivo aparece antes do trabalho demorado

        print("Montando o som e conferindo a fala...")
        som = som_da_montagem(pecas, tomadas)
        palavras = transcrever_som(som, tomadas)
        conferir_palavras(pecas, palavras, tomadas)
        if args.ouvir:
            provas = pastas.pasta(args.nome, pastas.PROVAS)
            provas.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as tmp:
                gravar_wav(som, Path(tmp) / "montagem.wav")
                rodar(["ffmpeg", "-y", "-v", "error", "-i", str(Path(tmp) / "montagem.wav"), "-c:a", "aac", "-b:a", "128k",
                       str(provas / "montagem.m4a")])
            print(f"  -> {provas / 'montagem.m4a'}")
            return None
        print("Montando o vídeo...")
        montar_video(pecas, tomadas, base / "original.mp4")
        entregar(args.nome, pecas, palavras, emendas, duracao)
        print(f"  -> {base / 'original.mp4'}\nSiga para: python 05-suavizar-cortes.py {args.nome}")
    except (ValueError, RuntimeError, KeyError, OSError, subprocess.CalledProcessError) as erro:
        sys.exit(f"[erro] {type(erro).__name__}: {erro}")
    return None


if __name__ == "__main__":
    main()
