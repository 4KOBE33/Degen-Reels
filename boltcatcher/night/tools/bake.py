import numpy as np, sys, time, pickle, json, base64, bpy; from numba import njit, prange; from PIL import Image; from shape import *; from mesh import grad
v=int(sys.argv[1]); RES=int(sys.argv[2]) if len(sys.argv)>2 else 2048; t0=time.time(); say=lambda *a: print(v,round(time.time()-t0,1),*a,flush=True)
WANT={0:(12500,),1:(900,),2:(520,),3:(520,),4:(220,),5:(3600 if v!=2 else 5200,),6:(3000,),7:(2600 if v!=1 else 1400,),8:(1300,)}
if v==1: WANT[5]=(500,)
TET=np.array([[1.,1,1],[1,-1,-1],[-1,1,-1],[-1,-1,1]])
@njit
def comps(n,Q):
    p=np.arange(n)
    def f(i):
        while p[i]!=i: p[i]=p[p[i]]; i=p[i]
        return i
    for q in Q:
        a=f(q[0])
        for j in (1,2,3): b=f(q[j]); p[b]=a
    return np.array([f(i) for i in range(n)])
big=pickle.load(open(f'big{v}.pkl','rb')); objs=[]
def cull(p,V,Q):
    if p in (0,5):
        for c in ((5,6,7) if p==0 else (6,)): 
            hid=many(c,v,V)[0]<-.0055; Q=Q[~hid[Q].all(1)]
    c=comps(len(V),Q); n=np.bincount(c[Q[:,0]],minlength=len(V)); Q=Q[n[c[Q[:,0]]]>(400 if p==0 else 3000 if p in(5,6) else 60)]; use=np.unique(Q); m=np.full(len(V),-1); m[use]=np.arange(len(use)); return V[use],m[Q]
def obj(name,V,T): me=bpy.data.meshes.new(name); me.from_pydata(V.tolist(),[],T.tolist()); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); return o
def applied(o):
    dg=bpy.context.evaluated_depsgraph_get(); m=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data=m; return o
warp=[]
for p,(V,Q) in big.items():
    V,Q=cull(p,V,Q); o=obj(f'p{p}',V,Q); k=o.modifiers.new('d','DECIMATE'); k.use_collapse_triangulate=True; k.ratio=min(1,WANT[p][0]/(2*len(Q)))
    if p==0:                     # keep more triangles in the face, hands and wounds
        d,g=many(0,v,V); az=np.abs(V[:,2]); fine=np.clip((V[:,1]-1.47)/.05,0,1); fine=np.maximum(fine,np.clip((az-.455)/.03,0,1)*(V[:,1]<1.08)); fine=np.maximum(fine,np.where((g>.4)&(V[:,1]<1.47),.6,0)); vg=o.vertex_groups.new(name='w')
        for lv in range(11):
            i=np.nonzero(np.round(fine*10)==lv)[0]
            if len(i): vg.add(i.tolist(),1-.80*lv/10,'REPLACE')
        k.vertex_group='w'; k.vertex_group_factor=1.
    applied(o)
    if len(o.data.polygons)>WANT[p][0]*1.02: k=o.modifiers.new('d','DECIMATE'); k.use_collapse_triangulate=True; k.ratio=WANT[p][0]/len(o.data.polygons); applied(o)
    o.data.materials.clear(); 
    for i in range(9): o.data.materials.append(bpy.data.materials.get(f'm{i}') or bpy.data.materials.new(f'm{i}'))
    o.data.polygons.foreach_set('material_index',np.full(len(o.data.polygons),p,np.int32)); objs.append(o); say('part',p,len(o.data.polygons))
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.join(); ob=bpy.context.view_layer.objects.active; me=ob.data; n=len(me.vertices); co=np.empty(n*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); pv=np.zeros(n,int)
for f in me.polygons:
    for i in f.vertices: pv[i]=f.material_index
C=co.copy(); H=np.array([HX,HY,HZ]); s=np.array([1,2.1,1.3,1.3,1.6,.95,.78,.72,.85])[pv]; isf=pv==0; hd=np.clip((co[:,1]-1.45)/.09,0,1)*isf; hn=np.clip((np.abs(co[:,2])-.44)/.05,0,1)*isf*(co[:,1]<1.1); s=s+hd*1.15+hn*.45
C=np.where(hd[:,None]>0,np.array([.09,1.45,0])+(co-[.09,1.45,0])*s[:,None],np.where(hn[:,None]>0,np.array([1,1,0])*co+[0,0,1]*co+(co-WR*np.stack([np.ones(n),np.ones(n),np.sign(co[:,2])],1))*(s-1)[:,None],co*s[:,None]))
me.vertices.foreach_set('co',C.ravel()); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.25,island_margin=.0010,area_weight=.4,scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT')
bpy.ops.object.mode_set(mode='OBJECT'); me.vertices.foreach_set('co',co.ravel()); me.update(); say('unwrapped')
def read(me):
    n=len(me.vertices); V=np.empty(n*3); me.vertices.foreach_get('co',V); V=V.reshape(-1,3); T=np.empty(len(me.polygons)*3,int); me.polygons.foreach_get('vertices',T); T=T.reshape(-1,3); u=np.empty(len(me.loops)*2); me.uv_layers.active.data.foreach_get('uv',u); m=np.empty(len(me.polygons),int); me.polygons.foreach_get('material_index',m); return V,T,u.reshape(-1,3,2),m
V,T,UV,M=read(me)
@njit
def raster(V,T,UV,M,R,P,I):
    for t in range(len(T)):
        a=UV[t]*R-.5; ar=(a[1,0]-a[0,0])*(a[2,1]-a[0,1])-(a[1,1]-a[0,1])*(a[2,0]-a[0,0])
        if abs(ar)<1e-9: continue
        for y in range(max(0,int(a[:,1].min())-1),min(R-1,int(a[:,1].max())+2)+1):
            for x in range(max(0,int(a[:,0].min())-1),min(R-1,int(a[:,0].max())+2)+1):
                u=((a[1,0]-x)*(a[2,1]-y)-(a[1,1]-y)*(a[2,0]-x))/ar; w=((a[2,0]-x)*(a[0,1]-y)-(a[2,1]-y)*(a[0,0]-x))/ar; q=1-u-w; m=min(u,w,q)
                if m<-1e-6 and I[y,x]>=0: continue
                if m<-.35 or m*abs(ar)**.5<-1.2: continue
                u=max(0.,u);w=max(0.,w);q=max(0.,q);s=u+w+q; P[y,x]=(V[T[t,0]]*u+V[T[t,1]]*w+V[T[t,2]]*q)/s; I[y,x]=M[t] if m>=-1e-6 else -2-M[t]
P=np.zeros((RES,RES,3)); I=np.full((RES,RES),-1,np.int64); raster(V,T,UV,M,RES,P,I); I=np.where(I<=-2,-2-I,I); say('texels',(I>=0).mean())
@njit(fastmath=True)
def mix(a,b,t): return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t)
@njit(fastmath=True)
def paint(p,v,x,y,z,nx,ny,nz,ao,g):
    az=abs(z); a=fbm(x,y,z,6,1); b=fbm(x,y,z,19,2); c=noise(x*130,y*130,z*130,3); e=noise(x*420,y*420,z*420,4); glow=0.; hx=(x-HX)/HS; hy=(y-HY)/HS; hz=z/HS
    # blood: out of the mouth, down the front, and round every wound
    front=step(.0,.05,x)*step(-.1,.4,nx); st=noise(z*46,y*3.2,1.,8)*.6+noise(z*120,y*7,2.,9)*.4; run=step(.05,.30,st+.55*math.exp(-(z/.045)**2)-.9*clamp((1.50-y)/.62)-.1)*front*step(1.585,1.545,y)*step(.10,.055,az); mouth=ell(hx,hy,hz,.070,-.082,0.,.055,.034,.048)/.02; run=max(run,step(.9,-.3,mouth+b*1.2)*.95)
    w=wound(x,y,z,v)+b*.02; run=max(run,step(.028,-.004,w)*.9); run=max(run,step(.035,.0,w+noise(z*40,y*3,3.,2)*.03)*step(.0,-.06,min(0.,y-1.2))*.0); arm_=step(.36,.46,az)*step(1.15,1.0,y); run=max(run,arm_*step(.05,.35,b+.3*a+.12)*.85); splat=step(.50,.58,noise(x*21,y*21,z*21,14)*.7+noise(x*60,y*60,z*60,15)*.3); run=max(run,splat*.8)
    blood=mix((.036,.0050,.0032),(.012,.0030,.0024),.5+.5*c)
    if p==4:
        q=math.atan2(math.sqrt((hy-.001)**2+(az/HS-.0325)**2),hx-.0495); r=.42; col=(.24,.22,.165); vein=step(.25,.0,abs(noise(hy*260,hz*260,1.,2)))*step(.5,1.1,q); col=mix(col,(.22,.035,.02),vein*.7); ir=step(r+.06,r-.04,q); col=mix(col,(.20,.25,.25),ir*.9); col=mix(col,(.10,.13,.13),step(.22,.12,q)*.7); return col[0],col[1],col[2],.10,ir
    if p in (2,3):
        gum=clamp((abs(hy+.071)-.004)/.008) ; col=mix((.20,.145,.065),(.085,.046,.018),.5+.5*c); col=mix(col,(.05,.012,.008),clamp(gum*.75+b*.6)); return col[0],col[1],col[2],.32,0.
    if p==8: col=mix((.022,.017,.014),(.050,.042,.036),.5+.5*c); fr=step(.2,.7,noise(x*60,y*60,z*60,6)+.5*ny); col=mix(col,(.13,.14,.155),fr*.30); return col[0],col[1],col[2],.55,0.
    if p<=1:
        col=mix((.088,.076,.052),(.044,.048,.037),clamp(.5+a*1.3)); col=mix(col,(.070,.030,.024),clamp(b*1.5-.15)*.6); col=mix(col,(.027,.014,.021),step(.0,.42,fbm(x,y,z,9,7)+.25*step(1.2,.9,y))*.75); col=mix(col,(.075,.062,.020),step(.25,.5,fbm(x,y,z,12,12))*.45)
        wx=noise(x*28,y*28,z*28,5)*.35; wy=noise(x*28,y*28,z*28,6)*.35; vn=abs(noise(x*24+wx,y*15+wy,z*24+wx,17)); v2=abs(noise(x*52+wx,y*34+wy,z*52-wx,18)); on=step(-.25,.25,noise(x*9,y*9,z*9,19)); vein=max(step(.055,.008,vn),step(.07,.01,v2)*.6)*on; col=mix(col,(.010,.016,.022),vein*.72)
        i=0 if z<0 else 1; R=FR[i]; qx=(x-WR[0])*R[0][0]+(y-WR[1])*R[0][1]+(z-(WR[2] if i else -WR[2]))*R[0][2]
        if az>.38 and y<1.1: col=mix(col,(.020,.013,.014),step(.06,.17,qx+b*.05)*.92)
        if y<.16: col=mix(col,(.020,.013,.014),step(.14,.04,y+b*.05)*.85)
        if y>1.47:
            col=mix(col,(.030,.010,.012),step(1.,-.2,ell(hx,hy,az/HS,.088,.001,.033,.030,.024,.030)/.012+b)*.9); col=mix(col,(.020,.013,.014),max(step(.026,.008,sph(hx,hy,hz,.100,-.024,0.,.010)+b*.008),step(.02,.0,sph(hx,hy,az/HS,-.006,.0,.082,.02)+b*.012))*.8)
        col=mix(col,(col[0]*.45,col[1]*.42,col[2]*.40),step(.08,.42,c)*step(.0,.4,a)*.5); k=1+.22*c+.14*e; col=(col[0]*k,col[1]*k,col[2]*k); rough=.50+.12*b+.10*c-.10*vein
        m1=step(.12,.42,g+b*.10); m2=step(.62,.86,g+b*.06); raw=mix((.018,.0024,.0024),(.072,.0085,.0062),clamp(.5+.8*noise(x*75,y*75,z*75,21)+.3*c)); raw=mix(raw,(.10,.050,.022),step(.45,.7,noise(x*50,y*50,z*50,23))*.6); bone=mix((.195,.145,.080),(.070,.034,.016),clamp(.35+b*1.1+.5*c*c)); col=mix(mix(col,raw,m1),bone,m2); rough=rough+(.20-rough)*m1; rough=rough+(.45-rough)*m2; run*=1-.65*m2
    elif p==5:
        if v==0:
            q=.5+.5*math.sin((x*.7+z)*2*math.pi/.050) if az<.2 else .5+.5*math.sin((az*.6-y*.8)*2*math.pi/.050); r=.5+.5*math.sin((y+.35*az)*2*math.pi/.050); s1=step(.45,.55,q); s2=step(.45,.55,r); col=mix((.046,.009,.007),(.010,.010,.012),(s1+s2)*.42); col=mix(col,(.085,.066,.044),(step(.955,.99,q)+step(.955,.99,r))*.28)
        elif v==1: col=(.060,.034,.018)
        else:
            col=(.040,.040,.024); band=max(step(.024,.021,abs(y-1.165+.02*x)) if az<.2 else 0.,step(.020,.017,abs(math.sqrt((x-WR[0])**2+(y-WR[1])**2+(az-WR[2])**2)-.13)) if az>.25 else 0.); band=max(band,step(.018,.015,abs(y-.72))*(1. if y<.8 else 0.)); col=mix(col,(.27,.28,.25),band*step(-.55,-.1,noise(x*30,y*30,z*30,3)+.2*c))
        col=mix(col,(.026,.019,.013),step(-.15,.45,a+.3*b)*.72); col=mix(col,(col[0]*1.5+.012,col[1]*1.5+.011,col[2]*1.5+.010),step(.1,.5,b)*.35); k=1+.20*c+.26*e; col=(col[0]*k,col[1]*k,col[2]*k); rough=.90
    elif p==6:
        col=((.036,.040,.050),(.040,.025,.014),(.040,.036,.032))[v]; col=mix(col,(.034,.024,.015),step(.35,.0,abs(y-.50)*2.2+b*.4)*.7); col=mix(col,(col[0]*1.7+.014,col[1]*1.7+.013,col[2]*1.7+.012),step(.05,.5,b)*.35); col=mix(col,(.030,.024,.018),step(.0,.5,a)*.5)
        if abs(y-.972+.05*x)<.019: col=mix((.030,.018,.011),(.060,.036,.020),.5+.5*c)
        k=1+.20*c+.26*e; col=(col[0]*k,col[1]*k,col[2]*k); rough=.92
    else: col=mix((.022,.016,.012),(.070,.045,.028),step(.05,.45,b+.3*c)); col=mix(col,(.13,.11,.09),step(.30,.6,noise(x*90,y*90,z*90,4)+.3*b)*.5); rough=.55
    if p!=7 or splat>.5:
        k=run*(.80+.20*c); col=mix(col,blood,clamp(k*.96)); rough=rough+((.30 if p<=1 else .62)-rough)*clamp(k)
    fz=step(.45,.95,ny*.75+.40*noise(x*34,y*34,z*34,22)+.25*c)*(.0 if p<=1 and g>.35 else 1.)+step(.55,.85,noise(x*70,y*70,z*70,24)*.6+.4*c)*.25+step(.16,.0,y)*.35*step(-.2,.4,b); col=mix(col,(.42,.47,.52),clamp(fz)*(.13 if p<=1 else .22)); rough=rough+(.8-rough)*clamp(fz)*.6
    o=.16+.84*step(.10,.88,ao); return col[0]*o,col[1]*o,col[2]*o,rough,0.
@njit(parallel=True,fastmath=True,cache=True)
def texels(Pt,It,v):
    n=len(Pt); C=np.zeros((n,3)); Nn=np.zeros((n,3)); O=np.zeros((n,3)); s=TET
    for q in prange(n):
        p=It[q]; x,y,z=Pt[q]; e=.0012
        for r in range(3):
            nx=ny=nz=0.
            for k in range(4): d,_=sdf(p,v,x+s[k,0]*e,y+s[k,1]*e,z+s[k,2]*e); nx+=s[k,0]*d; ny+=s[k,1]*d; nz+=s[k,2]*d
            l=1/(math.sqrt(nx*nx+ny*ny+nz*nz)+1e-12); nx*=l; ny*=l; nz*=l
            d,g=sdf(p,v,x,y,z)
            if r<2: d=min(max(d,-.006),.006); x-=nx*d; y-=ny*d; z-=nz*d; e=.0007
        ao=1.; 
        for h,wt in ((.007,.24),(.018,.26),(.042,.28),(.090,.22)):
            X,Y,Z=x+nx*h,y+ny*h,z+nz*h; d=sdf(p,v,X,Y,Z)[0]
            if p!=0: d=min(d,sdf(0,v,X,Y,Z)[0])
            if p!=5: d=min(d,sdf(5,v,X,Y,Z)[0])
            if p!=6: d=min(d,sdf(6,v,X,Y,Z)[0])
            ao-=wt*clamp(1-d/h)
        r_,g_,b_,ro,gl=paint(p,v,x,y,z,nx,ny,nz,ao,g); C[q,0]=r_;C[q,1]=g_;C[q,2]=b_; Nn[q,0]=nx;Nn[q,1]=ny;Nn[q,2]=nz; O[q,0]=ao;O[q,1]=ro;O[q,2]=gl
    return C,Nn,O
on=I>=0; C,Nn,O=texels(P[on],I[on],v); say('painted')
def fill(A):
    im=np.zeros((RES,RES,3)); im[on]=A; ok=on.copy()
    for r in range(10):
        s=np.zeros_like(im); c=np.zeros((RES,RES)); 
        for dy,dx in ((0,1),(0,-1),(1,0),(-1,0)): s+=np.roll(im*ok[...,None],(dy,dx),(0,1)); c+=np.roll(ok,(dy,dx),(0,1))
        new=~ok&(c>0); im[new]=s[new]/c[new][:,None]; ok|=new
    im[~ok]=A.mean(0); return im[::-1]
sr=lambda c: np.where(c<.0031308,c*12.92,1.055*np.clip(c,0,1)**(1/2.4)-.055); save=lambda im,f,q,k=1: (lambda i: i.resize((RES//k,RES//k),Image.BOX) if k>1 else i)(Image.fromarray((np.clip(im,0,1)*255+.5).astype('u1'))).save(f,quality=q,method=6)
save(sr(fill(C)),f'dead{v}_c.webp',84); save(fill(Nn)*.5+.5,f'dead{v}_n.webp',88); save(fill(O),f'dead{v}_r.webp',80,2); say('images')
def seg(V,a,b): a=np.array(a,float);b=np.array(b,float);d=b-a;t=np.clip((V-a)@d/(d@d),0,1); return np.linalg.norm(V-a-t[:,None]*d,axis=1)
st=lambda a,b,x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def bones(V,pv):               # 0 hips 1,2 thighs 3,4 shins 5,6 feet 7 chest 8 head 9 jaw 10,11 upper arms 12,13 forearms. Right side (z<0) first.
    W=np.zeros((len(V),14)); x,y,z=V.T; az=np.abs(z); one=np.ones(len(V)); L=(z>0).astype(int); chest=st(1.02,1.19,y); W[:,0]=1-chest; W[:,7]=chest; nk=st(1.455,1.545,y+(x-.09)*.45)*(az<.16); W[:,7]*=1-nk; W[:,8]=nk
    S=np.stack([x-SH[0],y-SH[1],az-SH[2]],1); ax=EL-SH; ax/=np.linalg.norm(ax); u=S@ax; m=np.stack([x,y,az],1); da=np.minimum(seg(m,SH,EL),seg(m,EL,WR+(WR-EL))); dt=np.maximum(np.abs(az)-.105,0)
    inarm=st(-.030,.055,u)*st(.125,.175,az+np.where(y<1.3,(da<.09)*.06-.04,0)); inarm=np.where((y<.62)|(da>.13),0,inarm); fx=WR-EL; fl=np.linalg.norm(fx); fx=fx/fl; k=st(-.035,.035,(m-EL)@((fx+ax)/np.linalg.norm(fx+ax)))
    W*=(1-inarm)[:,None]; 
    for s in (0,1): W[:,10+s]+=inarm*(1-k)*(L==s); W[:,12+s]+=inarm*k*(L==s)
    d=[np.minimum(seg(V,HIP[i]-[0,.05,0],KN[i]),seg(V,KN[i],AN[i])) for i in (0,1)]; rl=st(-.03,.03,d[0]-d[1]); down=st(.95,.80,y)*(1-inarm)
    base=W[:,:9].copy(); W[:,:9]*=(1-down)[:,None]
    for i,w in ((0,1-rl),(1,rl)):
        kn=st(KN[i][1]+.05,KN[i][1]-.05,y); an=st(.125,.080,y); W[:,1+i]+=down*w*(1-kn); W[:,3+i]+=down*w*kn*(1-an); W[:,5+i]+=down*w*kn*an
    for p,b in ((1,9),(3,9),(2,8),(4,8),(8,8)): W[pv==p]=np.eye(14)[b]
    f=(pv==0)&(y>1.56)&(az<.16); W[f]=np.eye(14)[8]; i=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,i,1); w/=w.sum(1,keepdims=True); w=np.round(w*255).astype(int); w[:,0]+=255-w.sum(1); return i.astype('u1'),w.astype('u1')
def pack(name,V,T,UV,M):
    key=np.concatenate([T.reshape(-1,1),np.round(UV.reshape(-1,2)*65535).astype(int),np.repeat(M,3)[:,None]],1); q,ix=np.unique(key,axis=0,return_inverse=True); ix=ix.ravel(); P=V[q[:,0]]; pv=q[:,3]; N=np.zeros_like(P)
    for p in range(9):
        k=pv==p
        if k.any(): N[k]=grad(p,v,P[k],.002)
    b,w=bones(P,pv); s=2.; e={'name':name,'v':v,'s':s,'nv':len(P),'ni':len(ix)}; blob=b''
    for k,a in (('p',np.round(np.c_[P,np.zeros(len(P))]/s*32767).astype('<i2')),('u',q[:,1:3].astype('<u2')),('n',np.round(np.c_[N,np.zeros(len(P))]*127).astype('i1')),('b',b),('w',w),('i',ix.astype('<u2'))): blob+=b'\0'*(-len(blob)%4); e[k]=len(blob); blob+=a.tobytes()
    say(name,len(P),'points',len(T),'triangles'); return e,blob
out=[pack('near',V,T,UV,M)]
k=ob.modifiers.new('d','DECIMATE'); k.ratio=5200/len(T); k.use_collapse_triangulate=True; applied(ob); out.append(pack('far',*read(ob.data))); pickle.dump(out,open(f'dead{v}.pkl','wb')); say('done')
