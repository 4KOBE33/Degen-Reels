import numpy as np, pickle, sys; from numba import njit; from PIL import Image
@njit(fastmath=True)
def ras(P,Q,C,Z,I):
    H,W=Z.shape
    for t in range(len(Q)):
        a,b,c=P[Q[t,0]],P[Q[t,1]],P[Q[t,2]]; ar=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if ar==0: continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(H-1,int(max(a[1],b[1],c[1]))+1)+1):
            for x in range(max(0,int(min(a[0],b[0],c[0]))),min(W-1,int(max(a[0],b[0],c[0]))+1)+1):
                u=((b[0]-x)*(c[1]-y)-(b[1]-y)*(c[0]-x))/ar; w=((c[0]-x)*(a[1]-y)-(c[1]-y)*(a[0]-x))/ar; q=1-u-w
                if u<0 or w<0 or q<0: continue
                z=u*a[2]+w*b[2]+q*c[2]
                if z<Z[y,x]: Z[y,x]=z; I[y,x]=C[t]
COL={0:(.62,.62,.56),1:(.62,.6,.56),2:(.8,.75,.6),3:(.8,.75,.6),4:(.9,.95,1),5:(.38,.42,.5),6:(.42,.36,.30),7:(.25,.22,.2),8:(.15,.13,.12)}
def view(big,yaw,ctr,scale,W,H,pitch=0.):
    Z=np.full((H,W),1e9); I=np.zeros((H,W,3))+.06; c,s=np.cos(yaw),np.sin(yaw)
    for p,(V,Q) in big.items():
        X=V-np.array(ctr); f=X[:,0]*c+X[:,2]*s; r=-X[:,0]*s+X[:,2]*c; y=X[:,1]; y,f=y*np.cos(pitch)-f*np.sin(pitch),f*np.cos(pitch)+y*np.sin(pitch); r=-r; T=np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]]) if Q.shape[1]==4 else Q
        S=np.stack([W/2+r*scale,H/2-y*scale,-f],1); E=np.stack([r,y,f],1); n=np.cross(E[T[:,1]]-E[T[:,0]],E[T[:,2]]-E[T[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12; n*=np.sign(n[:,2:]+1e-9); l=np.clip(n@np.array([-.55,.6,.58]),0,1)*.95+np.clip(n@np.array([.9,.1,.3]),0,1)*.25+.08
        ras(S,T.astype(np.int64),l[:,None]*np.array(COL[p]),Z,I)
    return (np.clip(I,0,1)**.4545*255).astype('u1')
if __name__=='__main__':
    rows=[]
    for v in sys.argv[2:]:
        b=pickle.load(open(f'big{v}.pkl','rb')); rows.append(np.hstack([view(b,.0,(0,.92,0),430,560,860),view(b,.8,(0,.92,0),430,480,860),view(b,2.7,(0,.92,0),430,480,860),np.vstack([view(b,.35,(.15,1.60,0),1500,520,430),view(b,.25,(.05,1.28,0),900,520,430)])]))
    Image.fromarray(np.vstack(rows)).save(sys.argv[1])
