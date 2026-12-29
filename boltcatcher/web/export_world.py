import sys, math, json, random
sys.path.insert(0, '../blender'); import numpy as np, bpy
import kit, snowkit as sk, snowbase as sb, snow
from snow import *
kit.reset(); random.seed(1); np.random.seed(1); bank()
rock = bpy.data.materials.new('Basalt'); peak = bpy.data.materials.new('Peaks'); ice = bpy.data.materials.new('Glacier'); icl = bpy.data.materials.new('Icicle')
snow.ICE[0], snow.ICE[1] = icl, ice
sb.person = lambda *a, **k: None            # people are left out of the playable version for now
snow.QUALITY = .42; cliff(ice); snow.QUALITY = .5; mountains(peak, -180, 180); snow.QUALITY = 1
station(); boulders_n = [(x, y, s, t, n) for x, y, s, t, n in OUT]
for i, (x, y, s, t, n) in enumerate(boulders_n): crag(x, y, s, 200 + i * 7, rock, t, n, 4)
random.seed(4); wz = height(*WRECK); sb.wreck((*WRECK, wz + 26), (6, 1.5, -12), 1.45)
dg = bpy.context.evaluated_depsgraph_get(); out = {}
for o in list(kit.scene.objects):
    if o in kit.cutters or o.type not in ('MESH', 'CURVE', 'FONT') or o.hide_render: continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); me.calc_loop_triangles(); n = len(me.loop_triangles)
    if not n: continue
    L = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', L); mi = np.empty(n, np.int32); me.loop_triangles.foreach_get('material_index', mi)
    N = np.empty(n * 9, np.float32); me.loop_triangles.foreach_get('split_normals', N); N = N.reshape(-1, 3)
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)
    c = np.full(len(V), .5, np.float32)
    if 'cav' in me.attributes: me.attributes['cav'].data.foreach_get('value', c)
    for k, m in enumerate(me.materials):
        s = np.repeat(mi == k, 3)
        if s.any(): out.setdefault(m.name.split('.')[0] + ('_far' if o.name.startswith('Mountains') else ''), []).append((V[L[s]], N[s], c[L[s]]))
man = {}
for k, g in out.items():
    P, N, C = (np.concatenate(a) for a in zip(*g)); P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1) * .1; N = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1)
    np.concatenate([P, N, C[:, None]], 1).astype(np.float32).tofile('raw/%s.f32' % k); man[k] = len(P) // 3
json.dump(man, open('raw/man.json', 'w')); print(man, sum(man.values()))
# ground: near map 0.2 m cells over the arena, far map 4 m cells. rows run along three.js z = -y
def bake(x0, z0, cell, n):
    a = np.arange(n) * cell; X, Z = np.meshgrid(x0 + a, z0 + a); return terrain((X * 10).ravel().astype(np.float32), (-Z * 10).ravel().astype(np.float32)).reshape(n, n) * .1, X, Z
h, X, Z = bake(-56, -50, .2, 501); d = trodden((X * 10).astype(np.float32), (-Z * 10).astype(np.float32)); f, _, _ = bake(-1024, -1024, 4, 513)
print('near', h.min(), h.max(), 'far', f.min(), f.max()); np.round(h * 2000).astype('<i2').tofile('raw/near.i2'); np.round(f * 200).clip(-32767, 32767).astype('<i2').tofile('raw/far.i2'); (d.clip(0, 1) * 255).astype('u1').tofile('raw/dirt.u1')
z = np.arange(501) * .2 - 50; np.round(cliff_x(-z * 10) * 10).astype('<i2').tofile('raw/wall.i2')
