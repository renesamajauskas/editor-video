"""Perfil adaptativo de desempenho para o editor de vídeo.

Detecta o hardware do computador atual (CPU, RAM e placa de vídeo com codificação
realmente mais rápida que o processador) e devolve os parâmetros ideais de FFmpeg
e paralelismo para cada etapa.

Regras escolhidas com base em medição prática:
  - Etapas intermediárias (03, 04, 05, 07): usam preset rápido (veryfast na CPU)
    com qualidade reforçada (CRF 17) para evitar perda geracional e cortar o tempo
    em até 4x sem impacto visual.
  - Etapas finais (09-legendas): usam preset fast (CRF 18) na CPU, ou prévia em
    veryfast quando há --limite.
  - Placa de vídeo no FFmpeg (modo auto): ativa apenas codificadores dedicados
    que comprovadamente superam a CPU sem degradar qualidade (NVIDIA NVENC no
    Windows/Linux e Apple VideoToolbox no macOS). Intel Quick Sync (h264_qsv) e
    AMD AMF ficam fora do automático porque em GPUs integradas costumam ficar mais
    lentos que libx264 veryfast.

Variável de ambiente opcional para forçar um codificador:
  EDITOR_CODIFICADOR=auto | cpu | nvenc | videotoolbox | qsv
"""

import ctypes
import functools
import os
import platform
import shutil
import subprocess
import sys


def nucleos_cpu():
    """Quantidade de threads lógicas do processador."""
    return max(1, os.cpu_count() or 4)


def memoria_ram_gb():
    """Memória RAM total instalada no computador, em GB (fallback: 16.0)."""
    sistema = sys.platform
    try:
        if sistema == "win32":
            class _Memoria(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            mem = _Memoria()
            mem.dwLength = ctypes.sizeof(_Memoria)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                return round(mem.ullTotalPhys / (1024 ** 3), 1)
        elif sistema == "darwin":
            r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5)
            if r.returncode == 0:
                return round(int(r.stdout.strip()) / (1024 ** 3), 1)
        else:
            with open("/proc/meminfo", encoding="utf-8") as f:
                for linha in f:
                    if linha.startswith("MemTotal:"):
                        kb = int(linha.split()[1])
                        return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 16.0


def _testar_codificador(nome):
    """Confirma com 1 quadro em memória se o codificador de hardware realmente funciona."""
    if shutil.which("ffmpeg") is None:
        return False
    try:
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:r=30:d=0.1",
             "-frames:v", "1", "-c:v", nome, "-pix_fmt", "yuv420p", "-f", "null", "-"],
            capture_output=True, timeout=10,
        )
        return r.returncode == 0
    except Exception:
        return False


@functools.lru_cache(maxsize=1)
def codificador_video():
    """Escolhe o codificador H.264 mais eficiente para este computador."""
    forcado = os.environ.get("EDITOR_CODIFICADOR", "auto").strip().lower()
    atalhos = {
        "cpu": "libx264",
        "libx264": "libx264",
        "x264": "libx264",
        "nvenc": "h264_nvenc",
        "h264_nvenc": "h264_nvenc",
        "videotoolbox": "h264_videotoolbox",
        "h264_videotoolbox": "h264_videotoolbox",
        "qsv": "h264_qsv",
        "h264_qsv": "h264_qsv",
    }
    if forcado != "auto" and forcado in atalhos:
        escolhido = atalhos[forcado]
        if escolhido == "libx264" or _testar_codificador(escolhido):
            return escolhido

    if sys.platform == "darwin":
        if _testar_codificador("h264_videotoolbox"):
            return "h264_videotoolbox"
    else:
        if _testar_codificador("h264_nvenc"):
            return "h264_nvenc"
    return "libx264"


def flags_video(perfil="intermediario", crf=None, preset=None):
    """Argumentos de vídeo para o FFmpeg adaptados ao computador e ao tipo de etapa.

    perfis aceitos:
      - "intermediario": etapas 03, 04, 05 e 07 (prioriza velocidade com alta fidelidade)
      - "final": etapa 09 final (equilíbrio entre velocidade e compressão)
      - "previa": prévias curtas com --limite (máxima velocidade)
    """
    # Se o usuário pediu um preset específico do x264, respeita na CPU.
    if preset:
        qualidade = crf if crf is not None else (17 if perfil == "intermediario" else 18)
        return ["-c:v", "libx264", "-crf", str(qualidade), "-preset", str(preset), "-pix_fmt", "yuv420p"]

    cod = codificador_video()
    if cod == "h264_nvenc":
        if perfil == "intermediario":
            cq, p = (crf if crf is not None else 17), "p4"
        elif perfil == "previa":
            cq, p = (crf if crf is not None else 19), "p3"
        else:
            cq, p = (crf if crf is not None else 18), "p5"
        return ["-c:v", "h264_nvenc", "-preset", p, "-rc", "vbr", "-cq", str(cq), "-b:v", "0", "-pix_fmt", "yuv420p"]

    if cod == "h264_videotoolbox":
        qv = {"intermediario": 72, "final": 68, "previa": 65}.get(perfil, 68)
        return ["-c:v", "h264_videotoolbox", "-q:v", str(qv), "-pix_fmt", "yuv420p"]

    if cod == "h264_qsv":
        gq = crf if crf is not None else (17 if perfil == "intermediario" else 18)
        return ["-c:v", "h264_qsv", "-preset", "fast", "-global_quality", str(gq), "-pix_fmt", "nv12"]

    # CPU (libx264): rápido e previsível em qualquer computador
    if perfil == "intermediario":
        return ["-c:v", "libx264", "-crf", str(crf if crf is not None else 17), "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    if perfil == "previa":
        return ["-c:v", "libx264", "-crf", str(crf if crf is not None else 18), "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-crf", str(crf if crf is not None else 18), "-preset", "fast", "-pix_fmt", "yuv420p"]


def processos_render():
    """Quantidade ideal de navegadores em paralelo no render.mjs para este computador.

    Equilibra memória RAM disponível (reserva ~3 GB para o sistema e ~3 GB por processo
    Chromium + WebGL + FFmpeg) com a metade das threads da CPU, entre 1 e 12.
    """
    cpus = nucleos_cpu()
    ram = memoria_ram_gb()
    limite_ram = max(1, int((ram - 3.0) // 3.0))
    limite_cpu = max(1, cpus // 2)
    return max(1, min(12, limite_cpu, limite_ram))


def resumo():
    """Resumo em uma linha do perfil de desempenho detectado para este computador."""
    cod = codificador_video()
    nomes = {
        "libx264": "CPU (libx264)",
        "h264_nvenc": "GPU NVIDIA (h264_nvenc)",
        "h264_videotoolbox": "GPU Apple (h264_videotoolbox)",
        "h264_qsv": "GPU Intel Quick Sync (h264_qsv)",
    }
    return (f"{nucleos_cpu()} threads, {memoria_ram_gb():.1f} GB RAM, "
            f"{processos_render()} processo(s) no render, codificador {nomes.get(cod, cod)} "
            f"[{platform.system()}]")
