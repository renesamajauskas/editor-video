"""Etapa 09, caminho completo (alternativa ao 09-adicionar-legendas.py): grava no vídeo motion graphics
feitos em código -- legenda cinética, B-roll animado, PIP, listas com morph e efeitos sonoros -- e,
se pedido, uma música criada junto, no ritmo da edição.

Uso:
    python 09-motion-graphics.py meu-video --preparar          dados.js, cena.html inicial e roteiro.txt
    python 09-motion-graphics.py meu-video --folha 3,18.5,42   folha de quadros, para revisar o visual
    python 09-motion-graphics.py meu-video --limite 30         prévia dos primeiros 30 s
    python 09-motion-graphics.py meu-video                     FINAL-motion.mp4
    python 09-motion-graphics.py meu-video --musica            + fundo rápido gerado -> FINAL-motion-com-musica.mp4
    python 09-motion-graphics.py meu-video --trilha trilha.py  + trilha composta para a peça (ou um áudio novo)
    python 09-motion-graphics.py meu-video --preparar --sem-video --duracao 60   vídeo só de motion (sem voz)

Antes de escrever as cenas de um vídeo, siga o briefing em editor/docs/BRIEFING.md: perguntas rápidas
(intenção, direção visual, o que evitar) e o roteiro de cenas aprovado, para cada vídeo ter um estilo
próprio (o histórico fica em projeto/historico-estilos.md).

As animações de cada vídeo ficam em videos/<nome>/motion/cena.html, escrita a partir do roteiro
(--preparar gera roteiro.txt, com cada palavra e o seu tempo no vídeo final, e uma cena.html
inicial, só com a legenda). A cena usa o motor e os modelos de editor/motion/motor/ (lista, cartão,
título, fichas, citação, contador, fecho...) e um estilo de editor/motion/motor/estilos/.

O vídeo base é o do 07-ajustar-ritmo.py (ou o do 06, se o 07 não foi aplicado), sem legenda: os
tempos das palavras são remapeados como no 08/09. A renderização é feita pelo editor/motion/render.mjs
(Node + Playwright), em paralelo; o resultado sai em 1080x1920.

Música (--musica): o editor/motion/musica.py cria uma trilha (lo-fi, sintetizada em código) com as batidas
encaixadas nos momentos fortes da edição (trocas de cena, impactos), que sobe de intensidade nos
B-rolls e tem um impacto em cada momento forte. A grade de batidas vai para motion/grade.js, que as
animações usam para entrar na batida. A trilha (motion/trilha.wav) é misturada pelo
10-adicionar-musica.py (com ducking sob a voz), que gera o FINAL-motion-com-musica.mp4. Para trocar só
a música depois: python 10-adicionar-musica.py <nome> -m gerada.

Trilha composta (--trilha): para peça em que a música conta (vídeo só de motion, showreel, abertura).
Aceita um trilha.py (escrito com o editor/motion/compor.py, roda e grava motion/trilha.wav e
motion/grade.js) ou um arquivo de áudio novo feito para a peça (.wav, .mp3...). A música nunca é
acelerada nem esticada: a edição cai na grade dela. A mistura é a mesma do --musica.

Vídeo só de motion (--sem-video, na primeira vez com --preparar e --duracao): não há vídeo base nem
fala; a cena desenha a tela inteira e marca o tempo pela grade de batidas (compasso(n) no motor.js).
Com --musica, a música vai direto para o FINAL-motion.mp4, sem o ducking do 10 (não há voz), e o volume
final é normalizado (-16 LUFS).

É gerado videos/<nome>/FINAL-motion.mp4 (com --limite, videos/<nome>/previas/previa-motion.mp4; com
--folha, videos/<nome>/previas/folha-motion.jpg).

Requer o Node.js e, uma vez, em editor/: npm install && npx playwright install chromium.
"""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pastas

PASTA_MOTOR = pastas.PASTA_MOTION
RENDER = PASTA_MOTOR / "render.mjs"
MODELO_CENA = PASTA_MOTOR / "modelo-cena.html"
PASTA_PREVIAS = "previas"


def _carregar(nome_arquivo, modulo):
    spec = importlib.util.spec_from_file_location(modulo, Path(__file__).resolve().parent / nome_arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


legenda = _carregar("08-gerar-legenda.py", "legenda")
sys.path.insert(0, str(PASTA_MOTOR))
import musica  # noqa: E402  (editor/motion/musica.py)
sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402  (projeto/identidade.py: regrava o estilo consultorio.css)


def sondar(video):
    saida = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(video)],
        capture_output=True, text=True, check=True).stdout
    dados = json.loads(saida)
    s = dados["streams"][0]
    num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    return int(s["width"]), int(s["height"]), num / den, float(dados["format"]["duration"])


def exportar_dados(nome):
    """Grava motion/dados.js: vídeo base, palavras com os tempos do vídeo final e a caixa do rosto."""
    transcricao = pastas.pasta(nome, pastas.SEM_ERROS) / f"{nome}.json"
    if not transcricao.is_file():
        raise FileNotFoundError(f"transcrição não encontrada: {transcricao} (rode até o 04 antes)")
    palavras = legenda.carregar_palavras(transcricao)
    relatorio = pastas.pasta(nome, pastas.SUAVIZADOS) / pastas.NOME_RELATORIO_TRANSICOES
    if relatorio.is_file():
        palavras = legenda.remapear(palavras, legenda.ler_emendas(relatorio))
    ritmo = legenda.video_do_ritmo(nome)
    if ritmo:
        video = ritmo[0]
        palavras = legenda.remapear_ritmo(palavras, ritmo[1])
    else:
        video = pastas.arquivo_da_etapa(nome, pastas.AUDIO_TRATADO)
        if not (video and video.is_file()):
            raise FileNotFoundError(f"vídeo do 06/07 não encontrado para {nome}")
    largura, altura, fps, duracao = sondar(video)

    rostos = []
    if relatorio.is_file():
        rostos = [e["deteccao_facial"]["caixa_rosto"] for e in json.loads(relatorio.read_text(encoding="utf-8"))
                  if e.get("deteccao_facial", {}).get("sucesso") and e["deteccao_facial"].get("caixa_rosto")]
    rosto = ({k: round(sorted(r[k] for r in rostos)[len(rostos) // 2], 4) for k in ("x0", "y0", "x1", "y1")}
             if rostos else None)

    dados = {
        "video": video.as_posix(), "audio": video.as_posix(),
        "largura": largura, "altura": altura, "fps": fps, "duracao": duracao, "rosto": rosto,
        "palavras": [{"p": p["palavra"], "i": p["inicio"], "f": p["fim"]} for p in palavras],
    }
    pasta = pastas.pasta(nome, pastas.MOTION)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "dados.js").write_text("window.DADOS = " + json.dumps(dados, ensure_ascii=False, indent=1) + ";\n",
                                    encoding="utf-8")
    grade = pasta / "grade.js"
    if not grade.is_file():
        grade.write_text("window.GRADE = null;   // batidas da música gerada (09 --musica)\n", encoding="utf-8")
    print(f"  {len(palavras)} palavras, {duracao:.1f} s, vídeo base {video.relative_to(pastas.PASTA_PROJETO)}")
    return dados


def ler_dados(nome):
    """O dados.js já gravado (window.DADOS), ou None."""
    arquivo = pastas.pasta(nome, pastas.MOTION) / "dados.js"
    if not arquivo.is_file():
        return None
    texto = arquivo.read_text(encoding="utf-8")
    return json.loads(texto[texto.index("=") + 1:].strip().rstrip(";"))


def dados_sem_video(nome, duracao, fps):
    """Grava o dados.js de um vídeo só de motion: sem vídeo base, sem áudio e sem palavras."""
    anteriores = ler_dados(nome)
    duracao = duracao or (anteriores or {}).get("duracao")
    if not duracao:
        raise ValueError("informe a duração do vídeo só de motion: --duracao <segundos>")
    dados = {"video": None, "audio": None, "largura": 1080, "altura": 1920, "fps": fps,
             "duracao": duracao, "rosto": None, "palavras": []}
    pasta = pastas.pasta(nome, pastas.MOTION)
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "dados.js").write_text("window.DADOS = " + json.dumps(dados, indent=1) + ";\n", encoding="utf-8")
    grade = pasta / "grade.js"
    if not grade.is_file():
        grade.write_text("window.GRADE = null;   // batidas da música gerada (09 --musica)\n", encoding="utf-8")
    print(f"  Vídeo só de motion: {duracao:.1f} s a {fps} fps")
    return dados


def escrever_roteiro(nome, dados):
    """roteiro.txt: a fala em linhas (quebradas nas pausas), cada palavra com o seu tempo."""
    linhas, atual, fim_anterior = [], [], 0.0
    for p in dados["palavras"]:
        pausa = p["i"] - fim_anterior
        if atual and pausa > 0.35:
            linhas.append(" ".join(atual))
            atual = []
        atual.append(f"[{p['i']:.2f}]{p['p']}" + (f"(+{pausa:.2f})" if pausa > 0.25 else ""))
        fim_anterior = min(p["f"], p["i"] + 0.9)
    linhas.append(" ".join(atual))
    destino = pastas.pasta(nome, pastas.MOTION) / "roteiro.txt"
    destino.write_text(f"# {nome}: {dados['duracao']:.2f} s. [tempo]palavra(+pausa antes dela)\n\n" + "\n".join(linhas) + "\n",
                       encoding="utf-8")
    print(f"  Roteiro -> {destino}")


def node(*argumentos):
    r = subprocess.run(["node", str(RENDER), *map(str, argumentos)], cwd=pastas.PASTA_PROJETO)
    if r.returncode != 0:
        raise RuntimeError("a renderização falhou (veja as mensagens acima)")


def processar(nome, args):
    pasta = pastas.pasta(nome, pastas.MOTION)
    cena = pasta / "cena.html"
    anteriores = ler_dados(nome)
    sem_video = args.sem_video or (anteriores is not None and anteriores.get("video") is None)
    dados = dados_sem_video(nome, args.duracao, args.fps) if sem_video else exportar_dados(nome)

    if not identidade.gerar_estilo():
        print("  [aviso] design.md ainda sem a marca definida: a animação usa o estilo neutro.")

    if args.preparar:
        if not sem_video:
            escrever_roteiro(nome, dados)
        if cena.is_file():
            print(f"  {cena} já existe (mantida)")
        else:
            shutil.copy(MODELO_CENA, cena)
            print(f"  Cena inicial (só legenda) -> {cena}")
        print(f"  Próximo passo: o briefing de {(pastas.PASTA_EDITOR / 'docs' / 'BRIEFING.md').relative_to(pastas.PASTA_PROJETO)}")
        return
    if not cena.is_file():
        raise FileNotFoundError(f"{cena} não existe: rode com --preparar e escreva as cenas")

    previas = pastas.pasta(nome, PASTA_PREVIAS)
    if args.folha:
        previas.mkdir(parents=True, exist_ok=True)
        node(cena, "--quadros", args.folha, "--colunas", args.colunas, "--saida", previas / "folha-motion.jpg")
        return

    if args.musica and not args.trilha:
        print("  Criando a música no ritmo da edição...")
        info = pasta / "info.json"
        fortes = lambda: sorted(round(c["t"], 3) for c in json.loads(info.read_text(encoding="utf-8"))["CUES"] if c.get("forte"))
        node(cena, "--info", info)
        anteriores = fortes()
        musica.gerar(info, pasta / "trilha.wav", pasta / "grade.js", estilo=args.estilo_musica, semente=args.semente)
        # A cena relê a grade nova: se os momentos fortes mudaram (cenas marcadas em compassos, por
        # exemplo), a música é gerada de novo com os tempos certos.
        node(cena, "--info", info)
        if fortes() != anteriores:
            print("  A grade mudou os momentos fortes da cena: gerando a música de novo...")
            musica.gerar(info, pasta / "trilha.wav", pasta / "grade.js", estilo=args.estilo_musica, semente=args.semente)

    limite = min(args.limite, dados["duracao"]) if args.limite else None
    destino = previas / "previa-motion.mp4" if limite else pastas.pasta_do_video(nome) / pastas.FINAL_MOTION
    destino.parent.mkdir(parents=True, exist_ok=True)
    extra = ["--fim", limite] if limite else []
    trilha_wav = pasta / "trilha.wav"
    if args.trilha:
        origem = Path(args.trilha)
        if not origem.is_absolute() and not origem.is_file():
            origem = pasta / origem
        if not origem.is_file():
            raise FileNotFoundError(f"trilha não encontrada: {args.trilha}")
        if origem.suffix.lower() == ".py":
            print(f"  Compondo a trilha ({origem.name})...")
            ambiente = dict(os.environ, PYTHONPATH=os.pathsep.join(
                [str(pastas.PASTA_MOTION), os.environ.get("PYTHONPATH", "")]))
            if subprocess.run([sys.executable, str(origem)], cwd=str(origem.parent), env=ambiente).returncode != 0:
                raise RuntimeError(f"{origem.name} falhou")
            trilha_wav = origem.parent / "trilha.wav"
        else:
            trilha_wav = origem     # áudio novo, feito para a peça: entra como está, sem mudar o andamento
    com_musica = bool(args.musica or args.trilha)

    if args.sem_sfx:
        extra.append("--sem-sfx")
    if com_musica and sem_video:     # sem voz: a música entra direto, sem o ducking do 10
        extra += ["--musica", trilha_wav]
    if args.processos:
        extra += ["--processos", args.processos]
    node(cena, "--saida", destino, *extra)
    print(f"  -> {destino}")

    if com_musica and not sem_video:
        print("  Misturando a música (10-adicionar-musica.py)...")
        cmd = [sys.executable, str(Path(__file__).resolve().parent / "10-adicionar-musica.py"), str(destino),
               "-m", str(trilha_wav)]
        if limite:
            cmd += ["--limite", str(limite)]
        if args.volume_musica is not None:
            cmd += ["--volume", str(args.volume_musica)]
        if subprocess.run(cmd).returncode != 0:
            raise RuntimeError("o 10-adicionar-musica.py falhou")


def main():
    parser = argparse.ArgumentParser(description="Motion graphics (legenda cinética, B-roll, PIP) e música gerada, no lugar do 09-adicionar-legendas.py.")
    parser.add_argument("video", help="Nome do vídeo (ou a pasta videos/<nome>)")
    parser.add_argument("--preparar", action="store_true", help="Só gera dados.js, roteiro.txt e uma cena.html inicial")
    parser.add_argument("--folha", help="Instantes (s) separados por vírgula: gera previas/folha-motion.jpg em vez do vídeo")
    parser.add_argument("--colunas", type=int, default=5, help="Colunas da folha de quadros (padrão: 5)")
    parser.add_argument("--limite", type=float, help="Renderiza só os primeiros N segundos, em previas/previa-motion.mp4")
    parser.add_argument("--musica", action="store_true", help="Fundo rápido gerado (lo-fi/calmo/vibrante) sob a voz -> FINAL-motion-com-musica.mp4")
    parser.add_argument("--trilha", help="Trilha composta para a peça: um trilha.py (compor.py) ou um arquivo de áudio novo")
    parser.add_argument("--estilo-musica", default="lofi", choices=sorted(musica.ESTILOS), help="Estilo da música gerada (padrão: lofi)")
    parser.add_argument("--semente", type=int, default=7, help="Semente da música gerada: outro número, outra variação (padrão: 7)")
    parser.add_argument("--volume-musica", type=float, help="Volume da música nas pausas, em dB abaixo da voz (padrão: o do 10)")
    parser.add_argument("--sem-sfx", action="store_true", help="Sem os efeitos sonoros das animações")
    parser.add_argument("--processos", type=int, default=None, help="Navegadores renderizando em paralelo (padrão: automático pelo computador)")
    parser.add_argument("--sem-video", action="store_true", help="Vídeo só de motion, sem vídeo base nem voz (use com --duracao)")
    parser.add_argument("--duracao", type=float, help="Duração em segundos do vídeo só de motion")
    parser.add_argument("--fps", type=float, default=30, help="Quadros por segundo do vídeo só de motion (padrão: 30)")
    args = parser.parse_args()

    for programa in ("ffmpeg", "ffprobe", "node"):
        if shutil.which(programa) is None:
            sys.exit(f"{programa} não encontrado no PATH.")
    if not (pastas.PASTA_EDITOR / "node_modules" / "playwright").is_dir():
        sys.exit(f"Instale as dependências: cd {pastas.PASTA_EDITOR} && npm install && npx playwright install chromium")
    entrada = Path(args.video)
    nome = entrada.resolve().name if pastas.eh_pasta_de_video(entrada) else str(args.video)
    if args.sem_video and args.preparar:
        pastas.pasta_do_video(nome).mkdir(parents=True, exist_ok=True)
    if not pastas.pasta_do_video(nome).is_dir():
        sys.exit(f"Vídeo não encontrado: {pastas.pasta_do_video(nome)}")

    print(f"Motion graphics em: {nome}")
    try:
        processar(nome, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {nome}:\n{erro}")


if __name__ == "__main__":
    main()
