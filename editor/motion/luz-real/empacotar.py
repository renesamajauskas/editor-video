# Enxuga as texturas (PNG sem transparência vira JPEG 93) e gera pacote.zip.   python editor/motion/luz-real/empacotar.py <pasta>
import sys, json, struct, io, os, zipfile
from PIL import Image
pasta = sys.argv[1]
def enxugar(arq):
    b = open(arq, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20 + n]); B = b[20 + n + 8:]; troca = {}
    for im in J.get('images', []):
        v = J['bufferViews'][im['bufferView']]; d = B[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]; i = Image.open(io.BytesIO(d))
        if i.mode in ('RGBA', 'LA') and i.getchannel('A').getextrema()[0] < 255: continue
        o = io.BytesIO(); i.convert('RGB').save(o, 'JPEG', quality=93, subsampling=0)
        if o.tell() < len(d): troca[im['bufferView']] = o.getvalue(); im['mimeType'] = 'image/jpeg'
    novo = bytearray()
    for k, v in enumerate(J['bufferViews']):
        d = troca.get(k) or B[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]; novo += b'\0' * (-len(novo) % 4); v['byteOffset'] = len(novo); v['byteLength'] = len(d); novo += d
    novo += b'\0' * (-len(novo) % 4); J['buffers'] = [{'byteLength': len(novo)}]; j = json.dumps(J, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    open(arq, 'wb').write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(novo)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(novo), b'BIN\0') + novo)
for f in ('sala.glb', 'moveis.glb'): enxugar(os.path.join(pasta, f))
with zipfile.ZipFile(os.path.join(pasta, 'pacote.zip'), 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in ('sala.glb', 'moveis.glb', 'quadros.json', 'ambiente.hdr', 'render.py'): z.write(os.path.join(pasta, f), f)
print('pacote.zip', round(os.path.getsize(os.path.join(pasta, 'pacote.zip')) / 1e6, 1), 'MB')
