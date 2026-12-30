import numpy as np, pickle, sys; from numba import njit; from PIL import Image
@njit(fastmath=True)
def ras(S,T,U,A,Z,O):
    H,W=Z.shape
    for t in range(len(T)):
        a,b,c=S[T[t,0]],S[T[t,1]],S[T[t,2]]; ar=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if ar==0: continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(H-1,int(max(a[1],b[1],c[1]))+1)+1):
            for x in range(max(0,int(min(a[0],b[0],c[0]))),min(W-1,int(max(a[0],b[0],c[0]))+1)+1):
                u=((b[0]-x)*(c[1]-y)-(b[1]-y)*(c[0]-x))/ar; w=((c[0]-x)*(a[1]-y)-(c[1]-y)*(a[0]-x))/ar; q=1-u-w
                if u<0 or w<0 or q<0: continue
                z=u*a[2]+w*b[2]+q*c[2]
                if z<Z[y,x]: Z[y,x]=z; O[y,x]=U[T[t,0]]*u+U[T[t,1]]*w+U[T[t,2]]*q
def load(v,k=0):
    e,b=pickle.load(open(f'dead{v}f.pkl','rb'))[k]; f=lambda n,t,c,m: np.frombuffer(b,t,m*c,e[n]).reshape(m,c).astype(float); return f('p','<i2',4,e['nv'])[:,:3]*e['s']/32767,f('u','<u2',2,e['nv'])/65535,np.frombuffer(b,'<u2',e['ni'],e['i']).reshape(-1,3).astype(np.int64)
def view(v,yaw,ctr,scale,W,H,k=0,power=5.5):
    V,U,T=load(v,k); im=[np.asarray(Image.open(f'dead{v}_{c}.webp').convert('RGB'))/255. for c in 'cnr']; c,s=np.cos(yaw),np.sin(yaw); R=np.array([[s,0,-c],[0,1,0],[c,0,s]]); X=(V-ctr)@R.T; S=np.stack([W/2+X[:,0]*scale,H/2-X[:,1]*scale,-X[:,2]],1); Z=np.full((H,W),1e9); O=np.zeros((H,W,2)); ras(S,T,U,None,Z,O); on=Z<1e8
    def smp(i): r=i.shape[0]; return i[np.clip(((1-O[...,1])*r).astype(int),0,r-1),np.clip((O[...,0]*r).astype(int),0,r-1)]
    C=smp(im[0])**2.2; N=(smp(im[1])*2-1)@R.T; N/=np.linalg.norm(N,axis=-1,keepdims=True)+1e-9; M=smp(im[2]); L=np.array([.35,-.05,.93]); L/=np.linalg.norm(L); nl=np.clip(N@L,0,1); Hh=L+[0,0,1]; Hh/=np.linalg.norm(Hh); r=np.clip(M[...,1],.06,1)**2; nh=np.clip(N@Hh,0,1); D=r*r/(np.pi*((nh*nh*(r*r-1)+1)**2)+1e-9)*.01
    c=C*(nl[...,None]*power+np.array([.10,.14,.22])*M[...,:1])+(D*nl)[...,None]*power*.9+M[...,2:]*np.array([.6,.75,.8])*.16; c=np.where(on[...,None],c,.006); c=np.clip((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0,1); return (c**.4545*255).astype('u1')
if __name__=='__main__':
    rows=[]
    for v in sys.argv[2:]: rows.append(np.hstack([view(v,.0,(0,.92,0),430,480,860),view(v,.75,(0,.92,0),430,480,860),view(v,2.7,(0,.92,0),430,420,860),np.vstack([view(v,.35,(.15,1.60,0),1500,640,430),view(v,.25,(.05,1.24,0),900,640,430)])]))
    Image.fromarray(np.vstack(rows)).save(sys.argv[1])
