# splits the soldier into parts for the simplifier: raw/parts.json + raw/parts.f32 (px py pz nx ny nz, soldier space, 10 cm units, Z up)
import pickle, json, numpy as np
keep, out = pickle.load(open('raw/soldier.pkl', 'rb')); parts = []; blob = []; off = 0
arms = ('Glove','KnuckleGuard','FingerPad','CuffStrap','CuffBuckle','Sleeve','ForearmGuard','ElbowCop','ArmStrap')
for name, par, mats, V, L, mi, N in out:
    b = name.split('.')[0]; p = par.split('.')[0]
    if b in ('SensorScrew','SensorStep','Lining','PackLED','FlagThread') : continue
    for k, m in enumerate(mats):
        s = mi == k
        if not s.any(): continue
        P = V[L[s].ravel()]; n = N[np.repeat(s, 3)]; d = np.concatenate([P, n], 1).astype(np.float32); blob.append(d); parts.append(dict(name=b, par=p, mat=m.split('.')[0], off=off, n=len(d), arm=b.startswith(arms), box=float(np.ptp(P, 0).max()))); off += len(d)
np.concatenate(blob).tofile('raw/parts.f32'); json.dump(parts, open('raw/parts.json', 'w')); print(len(parts), off // 3, {k: (np.round(v, 2) if not isinstance(v, dict) else {a: np.round(b if not isinstance(b, tuple) else b[1], 2).tolist() for a, b in v.items()}) for k, v in keep.items() if k not in ('gunR',)})
