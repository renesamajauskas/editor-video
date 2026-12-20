"""Monta o caderno do Kaggle (.ipynb) a partir de kaggle.py, para importar em File > Import Notebook.

Uso: python editor/motion/luz-real/caderno.py <saida.ipynb> [--quadros '30,126,270-274'] [--amostras 96] [--largura 1080]
Sem --quadros: calcula o vídeo inteiro.
"""
import argparse, json, re
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('saida'); p.add_argument('--quadros', default=''); p.add_argument('--amostras', type=int, default=96); p.add_argument('--largura', type=int, default=1080)
a = p.parse_args()
cod = (Path(__file__).parent / 'kaggle.py').read_text(encoding='utf-8')
cod = re.sub(r"^QUADROS = .*$", f"QUADROS = '{a.quadros}'     # vazio = vídeo inteiro", cod, count=1, flags=re.M)
cod = re.sub(r"^AMOSTRAS, LARGURA = .*$", f"AMOSTRAS, LARGURA = {a.amostras}, {a.largura}", cod, count=1, flags=re.M)
nb = {'cells': [{'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': cod.splitlines(True)}],
      'metadata': {'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'}}, 'nbformat': 4, 'nbformat_minor': 5}
Path(a.saida).write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding='utf-8')
print('caderno:', a.saida, '| quadros:', a.quadros or 'todos')
