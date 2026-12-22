"""Cria efeitos sonoros sob demanda via earshot (opcional) e monta o painel HTML de escolha.

Usado pela IA quando uma cena pede um som que não está no catálogo, ou quando a pessoa não gostou
de um efeito na prévia e quer testar alternativas/ajustes antes de escolher.

Uso (da pasta editor-video/):
    python editor/etapas/criar-som.py "heavy wooden door slamming" --nome porta_pesada --n 3
    python editor/etapas/criar-som.py "short metallic click" --nome clique_metal --n 3 --video videos/meu/previas/previa-motion.mp4 --instante 14.2
    python editor/etapas/criar-som.py "soft click" --nome click --mais-grave --n 3
    python editor/etapas/criar-som.py "espresso machine steaming" --nome cafe --construir --parte "steam hissing" --parte "low hum"
    python editor/etapas/criar-som.py --salvar caminho/escolhido.wav --nome porta_pesada

Saída:
    - Os arquivos .wav candidatos + trecho.mp4 (quando --video e --instante forem passados)
    - escolher-som.html: painel interativo no navegador para ouvir cada opção isolada ou sincronizada
      exatamente no instante do vídeo, marcar a decisão e copiar o resumo para o chat.

Requer earshot opcional instalado (ver assets/sound-effects/earshot/LEIAME.md). Sem ele, avisa
de forma limpa sem quebrar o editor.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pastas


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def salvar_no_pacote(arquivos: list[str], nome: str):
    destino_dir = pastas.PASTA_ASSETS / "sound-effects" / "earshot"
    destino_dir.mkdir(parents=True, exist_ok=True)
    nomes_path = destino_dir / "nomes.json"
    mapa = json.loads(nomes_path.read_text(encoding="utf-8-sig")) if nomes_path.is_file() else {}

    salvos = []
    for idx, arq in enumerate(arquivos, start=1):
        src = Path(arq).resolve()
        if not src.is_file():
            sys.exit(f"Arquivo não encontrado para salvar: {src}")
        dst_name = f"{nome}.wav" if len(arquivos) == 1 else f"{nome}-{idx}.wav"
        shutil.copy2(src, destino_dir / dst_name)
        salvos.append(dst_name)

    mapa[nome] = salvos[0] if len(salvos) == 1 else salvos
    nomes_path.write_text(json.dumps(mapa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  Salvo em assets/sound-effects/earshot/ ({nome} -> {mapa[nome]})")


def extrair_trecho_video(video: Path, instante: float, antes: float, depois: float, destino: Path) -> tuple[bool, float]:
    if not video.is_file() or shutil.which("ffmpeg") is None:
        return False, 0.0
    inicio = max(0.0, instante - antes)
    duracao = (instante - inicio) + depois
    offset = instante - inicio
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{inicio:.3f}", "-i", str(video), "-t", f"{duracao:.3f}",
        "-vf", "scale=360:-2:flags=lanczos",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
        str(destino),
    ]
    r = rodar(cmd)
    return (r.returncode == 0 and destino.is_file()), offset


def montar_html(
    pasta: Path,
    nome: str,
    pedido: str,
    candidatos: list[dict],
    tem_video: bool,
    offset_s: float,
    instante_orig: float | None,
    saida_earshot: str,
):
    video_bloco = ""
    if tem_video:
        inst_txt = f"{instante_orig:.2f} s" if instante_orig is not None else f"{offset_s:.2f} s"
        video_bloco = f"""
  <div class="video-box">
    <video id="vid" src="trecho.mp4" playsinline controls></video>
    <div class="vmeta">
      <div><strong>Trecho do vídeo (baixa resolução)</strong></div>
      <div class="muted">O som entra sincronizado em <code>{offset_s:.2f} s</code> do clipe (instante <code>{inst_txt}</code> do vídeo).</div>
      <label class="vol">Volume do efeito: <input id="sfxVol" type="range" min="0.1" max="1.5" step="0.05" value="0.85"> <span id="sfxVolVal">85%</span></label>
      <label class="vol"><input id="muteVid" type="checkbox"> Silenciar áudio original do trecho</label>
    </div>
  </div>"""

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Escolher som: {nome}</title>
<style>
  :root {{
    --bg: #0c0d10; --card: #15171c; --border: #262933; --text: #eceef2;
    --muted: #939aa8; --accent: #3b82f6; --green: #22c55e;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }}
  .wrap {{ max-width: 980px; margin: 0 auto; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; }}
  .sub {{ color: var(--muted); margin: 0 0 18px; font-size: 14px; line-height: 1.5; }}
  .video-box {{ display: flex; gap: 18px; align-items: center; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; margin-bottom: 18px; flex-wrap: wrap; }}
  .video-box video {{ width: 220px; max-height: 390px; border-radius: 8px; background: #000; }}
  .vmeta {{ flex: 1; min-width: 240px; display: flex; flex-direction: column; gap: 10px; font-size: 13px; }}
  .muted {{ color: var(--muted); }}
  .vol {{ display: flex; align-items: center; gap: 8px; color: var(--text); font-size: 13px; }}
  .list {{ display: flex; flex-direction: column; gap: 10px; margin-bottom: 18px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; display: flex; gap: 12px; align-items: center; justify-content: space-between; flex-wrap: wrap; }}
  .info {{ display: flex; flex-direction: column; gap: 3px; }}
  .fname {{ font-family: ui-monospace, Consolas, monospace; font-weight: 700; font-size: 15px; }}
  .meta {{ font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: var(--muted); }}
  .actions {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  .btn {{ background: #22252f; color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; font-weight: 600; cursor: pointer; font-size: 13px; }}
  .btn:hover {{ border-color: var(--accent); }}
  .btn.pri {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .btn.playing {{ background: var(--green); border-color: var(--green); color: #052010; }}
  .decide {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }}
  select, input[type="text"] {{ background: #0f1116; color: var(--text); border: 1px solid var(--border); border-radius: 7px; padding: 8px 10px; font-size: 13px; width: 100%; }}
  .row-form {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  @media (max-width: 680px) {{ .row-form {{ grid-template-columns: 1fr; }} }}
  .status {{ font-size: 13px; color: var(--green); font-weight: 600; }}
  details {{ margin-top: 16px; color: var(--muted); font-size: 12px; }}
  pre {{ background: #090a0d; padding: 10px; border-radius: 8px; overflow-x: auto; color: #b7c0d1; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>Escolher som: <code>{nome}</code></h1>
  <p class="sub">Pedido no earshot: <code>{pedido}</code>. Ouça cada opção isolada{" ou sincronizada no trecho do vídeo" if tem_video else ""}, escolha o vencedor ou peça um ajuste, e clique em <strong>Copiar escolha</strong>.</p>
  {video_bloco}
  <div id="list" class="list"></div>
  <div class="decide">
    <div class="row-form">
      <div>
        <label class="muted" style="font-size:12px;">Decisão</label>
        <select id="decisao">
          {''.join(f'<option value="{c["file"]}">Usar {c["file"]}</option>' for c in candidatos)}
          <option value="REFAZER">Nenhum serviu (gerar novas opções / ajustar)</option>
          <option value="SEM_SOM">Deixar sem som neste momento</option>
        </select>
      </div>
      <div>
        <label class="muted" style="font-size:12px;">Onde guardar se aprovar</label>
        <select id="escopo">
          <option value="video">Só neste vídeo</option>
          <option value="padrao">Salvar no pacote padrão (assets/sound-effects/earshot/nomes.json)</option>
        </select>
      </div>
    </div>
    <input id="obs" type="text" placeholder="Sugestão de ajuste (ex.: mais grave, mais curto, menos eco, outro estilo...)">
    <div style="display:flex; gap:10px; align-items:center;">
      <button class="btn pri" onclick="copiar()">Copiar escolha para o chat</button>
      <button class="btn" onclick="parar()">Parar tudo</button>
      <span id="status" class="status"></span>
    </div>
  </div>
  <details>
    <summary>Saída técnica do earshot (alternativas e medições)</summary>
    <pre>{saida_earshot.replace('&', '&amp;').replace('<', '&lt;')}</pre>
  </details>
</div>
<script>
const CANDIDATOS = {json.dumps(candidatos, ensure_ascii=False)};
const TEM_VIDEO = {"true" if tem_video else "false"};
const OFFSET_S = {offset_s:.4f};
let audioAtual = null, btnAtual = null, timerSfx = null;

const vid = document.getElementById('vid');
const volSlider = document.getElementById('sfxVol');
const volVal = document.getElementById('sfxVolVal');
const muteVid = document.getElementById('muteVid');
if (volSlider) volSlider.oninput = () => {{ volVal.textContent = Math.round(volSlider.value * 100) + '%'; }};
if (muteVid && vid) muteVid.onchange = () => {{ vid.muted = muteVid.checked; }};

function parar() {{
  if (timerSfx) {{ clearTimeout(timerSfx); timerSfx = null; }}
  if (audioAtual) {{ audioAtual.pause(); audioAtual.currentTime = 0; audioAtual = null; }}
  if (vid) {{ vid.pause(); }}
  if (btnAtual) {{ btnAtual.classList.remove('playing'); btnAtual = null; }}
}}

function tocarSo(file, btn) {{
  parar();
  const a = new Audio(file);
  a.volume = Math.min(1, volSlider ? Number(volSlider.value) : 0.9);
  audioAtual = a; btnAtual = btn; btn.classList.add('playing');
  a.onended = () => {{ if (btnAtual === btn) {{ btn.classList.remove('playing'); btnAtual = null; audioAtual = null; }} }};
  a.play();
}}

function tocarNoVideo(file, peakS, btn) {{
  if (!vid) return tocarSo(file, btn);
  parar();
  btnAtual = btn; btn.classList.add('playing');
  const a = new Audio(file);
  a.volume = Math.min(1, volSlider ? Number(volSlider.value) : 0.85);
  audioAtual = a;
  vid.currentTime = 0;
  vid.muted = muteVid ? muteVid.checked : false;
  const delayMs = Math.max(0, (OFFSET_S - (peakS || 0)) * 1000);
  vid.play().then(() => {{
    timerSfx = setTimeout(() => {{ a.play(); }}, delayMs);
  }});
  vid.onended = () => {{ if (btnAtual === btn) {{ btn.classList.remove('playing'); btnAtual = null; }} }};
}}

const list = document.getElementById('list');
CANDIDATOS.forEach((c, i) => {{
  const card = document.createElement('div');
  card.className = 'card';
  card.innerHTML = `<div class="info"><div class="fname">#${{i + 1}} · ${{c.file}}</div><div class="meta">${{c.info}}</div></div>`;
  const acts = document.createElement('div');
  acts.className = 'actions';
  const b1 = document.createElement('button');
  b1.className = 'btn';
  b1.textContent = '▶ Ouvir som';
  b1.onclick = () => tocarSo(c.file, b1);
  acts.appendChild(b1);
  if (TEM_VIDEO) {{
    const b2 = document.createElement('button');
    b2.className = 'btn pri';
    b2.textContent = '▶ Testar no vídeo';
    b2.onclick = () => tocarNoVideo(c.file, c.peak_s, b2);
    acts.appendChild(b2);
  }}
  card.appendChild(acts);
  list.appendChild(card);
}});

function copiar() {{
  const dec = document.getElementById('decisao').value;
  const escopo = document.getElementById('escopo').value;
  const obs = document.getElementById('obs').value.trim();
  const linhas = [
    `Escolha de som ({nome}): ${{dec}}`,
    `Escopo: ${{escopo === 'padrao' ? 'salvar no pacote padrão (nomes.json)' : 'só neste vídeo'}}`,
  ];
  if (obs) linhas.push(`Ajuste / obs: ${{obs}}`);
  navigator.clipboard.writeText(linhas.join('\\n')).then(() => {{
    const st = document.getElementById('status');
    st.textContent = 'Copiado! Cole no chat.';
    setTimeout(() => st.textContent = '', 3500);
  }});
}}
</script>
</body>
</html>
"""
    destino = pasta / "escolher-som.html"
    destino.write_text(html, encoding="utf-8")
    return destino


def parse_linhas_earshot(saida: str, pasta: Path) -> list[dict]:
    import re
    encontrados = []
    for linha in saida.splitlines():
        m = re.match(r"^([^:\s]+\.wav):\s+(.+)$", linha.strip())
        if not m:
            continue
        arq = Path(m.group(1)).name
        if not (pasta / arq).is_file():
            continue
        info = m.group(2)
        pm = re.search(r"peak at\s+([\d.]+)\s*s", info)
        encontrados.append({
            "file": arq,
            "info": info,
            "peak_s": float(pm.group(1)) if pm else 0.0,
        })
    if not encontrados:
        for wav in sorted(pasta.glob("*.wav")):
            encontrados.append({"file": wav.name, "info": "WAV gerado", "peak_s": 0.0})
    return encontrados


def main():
    parser = argparse.ArgumentParser(description="Cria efeitos sonoros via earshot e gera painel HTML de escolha.")
    parser.add_argument("pedido", nargs="?", help="Descrição do som em inglês (ex.: 'heavy wooden door slamming')")
    parser.add_argument("--nome", required=True, help="Nome curto do som (usado nos arquivos e no nomes.json)")
    parser.add_argument("--n", type=int, default=3, help="Quantidade de variações (padrão: 3)")
    parser.add_argument("--sound", help="ID exato de um design do catálogo do earshot (ex.: door/shut)")
    parser.add_argument("--duracao", type=float, help="Duração desejada em segundos")
    parser.add_argument("--mais-grave", action="store_true", help="Deixa o som mais grave e encorpado")
    parser.add_argument("--mais-agudo", action="store_true", help="Deixa o som mais agudo e brilhante")
    parser.add_argument("--mais-curto", action="store_true", help="Deixa o som menor e mais seco")
    parser.add_argument("--mais-suave", action="store_true", help="Reduz energia/dureza do ataque")
    parser.add_argument("--construir", action="store_true", help="Usa earshot build (monta por partes quando não há no catálogo)")
    parser.add_argument("--parte", action="append", default=[], help="Parte para --construir (pode repetir)")
    parser.add_argument("--video", help="Vídeo .mp4 para gerar trecho curto de teste sincronizado no HTML")
    parser.add_argument("--instante", type=float, help="Segundo exato no vídeo onde o som deve entrar")
    parser.add_argument("--antes", type=float, default=2.0, help="Segundos de vídeo antes do instante (padrão: 2.0)")
    parser.add_argument("--depois", type=float, default=2.5, help="Segundos de vídeo depois do instante (padrão: 2.5)")
    parser.add_argument("-o", "--saida", help="Pasta de saída (padrão: videos/_sons-criados/<nome>)")
    parser.add_argument("--salvar", nargs="+", help="Salva 1 ou mais WAVs aprovados em assets/sound-effects/earshot/ e atualiza nomes.json")
    args = parser.parse_args()

    if args.salvar:
        salvar_no_pacote(args.salvar, args.nome)
        return

    if not args.pedido and not args.sound:
        sys.exit("Informe a descrição em inglês do som ou --sound <id> (ou use --salvar <wav> --nome <nome>).")

    earshot_bin = shutil.which("earshot")
    if not earshot_bin:
        sys.exit(
            "O earshot opcional não está instalado neste computador.\n"
            "Para criar sons sob demanda, siga as instruções em assets/sound-effects/earshot/LEIAME.md.\n"
            "Sem ele, use os 19 sons prontos em assets/sound-effects/earshot/, codigo/ ou kenney-*/."
        )

    pasta = Path(args.saida).resolve() if args.saida else (pastas.PASTA_VIDEOS / "_sons-criados" / args.nome)
    pasta.mkdir(parents=True, exist_ok=True)
    for antigo in pasta.glob("*.wav"):
        antigo.unlink()

    pedido = args.pedido or args.sound
    out_wav = pasta / f"{args.nome}.wav"

    if args.construir:
        cmd = [earshot_bin, "build", pedido, "-o", str(out_wav)]
        for p in args.parte:
            cmd += ["--part", p]
    else:
        cmd = [earshot_bin, "make", pedido, "-o", str(out_wav), "--n", str(args.n)]
        if args.sound:
            cmd += ["--sound", args.sound]
        if args.duracao:
            cmd += ["--dur", str(args.duracao)]
        if args.mais_grave:
            cmd += ["--size", "0.65", "--bright", "-0.6"]
        if args.mais_agudo:
            cmd += ["--size", "-0.55", "--bright", "0.65"]
        if args.mais_curto:
            cmd += ["--size", "-0.5", "--ring", "-0.6", "--space", "-0.5"]
        if args.mais_suave:
            cmd += ["--energy", "-0.5", "--hard", "-0.5"]

    print(f"  Gerando som via earshot ({args.nome})...")
    r = rodar(cmd)
    saida = (r.stdout or "") + ("\n" + r.stderr if r.stderr else "")
    if r.returncode != 0:
        sys.exit(f"Erro ao gerar som com earshot:\n{saida.strip()}")

    candidatos = parse_linhas_earshot(saida, pasta)
    tem_video, offset_s = False, 0.0
    if args.video and args.instante is not None:
        print(f"  Recortando trecho do vídeo ao redor de {args.instante:.2f} s...")
        tem_video, offset_s = extrair_trecho_video(
            Path(args.video).resolve(), args.instante, args.antes, args.depois, pasta / "trecho.mp4"
        )

    html_path = montar_html(pasta, args.nome, pedido, candidatos, tem_video, offset_s, args.instante, saida.strip())
    print(f"  {len(candidatos)} opção(ões) gerada(s) em {pasta}")
    print(f"  Painel de escolha -> {html_path}")


if __name__ == "__main__":
    main()
