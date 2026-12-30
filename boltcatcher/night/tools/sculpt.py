# The frozen miners' own bodies: three dead heads with loose jaws, clawed hands, an open chest. Built as distance fields, meshed, thinned out, packed.
import numpy as np, sys, json, base64
rng=np.random.default_rng(7); N=np.linalg.norm
def smin(a,b,k): h=np.clip(.5+.5*(b-a)/k,0,1); return b+(a-b)*h-k*h*(1-h)
def smax(a,b,k): return -smin(-a,-b,k)
def ell(p,c,r): q=(p-np.array(c))/np.array(r); l=N(q,axis=-1); g=N(q/np.array(r),axis=-1)+1e-9; return l*(l-1)/g
def sph(p,c,r): return N(p-np.array(c),axis=-1)-r
def cap(p,a,b,r0,r1=None):
    a=np.array(a,float); b=np.array(b,float); r1=r0 if r1 is None else r1; d=b-a; t=np.clip(((p-a)@d)/(d@d),0,1); return N(p-a-t[...,None]*d,axis=-1)-(r0+(r1-r0)*t)
_L=[rng.random((17,17,17)) for _ in range(3)]
def noise(p,f,s=0):
    q=(p*f+31.7*(s+1))%16; i=q.astype(int); u=q-i; u=u*u*(3-2*u); L=_L[s%3]; o=0
    for a in (0,1):
        for b in (0,1):
            for c in (0,1): o=o+L[(i[...,0]+a)%16,(i[...,1]+b)%16,(i[...,2]+c)%16]*(u[...,0] if a else 1-u[...,0])*(u[...,1] if b else 1-u[...,1])*(u[...,2] if c else 1-u[...,2])
    return o*2-1
def fbm(p,f): return noise(p,f)*.55+noise(p,f*2.1,1)*.3+noise(p,f*4.3,2)*.15
def rotz(p,c,a): c=np.array(c); q=p-c; s,k=np.sin(a),np.cos(a); return np.stack([q[...,0]*k-q[...,1]*s,q[...,0]*s+q[...,1]*k,q[...,2]],-1)+c
M=lambda p: np.stack([p[...,0],p[...,1],np.abs(p[...,2])],-1)       # mirror in z
# each field: distance, and a mask: 0 skin, .5 raw, 1 bone
def head(v):
    def f(p):
        m=M(p); wob=fbm(p,14)*.0035; d=ell(p,(-.012,.048,0),(.093,.079,.069)); d=smin(d,ell(p,(.040,-.012,0),(.050,.066,.054)),.030)
        d=smin(d,cap(m,(.080,.022,.008),(.066,.033,.053),.0135,.010),.011); d=smin(d,cap(m,(.000,-.028,.057),(.016,-.066,.053),.0130,.0085),.014)                                   # brow
        d=smin(d,cap(m,(.069,-.022,.036),(.008,-.012,.068),.0125,.008),.014)                                # cheekbone
        d=smin(d,cap(p,(.083,.020,0),(.100,-.012,0),.0065,.006),.012); d=smin(d,ell(p,(.062,-.052,0),(.034,.020,.034)),.014)      # nose bridge, upper jaw
        d=smax(d,-ell(m,(.046,-.052,.064),(.040,.026,.022)),.018); d=smax(d,-ell(m,(.040,.030,.088),(.040,.034,.024)),.022)       # hollow cheeks, temples
        d=smax(d,-ell(m,(.092,.004,.033),(.044,.0170,.0220)),.007)                                          # eye sockets
        d=smax(d,-ell(p,(.106,-.026,0),(.018,.013,.0085)),.005); d=smax(d,-ell(m,(.104,-.031,.006),(.017,.009,.006)),.004)       # the nose is gone
        d=smax(d,-ell(p,(.040,-.094,0),(.064,.028,.028)),.006)                                              # roof of the mouth
        d=d+fbm(p*np.array([1,.30,1]),62)*.0016; lines=np.sin(p[...,1]*520+np.sin(p[...,2]*90)*1.2)*np.exp(-((p[...,1]-.058)/.022)**2)*(p[...,0]>.03)*.0009; d=d+wob+lines
        for a,b,r in [((-.030,-.030,.010),(-.040,-.200,.014),.025),((-.018,-.050,.044),(-.006,-.190,.014),.0085),((-.005,-.060,.012),(-.010,-.200,.010),.016),((-.045,-.030,.040),(-.060,-.200,.044),.0135)]: d=smin(d,cap(m,a,b,r),.014)     # neck, cords
        if v!=1: d=smin(d,ell(m,(-.006,.000,.079),(.013,.024,.006)),.006)                                   # what is left of the ears
        g=np.zeros(d.shape); n=fbm(p,22)
        peel={0:sph(p,(.062,-.030,.052),.034),1:ell(p,(.060,.020,.050),(.070,.085,.046)),2:sph(p,(.070,.062,-.030),.036)}[v]+n*.016; k=np.clip(-peel/.010,0,1); d=d+k*.0032+k*(1-k)*4*-.0010; g=np.maximum(g,np.where(peel<0,.5+.5*np.clip(-peel/.013,0,1),np.clip(1+peel/-.007,0,1)*.45))
        wp=p+np.stack([noise(p,70,i) for i in range(3)],-1)*.006+np.stack([noise(p,33,2-i) for i in range(3)],-1)*.012; pits=np.clip((noise(wp,37,1)*.7+noise(wp,71,0)*.3-.36)/.2,0,1); d=d+pits*.0030; g=np.maximum(g,pits*.5)
        lip=np.exp(-(ell(p,(.045,-.076,0),(.052,.013,.034))/.006)**2); g=np.maximum(g,lip*.5); sk=np.clip(1-ell(m,(.096,.004,.033),(.030,.0185,.0215))/.007,0,1); g=np.maximum(g,sk*.42); return d,g
    return f
def teeth(up,v):
    out=[]; r=np.random.default_rng(3+v+(9 if up else 0))
    for i in range(12):
        if r.random()<.20: continue
        t=(i-5.5)/5.5*1.28; x=.040+.049*np.cos(t*1.05)-.004; z=.0285*np.sin(t)*1.02; L=(.013 if abs(i-5.5)<4 else .010)*r.uniform(.75,1.2)*(1.35 if i in(3,8) else 1)
        y=-.064 if up else -.078; s=-1 if up else 1; out.append(((x-.002,y-s*.006,z),(x+r.uniform(-.002,.003),y+s*L,z*1.02+r.uniform(-.0015,.0015)),r.uniform(.0036,.0046),.0022))
    return out
def tooth(v,up):
    T=teeth(up,v)
    def f(p):
        d=np.full(p.shape[:-1],9.)
        for a,b,r0,r1 in T: q=p.copy(); d=np.minimum(d,cap(q,a,b,r0,r1))
        return d,np.clip((np.abs(p[...,1]+.071)-.004)/-.02+1,0,1)
    return f
HINGE=(-.004,-.030,0)
def jaw(v):
    def f(p):
        m=M(p); d=cap(m,(-.002,-.034,.057),(.006,-.080,.052),.0085,.011); d=smin(d,cap(m,(.006,-.080,.052),(.074,-.104,.017),.0115,.0125),.012); d=smin(d,cap(p,(.078,-.104,-.014),(.078,-.104,.014),.0135),.012)
        d=smin(d,cap(m,(.030,-.085,.040),(.080,-.091,.014),.0075),.008); d=smin(d,ell(p,(.030,-.106,0),(.045,.008,.036)),.012); tongue=ell(p,(.040,-.091,.004),(.036,.0075,.014)); d=smin(d,tongue,.004)
        d=smin(d,smax(ell(m,(.012,-.056,.054),(.036,.050,.0100)),-(p[...,0]-(.032+noise(p,60)*.006)),.004),.008); d=d+fbm(p,18)*.0030; n=fbm(p,24); g=np.clip(.5-tongue/.006,0,1)*.5; peel=sph(p,(.070,-.105,.02 if v!=2 else -.02),.030)+n*.014; g=np.maximum(g,np.clip(.45-peel/.012,0,1)*(1 if v==1 else .62)); g=np.maximum(g,np.clip((p[...,0]-.016)/.006,0,1)*np.clip((p[...,1]+.090)/.006,0,1)*np.clip(noise(p,45)*3+.6,0,1)*.42); return d,g
    return f
def eyes(p): m=M(p); return sph(m,(.0525,.003,.0325),.0118),np.zeros(p.shape[:-1])
def hand(p):
    d=ell(p,(.075,0,0),(.048,.0125,.036)); d=smin(d,cap(p,(-.11,.004,0),(.045,0,0),.024,.0185),.020); d=smin(d,cap(p,(-.10,.010,.010),(.03,.009,.010),.010,.008),.006); g=np.zeros(d.shape); r=np.random.default_rng(5)
    F=[(.030,.052,.040,.030,.18),(.011,.060,.045,.033,.05),(-.010,.056,.042,.031,-.08),(-.029,.045,.033,.026,-.24)]
    for i,(z,a,b,c,s) in enumerate(F):
        A=np.array([.108-abs(z)*.25,.002,z]); q=.16+r.uniform(-.12,.18); e=lambda th,L: np.array([np.cos(th)*L,np.sin(th)*L,s*L*.8]); B=A+e(q,a); C=B+e(q-.75,b); D=C+e(q-1.45,c); E=D+e(q-1.75,.021)
        d=smin(d,cap(p,(.045,.006,z*.55),A,.0065,.0078),.010)
        for u,w,r0,r1 in [(A,B,.0072,.0060),(B,C,.0064,.0052),(C,D,.0055,.0044)]: d=smin(d,cap(p,u,w,r0,r1),.004)
        for k,rr in ((A,.0102),(B,.0088),(C,.0074)): d=smin(d,sph(p,k,rr),.004); g=np.maximum(g,np.clip(1.35-sph(p,k+np.array([0,.004,0]),rr)/.004,0,1)*.62)
        nail=cap(p,D+(E-D)*.1,E,.0043,.0012); d=smin(d,nail,.0015); g=np.maximum(g,np.clip(.8-nail/.0022,0,1))
    A=np.array([.052,-.004,.034]); B=np.array([.088,-.012,.062]); C=np.array([.120,-.026,.068]); D=np.array([.138,-.042,.064]); d=smin(d,cap(p,(.03,0,.018),A,.014,.011),.010)
    for u,w,r0,r1 in [(A,B,.0095,.0075),(B,C,.0072,.0055)]: d=smin(d,cap(p,u,w,r0,r1),.004)
    nail=cap(p,C,D,.0046,.0012); d=smin(d,nail,.0015); g=np.maximum(g,np.clip(.8-nail/.0022,0,1)); w=sph(p,(-.02,.012,.0),.034)+fbm(p,26)*.018; k=np.clip(-w/.006,0,1); d=d+k*.0035+fbm(p,30)*.0018; g=np.maximum(g,k*.5+np.clip(-w/.012-.6,0,.4)); return d,g
def chest(p):        # x out of the body, y up, z across: a hollow with ribs over it
    m=p; back=smax(ell(p,(-.055,0,0),(.050,.150,.125)),-ell(p,(-.020,0,0),(.045,.125,.105)),.010); d=back+fbm(p,20)*.004; g=np.full(d.shape,.40)
    gut=np.full(d.shape,9.)
    for i in range(5): gut=np.minimum(gut,cap(p,(-.045,-.075+i*.012,-.07+.03*(i%2)),(-.030,-.085+i*.015,.07-.02*(i%2)),.013))
    d=smin(d,gut+fbm(p,34)*.004,.006); q=p.copy(); ribs=np.full(d.shape,9.); r=np.random.default_rng(11)
    for i in range(6):
        y=.098-i*.036; cut=[1,1,.45,1,.7,.9][i]; pts=[np.array([-.060+.062*np.sin(np.pi*t)**.7,y+.012-.050*np.sin(np.pi*t)*(1 if t<.5 else 1)+.02*abs(t-.5)+r.uniform(-.002,.002),-.118+.236*t]) for t in np.linspace(0,1,9)]
        for a,b,t in zip(pts,pts[1:],np.linspace(0,1,8)):
            if t<cut: ribs=np.minimum(ribs,cap(p,a,b,.0068))
    st=ell(p,(.000,.012,0),(.0075,.088,.013)); ribs=smin(ribs,st,.005)
    g=np.where(ribs<d+.001,.96,g); d=smin(d,ribs+fbm(p,40)*.0014,.003); return d,g
def mesh(f,lo,hi,h):
    lo=np.array(lo);n=np.ceil((np.array(hi)-lo)/h).astype(int)+1; ax=[lo[i]+np.arange(n[i])*h for i in range(3)]; P=np.stack(np.meshgrid(*ax,indexing='ij'),-1).astype(np.float32); D=np.concatenate([f(P[i:i+16].astype(float))[0] for i in range(0,n[0],16)],0); D[[0,-1]]=np.maximum(D[[0,-1]],h*.3); D[:,[0,-1]]=np.maximum(D[:,[0,-1]],h*.3); D[:,:,[0,-1]]=np.maximum(D[:,:,[0,-1]],h*.3)
    S=D<0; c=np.zeros(n-1); w=np.zeros((*(n-1),3)); X=slice(None,-1),slice(1,None)
    for a in range(3):
        b,e=[k for k in range(3) if k!=a]
        for i in (0,1):
            for j in (0,1):
                s0=[None]*3; s0[a]=X[0]; s0[b]=X[i]; s0[e]=X[j]; s1=list(s0); s1[a]=X[1]; d0,d1=D[tuple(s0)],D[tuple(s1)]; x=(d0<0)!=(d1<0); t=np.where(x,d0/np.where(x,d0-d1,1),0); c+=x; w[...,a]+=t*x; w[...,b]+=i*x; w[...,e]+=j*x
    on=c>0; I=np.full(on.shape,-1); I[on]=np.arange(on.sum()); V=(np.argwhere(on)+w[on]/c[on][:,None])*h+lo; Q=[]
    for a in range(3):
        b,e=(a+1)%3,(a+2)%3; s0=[X[0] if k==a else slice(1,-1) for k in range(3)]; s1=[X[1] if k==a else slice(1,-1) for k in range(3)]; d0,d1=S[tuple(s0)],S[tuple(s1)]
        for flip,mk in ((0,d0&~d1),(1,~d0&d1)):
            q=np.argwhere(mk); q[:,b]+=1; q[:,e]+=1
            def at(db,de): r=q.copy(); r[:,b]-=db; r[:,e]-=de; return I[tuple(r.T)]
            quad=np.stack([at(1,1),at(0,1),at(0,0),at(1,0)],1); Q.append(quad[:,::-1] if flip else quad)
    Q=np.concatenate(Q); return V,Q
def finish(f,V,T,ao=.05):
    e=.0012; n=np.stack([f(V+np.eye(3)[i]*e)[0]-f(V-np.eye(3)[i]*e)[0] for i in range(3)],-1); n/=N(n,axis=-1,keepdims=True)+1e-9; o=np.zeros(len(V)); 
    for s,w in ((ao*.12,.30),(ao*.3,.30),(ao*.6,.22),(ao,.18)): o+=w*np.clip(f(V+n*s)[0]/s,0,1)
    return n,o,f(V)[1]
def thin(V,Q,tris):
    import bpy
    me=bpy.data.meshes.new('m'); me.from_pydata(V.tolist(),[],Q.tolist()); ob=bpy.data.objects.new('m',me); bpy.context.scene.collection.objects.link(ob); k=ob.modifiers.new('d','DECIMATE'); k.ratio=min(1,tris/(2*len(Q))); k.use_collapse_triangulate=True; dg=bpy.context.evaluated_depsgraph_get(); m=ob.evaluated_get(dg).to_mesh(); m.calc_loop_triangles(); v=np.array([x.co[:] for x in m.vertices]); t=np.array([x.vertices[:] for x in m.loop_triangles]); bpy.data.objects.remove(ob); return v,t
def hair(v):
    r=np.random.default_rng(20+v); P=[];T=[]; k=0; hf=head(v)
    for i in range({0:170,1:46,2:120}[v]):
        a=r.uniform(-np.pi,np.pi); e=r.uniform(.15,1.35); d=np.array([np.cos(e)*np.cos(a),np.sin(e),np.cos(e)*np.sin(a)]);
        if d[0]>.55 and d[1]<.75: continue
        s=np.array([-.012,.050,0])+d*np.array([.098,.085,.074]); L=r.uniform(.05,.13)*(1 if d[0]<.3 else .6); w=r.uniform(.0025,.0065); side=np.cross(d,[0,1,.2]); side/=N(side)+1e-9; pts=[]; q=s.copy(); u=d*.5+np.array([-.25,-.1,0])+r.normal(0,.16,3)
        for j in range(5):
            pts.append(q.copy()); u=u+np.array([0,-.42,0]); u/=N(u); q=q+u*L/4; g=float(hf(q[None])[0][0]); q=q+(q-np.array([-.012,.03,0]))/N(q-np.array([-.012,.03,0]))*max(0,.004-g)
        for j,q in enumerate(pts): ww=w*(1-j/4.6); P+= [q-side*ww,q+side*ww]
        for j in range(4): b=k+j*2; T+=[[b,b+2,b+1],[b+1,b+2,b+3]]
        k+=10
    P=np.array(P); return P,np.array(T)
def pack(parts):
    out=[]; blob=b''
    for name,V,n,o,g,T,pid,bone in parts:
        s=float(np.abs(V).max())*1.0001; e={'name':name,'s':s,'nv':len(V),'ni':int(T.size),'pid':pid,'bone':bone}
        for key,a in (('v',np.round(V/s*32767).astype('<i2')),('n',np.round(np.clip(np.c_[n,o*2-1],-1,1)*127).astype('i1')),('g',np.round(np.clip(g,0,1)*255).astype('u1')),('i',T.astype('<u2'))):
            blob+=b'\0'*(-len(blob)%4); e[key]=len(blob); blob+=a.tobytes()
        out.append(e)
    return {'parts':out,'data':base64.b64encode(blob).decode()}
if __name__=='__main__':
    import time; which=sys.argv[1]; t0=time.time(); parts=[]
    def add(name,f,lo,hi,h,tris,pid,bone,small=None):
        V,Q=mesh(f,lo,hi,h); v,t=thin(V,Q,tris); n,o,g=finish(f,v,t); parts.append((name,v,n,o,g,t,pid,bone))
    if which in '012':
        v=int(which); add(f'head{v}',head(v),(-.14,-.21,-.12),(.13,.15,.12),.0034,5200,'Flesh','head'); add(f'jaw{v}',jaw(v),(-.03,-.14,-.08),(.11,-.012,.08),.0028,1900,'Flesh','jaw'); add(f'tu{v}',tooth(v,True),(.02,-.10,-.05),(.11,-.05,.05),.0016,700,'Teeth','head'); add(f'tl{v}',tooth(v,False),(.02,-.10,-.05),(.11,-.05,.05),.0016,700,'Teeth','jaw'); add(f'eye{v}',eyes,(.04,-.02,-.06),(.09,.03,.06),.003,320,'Eye','head')
        P,T=hair(v); parts.append((f'hair{v}',P,np.array([(p-[-.012,.02,0])/N(p-[-.012,.02,0]) for p in P]),np.full(len(P),.8),np.zeros(len(P)),T,'Hair','head'))
    else: add('hand',hand,(-.12,-.09,-.07),(.27,.06,.10),.0026,2600,'Flesh','hand'); add('chest',chest,(-.12,-.17,-.15),(.03,.17,.15),.0034,2600,'Flesh','chest')
    json.dump(pack(parts),open(f'part{which}.json','w')); print(which,[(p[0],len(p[1]),len(p[5])) for p in parts],round(time.time()-t0,1),'s')
