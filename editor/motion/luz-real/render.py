# Calcula o cenário com luz real (Blender Cycles), quadro a quadro, com a câmera da cena. Roda aqui ou no Kaggle. Ver LEIAME.md.
#   blender -b --factory-startup -P render.py -- --pasta P --saida S [--quadros 30,60,270-274] [--largura 1080] [--amostras 96] [--hdr arquivo]
# Quadro que já existe na saída é pulado: dá para parar e continuar.
import bpy, json, sys, math, time, os, argparse
from mathutils import Matrix, Vector
ap = argparse.ArgumentParser(); A = ap.add_argument
A('--pasta'); A('--saida'); A('--quadros'); A('--largura', type=int, default=1080); A('--amostras', type=int, default=96); A('--hdr'); A('--exposicao', type=float, default=0.1)
a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:]); a.pasta, a.saida = os.path.abspath(a.pasta), os.path.abspath(a.saida); os.makedirs(a.saida, exist_ok=True)
D = json.load(open(os.path.join(a.pasta, 'quadros.json'))); Q = D['quadros']
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); CI = C.inverted(); P = lambda v: Vector((v[0], -v[2], v[1]))
mat = lambda e: Matrix([[e[c * 4 + r] for c in range(4)] for r in range(4)])
bpy.ops.import_scene.gltf(filepath=os.path.join(a.pasta, 'sala.glb')); bpy.ops.import_scene.gltf(filepath=os.path.join(a.pasta, 'moveis.glb'))
pecas = [bpy.data.objects[n] for n in D['nomes']]
for o, n in zip(pecas, D['nomes']): o.parent = None; o.visible_camera = not n.startswith('boneco')
preto = bpy.data.materials.new('tinta'); preto.use_nodes = True; preto.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.004, .006, .007, 1)
fios = []
for f in Q[0]['fios']:
    cu = bpy.data.curves.new('fio', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = f['r']; cu.bevel_resolution = 3; s = cu.splines.new('POLY'); s.points.add(len(f['p']) - 1)
    o = bpy.data.objects.new('fio', cu); cu.materials.append(preto); o.visible_camera = False; sc.collection.objects.link(o); fios.append(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.sensor_fit = 'VERTICAL'; cam.data.clip_start = .05; cam.data.dof.use_dof = True

def luz(tipo, de, para, cor, f, **k):
    l = bpy.data.lights.new('l', tipo); l.color = cor; l.energy = f
    for x, v in k.items(): setattr(l, x, v)
    o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); o.location = P(de); o.rotation_euler = (P(para) - P(de)).to_track_quat('-Z', 'Y').to_euler(); return o
# luz de dia do consultório: sol baixo por uma janela fora do quadro, céu claro de lado, janela do fundo e luminária
SOL = (-2.6, 4.2, 4.4)
luz('SUN', SOL, (0, .6, -2), (1, .84, .64), 7.0, angle=math.radians(1.2))
luz('AREA', (-3.2, 2.2, 1.6), (.2, .7, -2.2), (.86, .93, 1), 150, shape='RECTANGLE', size=2.4, size_y=2.0)
luz('AREA', (-1.6, 1.9, -4.6), (0, .8, -1.5), (.84, .92, 1), 70, shape='RECTANGLE', size=1.6, size_y=1.5)
luz('POINT', (.25, 2.0, -1.9), (0, 0, -2), (1, .78, .52), 7, shadow_soft_size=.14)
d = (Vector(SOL) - Vector((0, .6, -2))).normalized(); c0 = Vector((-.5, .7, -2.2)) + d * 5.2; lado = Vector((0, 1, 0)).cross(d).normalized(); up = d.cross(lado)
def barra(u, v, lu, lv):
    q = [c0 + lado * (u + x * lu) + up * (v + y * lv) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    m = bpy.data.meshes.new('b'); m.from_pydata([P(x) for x in q], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('b', m); sc.collection.objects.link(o); o.visible_camera = o.visible_glossy = o.visible_diffuse = False
for u in (-.55, 0, .55): barra(u, 0, .045, 1.3)
for v in (-.45, .45): barra(0, v, 1.2, .04)
barra(-3.1, 0, 2, 4); barra(3.1, 0, 2, 4); barra(0, 3.1, 1.2, 2); barra(0, -3.0, 1.2, 2)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; t = w.node_tree; im = t.nodes.new('ShaderNodeTexEnvironment')
im.image = bpy.data.images.load(a.hdr or os.path.join(a.pasta, 'ambiente.hdr')); t.links.new(im.outputs[0], t.nodes['Background'].inputs[0]); t.nodes['Background'].inputs[1].default_value = .16

r = sc.render; r.engine = 'CYCLES'; c = sc.cycles; c.samples = a.amostras; c.use_adaptive_sampling = True; c.max_bounces = 8; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
pr = bpy.context.preferences.addons['cycles'].preferences
for tipo in ('OPTIX', 'CUDA'):
    try: pr.compute_device_type = tipo; pr.get_devices()
    except Exception: continue
    g = [x for x in pr.devices if x.type == tipo]
    if g:
        for x in pr.devices: x.use = x.type == tipo
        c.device = 'GPU'; c.denoising_use_gpu = True; print('PLACA', tipo, [x.name for x in g], flush=True); break
else: print('PLACA nenhuma, usando o processador', flush=True)
r.use_persistent_data = True; r.resolution_x = a.largura; r.resolution_y = round(a.largura * D['tela']['h'] / D['tela']['w']); r.resolution_percentage = 100
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = a.exposicao
r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 97
some = {}
for o in bpy.data.objects:
    if o.name.startswith('some') and '_' in o.name: some.setdefault(int(o.name[4:].split('_')[0]), []).append(o)

lista = range(len(Q)) if not a.quadros else [i for x in a.quadros.split(',') for i in range(int(x.split('-')[0]), int(x.split('-')[-1]) + 1)]
for i in lista:
    arq = os.path.join(a.saida, f'q{i:05d}.jpg')
    if os.path.exists(arq): continue
    q = Q[i]; t0 = time.time(); cam.matrix_world = C @ mat(q['cam']); cam.data.angle = math.radians(q['fov'])
    cam.data.dof.focus_distance = q['foco']; cam.data.dof.aperture_fstop = cam.data.lens / 1000 / (2 * q['abertura'])
    for o, e in zip(pecas, q['pecas']):
        o.hide_render = e is None
        if e: o.matrix_world = C @ mat(e) @ CI
    for s, f in zip(fios, q['fios']):
        for k, v in zip(s.points, f['p']): k.co = (*P(v), 1)
        s.id_data.update_tag()
    for k, v in enumerate(q['some']):
        for o in some.get(k, []): o.hide_render = not v
    r.filepath = arq + '.parte.jpg'; bpy.ops.render.render(write_still=True); os.replace(r.filepath, arq); print(f'QUADRO {i} {time.time() - t0:.1f}s', flush=True)
