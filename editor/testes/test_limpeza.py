"""Testes do fim do processo: limpar.py, efeitos.py, arquivar-post.py e a numeração do 11-entregar.py.

Uso (da raiz de editor-video):
    python -m unittest discover -s editor/testes -p test_limpeza.py -v

Cada teste monta um editor inventado em uma pasta temporária, com vídeos de mentira feitos pelo FFmpeg. Nada vai para a
Lixeira de verdade: o descarte é trocado por uma pasta do teste. Roda no layout do Consultório OS e no do editor sozinho.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path

EDITOR = Path(__file__).resolve().parent.parent.parent
MES = f"{date.today():%Y-%m}"
RODAR = """
import runpy, sys, pathlib
etapas, lixeira, modo = sys.argv[1:4]
sys.path.insert(0, etapas)
for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8")
import limpar
limpar.conferir_lixeira = lambda itens: None
limpar.para_a_lixeira = lambda p: p.rename(pathlib.Path(lixeira) / p.name)
if modo == "unix": limpar.NO_WINDOWS = False
sys.argv = ["limpar.py", *sys.argv[4:]]
sys.exit(limpar.main())
"""


PRONTOS = Path(tempfile.mkdtemp(prefix="modelos-limpeza-"))       # vídeos e montagens de mentira, feitos uma vez só


def apagar(pasta):
    """Apaga uma pasta do teste. No Windows, pasta marcada como só leitura recusa: tira a marca antes."""
    for p in [pasta, *pasta.rglob("*")]:
        p.chmod(0o777)
    shutil.rmtree(pasta, ignore_errors=True)


def tearDownModule():
    apagar(PRONTOS)


def video(destino, cor="red", segundos=3):
    destino.parent.mkdir(parents=True, exist_ok=True)
    modelo = PRONTOS / f"{cor}-{segundos}{destino.suffix}"
    if not modelo.is_file():
        gerar(modelo, cor, segundos)
    shutil.copy2(modelo, destino)


def gerar(destino, cor, segundos):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={cor}:s=108x192:r=10:d={segundos}", "-f", "lavfi", "-i",
                    f"sine=440:d={segundos}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    "-shortest", str(destino)], check=True)


def retrato(pasta):
    return {p.relative_to(pasta).as_posix(): p.read_bytes() for p in pasta.rglob("*") if p.is_file()}


@unittest.skipUnless(shutil.which("ffmpeg"), "precisa do FFmpeg")
class Base(unittest.TestCase):
    os_completo = False

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="teste limpeza ção ")).resolve()
        self.addCleanup(apagar, self.tmp)
        if self.os_completo:
            self.marketing = self.tmp / "Operacao" / "marketing"
            self.projeto = self.marketing / "ferramentas" / "editor-video"
            self.posts = self.marketing / "organico" / "reels"
            (self.tmp / "Contexto").mkdir()
        else:
            self.projeto = self.tmp / "outro-nome"
            self.posts = self.projeto / "entregas"
        self.etapas = self.projeto / "editor" / "etapas"
        shutil.copytree(EDITOR / "editor" / "etapas", self.etapas, ignore=shutil.ignore_patterns("__pycache__"))
        (self.projeto / "projeto").mkdir()
        shutil.copy2(EDITOR / "projeto" / "identidade.py", self.projeto / "projeto")
        self.videos, self.lixeira, self.temp = self.projeto / "videos", self.tmp / "lixeira", self.tmp / "temp"
        for p in (self.videos, self.lixeira, self.temp, self.posts):
            p.mkdir(parents=True)
        self.env = {**os.environ, "TEMP": str(self.temp), "TMP": str(self.temp), "TMPDIR": str(self.temp),
                    "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}

    def rodar(self, comando, *args, cwd=None):
        return subprocess.run([*comando, *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=self.env, cwd=cwd or self.projeto)

    def limpar(self, *args, modo="windows"):
        r = self.rodar([sys.executable, "-c", RODAR, str(self.etapas), str(self.lixeira), modo], *args)
        return r.returncode, r.stdout + r.stderr

    def etapa(self, arquivo, *args, cwd=None):
        r = self.rodar([sys.executable, str(self.etapas / arquivo)], *args, cwd=cwd)
        return r.returncode, r.stdout + r.stderr

    def envelhecer(self, *bancadas):
        antes = time.time() - 7200
        for b in bancadas:
            for f in b.rglob("*"):
                if f.is_file():
                    os.utime(f, (antes, antes))

    def montar(self, nome="exame", tipo="com animação", original=True):
        """Bancada e pasta do conteúdo de um vídeo aprovado, prontas para limpar."""
        b, reel = self.videos / nome, self.posts / f"{MES}-{nome}"
        modelo = PRONTOS / f"{nome}-{'os' if self.os_completo else 'sozinho'}"
        if modelo.is_dir():
            shutil.copytree(modelo / "bancada", b)
            shutil.copytree(modelo / "reel", reel)
            for dados in (b / "motion/dados.js", reel / "edicao/dados.js"):
                raiz = (modelo / "raiz.txt").read_text(encoding="utf-8")
                dados.write_text(dados.read_text(encoding="utf-8").replace(json.dumps(raiz)[1:-1], json.dumps(self.tmp.as_posix())[1:-1]), encoding="utf-8")
            self.envelhecer(b)
            return b, reel
        self.produzir(nome, tipo, original)
        shutil.copytree(b, modelo / "bancada")
        shutil.copytree(reel, modelo / "reel")
        (modelo / "raiz.txt").write_text(self.tmp.as_posix(), encoding="utf-8")
        return b, reel

    def produzir(self, nome, tipo, original):
        b, com_voz = self.videos / nome, not tipo.startswith("só animação")
        video(b / "FINAL-motion.mp4", "blue")
        if com_voz:
            video(b / "etapas/06-audio-tratado" / f"{nome}.mp4", "green")
            video(b / "etapas/05-suavizados" / f"{nome}.mp4", "green")
            (b / "etapas/04-sem-erros").mkdir(parents=True)
            palavras = [{"palavra": "Oi.", "inicio": 0.2, "fim": 0.6}, {"palavra": "Tudo.", "inicio": 1.0, "fim": 1.5}]
            (b / "etapas/04-sem-erros" / f"{nome}.json").write_text(json.dumps({"palavras": palavras}), encoding="utf-8")
        if original:
            video(b / "original.mp4", "red")
        motion = b / "motion"
        (motion / "imagens").mkdir(parents=True)
        (motion / "imagens/foto.png").write_bytes(b"foto")
        (motion / "solta.png").write_bytes(b"ninguem usa")
        (motion / "cena.html").write_text('<img src="imagens/foto.png"><script>function cenaContador(){}</script>', encoding="utf-8")
        base = (b / "etapas/06-audio-tratado" / f"{nome}.mp4").as_posix() if com_voz else None
        (motion / "dados.js").write_text("window.DADOS = " + json.dumps({"video": base, "duracao": 3.0, "palavras": []}) + ";", encoding="utf-8")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=220:d=3", str(motion / "trilha.wav")], check=True)
        reel = self.posts / f"{MES}-{nome}"
        codigo, saida = self.etapa("11-entregar.py", nome, "--fase", "final")
        self.assertEqual(codigo, 0, saida)
        (reel / "andamento.md").write_text(
            f"# Andamento: {nome}\n\n- Tipo: {tipo}\n- Postagem:\n\n| Fase | Situação | Aprovada em | Versão aprovada |\n|---|---|---|---|\n"
            "| Fala | aprovada | 01/12/2026 | |\n| Acabamento | aprovada | 02/12/2026 | v1 |\n", encoding="utf-8")
        if not tipo.startswith("só legenda"):
            (reel / "efeitos.md").write_text("| Nº | Nome | Tempo | O que acontece | Como refazer | Som |\n|---|---|---|---|---|---|\n"
                                             "| 1 | Contador que sobe | 0,5 a 2,5 | Sobe | `cenaContador` em cena.html | nenhum |\n", encoding="utf-8")
        self.envelhecer(b)


class TestLimpeza(Base):
    def test_limpa_restaura_e_nao_perde_nada(self):
        b, reel = self.montar()
        antes, original = retrato(b), (b / "original.mp4").read_bytes()
        codigo, saida = self.limpar("exame")
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(retrato(b), antes)
        self.assertFalse((reel / "gravacoes").exists(), "simulação não copia")
        codigo, saida = self.limpar("exame", "--confirmar")
        self.assertEqual(codigo, 0, saida)
        self.assertFalse(b.exists())
        self.assertEqual((reel / "gravacoes/original.mp4").read_bytes(), original)
        guardados = retrato(reel / "edicao/bancada/exame")
        self.assertIn("motion/imagens/foto.png", guardados)
        self.assertNotIn("motion/solta.png", guardados)
        self.assertIn("Bancada limpa", (reel / "ARQUIVOS.md").read_text(encoding="utf-8"))
        pacote = next(self.lixeira.iterdir())
        self.assertEqual(pacote.name, f"VIDEO-{date.today():%Y-%m-%d}-exame")
        if sys.platform == "win32":
            for _ in range(2):                                            # rodar de novo não estraga nada
                subprocess.run([str(pacote / "VOLTAR-AO-LUGAR.cmd"), "direto"], capture_output=True, check=True)
                self.assertEqual(retrato(b), antes)

    def test_reabrir_nao_escreve_por_cima(self):
        b, reel = self.montar()
        self.assertEqual(self.limpar("exame", "--confirmar")[0], 0)
        (b / "motion").mkdir(parents=True)
        (b / "motion/cena.html").write_text("mexida", encoding="utf-8")
        codigo, saida = self.limpar("exame", "--reabrir")
        self.assertEqual(codigo, 0, saida)
        self.assertEqual((b / "motion/cena.html").read_text(encoding="utf-8"), "mexida")
        for r in ("motion/dados.js", "motion/trilha.wav", "motion/imagens/foto.png", "etapas/06-audio-tratado/exame.mp4"):
            self.assertTrue((b / r).is_file(), r)

    def test_recusas(self):
        b, reel = self.montar()
        andamento = (reel / "andamento.md").read_text(encoding="utf-8")

        def recusa(trecho):
            antes = retrato(b)
            codigo, saida = self.limpar("exame", "--confirmar")
            self.assertEqual(codigo, 1, saida)
            self.assertIn(trecho, saida)
            self.assertEqual(retrato(b), antes)

        (reel / "andamento.md").write_text(andamento.replace("| Acabamento | aprovada", "| Acabamento | em revisão"), encoding="utf-8")
        recusa("não está como aprovado")
        (reel / "andamento.md").write_text(andamento, encoding="utf-8")
        (b / ".nao-limpar").touch()
        self.envelhecer(b)
        recusa(".nao-limpar")
        (b / ".nao-limpar").unlink()
        (b / "nota.txt").write_text("agora", encoding="utf-8")
        recusa("há menos de")
        self.envelhecer(b)
        final = next((reel / "v1").glob("*.mp4"))
        inteiro = final.read_bytes()
        final.write_bytes(inteiro[:len(inteiro) // 2])
        recusa("não abre até o fim")
        final.write_bytes(inteiro)
        (reel / "efeitos.md").rename(reel / "guardado.md")
        recusa("falta efeitos.md")
        (reel / "guardado.md").rename(reel / "efeitos.md")
        (b / "original.mp4").unlink()
        recusa("não achei a gravação original")

    def test_todas_as_tomadas_vao_para_gravacoes(self):
        b, reel = self.montar()
        fora = self.tmp / "celular"
        video(fora / "IMG_01.mov", "white")
        video(fora / "IMG_02.mov", "black")
        (b / "partes/audio").mkdir(parents=True)
        for n in ("IMG_01", "IMG_02"):
            (b / f"partes/audio/{n}.mp3").write_bytes(b"x")
        montagem = {"originais": fora.as_posix(), "trechos": [{"fonte": "IMG_01", "inicio": 0, "fim": 1}, {"pausa": 0.4}, {"fonte": "IMG_03", "inicio": 0, "fim": 1}]}
        (b / "montagem.json").write_text(json.dumps(montagem), encoding="utf-8")
        self.envelhecer(b)
        codigo, saida = self.limpar("exame", "--confirmar")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("IMG_03", saida)
        self.assertTrue(b.is_dir())
        video(reel / "gravacoes/IMG_03.mov", "gray")
        codigo, saida = self.limpar("exame", "--confirmar")
        self.assertEqual(codigo, 0, saida)
        self.assertEqual({p.name for p in (reel / "gravacoes").iterdir()}, {"IMG_01.mov", "IMG_02.mov", "IMG_03.mov", "original.mp4"})
        self.assertEqual((reel / "gravacoes/IMG_02.mov").read_bytes(), (fora / "IMG_02.mov").read_bytes())
        self.assertTrue((fora / "IMG_01.mov").is_file(), "a pasta da pessoa não é tocada")

    def test_gravacao_diferente_com_o_mesmo_nome_nao_e_sobrescrita(self):
        b, reel = self.montar()
        video(reel / "gravacoes/original.mp4", "yellow")
        antiga = (reel / "gravacoes/original.mp4").read_bytes()
        nova = (b / "original.mp4").read_bytes()
        self.assertEqual(self.limpar("exame", "--confirmar")[0], 0)
        self.assertEqual((reel / "gravacoes/original.mp4").read_bytes(), antiga)
        self.assertEqual((reel / "gravacoes/original-2.mp4").read_bytes(), nova)

    def test_so_legenda_e_so_animacao(self):
        for nome, tipo, original in (("legendado", "só legenda", True), ("animado", "só animação", False)):
            b, _ = self.montar(nome, tipo, original)
            codigo, saida = self.limpar(nome, "--confirmar")
            self.assertEqual(codigo, 0, saida)
            self.assertFalse(b.exists())

    def test_nao_leva_bancada_de_outro_video(self):
        b, _ = self.montar()
        outro = self.videos / "exame-2"
        video(outro / "original.mp4")
        self.envelhecer(outro)
        self.assertEqual(self.limpar("exame", "--confirmar")[0], 0)
        self.assertTrue((outro / "original.mp4").is_file())

    def test_arquivo_de_outro_video_vai_junto(self):
        b, reel = self.montar()
        outro = self.videos / "outro/motion"
        outro.mkdir(parents=True)
        (outro / "maca.png").write_bytes(b"maca")
        (outro / "pera.png").write_bytes(b"pera")
        (b / "motion/extra.js").write_text("a='/videos/outro/motion/maca.png'; b='../../outro/motion/pera.png'", encoding="utf-8")
        self.envelhecer(b)
        self.assertEqual(self.limpar("exame", "--confirmar")[0], 0)
        self.assertEqual(set(retrato(reel / "edicao/bancada/outro")), {"motion/maca.png", "motion/pera.png"})

    @unittest.skipUnless(sys.platform == "win32", "só o Windows trava arquivo aberto")
    def test_arquivo_aberto_volta_tudo(self):
        b, _ = self.montar()
        antes = retrato(b)
        with open(b / "etapas/06-audio-tratado/exame.mp4", "rb"):
            codigo, saida = self.limpar("exame", "--confirmar")
        self.assertEqual(codigo, 1, saida)
        self.assertIn("tudo voltou ao lugar", saida)
        self.assertEqual(retrato(b), antes)
        self.assertEqual([p.name for p in self.videos.iterdir()], ["exame"])

    def test_temporarios_so_os_parados_e_so_de_render(self):
        b, _ = self.montar()
        for nome, arquivo, velho in (("motion-a", "v_00001.jpg", True), ("motion-b", "v_00001.jpg", False), ("motion-c", "tese.docx", True)):
            p = self.temp / nome
            p.mkdir()
            (p / arquivo).write_bytes(b"x")
            if velho:
                for alvo in (p / arquivo, p):
                    os.utime(alvo, (time.time() - 200000,) * 2)
        self.assertEqual(self.limpar("exame", "--confirmar")[0], 0)
        self.assertEqual(sorted(p.name for p in self.temp.glob("motion-*")), ["motion-b", "motion-c"])

    @unittest.skipUnless(shutil.which("sh"), "precisa de um terminal sh")
    def test_caminho_do_mac_e_do_linux(self):
        b, _ = self.montar()
        antes = retrato(b)
        codigo, saida = self.limpar("exame", "--confirmar", modo="unix")
        self.assertEqual(codigo, 0, saida)
        pacote = next((self.projeto / "_lixeira").iterdir())
        script = next(pacote.glob("VOLTAR-AO-LUGAR*"))
        for _ in range(2):
            r = subprocess.run(["sh", str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(retrato(b), antes)


class TestLimpezaNoConsultorio(TestLimpeza):
    os_completo = True


class TestEfeitosEArquivo(Base):
    def arquivar(self, *args):
        return self.etapa("arquivar-post.py", *args)

    def test_efeitos_arquivar_e_numeracao(self):
        b, reel = self.montar()
        codigo, saida = self.etapa("efeitos.py", "exame")
        self.assertEqual(codigo, 0, saida)
        self.assertTrue((reel / "efeitos/01-contador-que-sobe.jpg").is_file())
        catalogo = self.projeto / "projeto/catalogo-efeitos.md"
        self.assertEqual(self.etapa("11-entregar.py", "exame", "--fase", "final")[0], 0)            # cria a v2
        (reel / "notas.md").write_text("[a](v2/exame-v2.mp4) e `v1/exame-v1.mp4`, a v2 ficou melhor", encoding="utf-8")
        (reel / "capa.html").write_text('<video src="v2/exame-v2.mp4"></video>', encoding="utf-8")
        (reel / "v1/pagina.html").write_text('<a href="../capa.html"><a href="exame-v1.mp4"><a href="../v2/exame-v2.mp4">', encoding="utf-8")
        midias = sorted(p.read_bytes() for p in reel.rglob("*") if p.suffix in {".mp4", ".wav", ".jpg"})
        pedido = [reel, "--data", "05/12/2026", "--final", "v2/exame-v2.mp4"]
        antes = retrato(self.posts)
        self.assertEqual(self.arquivar(*pedido)[0], 0)
        self.assertEqual(retrato(self.posts), antes)
        codigo, saida = self.arquivar(*pedido, "--confirmar")
        self.assertEqual(codigo, 0, saida)
        novo = self.posts / "2026-12-05-exame"
        self.assertFalse(reel.exists())
        self.assertEqual(sorted(p.read_bytes() for p in novo.rglob("*") if p.suffix in {".mp4", ".wav", ".jpg"}), midias)
        self.assertEqual((novo / "notas.md").read_text(encoding="utf-8"),
                         "[a](final/exame-v2.mp4) e `versoes/v1/exame-v1.mp4`, a v2 ficou melhor")
        self.assertEqual((novo / "capa.html").read_text(encoding="utf-8"), '<video src="final/exame-v2.mp4"></video>')
        self.assertEqual((novo / "versoes/v1/pagina.html").read_text(encoding="utf-8"),
                         '<a href="../../capa.html"><a href="exame-v1.mp4"><a href="../../final/exame-v2.mp4">')
        self.assertIn("- Postagem: 05/12/2026", (novo / "andamento.md").read_text(encoding="utf-8"))
        texto = catalogo.read_text(encoding="utf-8")
        self.assertIn("2026-12-05-exame/efeitos/01", texto)
        link = texto.split("[ver](<")[1].split(">)")[0]
        self.assertTrue((catalogo.parent / link).is_file(), link)
        self.assertEqual(self.arquivar(novo, *pedido[1:], "--confirmar")[0], 1, "não arquiva duas vezes")
        self.assertEqual(self.etapa("11-entregar.py", "exame", "--fase", "final", "--versao", "v1")[0], 1)
        codigo, saida = self.etapa("11-entregar.py", "exame", "--fase", "final")
        self.assertEqual(codigo, 0, saida)
        self.assertTrue((novo / "v3/exame-v3.mp4").is_file(), "a numeração continua")
        (novo / "andamento.md").write_text((novo / "andamento.md").read_text(encoding="utf-8").replace("| v1 |", "| v2 |"), encoding="utf-8")
        self.envelhecer(b)
        codigo, saida = self.limpar("exame", "--confirmar")
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(next(self.lixeira.iterdir()).name, "VIDEO-2026-12-05-exame")

    def test_versao_inteira_e_curinga(self):
        for tema, final, resta in (("um", "v2", None), ("dois", "v2/*.png", "carrossel.html")):
            post = self.posts / f"{MES}-{tema}"
            (post / "v1").mkdir(parents=True)
            (post / "v2").mkdir()
            (post / "v1/a.png").write_bytes(b"1")
            (post / "v2/slide-01.png").write_bytes(b"2")
            (post / "v2/carrossel.html").write_text('<img src="slide-01.png">', encoding="utf-8")
            codigo, saida = self.arquivar(post, "--data", "06/12/2026", "--final", final, "--confirmar")
            self.assertEqual(codigo, 0, saida)
            novo = self.posts / f"2026-12-06-{tema}"
            self.assertTrue((novo / "final/slide-01.png").is_file())
            self.assertTrue((novo / "versoes/v1/a.png").is_file())
            if resta:
                self.assertEqual((novo / "versoes/v2" / resta).read_text(encoding="utf-8"), '<img src="../../final/slide-01.png">')
            else:
                self.assertFalse((novo / "versoes/v2").exists())

    def test_nao_sai_da_pasta_dos_posts(self):
        fora = self.projeto / f"{MES}-fora"
        (fora / "v1").mkdir(parents=True)
        self.assertEqual(self.arquivar(fora, "--data", "05/12/2026", "--final", "v1", "--confirmar")[0], 1)
        self.assertTrue(fora.is_dir())


class TestEfeitosEArquivoNoConsultorio(TestEfeitosEArquivo):
    os_completo = True


del Base

if __name__ == "__main__":
    unittest.main()
