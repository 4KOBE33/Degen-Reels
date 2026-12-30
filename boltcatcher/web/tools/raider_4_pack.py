# light-occlusion, bones and packing: writes people.json for the game (game axes: x, up, -y; meters)
import json, base64, pickle, time, sys, numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from mathutils import Vector
OUT = '/home/user/Degen-Reels/boltcatcher/web/'; res = json.load(open('raw/lod.json')); B = open('raw/lod.bin', 'rb').read(); keep, _ = pickle.load(open('raw/soldier.pkl', 'rb')); go = np.array(keep['rigs']['gunr'][1])
# color, roughness, metalness, kind (0 paint, 1 cloth, 2 leather, 3 snow, 4 glowing, 5 bare metal), snow that has settled on it
PAL = {'SlatePaint': (.062, .078, .094, .5, .25, 0, .55), 'RustRed': (.255, .040, .018, .52, .15, 0, .45), 'OldIron': (.11, .105, .10, .42, .85, 5, .3), 'SoldierBrass': (.40, .245, .085, .38, .9, 5, .1), 'Rubber': (.022, .022, .024, .62, 0, 2, .3), 'BonePaint': (.56, .53, .45, .6, 0, 0, .2), 'ParkaCloth': (.125, .128, .124, .92, 0, 1, .5), 'Lining': (.034, .035, .036, .95, 0, 1, 0), 'GloveLeather': (.082, .050, .032, .60, 0, 2, .22), 'PalmSuede': (.032, .029, .027, .85, 0, 2, .1), 'DriftSnow': (.80, .85, .91, .85, 0, 3, 0), 'PackedSnow': (.80, .85, .91, .85, 0, 3, 0), 'SnowPants': (.085, .080, .072, .95, 0, 1, .5), 'Canvas': (.115, .098, .070, .92, 0, 1, .5), 'Webbing': (.070, .062, .048, .9, 0, 1, .3), 'OldLeather': (.085, .043, .024, .55, 0, 2, .3), 'WrapCloth': (.24, .215, .18, .95, 0, 1, .5), 'TornCloth': (.20, .040, .025, .95, 0, 1, .3), 'Void': (.004, .004, .004, .8, 0, 5, 0), 'SensorGlass': (.02, .04, .07, .05, .8, 5, 0), 'SlitAmber': (1, .30, .03, .3, 0, 4, 0), 'HeaterGlow': (1, .22, .03, .5, 0, 4, 0), 'PackLight': (1, .15, .03, .5, 0, 4, 0), 'FurCard': (.17, .13, .095, 1, 0, 1, .4), 'IcicleIce': (.55, .68, .75, .1, 0, 3, 0),
       'FlagCloth': (.23, .030, .020, .95, 0, 1, .12, 1), 'OchreQuilt': (.20, .115, .032, .92, 0, 1, .35),
       'BlackPaint': (.045, .052, .065, .44, .45, 5, .3), 'RawSteel': (.30, .295, .285, .42, .95, 5, .2), 'TarnishedBrass': (.40, .26, .095, .42, .92, 5, .1), 'GripWood': (.16, .075, .032, .55, 0, 2, 0)}
names = list(PAL); unknown = set()
def mid(m):
    m = {'FinSteel': 'RawSteel', 'OiledSteel': 'BlackPaint', 'PadLeather': 'OldLeather', 'BootLeather': 'OldLeather', 'BootRubber': 'Rubber', 'PowderSnow': 'DriftSnow', 'CoatedGlass': 'SensorGlass', 'PlateSteel': 'RawSteel', 'Cord': 'Webbing', 'Parkerized': 'BlackPaint'}.get(m, m)
    if m not in PAL: unknown.add(m); return names.index('BlackPaint')
    return names.index(m)
def load(ps):
    V, N, I, M, O, n = [], [], [], [], [], 0
    for k, p in enumerate(ps):
        a = np.frombuffer(B, '<f4', p['nv'] * 6, p['v']).reshape(-1, 6); V.append(a[:, :3]); N.append(a[:, 3:]); I.append(np.frombuffer(B, '<u4', p['ni'], p['i']).reshape(-1, 3) + n); M += [mid(p['mat'])] * p['nv']; O += [k] * p['nv']; n += p['nv']
    return np.concatenate(V).astype(float), np.concatenate(N).astype(float), np.concatenate(I), np.array(M), np.array(O)
rng = np.random.default_rng(1); g = (1 + 5 ** .5) / 2
def rays(k): i = np.arange(k) + .5; r = np.sqrt(i / k); th = 2 * np.pi * i / g; return np.stack([r * np.cos(th), r * np.sin(th), np.sqrt(1 - r * r)], 1)
def ao(V, N, tree, far, eps, k=40):
    R = rays(k); out = np.ones(len(V))
    for i in range(len(V)):
        n = N[i] / (np.linalg.norm(N[i]) or 1); t = np.cross(n, (1, 0, 0) if abs(n[0]) < .8 else (0, 1, 0)); t /= np.linalg.norm(t); b = np.cross(n, t); o = Vector(V[i] + n * eps); s = 0.
        for d in R @ np.stack([t, b, n]):
            h = tree.ray_cast(o, Vector(d), far)
            if h[0] is not None: s += 1 - (h[3] / far) ** .6
        out[i] = 1 - s / k
    return out
meta = {'pal': [PAL[n] for n in names], 'mats': names}; blob = bytearray()
def put(a):
    o = len(blob); blob.extend(a.tobytes()); blob.extend(b'\0' * (-len(blob) % 4)); return o
def pack(name, V, N, I, M, A, W=None):
    P = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1) * .1; N = N / np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]; N = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1); s = float(np.abs(P).max())
    v = np.zeros((len(P), 4), '<i2'); v[:, :3] = np.round(P / s * 32767); v[:, 3] = M; n = np.zeros((len(P), 4), 'i1'); n[:, :3] = np.round(N * 127); n[:, 3] = np.round(A.clip(0, 1) * 127)
    meta[name] = dict(s=s, nv=len(P), ni=int(I.size), v=put(v), n=put(n), i=put(I.astype('<u2').ravel())); 
    if W is not None: meta[name]['w'] = put(W)
t = time.time()
def edges(V, N, I):
    """How sharply the surface turns outward at each vertex, 0..1: where paint wears off and cloth goes pale."""
    _, inv = np.unique(np.round(V * 200).astype(int), axis=0, return_inverse=True); inv = inv.ravel(); n = inv.max() + 1; S = np.zeros((n, 3)); np.add.at(S, inv, N); S /= np.maximum(np.linalg.norm(S, axis=1), 1e-6)[:, None]; P = np.zeros((n, 3)); P[inv] = V; T = inv[I]; s = np.zeros(n); c = np.zeros(n)
    for a, b in ((0, 1), (1, 2), (2, 0), (1, 0), (2, 1), (0, 2)): d = P[T[:, a]] - P[T[:, b]]; l = np.maximum(np.linalg.norm(d, axis=1), 1e-6); np.add.at(s, T[:, a], (S[T[:, a]] * d).sum(1) / l); np.add.at(c, T[:, a], 1)
    return np.clip(s / np.maximum(c, 1) * 1.6, 0, 1)[inv]
def raider(lod, gl, out):
    # the raider: body plus the blaster in its hands
    V, N, I, M, O = load(res[lod]); Vg, Ng, Ig, Mg, Og = load(res[gl]); Vg = Vg + go; parts = res[lod] + res[gl]; I = np.concatenate([I, Ig + len(V)]); V, N, M, O = np.concatenate([V, Vg]), np.concatenate([N, Ng]), np.concatenate([M, Mg]), np.concatenate([O, Og + len(res[lod])])
    A = ao(V, N, BVHTree.FromPolygons(V.tolist(), I.tolist()), 5., .05, 28); print('ao', time.time() - t)
    J = {k: {s: np.array(keep[k][s]) for s in 'LR'} for k in ('HP', 'KN', 'AN')}; ss = lambda x, a, b: (lambda q: q * q * (3 - 2 * q))(np.clip((x - a) / (b - a), 0, 1)); W = np.zeros((len(V), 4), 'u1'); unit = lambda v: v / np.linalg.norm(v)
    def seg(p, a, b): u = b - a; h = np.clip((p - a) @ u / (u @ u), 0, 1); return np.linalg.norm(p - a - h * u)
    SH, EL, WR = ({s: np.array(keep[k][s]) for s in 'LR'} for k in ('SH', 'EL', 'WR'))
    for i, p in enumerate(V):   # bones: 7 arms and blaster, 0 body, 1/2 thigh L/R, 3/4 shin, 5/6 foot
        nm, par = parts[O[i]]['name'], parts[O[i]]['par']; b0, b1, w = 0, 0, 0.
        if par[:4] in ('Foot', 'Shin'): b0 = (5 if par[:4] == 'Foot' else 3) + (par[-1] == 'R')
        elif par in ('GunFrame', 'Cuff', 'CuffBuckle') or par[:7] == 'Forearm': b0 = 7
        elif par[:8] == 'UpperArm': b0, b1, w = 0, 7, .45
        elif nm[:6] == 'Sleeve' or nm == 'ArmStrap' or nm == 'StrapBuckle' and p[2] > 11.5 and min(seg(p, SH[s], EL[s]) for s in 'LR') < .95:
            s = min('LR', key=lambda s: min(seg(p, SH[s], EL[s]), seg(p, EL[s], WR[s]))); b0, b1, w = 0, 7, ss(np.linalg.norm(p - SH[s]), .35, 2.0)
        elif par == 'Soldier' and nm not in ('Belt', 'Harness', 'RibStrap', 'HoseL', 'HoseR', 'SleeveL', 'SleeveR', 'ArmStrap') or par in ('Buckle', 'Toggle', 'Pouch') and p[2] < 9.4:
            s = nm[-1] if nm[:-1] == 'Trouser' else min('LR', key=lambda s: min(seg(p, J['HP'][s], J['KN'][s]), seg(p, J['KN'][s], J['AN'][s]))); k = s == 'R'; hp, kn, an = J['HP'][s], J['KN'][s], J['AN'][s]
            if nm[:-1] == 'Trouser' or nm == 'LegStrap' or nm == 'SettledSnow' and p[2] < 7:
                nk = unit(unit(kn - hp) + unit(an - kn)); q = (p - kn) @ nk
                if q > -.6: b0, b1, w = 1 + k, 3 + k, ss(q, -.6, .6)
                else: b0, b1, w = 0, 1 + k, ss((p - hp) @ unit(kn - hp), -.7, .9)
                if nm == 'LegStrap': w = round(float(w))
            elif nm in ('Parka', 'TornCloth', 'SettledSnow', 'PouchBody', 'PouchFlap', 'PouchStud', 'TogglePeg', 'ToggleTab', 'StrapBuckle'): b0, b1, w = 0, 1 + k, .72 * ss(9.6 - p[2], 0, 3.2) * ss(abs((p - (J['HP']['L'] + J['HP']['R']) / 2) @ unit(J['HP']['L'] - J['HP']['R'])), .0, .7)
        W[i] = b0, b1, round(255 * float(w)), 0
    W[:, 3] = np.round(edges(V, N, I) * 255); pack(out, V, N, I, M, A, W)
raider('far', 'gun', 'raider'); raider('near', 'gunNear', 'raiderNear'); J = {k: {s: np.array(keep[k][s]) for s in 'LR'} for k in ('HP', 'KN', 'AN')}; SH = {s: np.array(keep['SH'][s]) for s in 'LR'}
f = lambda p: [round(float(p[0]) * .1, 4), round(float(p[2]) * .1, 4), round(float(-p[1]) * .1, 4)]
meta['rig'] = {'hip': [f(J['HP'][s]) for s in 'LR'], 'knee': [f(J['KN'][s]) for s in 'LR'], 'ankle': [f(J['AN'][s]) for s in 'LR'], 'foot': [16 * 0 + 4, -48], 'shoulder': f((SH['L'] + SH['R']) / 2), 'muzzle': f(go + np.array([4.7, 0, .5])), 'head': f(keep['rigs']['head'][1])}; print('raider', time.time() - t)
# your own arms, in the blaster's space, and the blaster's own creases
V, N, I, M, O = load(res['arms']); V = V - go; m = json.load(open(OUT + 'world.json')); wb = base64.b64decode(m['data']); gv, gn, gi, names_, c = [], [], [], [], 0
for k, a in m['meshes'].items():
    if not k.startswith('gun:'): continue
    q = np.frombuffer(wb, '<i2', a['nv'] * 4, a['v']).reshape(-1, 4)[:, :3] / 32767 * a['s'] + a['c']; n = np.frombuffer(wb, 'i1', a['nv'] * 4, a['n']).reshape(-1, 4)[:, :3] / 127; ix = np.frombuffer(wb, '<u4' if a['big'] else '<u2', a['ni'], a['i']).astype(int).reshape(-1, 3)
    z = lambda x: np.stack([x[:, 0], -x[:, 2], x[:, 1]], 1); gv.append(z(q) * 10); gn.append(z(n)); names_.append((k, c, a['nv'])); 
    if not any(s in k for s in ('GaugeGlass', 'needle')): gi.append(ix + c)
    c += a['nv']
gv, gn = np.concatenate(gv), np.concatenate(gn); gi = np.concatenate(gi); both = BVHTree.FromPolygons(np.concatenate([gv, V]).tolist(), np.concatenate([gi, I + len(gv)]).tolist())
WA = np.zeros((len(V), 4), 'u1'); WA[:, 3] = np.round(edges(V, N, I) * 255); pack('arms', V, N, I, M, ao(V, N, both, 2.2, .012, 32), WA); print('arms', time.time() - t); ga = ao(gv, gn, both, 1.2, .008, 28); meta['gunao'] = {k: put(np.round(ga[o:o + n] * 255).astype('u1')) for k, o, n in names_}
meta['data'] = base64.b64encode(bytes(blob)).decode(); json.dump(meta, open(OUT + 'people.json', 'w')); print('unknown', unknown, len(blob) / 1e6, 'MB', time.time() - t)
