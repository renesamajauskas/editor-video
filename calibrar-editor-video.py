"""Script de calibração automática do Editor de Vídeo com o Consultório OS.

Lê as definições oficiais de Contexto/design.md e Contexto/metodo.md
e sincroniza os tokens de cor, tipografia e vocabulário técnico dentro do editor.
"""

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "projeto"))
import identidade  # noqa: E402

def extrair_vocabulario_metodo(caminho_metodo):
    if not os.path.exists(caminho_metodo):
        return []
    with open(caminho_metodo, "r", encoding="utf-8") as f:
        linhas = f.readlines()
    
    termos = []
    for linha in linhas:
        linha_limpa = linha.strip()
        if linha_limpa.startswith("-") or linha_limpa.startswith("*"):
            termo = re.sub(r"^[-*]\s*", "", linha_limpa)
            if len(termo) > 3 and not termo.startswith("["):
                termos.append(termo)
    return termos

def sincronizar_editor(raiz_consultorio, raiz_editor):
    caminho_metodo = identidade.PASTA_CONTEXTO / "metodo.md"

    print("[*] Lendo identidade visual do consultório...")
    tokens = identidade.gerar_estilo()
    if tokens:
        print(f"[OK] Marca aplicada à legenda e à animação: {tokens['primary']} sobre {tokens['bg']}, "
              f"{tokens['font_display']} + {tokens['font_mono']}")
    else:
        print("[!] design.md ainda sem a marca definida: estilo neutro.")
    identidade.fonte_da_legenda()   # avisa se faltar o arquivo da fonte para a legenda

    # 2. Atualizar Vocabulário Técnico sem sobrescrever correções manuais
    pasta_projeto = Path(raiz_editor) / "projeto"
    pasta_projeto.mkdir(parents=True, exist_ok=True)
    caminho_vocab = pasta_projeto / "vocabulario.md"

    termos = extrair_vocabulario_metodo(caminho_metodo)
    marcador_inicio = "<!-- CALIBRACAO_AUTO_INICIO -->"
    marcador_fim = "<!-- CALIBRACAO_AUTO_FIM -->"
    bloco_termos = [marcador_inicio, "## Termos Extraídos do Método do Consultório", ""]
    if termos:
        bloco_termos.extend(f"- {t}" for t in termos)
    else:
        bloco_termos.append("- *(Nenhum termo listado ainda em Contexto/metodo.md)*")
    bloco_termos.append(marcador_fim)
    texto_bloco = "\n".join(bloco_termos)

    if caminho_vocab.exists():
        conteudo_atual = caminho_vocab.read_text(encoding="utf-8")
        if marcador_inicio in conteudo_atual and marcador_fim in conteudo_atual:
            padrao_bloco = re.compile(
                re.escape(marcador_inicio) + r".*?" + re.escape(marcador_fim),
                re.DOTALL,
            )
            conteudo_vocab = padrao_bloco.sub(lambda _: texto_bloco, conteudo_atual)
        else:
            conteudo_vocab = conteudo_atual.rstrip() + "\n\n" + texto_bloco + "\n"
    else:
        conteudo_vocab = "# Vocabulário Clínico Oficial\n\n" + texto_bloco + "\n"

    with open(caminho_vocab, "w", encoding="utf-8") as f:
        f.write(conteudo_vocab)
    print(f"[OK] Dicionário Clínico sincronizado em: {caminho_vocab}")

    print("\nCalibração concluída. A legenda e a animação já leem a marca sozinhas, sem opções extras no comando.")

if __name__ == "__main__":
    dir_atual = Path(__file__).resolve().parent
    sincronizar_editor(identidade.RAIZ, dir_atual)
