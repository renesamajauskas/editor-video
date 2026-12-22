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
auditar_som = carregar(ETAPAS / "auditar-som.py", "auditar_som")
auditar_video = carregar(ETAPAS / "auditar-video.py", "auditar_video")
ouvir_mix = carregar(ETAPAS / "ouvir-mix.py", "ouvir_mix")
estudar_ref = carregar(ETAPAS / "estudar-referencia.py", "estudar_ref")
analisar_musica = carregar(ETAPAS / "analisar-musica.py", "analisar_musica")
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


class TestAuditoriaPosRenderESalaAB(unittest.TestCase):
    def test_auditar_som_detecta_fase_mono_bordas_e_sincronia(self):
        sr = auditar_som.TAXA
        t = np.arange(sr, dtype=np.float32) / sr
        tom = 0.25 * np.sin(2 * np.pi * 440 * t)
        em_fase = np.column_stack([tom, tom])
        fora_fase = np.column_stack([tom, -tom])

        ok = auditar_som.medir_fase_mono(em_fase, sr)
        ruim = auditar_som.medir_fase_mono(fora_fase, sr)
        self.assertFalse(ok["alerta"])
        self.assertTrue(ruim["alerta"])
        self.assertGreater(ruim["pior_perda_db"], 10.0)

        # Cue em 0.50 s com estalo exatamente em 0.505 s (offset +5 ms -> ok)
        mono = np.full(sr, 1e-4, dtype=np.float32)
        p = int(0.505 * sr)
        mono[p:p + int(0.03 * sr)] = 0.6 * np.sin(2 * np.pi * 1000 * np.arange(int(0.03 * sr)) / sr)
        sinc = auditar_som.medir_sincronia_cues(mono, [{"t": 0.5, "tipo": "click"}], sr)
        self.assertEqual(len(sinc), 1)
        self.assertEqual(sinc[0]["estado"], "ok")
        self.assertLessEqual(abs(sinc[0]["offset_ms"]), 15.0)

        bordas = auditar_som.medir_bordas(em_fase[:, 0], sr)
        self.assertTrue(bordas["corte_seco_fim"])

    def test_auditar_video_detecta_flash_bloco_preto_e_ritmo(self):
        # 1) Flash local de 1 quadro (patch 6x6 branco no meio de fundo cinza)
        q_flash = np.full((10, 54, 96), 80, dtype=np.uint8)
        q_flash[4, 20:26, 40:46] = 220
        flashes = auditar_video.detectar_flashes_locais(q_flash)
        self.assertEqual(len(flashes), 1)
        self.assertEqual(flashes[0]["quadro"], 4)

        # 2) Bloco preto não pintado por 2 quadros sobre cena clara (160x96 -> 16x16 tiles)
        q_bloco = np.full((12, 96, 160), 160, dtype=np.uint8)
        q_bloco[5:7, 24:54, 40:100] = 0  # >= 4x4 tiles totalmente pretos
        blocos = auditar_video.detectar_blocos_pretos(q_bloco)
        self.assertEqual(len(blocos), 1)
        self.assertEqual(blocos[0]["inicio"], 5)
        self.assertEqual(blocos[0]["fim"], 6)

        # 3) Ritmo visual detecta vídeo totalmente estático como trecho parado
        q_parado = np.full((90, 96, 160), 120, dtype=np.uint8)  # 3 s a 30 fps
        mov = auditar_video.analisar_movimento_e_ritmo(q_parado, 30.0, cauda=0.5, janela_s=1.0)
        self.assertTrue(len(mov["congelados"]) >= 1)
        self.assertTrue(len(mov["ritmo_visual"]["trechos_parados"]) >= 1)

    def test_ouvir_mix_gera_html_seguro(self):
        html = ouvir_mix.gerar_html([{
            "id": "a", "titulo": "Opção A", "origem": "mix</script>.mp4", "src": "a.mp4",
            "tem_video": True, "celular": False, "duracao": 4.0, "lufs": -18.0, "pico": -2.1,
            "ganho_db": -2.0, "lufs_original": -16.0, "mono": {"em_s": 0.0, "perda_db": 0.1}, "onda": [[100, 50, 50]],
        }], "Teste <Sala>", True)
        self.assertNotIn("mix</script>", html)
        self.assertIn(r"\u003c/script>", html)

    def test_analisar_musica_estima_bpm_120_e_bandas(self):
        sr = 16000
        dur = 12.0
        x = np.zeros(int(sr * dur), dtype=np.float32)
        # Batida a cada 0.5 s (120 BPM) com salto de energia a partir de 6 s
        for k in range(int(dur * 2)):
            ini = int(k * 0.5 * sr)
            ganho = 0.8 if k >= 12 else 0.2
            t_hit = np.arange(int(0.08 * sr), dtype=np.float32) / sr
            x[ini:ini + len(t_hit)] += ganho * np.sin(2 * np.pi * 80 * t_hit) * np.exp(-t_hit * 25)
        fluxo, grave, pot = analisar_musica.extrair_caracteristicas(x)
        bpms = analisar_musica.estimar_bpm(fluxo)
        self.assertTrue(any(abs(b - 120.0) <= 1.0 for b in bpms), f"esperava 120 BPM em {bpms}")
        bandas = analisar_musica.envelopes_bandas(x, sr)
        self.assertEqual(set(bandas.keys()), {"passo", "grave", "medio", "agudo"})
        self.assertGreater(max(bandas["grave"]), 0.8)
        fase = analisar_musica.estimar_fase(fluxo, 120.0)
        batidas = [round(fase + k * 0.5, 4) for k in range(int(dur * 2)) if fase + k * 0.5 < dur]
        sug = analisar_musica.sugerir_inicio_para_virada(
            {"duracao": dur, "batidas": batidas, "_potencia": pot, "_fluxo": fluxo},
            virada_s=2.0, duracao_video=6.0,
        )
        self.assertTrue(len(sug) >= 1)
        self.assertAlmostEqual(sug[0]["inicio_s"], 4.0, delta=0.5)

    def test_estudar_referencia_metricas_e_html_seguro(self):
        q = np.full((3, 24, 24, 3), 50, dtype=np.uint8)
        q[1, 6:18, 6:18] = 200
        areas, centros, mapas, tw, th = estudar_ref._metricas_blocos(q)
        self.assertEqual((tw, th), (4, 4))
        self.assertAlmostEqual(areas[1], 0.25, places=3)
        self.assertIsNotNone(centros[1])
        html = estudar_ref.gerar_html_par({
            "a": {"nome": "a</script>.mp4", "w": 24, "h": 24, "fps": 30, "tw": 4, "th": 4, "som": None},
            "b": {"nome": "b.mp4", "w": 24, "h": 24, "fps": 60, "tw": 4, "th": 4, "som": None},
            "cel_h": 24, "borda": 4, "antes_ms": 100, "folhas": ["folha-001.png"],
            "passos": [{"ms": 0.0, "folha": 0, "slot": 0, "fa": 0, "fb": 0, "aa": 0, "ab": 0, "ca": None, "cb": None, "ma": mapas[0], "mb": mapas[0]}],
        })
        self.assertNotIn("a</script>", html)
        self.assertIn(r"\u003c/script>", html)


if __name__ == "__main__":
    unittest.main()
