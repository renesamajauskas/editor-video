"""Remove do vídeo os erros de fala apontados em uma análise (repetições, falsos começos etc.)
e reajusta a transcrição com os novos tempos.

Uso:
    python 04-remover-erros.py meu-video
    python 04-remover-erros.py meu-video --sugerir
    python 04-remover-erros.py meu-video minha_analise.json --simular
    python 04-remover-erros.py video.mp4 analise.json -o minha_pasta -t pasta_transcricoes

O vídeo pode ser informado pelo nome (usa videos/<nome>/etapas/03-sem-silencio/<nome>.mp4,
saída do 03-remover-silencios.py), pela pasta videos/<nome> ou pelo caminho (veja pastas.py).
Ele deve ser o mesmo ao qual a transcrição se refere: por padrão, a transcrição é lida de
videos/<nome>/etapas/03-sem-silencio/<nome>.json. Use --transcricoes para apontar outra
pasta (por exemplo, videos/<nome>/transcricoes para o vídeo original).

Sem a análise na linha de comando, é usada videos/<nome>/etapas/04-sem-erros/analise-erros.json.
A análise é um JSON com a lista de trechos a remover. Cada trecho aponta as palavras
(posição 0, 1, 2... na transcrição lida, ambos os extremos incluídos) ou um intervalo de tempo:
    [
      {"de": 12, "ate": 17, "motivo": "repetição: 'eu estou gravando ele como um teste'"},
      {"inicio": 30.5, "fim": 32.1, "motivo": "falso começo"}
    ]
O campo "motivo" é opcional. Também é aceito {"cortes": [...]}.

Ao apontar palavras, o corte vai do meio da pausa antes da primeira palavra até o meio da
pausa depois da última. Como o modelo de transcrição erra o início e o fim das palavras
curtas em até ~0,3 s, cada ponto de corte é depois ajustado ao áudio: ele é movido para a
ponto mais silencioso por perto (até 0,4 s), mantendo só uma pequena sobra de pausa junto
da fala (--manter-pausa). Use --sem-ajuste para cortar exatamente nos tempos da transcrição.

Com --sugerir, o script só lista (são candidatos: parte deles é só o modelo errando o tempo
de uma palavra curta, então confira o contexto antes de cortar) os sons que o áudio tem e a transcrição não (gaguejadas
que o modelo juntou em uma palavra só, por exemplo "na na" transcrito como "na") e as
respirações longas, para você incluí-los na análise com "inicio"/"fim". Nesse modo a análise
é opcional.

São gerados, em videos/<nome>/etapas/04-sem-erros (ou -o):
  - <nome>.mp4, o vídeo sem os trechos removidos;
  - <nome>.json e <nome>.txt, a transcrição sem as palavras removidas e com os tempos
    ajustados ao novo vídeo (mesmo formato do 02-transcrever-audio.py, além do campo
    "cortes_removidos", que traz os intervalos em tempo do vídeo recebido).
Os tempos estão em segundos.

Requer o FFmpeg instalado e disponível no PATH.
"""

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

import pastas

DURACAO_MINIMA_TRECHO = 0.02   # trechos menores que isso são ignorados
TAXA_AMOSTRAGEM = 16000
PASSO_ENERGIA = 0.01           # segundos por valor de volume (RMS)
LIMIAR_DB_PADRAO = 4.0         # dB acima do ruído de fundo para considerar que há som
ALCANCE_AJUSTE = 0.40          # até onde, em segundos, procurar uma pausa para mover o corte
PAUSA_FOLGA_DB = 8.0           # dB acima do ponto mais quieto da vizinhança que ainda contam como pausa
PAUSA_MINIMA = 0.05            # segundos seguidos de baixo volume para contar como pausa
MANTER_PAUSA_PADRAO = 0.12     # segundos de pausa mantidos junto da fala em cada ponta do corte
JANELA_SUAVE = 5               # quadros (50 ms) usados para suavizar o volume ao procurar pausas
SOM_MINIMO = 0.15              # segundos de som para ser listado em --sugerir
LACUNA_MINIMA = 0.30           # só procura sons sem palavra em lacunas maiores que isso


def _carregar_modulo_silencios():
    """Importa o 03-remover-silencios.py (o nome tem hífen e começa com número, então não dá para usar import)."""
    caminho = Path(__file__).resolve().parent / "03-remover-silencios.py"
    spec = importlib.util.spec_from_file_location("remover_silencios", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


silencios = _carregar_modulo_silencios()


def carregar_analise(caminho):
    """Lê o JSON da análise e devolve a lista de trechos."""
    caminho = Path(caminho)
    if not caminho.is_file():
        raise FileNotFoundError(f"Análise não encontrada: {caminho}")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    trechos = dados["cortes"] if isinstance(dados, dict) else dados
    if not isinstance(trechos, list):
        raise ValueError('A análise deve ser uma lista de trechos (ou {"cortes": [...]}).')
    return trechos


def intervalo_do_trecho(trecho, palavras, duracao):
    """Converte um trecho da análise em um intervalo (inicio, fim) em segundos."""
    if "de" in trecho and "ate" in trecho:
        de, ate = int(trecho["de"]), int(trecho["ate"])
        if not 0 <= de <= ate < len(palavras):
            raise ValueError(
                f"Palavras fora da transcrição (0 a {len(palavras) - 1}): de={de}, ate={ate}"
            )
        if de == 0:
            inicio = 0.0
        else:
            inicio = (palavras[de - 1]["fim"] + palavras[de]["inicio"]) / 2
        if ate == len(palavras) - 1:
            fim = duracao
        else:
            fim = (palavras[ate]["fim"] + palavras[ate + 1]["inicio"]) / 2
        return inicio, fim
    if "inicio" in trecho and "fim" in trecho:
        return float(trecho["inicio"]), float(trecho["fim"])
    raise ValueError(f'Trecho inválido (use "de"/"ate" ou "inicio"/"fim"): {trecho}')


def carregar_energia(video):
    """Volume (dB RMS) do áudio do vídeo a cada PASSO_ENERGIA segundos."""
    resultado = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1",
         "-ar", str(TAXA_AMOSTRAGEM), "-f", "s16le", "-"],
        capture_output=True,
    )
    if resultado.returncode != 0:
        raise RuntimeError(resultado.stderr.decode(errors="replace")[-500:])
    audio = np.frombuffer(resultado.stdout, dtype=np.int16).astype(np.float64) / 32768
    passo = int(TAXA_AMOSTRAGEM * PASSO_ENERGIA)
    quadros = len(audio) // passo
    quadrado = audio[:quadros * passo].reshape(quadros, passo) ** 2
    return 20 * np.log10(np.sqrt(quadrado.mean(axis=1)) + 1e-9)


def limiar_de_som(energia, limiar_db):
    """Volume acima do qual há som: ruído de fundo (10º percentil) mais `limiar_db`."""
    return float(np.percentile(energia, 10)) + limiar_db


def pausa_perto(suave, alvo):
    """Pausa mais próxima de `alvo` (dentro de ALCANCE_AJUSTE) como (inicio, fim) em segundos.

    Em vez de um limiar fixo (que falha quando o ruído de fundo varia), usa o ponto de menor
    volume da vizinhança como referência: pausa é todo trecho de pelo menos PAUSA_MINIMA que
    fica até PAUSA_FOLGA_DB acima desse mínimo. Entre as pausas da vizinhança, vale a mais
    próxima de `alvo` (a que o contém, se houver).
    """
    a = max(0, int((alvo - ALCANCE_AJUSTE) / PASSO_ENERGIA))
    b = min(len(suave), int((alvo + ALCANCE_AJUSTE) / PASSO_ENERGIA) + 1)
    if b <= a:
        return None
    janela = suave[a:b]
    quieto = np.append(janela <= janela.min() + PAUSA_FOLGA_DB, False)
    melhor, menor, inicio = None, None, None
    for i, e_quieto in enumerate(quieto):
        if e_quieto and inicio is None:
            inicio = i
        elif not e_quieto and inicio is not None:
            if (i - inicio) * PASSO_ENERGIA >= PAUSA_MINIMA:
                t0, t1 = (a + inicio) * PASSO_ENERGIA, (a + i) * PASSO_ENERGIA
                distancia = 0.0 if t0 <= alvo <= t1 else min(abs(t0 - alvo), abs(t1 - alvo))
                if menor is None or distancia < menor:
                    melhor, menor = (t0, t1), distancia
            inicio = None
    return melhor


def ajustar_ao_silencio(cortes, energia, duracao, manter, fixos=(), palavras_mantidas=()):
    """Move o começo e o fim de cada corte para dentro de uma pausa real do áudio.

    O modelo de transcrição erra o início e o fim das palavras curtas em até ~0,3 s, então o
    corte feito nos tempos da transcrição pode cair no meio de uma palavra ou de uma respiração.
    O começo do corte fica `manter` segundos depois de a fala anterior parar e o fim `manter`
    segundos antes de a fala seguinte começar. Os tempos em `fixos` (trechos apontados por
    "inicio"/"fim") nunca são movidos, e `palavras_mantidas` impede o ajuste de invadir uma
    palavra vizinha que deve permanecer no vídeo.
    """
    suave = np.convolve(energia, np.ones(JANELA_SUAVE) / JANELA_SUAVE, mode="same")
    ajustados = []
    for inicio, fim in cortes:
        novo_inicio, novo_fim = inicio, fim
        pausa_ini = None if inicio <= 0 or inicio in fixos else pausa_perto(suave, inicio)
        pausa_fim = None if fim >= duracao or fim in fixos else pausa_perto(suave, fim)
        if pausa_ini and pausa_ini == pausa_fim:
            ajustados.append((inicio, fim))   # corte inteiro dentro de uma pausa: nada a ajustar
            continue
        if pausa_ini:
            novo_inicio = min(pausa_ini[0] + manter, pausa_ini[1])
        if pausa_fim:
            novo_fim = max(pausa_fim[1] - manter, pausa_fim[0])
        # Trava de palavra protegida: não permite que o ajuste invada palavras mantidas vizinhas.
        if palavras_mantidas:
            anteriores = [p["fim"] for p in palavras_mantidas if p["fim"] <= inicio + 0.02]
            seguintes = [p["inicio"] for p in palavras_mantidas if p["inicio"] >= fim - 0.02]
            if anteriores:
                novo_inicio = max(novo_inicio, max(anteriores))
            if seguintes:
                novo_fim = min(novo_fim, min(seguintes))
        if novo_fim - novo_inicio <= DURACAO_MINIMA_TRECHO:
            novo_inicio, novo_fim = inicio, fim
        ajustados.append((round(novo_inicio, 3), round(novo_fim, 3)))
    return ajustados


def sugerir_sons_sem_palavra(palavras, energia, limiar):
    """Acha sons dentro de lacunas da transcrição (gaguejadas não transcritas, respirações).

    Devolve (inicio, fim, posicao_da_palavra_anterior, volume_maximo) de cada som.
    """
    achados = []
    for i, (atual, proxima) in enumerate(zip(palavras, palavras[1:])):
        inicio, fim = atual["fim"], proxima["inicio"]
        if fim - inicio <= LACUNA_MINIMA:
            continue
        # o fim estimado da palavra costuma vir antes do real, então ignora o começo da lacuna
        a = int((inicio + 0.15) / PASSO_ENERGIA)
        b = int((fim - 0.05) / PASSO_ENERGIA)
        comeco = None
        for k, ativo in enumerate(np.append(energia[a:b] > limiar, False)):
            if ativo and comeco is None:
                comeco = k
            elif not ativo and comeco is not None:
                duracao = (k - comeco) * PASSO_ENERGIA
                if duracao >= SOM_MINIMO:
                    t0 = (a + comeco) * PASSO_ENERGIA
                    achados.append((t0, t0 + duracao, i, float(energia[a + comeco:a + k].max())))
                comeco = None
    return achados


def calcular_cortes(trechos, palavras, duracao):
    """Devolve os intervalos a remover, ordenados, limitados ao vídeo e sem sobreposição."""
    intervalos = []
    for trecho in trechos:
        inicio, fim = intervalo_do_trecho(trecho, palavras, duracao)
        inicio, fim = max(0.0, inicio), min(duracao, fim)
        if fim - inicio > DURACAO_MINIMA_TRECHO:
            intervalos.append([round(inicio, 3), round(fim, 3)])
    intervalos.sort()

    cortes = []
    for inicio, fim in intervalos:
        if cortes and inicio <= cortes[-1][1]:
            cortes[-1][1] = max(cortes[-1][1], fim)
        else:
            cortes.append([inicio, fim])
    return [tuple(c) for c in cortes]


def indices_a_remover(trechos, palavras, duracao):
    """Posições das palavras apontadas pela análise (por posição ou por tempo)."""
    remover = set()
    for trecho in trechos:
        if "de" in trecho and "ate" in trecho:
            remover.update(range(int(trecho["de"]), int(trecho["ate"]) + 1))
        else:
            inicio, fim = intervalo_do_trecho(trecho, palavras, duracao)
            # por tempo só sai a palavra que cabe inteira no corte (sons sem palavra não tiram nenhuma)
            remover.update(
                i for i, p in enumerate(palavras) if inicio <= p["inicio"] and p["fim"] <= fim
            )
    return remover


def ajustar_transcricao(dados, cortes, duracao_nova, remover):
    """Cria a transcrição sem as palavras removidas e com os tempos recalculados."""
    palavras = []
    removidas = 0
    for indice, p in enumerate(dados["palavras"]):
        if indice in remover:
            removidas += 1
            continue
        inicio = silencios.ajustar_tempo(p["inicio"], cortes)
        fim = silencios.ajustar_tempo(p["fim"], cortes)
        palavras.append({
            "palavra": p["palavra"],
            "inicio": round(inicio, 3),
            "fim": round(max(fim, inicio), 3),
        })
    nova = {
        "arquivo": dados.get("arquivo"),
        "duracao": round(duracao_nova, 3),
        "duracao_original": dados.get("duracao"),
        "cortes_removidos": [{"inicio": i, "fim": f} for i, f in cortes],
        "palavras": palavras,
    }
    return nova, removidas


def processar(video, args):
    nome = pastas.nome_do_video(video)
    dados = silencios.carregar_transcricao(video, args.transcricoes or pastas.pasta(nome, pastas.SEM_SILENCIO))
    duracao = silencios.duracao_do_video(video)
    palavras = dados["palavras"]
    energia = carregar_energia(video)
    limiar = limiar_de_som(energia, args.limiar_db)

    if args.sugerir:
        sons = sugerir_sons_sem_palavra(palavras, energia, limiar)
        print(f"  {len(sons)} som(ns) sem palavra na transcrição (limiar {limiar:.1f} dB):")
        for inicio, fim, i, volume in sons:
            print(f"    {inicio:7.2f}s -> {fim:7.2f}s ({fim - inicio:.2f}s, pico {volume:.0f} dB) "
                  f"entre '{palavras[i]['palavra']}' [{i}] e '{palavras[i + 1]['palavra']}' [{i + 1}]")
        if not args.analise:
            return True

    if not args.analise:
        raise ValueError("Informe o JSON da análise (ou use --sugerir).")
    trechos = carregar_analise(args.analise)
    remover = indices_a_remover(trechos, palavras, duracao)
    palavras_mantidas = [p for i, p in enumerate(palavras) if i not in remover]
    cortes = calcular_cortes(trechos, palavras, duracao)
    if cortes and not args.sem_ajuste:
        originais = cortes
        fixos = {round(float(t), 3) for tr in trechos if "inicio" in tr and "fim" in tr
                 for t in (tr["inicio"], tr["fim"])}
        cortes = ajustar_ao_silencio(cortes, energia, duracao, args.manter_pausa, fixos, palavras_mantidas)
        print("  Pontos de corte ajustados às pausas do áudio:")
        for (i0, f0), (i1, f1) in zip(originais, cortes):
            print(f"    {i0:7.2f}s -> {f0:7.2f}s  =>  {i1:7.2f}s -> {f1:7.2f}s")
    if not cortes:
        print("  Nenhum trecho a remover; o vídeo não foi alterado.")
        return False

    removido = sum(f - i for i, f in cortes)
    duracao_nova = duracao - removido
    print(f"  {len(cortes)} trecho(s) removido(s): {removido:.1f}s de {duracao:.1f}s "
          f"(novo vídeo: {duracao_nova:.1f}s)")
    for i, f in cortes:
        print(f"    {i:8.2f}s -> {f:8.2f}s")

    nova, palavras_removidas = ajustar_transcricao(dados, cortes, duracao_nova, remover)
    print(f"  {palavras_removidas} palavra(s) removida(s) da transcrição")
    if args.simular:
        print("  [simulação] nada foi gerado.")
        return True

    pasta_saida = Path(args.saida) if args.saida else pastas.pasta(nome, pastas.SEM_ERROS)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / f"{nome}.mp4"
    if not silencios.cortar_video(video, silencios.trechos_mantidos(cortes, duracao), destino):
        raise RuntimeError("O FFmpeg falhou ao cortar o vídeo.")

    destino_json = pasta_saida / f"{nome}.json"
    destino_json.write_text(json.dumps(nova, ensure_ascii=False, indent=2), encoding="utf-8")
    destino_txt = pasta_saida / f"{nome}.txt"
    destino_txt.write_text(" ".join(p["palavra"] for p in nova["palavras"]), encoding="utf-8")
    print(f"  -> {destino}")
    print(f"  -> {destino_json}")
    print(f"  -> {destino_txt}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Remove do vídeo os erros de fala apontados em uma análise e ajusta os tempos da transcrição."
    )
    parser.add_argument(
        "video", help="Nome do vídeo, pasta videos/<nome> ou arquivo de vídeo a editar "
                      "(com o nome: videos/<nome>/etapas/03-sem-silencio/<nome>.mp4)",
    )
    parser.add_argument(
        "analise", nargs="?",
        help="JSON com os trechos a remover (padrão: videos/<nome>/etapas/04-sem-erros/analise-erros.json; "
             "opcional com --sugerir)",
    )
    parser.add_argument(
        "-o", "--saida",
        help="Pasta de saída (padrão: videos/<nome>/etapas/04-sem-erros)",
    )
    parser.add_argument(
        "-t", "--transcricoes",
        help="Pasta com o JSON de transcrição do vídeo (padrão: videos/<nome>/etapas/03-sem-silencio)",
    )
    parser.add_argument(
        "--simular", action="store_true",
        help="Só mostra o que seria removido, sem gerar vídeo nem transcrição",
    )
    parser.add_argument(
        "--sugerir", action="store_true",
        help="Lista os sons do áudio que não estão na transcrição (gaguejadas, respirações)",
    )
    parser.add_argument(
        "--sem-ajuste", action="store_true",
        help="Corta exatamente nos tempos da transcrição, sem ajustar às pausas do áudio",
    )
    parser.add_argument(
        "--manter-pausa", type=float, default=MANTER_PAUSA_PADRAO,
        help=f"Segundos de pausa mantidos junto da fala em cada ponta do corte (padrão: {MANTER_PAUSA_PADRAO})",
    )
    parser.add_argument(
        "--limiar-db", type=float, default=LIMIAR_DB_PADRAO,
        help=f"Só para --sugerir: dB acima do ruído de fundo para considerar que há som (padrão: {LIMIAR_DB_PADRAO})",
    )
    args = parser.parse_args()

    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("FFmpeg/ffprobe não encontrado. Instale-o e adicione ao PATH (https://ffmpeg.org/download.html).")

    video = pastas.resolver(args.video, pastas.SEM_SILENCIO)
    if not video.is_file():
        sys.exit(f"Vídeo não encontrado: {video}")

    nome = pastas.nome_do_video(video)
    analise_padrao = pastas.pasta(nome, pastas.SEM_ERROS) / pastas.NOME_ANALISE_ERROS
    if not args.analise and not args.sugerir:
        if not analise_padrao.is_file():
            parser.error(f"informe o JSON da análise (ou use --sugerir); não existe {analise_padrao}")
        args.analise = str(analise_padrao)
    if args.sugerir and not args.analise:
        args.simular = True

    print(f"Removendo erros de fala de: {video.name} ({nome})")
    try:
        processar(video, args)
    except Exception as erro:
        sys.exit(f"[erro] Falha ao processar {video.name}:\n{erro}")


if __name__ == "__main__":
    main()
