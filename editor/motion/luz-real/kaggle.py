# Caderno do Kaggle: calcula o cenário com luz real. Ligar Internet e GPU T4 x2. Um processo por placa.
QUADROS = '30,60,126,201,345,270-274'     # vazio = vídeo inteiro
AMOSTRAS, LARGURA = 96, 1080
import glob, os, subprocess, time, zipfile, hashlib, shutil, json
ini = time.time(); passo = lambda x: print(f'[{time.time() - ini:6.0f}s] {x}', flush=True)
T, S = '/tmp/cena', '/kaggle/working/quadros'; os.makedirs(T, exist_ok=True); os.makedirs(S, exist_ok=True)
print(subprocess.run('nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv; nproc', shell=True, capture_output=True, text=True).stdout)
partes = sorted(glob.glob('/kaggle/input/**/cenario.p*', recursive=True)); assert partes, 'faltou anexar o conjunto de arquivos'
with open(T + '/pacote.zip', 'wb') as f:
    for p in partes: f.write(open(p, 'rb').read())
zipfile.ZipFile(T + '/pacote.zip').extractall(T); passo(f'pacote pronto ({len(partes)} partes)')
V = 'blender-5.2.6-linux-x64'; U = 'https://download.blender.org/release/Blender5.2/'
subprocess.run(f'cd /tmp && curl -sSfLO {U}{V}.tar.xz && curl -sSfL {U}blender-5.2.6.sha256 | grep linux-x64 | sha256sum -c - && tar xf {V}.tar.xz', shell=True, check=True); passo('Blender baixado e conferido')
subprocess.run('apt-get update -qq; apt-get install -y -qq libxi6 libxrender1 libxkbcommon0 libxkbcommon-x11-0 libsm6 libice6 libgl1 libegl1 libxxf86vm1 libxfixes3 libwayland-client0 libwayland-egl1 libdecor-0-0 > /dev/null 2>&1', shell=True); passo('bibliotecas instaladas')
total = len(json.load(open(T + '/quadros.json'))['quadros'])
L = [i for x in QUADROS.split(',') for i in range(int(x.split('-')[0]), int(x.split('-')[-1]) + 1)] if QUADROS else list(range(total))
n = max(1, subprocess.getoutput('nvidia-smi -L').count('GPU '))
procs = []
for g in range(n):
    log = open(f'/kaggle/working/placa{g}.txt', 'w')
    procs.append(subprocess.Popen([f'/tmp/{V}/blender', '-b', '--factory-startup', '-P', T + '/render.py', '--', '--pasta', T, '--saida', S, '--largura', str(LARGURA), '--amostras', str(AMOSTRAS), '--quadros', ','.join(map(str, L[g::n]))], env={**os.environ, 'CUDA_VISIBLE_DEVICES': str(g)}, stdout=log, stderr=subprocess.STDOUT))
t0 = time.time()
for p in procs: p.wait()
passo(f'{len(glob.glob(S + "/*.jpg"))} de {len(L)} quadros em {time.time() - t0:.0f}s')
for g in range(n): print(f'--- placa {g}'); print('\n'.join(l for l in open(f'/kaggle/working/placa{g}.txt').read().split('\n') if l.startswith(('QUADRO', 'PLACA')) or 'rror' in l)[-3000:])
with zipfile.ZipFile('/kaggle/working/quadros.zip', 'w') as z:
    for f in sorted(glob.glob(S + '/*.jpg')): z.write(f, os.path.basename(f))
shutil.rmtree(S); print('quadros.zip', round(os.path.getsize('/kaggle/working/quadros.zip') / 1e6, 1), 'MB')
