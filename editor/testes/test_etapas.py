"""Suíte de testes das etapas do editor de vídeo (Python stdlib unittest).

Uso (da raiz de editor-video):
    python -m unittest discover -s editor/testes -v
"""

import importlib.util
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

ETAPAS = Path(__file__).resolve().parent.parent / "etapas"
MOTION = Path(__file__).resolve().parent.parent / "motion"
if str(ETAPAS) not in sys.path:
    sys.path.insert(0, str(ETAPAS))
if str(MOTION) not in sys.path:
    sys.path.insert(0, str(MOTION))


def carregar(caminho, nome):
    spec = importlib.util.spec_from_file_location(nome, caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


desempenho = carregar(ETAPAS / "desempenho.py", "desempenho")
m00 = carregar(ETAPAS / "00-montar-tomadas.py", "etapa00")
m02 = carregar(ETAPAS / "02-transcrever-audio.py", "etapa02")
m03 = carregar(ETAPAS / "03-remover-silencios.py", "etapa03")
m04 = carregar(ETAPAS / "04-remover-erros.py", "etapa04")
m06 = carregar(ETAPAS / "06-tratar-audio.py", "etapa06")
m07 = carregar(ETAPAS / "07-ajustar-ritmo.py", "etapa07")
m08 = carregar(ETAPAS / "08-gerar-legenda.py", "etapa08")
m10 = carregar(ETAPAS / "10-adicionar-musica.py", "etapa10")
compor = carregar(MOTION / "compor.py", "compor")


class TestDesempenhoECor(unittest.TestCase):
    def test_tags_bt709_presentes_em_todos_perfis(self):
        for perfil in ("intermediario", "final", "previa"):
            flags = desempenho.flags_video(perfil)
            for tag in ("-colorspace", "-color_primaries", "-color_trc", "-color_range"):
                self.assertIn(tag, flags)
            self.assertIn("bt709", flags)

    def test_mac_final_usa_libx264_em_vez_de_videotoolbox(self):
        with mock.patch.object(desempenho, "codificador_video", return_value="h264_videotoolbox"):
            final = desempenho.flags_video("final")
            previa = desempenho.flags_video("previa")
        self.assertIn("libx264", final)
        self.assertIn("h264_videotoolbox", previa)

    def test_audio_intermediario_lossless_e_final_aac(self):
        self.assertEqual(desempenho.flags_audio("intermediario"), ["-c:a", "alac"])
        self.assertEqual(desempenho.flags_audio("final"), ["-c:a", "aac", "-b:a", "192k"])

    def test_paralelismo_8gb_retorna_2_processos(self):
        with mock.patch.object(desempenho, "nucleos_cpu", return_value=8), \
             mock.patch.object(desempenho, "memoria_ram_gb", return_value=8.0):
            self.assertEqual(desempenho.processos_render(), 2)


class TestParakeetEDetectorVoz(unittest.TestCase):
    def test_tosse_isolada_nao_apaga_fala_baixa(self):
        sr = m02.TAXA_AMOSTRAGEM
        rng = np.random.default_rng(7)
        audio = rng.normal(0, 0.0008, sr * 5).astype(np.float32)  # piso de ruído ~-62 dB
        # Tosse / batida forte em 0.5s (pico 1.0)
        t_tosse = np.arange(int(0.1 * sr)) / sr
        audio[int(0.5 * sr):int(0.6 * sr)] += 0.95 * np.sin(2 * np.pi * 300 * t_tosse)
        # Fala baixa entre 2.0s e 3.2s (amplitude 0.015: < 4% do pico, mas muito acima do piso)
        t_fala = np.arange(int(1.2 * sr)) / sr
        audio[int(2.0 * sr):int(3.2 * sr)] += 0.015 * np.sin(2 * np.pi * 220 * t_fala)

        trechos = m02.dividir_em_trechos(audio)
        cobre_fala = any(de / sr <= 2.2 and ate / sr >= 3.0 for de, ate in trechos)
        self.assertTrue(cobre_fala, f"Fala baixa foi descartada após pico isolado: {trechos}")


class TestCortesEmendasEFade(unittest.TestCase):
    def test_00_fade_out_respeita_duracao_arredondada_na_grade(self):
        # 1.015s a 30fps arredonda para baixo para 1.000s (30 quadros)
        peca = {"inicio": 0.0, "fim": 1.015, "velocidade": 1.0}
        d = m00.duracao_da_peca(peca)
        filtro = m00.filtro_de_som(peca)
        st = float(filtro.split("st=")[1].split(":")[0])
        self.assertLessEqual(st + m00.MICROFADE, d + 1e-4)

    def test_03_filtro_alinha_a_quadro_e_etiqueta_bt709(self):
        f = m03.montar_filtro([(0.1, 1.5), (2.2, 4.0)], fps=Fraction(30, 1), hdr=False)
        self.assertIn("trim=start_frame=3:end_frame=45", f)
        self.assertIn("trim=start_frame=66:end_frame=120", f)
        self.assertIn("setparams=color_primaries=bt709", f)

    def test_04_trava_nao_invade_palavra_mantida(self):
        # Energia baixa em tudo para forçar pausa_perto a tentar expandir o corte
        energia = np.full(500, -50.0)
        palavras_mantidas = [
            {"palavra": "antes", "inicio": 0.5, "fim": 1.10},
            {"palavra": "depois", "inicio": 2.00, "fim": 2.60},
        ]
        ajustados = m04.ajustar_ao_silencio([(1.20, 1.90)], energia, 5.0, manter=0.12,
                                            palavras_mantidas=palavras_mantidas)
        ini, fim = ajustados[0]
        self.assertGreaterEqual(ini, 1.10)
        self.assertLessEqual(fim, 2.00)


class TestAudioRitmoELegenda(unittest.TestCase):
    def test_06_e_10_tem_alimiter_level_false_e_ducking_ratio_4(self):
        src06 = (ETAPAS / "06-tratar-audio.py").read_text(encoding="utf-8")
        src10 = (ETAPAS / "10-adicionar-musica.py").read_text(encoding="utf-8")
        self.assertIn("alimiter=limit=0.89:level=false", src06)
        self.assertIn("alimiter=limit=0.89:level=false", src10)
        self.assertIn("ratio=4", m10.DUCKING)

    def test_07_letras_expande_numeros_e_porcentagem(self):
        self.assertEqual(m07.letras("100"), len("cem"))
        self.assertEqual(m07.letras("97%"), len("noventaeseteporcento"))
        self.assertGreater(m07.letras("100%"), 6)

    def test_08_remapeia_ritmo_mesmo_sem_etapa_05(self):
        src08 = (ETAPAS / "08-gerar-legenda.py").read_text(encoding="utf-8")
        # Confere que `ritmo = None if args.sem_ritmo` está no mesmo nível de `if relatorio:` (4 espaços)
        self.assertIn("\n    ritmo = None if args.sem_ritmo else video_do_ritmo(nome)", src08)

    def test_compor_serra_bandlimited_sem_aliasing_extremo(self):
        t = compor.tempo(0.5)
        s = compor.serra(1200.0, t)
        self.assertTrue(np.isfinite(s).all())
        self.assertLessEqual(np.max(np.abs(s)), 1.5)


if __name__ == "__main__":
    unittest.main()
