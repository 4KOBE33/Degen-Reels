# A crude body that is only ever drawn into the shadow maps: points sharing a small cell become one.
import pickle, numpy as np
for v in range(3):
    near,far=pickle.load(open(f'dead{v}.pkl','rb')); e,b=near; n=e['nv']; f=lambda k,t,c: np.frombuffer(b,t,n*c,e[k]).reshape(n,c); P=f('p','<i2',4)[:,:3]*e['s']/32767; T=np.frombuffer(b,'<u2',e['ni'],e['i']).reshape(-1,3).astype(int)
    cell=np.where((np.abs(P[:,2])>.46)&(P[:,1]<1.05),.022,.036)[:,None]; key=np.c_[np.round(P/cell),cell*1000].astype(int); _,first,ix=np.unique(key,axis=0,return_index=True,return_inverse=True); ix=ix.ravel(); t=ix[T]; t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]; r=np.argmin(t,1); t=np.stack([t[np.arange(len(t)),(r+k)%3] for k in range(3)],1); t=np.unique(t,axis=0)
    out={'name':'shade','v':v,'s':e['s'],'nv':len(first),'ni':t.size}; blob=b''
    for k,a in (('p',f('p','<i2',4)[first]),('u',f('u','<u2',2)[first]),('n',f('n','i1',4)[first]),('b',f('b','u1',4)[first]),('w',f('w','u1',4)[first]),('i',t.astype('<u2'))): blob+=b'\0'*(-len(blob)%4); out[k]=len(blob); blob+=a.tobytes()
    pickle.dump([near,far,(out,blob)],open(f'dead{v}f.pkl','wb')); print(v,len(t),'triangles')
