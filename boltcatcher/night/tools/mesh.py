import numpy as np, sys, time, pickle; from shape import *
def net(D,lo,h):
    n=np.array(D.shape); 
    for a in range(3):
        s=[slice(None)]*3; s[a]=[0,-1]; D[tuple(s)]=np.maximum(D[tuple(s)],h*.3)
    S=D<0; c=np.zeros(n-1,np.uint8); w=np.zeros((*(n-1),3),np.float32); X=slice(None,-1),slice(1,None)
    for a in range(3):
        b,e=[k for k in range(3) if k!=a]
        for i in (0,1):
            for j in (0,1):
                s0=[None]*3; s0[a]=X[0]; s0[b]=X[i]; s0[e]=X[j]; s1=list(s0); s1[a]=X[1]; d0,d1=D[tuple(s0)],D[tuple(s1)]; x=(d0<0)!=(d1<0); q=np.nonzero(x); t=d0[q]/(d0[q]-d1[q]); c[q]+=1; w[(*q,a)]+=t; w[(*q,b)]+=i; w[(*q,e)]+=j
    on=c>0; I=np.full(on.shape,-1,np.int32); I[on]=np.arange(on.sum()); V=(np.argwhere(on)+w[on]/c[on][:,None])*h+lo; Q=[]
    for a in range(3):
        b,e=(a+1)%3,(a+2)%3; s0=[X[0] if k==a else slice(1,-1) for k in range(3)]; s1=[X[1] if k==a else slice(1,-1) for k in range(3)]; d0,d1=S[tuple(s0)],S[tuple(s1)]
        for flip,mk in ((0,d0&~d1),(1,~d0&d1)):
            q=np.argwhere(mk); q[:,b]+=1; q[:,e]+=1
            def at(db,de): r=q.copy(); r[:,b]-=db; r[:,e]-=de; return I[tuple(r.T)]
            quad=np.stack([at(1,1),at(0,1),at(0,0),at(1,0)],1); Q.append(quad[:,::-1] if flip else quad)
    return V,np.concatenate(Q)
def grad(p,v,P,e): 
    n=np.stack([many(p,v,P+np.eye(3)[i]*e)[0]-many(p,v,P-np.eye(3)[i]*e)[0] for i in range(3)],-1); return n/(np.linalg.norm(n,axis=-1,keepdims=True)+1e-12)
BOX={0:((-.33,-.005,-.66),(.42,1.80,.66),.0036),1:((.13,1.46,-.09),(.28,1.62,.09),.0024),2:((.16,1.50,-.06),(.27,1.57,.06),.0014),3:((.16,1.50,-.06),(.27,1.57,.06),.0014),4:((.18,1.59,-.06),(.24,1.65,.06),.0025),5:((-.32,.42,-.54),(.36,1.62,.54),.0044),6:((-.32,.05,-.32),(.36,1.03,.36),.0044),7:((-.34,-.004,-.22),(.46,.32,.34),.0040),8:((-.02,1.42,-.13),(.27,1.78,.13),.0020)}
def big(p,v):
    lo,hi,h=BOX[p]; lo=np.array(lo); n=(np.ceil((np.array(hi)-lo)/h)).astype(int)+1; V,Q=net(block(p,v,lo,n,h,5,1.7),lo,h)
    for _ in range(2): d=many(p,v,V)[0]; V=V-np.clip(d,-h*.5,h*.5)[:,None]*grad(p,v,V,h*.3)
    return V,Q
if __name__=='__main__':
    v=int(sys.argv[1]); t0=time.time(); out={}
    for p in range(9): out[p]=big(p,v); print(v,p,len(out[p][0]),round(time.time()-t0,1),flush=True)
    pickle.dump(out,open(f'big{v}.pkl','wb'))
