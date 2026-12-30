import sys, time, pickle; sys.path.insert(0, '../../blender'); import numpy as np, bpy, kit, soldier
t = time.time(); kit.reset(); orig = soldier.furs; keep = {}
def grab(d): keep.update({k: d[k] for k in ('SH','EL','WR','HP','KN','AN','LT','LS') if k in d}); keep['rigs'] = {n: (d[n].R, d[n].t) for n in ('torso','pel','head','gunr')}; keep['gunR'] = d['RG']; keep['foot'] = {s: (d['FT'][s].R, d['FT'][s].t) for s in 'LR'}; return orig(d)
soldier.furs = grab; soldier.build('aim', gun=False, hair=.0 if False else .25); print('built', time.time() - t)
dg = bpy.context.evaluated_depsgraph_get(); out = []
for o in list(bpy.data.objects):
    if o in kit.cutters or o.type not in ('MESH','CURVE','FONT') or o.hide_render: continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); me.calc_loop_triangles(); n = len(me.loop_triangles)
    if not n: continue
    L = np.empty(n*3, np.int32); me.loop_triangles.foreach_get('vertices', L); mi = np.empty(n, np.int32); me.loop_triangles.foreach_get('material_index', mi); N = np.empty(n*9, np.float32); me.loop_triangles.foreach_get('split_normals', N); V = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', V)
    mats = [m.name if m else '' for m in me.materials]
    if o.name.startswith('Parka') and 'pr' in me.attributes and me.attributes['pr'].domain == 'POINT':   # the quilted hip guard is painted into the coat: give it its own material
        a = np.empty(len(me.vertices), np.float32); me.attributes['pr'].data.foreach_get('value', a); mi[a[L.reshape(-1, 3)].mean(1) > .004] = len(mats); mats.append('OchreQuilt'); print('guard', int((mi == len(mats) - 1).sum()))
    out.append((o.name, o.parent.name if o.parent else '', mats, V.reshape(-1,3), L.reshape(-1,3), mi, N.reshape(-1,3)))
pickle.dump((keep, out), open('raw/soldier.pkl', 'wb')); print('done', time.time() - t); 
from collections import Counter; c = Counter()
for a in out: c[(a[0].split('.')[0], a[1].split('.')[0], a[2][0] if a[2] else '')] += len(a[4])
for k, v in c.items(): print(*k, v)
