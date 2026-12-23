"""Leva para a pasta do reel tudo o que a pessoa pode precisar depois: transcrições, voz isolada, música,
vídeo sem animação, versões e os arquivos da edição. videos/<nome>/ é só a bancada; quem guarda é a pasta do reel.

Uso:
    python 11-entregar.py <nome> --fase fala                    ao fechar a fala
    python 11-entregar.py <nome> --fase rascunho --video previas/rascunho.mp4
    python 11-entregar.py <nome> --fase final                   ao aprovar o vídeo (cria a próxima versão: v1, v2...)
    python 11-entregar.py <nome> --fase final --versao v2       regrava uma versão
    python 11-entregar.py <nome> --fase final --conferir        só diz o que falta, sem gravar nada

A pasta do reel é Operacao/marketing/organico/reels/AAAA-MM-<nome>/. Se não existe, é criada com o mês atual.
Com outro nome, use --reel. Com o editor sozinho (fora do Consultório OS), a pasta é entregas/AAAA-MM-<nome>/.
Depois que o post vai ao ar, o arquivar-post.py põe o dia no nome (AAAA-MM-DD-<nome>) e a pasta continua sendo achada.

O que sai, em <reel>/:
    transcricao/texto-corrido.md    a fala inteira, em parágrafos
    transcricao/por-tempo.md        uma frase por linha, com início e fim no vídeo
    transcricao/legenda.srt         legenda pronta para importar em outro programa
    transcricao/gravacoes.md        tudo o que foi gravado, inclusive o que ficou de fora (se houve etapa 00)
    audio/voz-tratada.wav           só a voz, montada, limpa e com o timbre escolhido
    audio/voz-original.wav          só a voz, montada, sem tratamento
    audio/musica.wav                só a música
    audio/mistura-final.wav         o áudio do vídeo final
    video/sem-animacao.mp4          o vídeo montado com a voz tratada, sem legenda, animação nem música
    rascunho/ e vN/                 cada versão mostrada à pessoa
    edicao/                         cópia dos arquivos que refazem o vídeo (cortes, cena, tempos)
    ARQUIVOS.md                     o índice de tudo, refeito a cada entrega

O roteiro.md já mora na pasta do reel: aqui só se avisa se ele falta. Transcrição corrigida à mão não se perde: a anterior vira
<arquivo>.anterior.md. Sai com erro (código 1) se faltar algo da fase.

Na fase final, mede o arquivo pronto (volume médio, pico e clarões) e avisa. O aviso não trava a entrega.

Os tempos são os de motion/dados.js, quando combina com o vídeo; senão, calculados como no 08 e no 09.
"""

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from statistics import median

import pastas

sys.path.insert(0, str(pastas.PASTA_CONFIG))
import identidade  # noqa: E402  (projeto/identidade.py: diz se o editor está dentro do Consultório OS)

FAIXA_DE_VOLUME = (-17.0, -13.0)   # LUFS do arquivo final; os alvos usados são -16 (padrão do editor) e -14
PICO_MAXIMO = -0.5                 # dBTP
SALTO_DE_CLARAO = 40               # quanto o brilho médio (0 a 255) sobe acima dos quadros vizinhos

REELS = pastas.PASTA_PROJETO.parent.parent / "organico" / "reels" if identidade.NO_CONSULTORIO else pastas.PASTA_PROJETO / "entregas"
FASES = ("fala", "rascunho", "final")
PAUSA_DE_PARAGRAFO = 0.6
FRASES_POR_PARAGRAFO = 4
LINHA_MAXIMA = (160, 10.0)     # letras e segundos por linha do por-tempo.md
AVISO = "Transcrição automática: confira nomes, números e palavras curtas antes de publicar.\n\n"
DA_EDICAO = ["montagem.json", "etapas/04-sem-erros/analise-erros.json", "etapas/05-suavizados/relatorio-transicoes.json",
             "etapas/07-ritmo/relatorio-ritmo.json", "motion/cena.html", "motion/cena-rascunho-aprovado.html",
             "motion/dados.js", "motion/grade.js", "motion/trilha.py", "motion/roteiro.txt"]

DESCRICAO = {
    "roteiro.md": "Roteiro original e legenda do post",
    "andamento.md": "Em que fase o vídeo está e o que foi decidido",
    "briefing.md": "Direção visual, cenas e ficha dos elementos",
    "efeitos.md": "Histórico dos efeitos: quando aparecem e como refazer",
    "transcricao/texto-corrido.md": "A fala inteira, em texto corrido",
    "transcricao/por-tempo.md": "A fala com o tempo de cada frase",
    "transcricao/legenda.srt": "Legenda para importar em outro programa",
    "transcricao/gravacoes.md": "Tudo o que foi gravado, inclusive o que ficou de fora",
    "audio/voz-tratada.wav": "Só a voz, limpa e tratada",
    "audio/voz-original.wav": "Só a voz, sem tratamento",
    "audio/musica.wav": "Só a música",
    "audio/mistura-final.wav": "O áudio completo do vídeo final",
    "video/sem-animacao.mp4": "Vídeo montado com a voz tratada, sem legenda, animação nem música",
}


def _carregar(arquivo, modulo):
    spec = importlib.util.spec_from_file_location(modulo, Path(__file__).resolve().parent / arquivo)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


legenda = _carregar("08-gerar-legenda.py", "legenda")


def duracao(arquivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arquivo)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def medir_volume_final(video):
    """(volume médio em LUFS, pico em dBTP) do arquivo pronto, ou None se ele não tem som."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-map", "0:a:0?", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    resumo = r.stderr.rpartition("Summary:")[2]
    volume, pico = re.search(r"I:\s+(-?[\d.]+) LUFS", resumo), re.search(r"Peak:\s+(-?[\d.]+) dBFS", resumo)
    return (float(volume[1]), float(pico[1])) if volume and pico else None


def achar_claroes(video):
    """Segundos em que a tela acende por poucos quadros. Cena clara que fica não conta: só o pico isolado."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-vf", "scale=32:32:flags=area,format=gray",
                        "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True)
    brilho = [sum(r.stdout[i:i + 1024]) / 1024 for i in range(0, len(r.stdout) - 1023, 1024)]
    por_quadro = duracao(video) / max(1, len(brilho))
    claros = [i for i, b in enumerate(brilho) if b - median(brilho[max(0, i - 4):i + 5]) > SALTO_DE_CLARAO]
    return [i * por_quadro for n, i in enumerate(claros) if n == 0 or i - claros[n - 1] > 1]


def conferir_final(video):
    medida = medir_volume_final(video)
    if medida is None:
        print("  [aviso] o vídeo final não tem som, ou o som é silêncio")
    else:
        volume, pico = medida
        print(f"  Volume do arquivo final: {volume:.1f} LUFS, pico {pico:.1f} dBTP")
        if not FAIXA_DE_VOLUME[0] <= volume <= FAIXA_DE_VOLUME[1]:
            print(f"  [aviso] volume fora da faixa combinada ({FAIXA_DE_VOLUME[0]:.0f} a {FAIXA_DE_VOLUME[1]:.0f}): "
                  f"está {'alto' if volume > FAIXA_DE_VOLUME[1] else 'baixo'}. Refazer a mistura com --lufs, ou dizer por que fica")
        if pico > PICO_MAXIMO:
            print(f"  [aviso] pico acima de {PICO_MAXIMO}: pode distorcer depois que a rede comprime")
    claroes = achar_claroes(video)
    if claroes:
        print("  [aviso] clarão em " + ", ".join(f"{t:.1f} s" for t in claroes) + ": conferir se é de propósito")
    else:
        print("  Clarões: nenhum")


def nome_do_reel(reel, nome=None):
    """O nome do vídeo, sem a data: AAAA-MM-<nome> em produção, AAAA-MM-DD-<nome> depois de postado."""
    if nome and eh_o_reel(reel, nome):
        return nome                     # nome que começa com dois números não se confunde com o dia
    return re.sub(r"^\d{4}-\d{2}(-\d{2})?-", "", reel.name)


def eh_o_reel(reel, nome):
    return bool(re.fullmatch(r"\d{4}-\d{2}(-\d{2})?-" + re.escape(nome), reel.name))


def achar_reel(nome, informado):
    if informado:
        p = Path(informado)
        p = p if p.is_absolute() else REELS / p
        if not p.is_dir():
            raise FileNotFoundError(f"pasta do reel não encontrada: {p}")
        return p
    achados = [p for p in REELS.glob(f"*-{nome}") if p.is_dir() and eh_o_reel(p, nome)]
    if len(achados) > 1:
        raise FileNotFoundError(f"{len(achados)} pastas de {nome} em {REELS}: diga qual com --reel")
    return achados[0] if achados else REELS / f"{date.today():%Y-%m}-{nome}"


def proxima_versao(reel):
    """A versão seguinte à maior já feita, contando as que foram arquivadas em versoes/ e a que foi ao ar (final/<nome>-vN)."""
    feitas = [int(p.name[1:]) for p in [*reel.glob("v*"), *reel.glob("versoes/v*")] if p.is_dir() and p.name[1:].isdigit()]
    feitas += [int(n[1]) for p in reel.glob("final/*") if (n := re.search(r"-v(\d+)$", p.stem))]
    return f"v{max(feitas, default=0) + 1}"


def video_da_fala(nome):
    ritmo = legenda.video_do_ritmo(nome)
    if ritmo:
        return ritmo[0]
    v = pastas.arquivo_da_etapa(nome, pastas.AUDIO_TRATADO)
    return v if v and v.is_file() else None


def ler_dados(nome):
    arquivo = pastas.pasta(nome, pastas.MOTION) / "dados.js"
    if not arquivo.is_file():
        return None
    texto = arquivo.read_text(encoding="utf-8")
    return json.loads(texto[texto.index("=") + 1:].strip().rstrip(";"))


def palavras_no_video(nome, video):
    dados = ler_dados(nome)
    if dados and dados.get("palavras") and abs(dados["duracao"] - duracao(video)) < 0.2:
        return [{"palavra": p["p"], "inicio": p["i"], "fim": p["f"]} for p in dados["palavras"]]
    transcricao = pastas.pasta(nome, pastas.SEM_ERROS) / f"{nome}.json"
    if not transcricao.is_file():
        return []
    palavras = legenda.carregar_palavras(transcricao)
    relatorio = pastas.pasta(nome, pastas.SUAVIZADOS) / pastas.NOME_RELATORIO_TRANSICOES
    if relatorio.is_file():
        palavras = legenda.remapear(palavras, legenda.ler_emendas(relatorio))
    ritmo = legenda.video_do_ritmo(nome)
    return legenda.remapear_ritmo(palavras, ritmo[1]) if ritmo else palavras


def relogio(t, separador="."):
    ms = round(t * 1000)
    if separador == ",":
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    decimos = round(t * 10)
    return f"{decimos // 600}:{decimos // 10 % 60:02d}.{decimos % 10}"


def gravar_texto(destino, texto):
    """Grava o texto. Se havia outro diferente (talvez corrigido à mão), ele vira <nome>.anterior.<ext>."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.is_file():
        if destino.read_text(encoding="utf-8") == texto:
            return
        anterior = destino.with_name(f"{destino.stem}.anterior{destino.suffix}")
        destino.replace(anterior)
        print(f"  [aviso] {destino.name} mudou: o anterior ficou em {anterior.name}")
    destino.write_text(texto, encoding="utf-8")


def gravar_transcricao(nome, reel, video):
    palavras = palavras_no_video(nome, video)
    if not palavras:
        return
    frases = legenda.separar_frases(palavras, PAUSA_DE_PARAGRAFO)
    paragrafos, atual = [], []
    for i, f in enumerate(frases):
        atual.append(legenda.juntar(f))
        ultima = i + 1 == len(frases)
        pausa = 0 if ultima else frases[i + 1][0]["inicio"] - f[-1]["fim"]
        terminou = f[-1]["palavra"].endswith(legenda.FIM_DE_FRASE)
        if ultima or (terminou and (len(atual) >= FRASES_POR_PARAGRAFO or pausa > PAUSA_DE_PARAGRAFO)):
            paragrafos.append(" ".join(atual))
            atual = []
    pasta = reel / "transcricao"
    gravar_texto(pasta / "texto-corrido.md", f"# {nome_do_reel(reel, nome)}: a fala em texto corrido\n\n{AVISO}" + "\n\n".join(paragrafos) + "\n")
    linhas = [f"| {relogio(f[0]['inicio'])} | {relogio(max(f[-1]['fim'], f[-1]['inicio']))} | {legenda.juntar(f)} |"
              for frase in frases for f in legenda.dividir_frase(frase, *LINHA_MAXIMA)]
    gravar_texto(pasta / "por-tempo.md", f"# {nome_do_reel(reel, nome)}: a fala por tempo\n\nMinuto e segundo no vídeo montado. {AVISO}"
                 "| Início | Fim | Fala |\n|---|---|---|\n" + "\n".join(linhas) + "\n")
    blocos = legenda.agrupar(palavras, legenda.MAX_CARACTERES_PADRAO, legenda.MAX_DURACAO_PADRAO, legenda.PAUSA_QUEBRA_PADRAO)
    itens = legenda.montar_legendas(blocos, argparse.Namespace(
        folga=legenda.FOLGA_PADRAO, duracao_minima=legenda.DURACAO_MINIMA_PADRAO, linhas=legenda.LINHAS_PADRAO,
        max_caracteres=legenda.MAX_CARACTERES_PADRAO))
    gravar_texto(pasta / "legenda.srt", "\n".join(
        f"{n}\n{relogio(x['inicio'], ',')} --> {relogio(x['fim'], ',')}\n{x['texto']}\n" for n, x in enumerate(itens, 1)))


def tirar_audio(origem, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(origem), "-vn", "-c:a", "pcm_s16le", "-ar", "48000", str(destino)],
                   check=True)


def copiar(origem, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origem, destino)


def da_bancada(nome, caminho):
    p = Path(caminho)
    if not p.is_absolute() and not p.is_file():
        p = pastas.pasta_do_video(nome) / p
    if not p.is_file():
        raise FileNotFoundError(f"arquivo não encontrado: {caminho}")
    return p


def video_final(nome):
    prontos = []
    for f in pastas.finais(nome):
        prontos.append(pastas.com_musica(f) if pastas.com_musica(f).is_file() else f)
    return prontos[0] if prontos else None


def obrigatorios(fase, com_voz, versao):
    lista = []
    if com_voz:
        lista += ["transcricao/texto-corrido.md", "transcricao/por-tempo.md", "transcricao/legenda.srt",
                  "audio/voz-tratada.wav", "audio/voz-original.wav", "video/sem-animacao.mp4"]
    if fase == "rascunho":
        lista.append("rascunho/*.mp4")
    if fase == "final":
        lista += [f"{versao or 'v*'}/*.mp4", "audio/mistura-final.wav"]
    return lista


def escrever_indice(nome, reel, atual):
    def tamanho(p):
        mb = p.stat().st_size / 1048576
        return f"{mb:.0f} MB" if mb >= 1 else "menos de 1 MB"

    linhas = [f"# Arquivos: {reel.name}", "",
              f"Índice refeito pelo editor em {date.today():%d/%m/%Y}. Não editar à mão.", ""]
    if atual:
        linhas += [f"**Última versão entregue:** `{atual.relative_to(reel).as_posix()}`", ""]
    linhas += ["| Arquivo | O que é | Tamanho |", "|---|---|---|"]
    conhecidos = [r for r in DESCRICAO if (reel / r).is_file()]
    linhas += [f"| `{r}` | {DESCRICAO[r]} | {tamanho(reel / r)} |" for r in conhecidos]
    outros = sorted(p for p in reel.rglob("*") if p.is_file() and p.name != "ARQUIVOS.md" and not p.name.startswith(".")
                    and p.relative_to(reel).as_posix() not in conhecidos
                    and p.relative_to(reel).parts[0] != "efeitos" and p.relative_to(reel).parts[:2] != ("edicao", "bancada"))
    for p in outros:
        r = p.relative_to(reel).as_posix()
        pasta = r.split("/")[0]
        texto = {"edicao": "Cópia de arquivo da edição", "rascunho": "Rascunho animado", "julgamentos": "Nota de um julgador",
                 "gravacoes": "Gravação original", "final": "O que foi ao ar", "versoes": "Versão anterior"}.get(pasta, "")
        if not texto and pasta[0] == "v" and pasta[1:2].isdigit():
            texto = f"Versão {pasta}"
        if not texto and r.startswith("capa"):
            texto = "Capa"
        linhas.append(f"| `{r}` | {texto} | {tamanho(p)} |")
    for pasta, texto in (("efeitos", "Folha de quadros de cada efeito"), ("edicao/bancada", "Código, cortes, tempos e imagens que refazem a edição")):
        quantos = sum(1 for p in (reel / pasta).rglob("*") if p.is_file())
        if quantos:
            linhas.append(f"| `{pasta}/` | {texto} ({quantos} arquivos) | |")
    if (reel / "edicao" / "bancada").is_dir() and not pastas.pasta_do_video(nome).is_dir():
        outra = "" if eh_o_reel(reel, nome) and reel.parent == REELS else f' --reel "{reel}"'
        linhas += ["", f"Bancada limpa. Para mexer de novo na edição: `python editor/etapas/limpar.py {nome} --reabrir{outra}`", ""]
    else:
        linhas += ["", f"Bancada (arquivos pesados do meio da edição): `{pastas.pasta_do_video(nome).relative_to(identidade.RAIZ).as_posix()}/`", ""]
    (reel / "ARQUIVOS.md").write_text("\n".join(linhas), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Entrega na pasta do reel tudo o que a pessoa pode precisar depois.")
    parser.add_argument("nome", help="Nome do vídeo (pasta videos/<nome>)")
    parser.add_argument("--fase", choices=FASES, required=True)
    parser.add_argument("--reel", help="Pasta do reel (padrão: organico/reels/AAAA-MM-<nome>)")
    parser.add_argument("--versao", help="Pasta da versão, como v1 ou v2 (padrão: a próxima)")
    parser.add_argument("--video", help="Vídeo da versão ou do rascunho (padrão na fase final: o FINAL mais recente)")
    parser.add_argument("--musica", help="A música usada (padrão: motion/trilha.wav)")
    parser.add_argument("--gravacoes", help="transcricao.md das gravações (padrão: partes/transcricao.md)")
    parser.add_argument("--conferir", action="store_true", help="Só diz o que falta")
    args = parser.parse_args()

    base = pastas.pasta_do_video(args.nome)
    try:
        if not base.is_dir():
            raise FileNotFoundError(f"bancada não encontrada: {base}")
        reel = achar_reel(args.nome, args.reel)
        dados = ler_dados(args.nome)
        com_voz = not (dados is not None and dados.get("video") is None)
        atual = None
        if args.versao and not (args.versao[0] == "v" and args.versao[1:2].isdigit()):
            raise ValueError("--versao deve ser v1, v2...")
        if not args.conferir:
            if args.versao and (reel / "versoes" / args.versao).is_dir():
                raise ValueError(f"{args.versao} já foi arquivada em versoes/: rode sem --versao para criar a próxima")
            if args.fase == "final" and not args.versao:
                args.versao = proxima_versao(reel)
            reel.mkdir(parents=True, exist_ok=True)
            fala = video_da_fala(args.nome) if com_voz else None
            if fala:
                print("  Transcrição, voz e vídeo sem animação...")
                gravar_transcricao(args.nome, reel, fala)
                tirar_audio(fala, reel / "audio" / "voz-tratada.wav")
                copiar(fala, reel / "video" / "sem-animacao.mp4")
                crua = pastas.arquivo_da_etapa(args.nome, pastas.SUAVIZADOS)
                if crua and crua.is_file():
                    tirar_audio(crua, reel / "audio" / "voz-original.wav")
            gravacoes = da_bancada(args.nome, args.gravacoes) if args.gravacoes else base / pastas.PARTES / "transcricao.md"
            if gravacoes.is_file():
                gravar_texto(reel / "transcricao" / "gravacoes.md", gravacoes.read_text(encoding="utf-8"))
            musica = da_bancada(args.nome, args.musica) if args.musica else base / pastas.MOTION / "trilha.wav"
            if musica.is_file():
                tirar_audio(musica, reel / "audio" / "musica.wav")
            origem = da_bancada(args.nome, args.video) if args.video else None
            if args.fase == "final":
                origem = origem or video_final(args.nome)
                destino = reel / args.versao / f"{nome_do_reel(reel, args.nome)}-{args.versao}.mp4"
            else:
                destino = reel / "rascunho" / f"{nome_do_reel(reel, args.nome)}-rascunho.mp4"
            if origem and args.fase != "fala":
                if origem.resolve().parent == destino.resolve().parent:
                    destino = reel / origem.resolve().relative_to(reel.resolve())     # já está na pasta da versão
                else:
                    copiar(origem, destino)
                atual = destino
                if args.fase == "final":
                    tirar_audio(destino, reel / "audio" / "mistura-final.wav")
            for r in DA_EDICAO:
                if (base / r).is_file():
                    copiar(base / r, reel / "edicao" / Path(r).name)
            escrever_indice(args.nome, reel, atual)
            print(f"  -> {reel}")
        if args.fase == "final":
            prontos = [atual] if atual else sorted([*reel.glob(f"{args.versao or 'v*'}/*.mp4"), *([] if args.versao else reel.glob("final/*.mp4"))], key=lambda p: p.stat().st_mtime)
            if prontos:
                conferir_final(prontos[-1])
        faltam = [r for r in obrigatorios(args.fase, com_voz, args.versao) if not any(reel.glob(r))
                  and not (r == "v*/*.mp4" and any(reel.glob("final/*.mp4")))]       # já arquivado
        if args.fase != "fala" and not (reel / "audio" / "musica.wav").is_file():
            print("  [aviso] sem audio/musica.wav: certo só se o vídeo não tem música")
        if args.fase == "final" and not (reel / "roteiro.md").is_file():
            print("  [aviso] sem roteiro.md na pasta do reel: salve ali o roteiro e a legenda do post")
        if faltam:
            print("Falta na pasta do reel:\n  " + "\n  ".join(faltam))
            return 1
        print("Pasta do reel completa para esta fase.")
        return 0
    except (FileNotFoundError, ValueError, subprocess.CalledProcessError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for saida in (sys.stdout, sys.stderr):
        saida.reconfigure(encoding="utf-8")
    sys.exit(main())
