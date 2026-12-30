# Three dead miners, head to boot, as distance fields. x forward, y up, z sideways, metres. Every function returns distance and a mask: 0 skin or cloth, .5 raw, 1 bone.
import numpy as np, math
from numba import njit, prange
J=njit(inline='always',fastmath=True); F=njit(fastmath=True,cache=True)
@J
def smin(a,b,k):
    h=max(k-abs(a-b),0.)/k; return min(a,b)-h*h*k*.25
@J
def smax(a,b,k):
    h=max(k-abs(a-b),0.)/k; return max(a,b)+h*h*k*.25
@J
def clamp(x,a=0.,b=1.): return a if x<a else b if x>b else x
@J
def step(a,b,x):
    t=clamp((x-a)/(b-a)); return t*t*(3-2*t)
@J
def ell(x,y,z,cx,cy,cz,a,b,c):
    u=(x-cx)/a; v=(y-cy)/b; w=(z-cz)/c; l=math.sqrt(u*u+v*v+w*w); g=math.sqrt((u/a)**2+(v/b)**2+(w/c)**2)+1e-9; return l*(l-1)/g
@J
def sph(x,y,z,cx,cy,cz,r): return math.sqrt((x-cx)**2+(y-cy)**2+(z-cz)**2)-r
@J
def cap(x,y,z,ax,ay,az,bx,by,bz,r0,r1):
    dx=bx-ax; dy=by-ay; dz=bz-az; t=clamp(((x-ax)*dx+(y-ay)*dy+(z-az)*dz)/(dx*dx+dy*dy+dz*dz)); return math.sqrt((x-ax-dx*t)**2+(y-ay-dy*t)**2+(z-az-dz*t)**2)-(r0+(r1-r0)*t)
@J
def hsh(i,j,k,s):
    n=(i*73856093)^(j*19349663)^(k*83492791)^(s*2654435); n=(n^(n>>13))*1274126177; n&=0xffffffff; n=((n^(n>>16))*668265263)&0xffffffff; return ((n^(n>>15))&0xffffff)/16777215.
@F
def noise(x,y,z,s=0):       # -1..1
    i=math.floor(x); j=math.floor(y); k=math.floor(z); u=x-i; v=y-j; w=z-k; i=int(i); j=int(j); k=int(k); u=u*u*(3-2*u); v=v*v*(3-2*v); w=w*w*(3-2*w)
    a=hsh(i,j,k,s)*(1-u)+hsh(i+1,j,k,s)*u; b=hsh(i,j+1,k,s)*(1-u)+hsh(i+1,j+1,k,s)*u; c=hsh(i,j,k+1,s)*(1-u)+hsh(i+1,j,k+1,s)*u; d=hsh(i,j+1,k+1,s)*(1-u)+hsh(i+1,j+1,k+1,s)*u
    return ((a*(1-v)+b*v)*(1-w)+(c*(1-v)+d*v)*w)*2-1
@F
def fbm(x,y,z,f,s=0): return noise(x*f,y*f,z*f,s)*.55+noise(x*f*2.1,y*f*2.1,z*f*2.1,s+1)*.3+noise(x*f*4.3,y*f*4.3,z*f*4.3,s+2)*.15
@F
def ridge(x,y,z,s=0): return 1-abs(noise(x,y,z,s)*.7+noise(x*2.03,y*2.03,z*2.03,s+5)*.3)*2
HX,HY,HZ,HS=.150,1.620,0.,1.06
SH=np.array([.015,1.395,.165]); EL=np.array([.050,1.160,.320]); WR=np.array([.180,.980,.440])
HIP=np.array([[.046,.923,-.0797],[-.046,.923,.0797]]); KN=np.array([[.2335,.52,-.1011],[-.0649,.4941,.1967]]); AN=np.array([[.235,.095,-.1],[-.205,.095,.155]]); TO=np.array([[.9976,-.070],[.669,.743]])
# hand: its own space, x along the fingers, y the back of it, z toward the thumb
def _hand():
    r=np.random.default_rng(5); S=[];K=[];Nl=[]
    for i,(z,a,b,c,s) in enumerate([(.030,.052,.040,.030,.18),(.011,.060,.045,.033,.05),(-.010,.056,.042,.031,-.08),(-.029,.045,.033,.026,-.24)]):
        A=np.array([.108-abs(z)*.25,.002,z]); q=.10+r.uniform(-.12,.18); e=lambda th,L: np.array([np.cos(th)*L,np.sin(th)*L,s*L*.8]); B=A+e(q,a); C=B+e(q-.62,b); D=C+e(q-1.18,c); E=D+e(q-1.45,.026)
        S+=[(*[.045,.006,z*.55],*A,.0066,.0080),(*A,*B,.0074,.0062),(*B,*C,.0066,.0054),(*C,*D,.0057,.0046)]; K+=[(*A,.0106),(*B,.0092),(*C,.0077)]; Nl.append((*(D+(E-D)*.05),*E,.0046,.0010))
    A=np.array([.052,-.004,.034]);B=np.array([.088,-.012,.062]);C=np.array([.120,-.026,.068]);D=np.array([.140,-.044,.063]); S+=[(.03,0,.018,*A,.014,.011),(*A,*B,.0095,.0077),(*B,*C,.0074,.0057)]; K+=[(*B,.0095)]; Nl.append((*C,*D,.0048,.0010)); return np.array(S),np.array(K),np.array(Nl)
HA,HK,HN=_hand()
def _frame(s):
    f=(WR-EL)*np.array([1,1,s]); f/=np.linalg.norm(f); f=f*.8+np.array([.35,-.25,-.10*s]); f/=np.linalg.norm(f); up=np.array([.35,.45,.75*s]); up-=f*(up@f); up/=np.linalg.norm(up); return np.array([f,up,np.cross(f,up)*(-1 if s>0 else 1)*-1])
FR=np.array([_frame(-1),_frame(1)])      # right hand (z<0), left hand
for i,s in enumerate((-1,1)):            # thumbs point inward and forward
    if FR[i][2]@np.array([.5,0,-s])<0: FR[i][2]*=-1
def _teeth():
    o=[]
    for v in range(3):
        for up in (1,0):
            r=np.random.default_rng(3+v+9*up); l=[]
            for i in range(12):
                miss=r.random()<.17; t=(i-5.5)/5.5*1.28; x=.040+.049*np.cos(t*1.05)-.004; z=.0285*np.sin(t)*1.02; L=(.0135 if abs(i-5.5)<4 else .010)*r.uniform(.72,1.25)*(1.4 if i in(3,8) else 1)*(.25 if miss else 1); y=-.062 if up else -.080; s=-1 if up else 1; l.append((x-.002,y-s*.006,z,x+r.uniform(-.003,.003),y+s*L,z*1.02+r.uniform(-.0018,.0018),r.uniform(.0038,.0050),.0024))
            o.append(l)
    return np.array(o).reshape(3,2,12,8)
TE=_teeth()
@F
def headf(x,y,z,v):
    az=abs(z); wob=fbm(x,y,z,14)*.0035; d=ell(x,y,z,-.012,.048,0.,.093,.079,.069); d=smin(d,ell(x,y,z,.040,-.012,0.,.050,.066,.054),.040)
    d=smin(d,cap(x,y,az,.080,.020,.008,.064,.032,.053,.0140,.0105),.014); d=smin(d,cap(x,y,az,0.,-.028,.057,.016,-.066,.053,.0130,.0085),.018); d=smin(d,cap(x,y,az,.069,-.022,.036,.008,-.012,.068,.0125,.008),.018)
    d=smin(d,cap(x,y,z,.083,.020,0.,.101,-.014,0.,.0068,.0065),.015); d=smin(d,ell(x,y,z,.062,-.052,0.,.034,.020,.034),.018)
    d=smax(d,-ell(x,y,az,.046,-.052,.066,.040,.026,.022),.026); d=smax(d,-ell(x,y,az,.040,.030,.090,.040,.034,.024),.028); d=smax(d,-ell(x,y,az,.092,.003,.033,.042,.0165,.0215),.009)
    d=smin(d,cap(x,y,az,.074,.0165,.018,.066,.0135,.047,.0052,.0045),.006)        # lids, sunk
    d=smax(d,-ell(x,y,z,.106,-.026,0.,.018,.013,.0085),.006); d=smax(d,-ell(x,y,az,.104,-.031,.006,.017,.009,.006),.004); d=smax(d,-ell(x,y,z,.040,-.094,0.,.064,.028,.028),.007)
    dry=ridge(x*95,y*30,z*95,3); d+=wob-.0010*max(dry,0.)*step(-.02,.03,x)+math.sin(y*500+math.sin(z*90)*1.4)*math.exp(-((y-.060)/.022)**2)*step(.02,.05,x)*.0008
    for q in range(4):
        if q==0: c=cap(x,y,az,-.030,-.030,.010,-.075,-.200,.016,.025,.030)
        elif q==1: c=cap(x,y,az,-.018,-.050,.044,.000,-.185,.016,.0088,.0095)
        elif q==2: c=cap(x,y,az,-.005,-.060,.010,-.025,-.200,.008,.017,.019)
        else: c=cap(x,y,az,-.045,-.030,.040,-.095,-.190,.060,.0140,.018)
        d=smin(d,c,.014)
    if v!=1: d=smin(d,ell(x,y,az,-.006,0.,.079,.013,.024,.006),.007)
    n=fbm(x,y,z,22)
    if v==0: p=sph(x,y,z,.062,-.030,.052,.036)
    elif v==1: p=ell(x,y,z,.060,.020,.050,.070,.085,.046)
    else: p=sph(x,y,z,.060,.072,-.030,.042)
    p+=n*.018; k=clamp(-p/.007); d+=k*.0034-k*(1-k)*4*.0016; g=0.
    if p<0: g=.5+.5*clamp(-p/.012)
    elif p<.007: g=.45*(1-p/.007)
    w=fbm(x,y,z,33,4)*.010; pit=clamp((noise(x*37+w*30,y*37+w*30,z*37,1)*.7+noise(x*71,y*71,z*71,2)*.3-.34)/.16); d+=pit*.0032; g=max(g,pit*.5)
    lip=ell(x,y,z,.045,-.076,0.,.052,.013,.034)/.006; g=max(g,math.exp(-lip*lip)*.5); g=max(g,.40*clamp(1-ell(x,y,az,.096,.003,.033,.030,.0185,.0215)/.006)); return d,g
@F
def jawf(x,y,z,v):
    az=abs(z); d=cap(x,y,az,-.002,-.034,.057,.006,-.080,.052,.0085,.011); d=smin(d,cap(x,y,az,.006,-.080,.052,.074,-.104,.017,.0118,.0125),.014); d=smin(d,cap(x,y,z,.075,-.103,-.015,.075,-.103,.015,.0112,.0112),.014); d=smin(d,cap(x,y,az,.030,-.085,.040,.080,-.091,.014,.0075,.0075),.008); d=smin(d,ell(x,y,z,.030,-.106,0.,.045,.008,.036),.012)
    t=ell(x,y,z,.044,-.090,.004,.040,.0078,.0140); d=smin(d,t,.004); ed=.030+noise(x*60,y*60,z*60)*.009+noise(x*150,y*150,z*150,2)*.004; m=smax(ell(x,y,az,.012,-.056,.054,.036,.050,.0100),x-ed,.004); d=smin(d,m,.008); d+=fbm(x,y,z,18)*.0030-.0010*max(ridge(x*70,y*28,z*70,3),0.); n=fbm(x,y,z,24)
    g=clamp(.5-t/.006)*.5; pe=sph(x,y,z,.070,-.105,-.02 if v==2 else .02,.030)+n*.014; g=max(g,clamp(.45-pe/.010)*(1. if v==1 else .62)); g=max(g,clamp((x-.012)/.008)*clamp((y+.088)/.006)*.45); return d,g
@F
def handf(x,y,z):
    d=ell(x,y,z,.075,0.,0.,.048,.0130,.037); d=smin(d,cap(x,y,z,-.05,0.,0.,.045,0.,0.,.0215,.0185),.022); d=smin(d,cap(x,y,z,-.05,.010,.010,.03,.009,.010,.010,.008),.006); g=0.
    if x>.20 or x>-.02:
        for i in range(len(HA)):
            a=HA[i]; d=smin(d,cap(x,y,z,a[0],a[1],a[2],a[3],a[4],a[5],a[6],a[7]),.0045 if i%4 or i>11 else .010)
        for i in range(len(HK)):
            a=HK[i]; q=sph(x,y,z,a[0],a[1],a[2],a[3]); d=smin(d,q,.004); g=max(g,.60*clamp(.7-sph(x,y-.005,z,a[0],a[1],a[2],a[3]*.6)/.003))
        for i in range(len(HN)):
            a=HN[i]; q=cap(x,y,z,a[0],a[1],a[2],a[3],a[4],a[5],a[6],a[7]); d=smin(d,q,.0012); g=max(g,.33*clamp(1-q/.0016))
    w=sph(x,y,z,.045,.014,0.,.026)+fbm(x,y,z,26)*.022; k=clamp(-w/.005); d+=k*.0026+fbm(x,y,z,34)*.0016-.0008*max(ridge(x*40,y*120,z*120,2),0.); g=max(g,k*.5+clamp(-w/.010-.7,0.,.45)); return d,g
@F
def torso(x,y,z):        # smooth, what the clothes hang on
    az=abs(z); d=ell(x,y,z,-.005,.945,0.,.088,.098,.128); d=smin(d,ell(x,y,z,.0,1.085,0.,.064,.13,.092),.07); d=smin(d,ell(x,y,z,.012,1.275,0.,.100,.172,.136),.08); d=smin(d,ell(x,y,z,-.030,1.375,0.,.075,.090,.125),.06); d=smin(d,cap(x,y,az,-.015,1.425,.04,.010,1.405,.150,.040,.040),.05); return smin(d,cap(x,y,z,.020,1.42,0.,.100,1.50,0.,.052,.044),.05)
@F
def arm(x,y,az):
    d=cap(x,y,az,SH[0],SH[1],SH[2],EL[0],EL[1],EL[2],.0400,.0300); d=smin(d,cap(x,y,az,EL[0],EL[1],EL[2],WR[0],WR[1],WR[2],.0335,.0215),.022); return smin(d,sph(x,y,az,EL[0]-.006,EL[1]-.004,EL[2]+.002,.0325),.012)
@F
def leg(x,y,z,i):
    a=HIP[i]; b=KN[i]; c=AN[i]; d=cap(x,y,z,a[0],a[1]-.02,a[2],b[0],b[1],b[2],.078,.049); d=smin(d,cap(x,y,z,b[0],b[1],b[2],c[0],c[1],c[2],.047,.031),.03); d=smin(d,sph(x,y,z,b[0]+.010,b[1],b[2],.043),.015); return smin(d,ell(x,y,z,b[0]*.72+c[0]*.28-.028,b[1]*.72+c[1]*.28,b[2]*.72+c[2]*.28,.040,.10,.042),.03)
@F
def foot(x,y,z,i,r,L):
    c=AN[i]; u=TO[i][0]; w=TO[i][1]; d=cap(x,y,z,c[0]-.040*u,.056,c[2]-.040*w,c[0]+L*u,.040,c[2]+L*w,r+.004,r-.006); d=smin(d,cap(x,y,z,c[0]-.01*u,.06,c[2]-.01*w,c[0],.15,c[2],r,r-.010),.05); return smax(d,.012-y,.012)
@F
def wound(x,y,z,v):      # negative inside a torn-open place
    n=fbm(x,y,z,24,7)*.030+noise(x*90,y*90,z*90,3)*.004
    if v==0: return ell(x,y,z,.105,1.255,.050,.085,.092,.072)+n
    if v==1: return min(ell(x,y,z,.085,1.085,.0,.080,.070,.085)+n,ell(x,y,z,.050,1.42,.13,.040,.034,.050)+n*.7)
    return min(ell(x,y,z,.045,1.455,-.075,.055,.040,.050)+n,ell(x,y,z,.105,1.20,-.050,.060,.070,.055)+n)
@F
def flesh(x,y,z,v):
    az=abs(z); g=0.; t0=torso(x,y,z); d=t0
    if y>.80 and y<1.60 and d<.10:
        ph=(y+.34*x+.10*az)/.0335; rib=.5+.5*math.cos(6.28318*ph); on=step(1.12,1.17,y)*step(1.425,1.36,y)*step(.010,.045,az+max(-x,0.)*.3); d-=.0062*(rib-.55)*on
        d+=.0045*math.exp(-(z/.012)**2)*step(.03,.06,x)*step(1.13,1.2,y)*step(1.42,1.36,y)
        if x<-.03: d-=.0085*math.exp(-(z/.013)**2)*(.35+.65*(.5+.5*math.cos(6.28318*y/.034)))
        d=smin(d,cap(x,y,az,.082,1.420,.020,.030,1.432,.150,.0085,.0095),.012); d=smin(d,ell(x,y,az,-.080,1.335,.082,.016,.068,.042),.040); d=smin(d,cap(x,y,az,.062,.985,.092,-.030,1.028,.112,.012,.014),.022)
        d=smax(d,-ell(x,y,z,.115,1.095,0.,.060,.075,.085),.045); d=smax(d,-ell(x,y,az,.075,1.452,.075,.030,.016,.045),.018)
    a=arm(x,y,az); el=cap(x,y,az,SH[0],SH[1],SH[2],EL[0],EL[1],EL[2],0.,0.)
    if a<.06: a+=.0022*ridge(x*38,y*16,z*38,6)-.0016
    d=smin(d,a,.045); i=0 if z<0 else 1
    q=1e9
    for i2 in range(2):
        l=leg(x,y,z,i2); q=min(q,l)
    if v==1: f=foot(x,y,z,1,.034,.118); toes=.004*math.sin(((x-AN[1][0])*-TO[1][1]+(z-AN[1][2])*TO[1][0])*330)*step(.085,.115,(x-AN[1][0])*TO[1][0]+(z-AN[1][2])*TO[1][1]); q=smin(q,f+toes,.03)
    d=smin(d,q+.004,.05); i=0 if z<0 else 1; R=FR[i]; hx=x-WR[0]; hy=y-WR[1]; hz=z-WR[2]*(1 if i else -1)
    if abs(hx)<.30 and abs(hy)<.30 and abs(hz)<.26:
        h,hg=handf(hx*R[0][0]+hy*R[0][1]+hz*R[0][2],hx*R[1][0]+hy*R[1][1]+hz*R[1][2],hx*R[2][0]+hy*R[2][1]+hz*R[2][2]); g=max(g,hg*step(.012,.0,h)); d=smin(d,h,.012)
    if y>1.35 and az<.16: h,hg=headf((x-HX)/HS,(y-HY)/HS,(z-HZ)/HS,v); h*=HS; g=max(g,hg*step(.020,.004,h)*step(1.44,1.50,y)); d=smin(d,h,.028)
    sk=noise(x*210,y*210,z*210,8); d+=fbm(x,y,z,17,2)*.0030+sk*.00022-.0006*max(ridge(x*48,y*48,z*48,9),0.)
    w=wound(x,y,z,v)
    if w<.03:
        k=clamp(1-w/.012); d-=.0022*k*step(-.004,.004,w); base=t0; d=smax(d,-(w+.001),.007); g=max(g,.5*clamp(1-w/.006))
        if v!=1 or y>1.2:
            ph=(y+.34*x+.10*az)/.0335; fr=abs(ph-math.floor(ph+.5)); rb=max(abs(base+.0045)-.0050,fr*.0335-.0062); cut=noise(math.floor(ph+.5)*3.7,v*5.,1.5)*.05; rb=max(rb,w-.012); rb=max(rb,-(az-.02+cut*.4) if False else rb); st=max(abs(base+.004)-.0055,az-.012); rb=smin(rb,max(st,w-.012),.004)
            if y>1.12 and y<1.42 and az<.13: 
                if rb<d: g=1.
                d=smin(d,rb,.0018)
        if v==1 and y<1.2:       # the belly is gone: backbone, and what still hangs out
            sp=cap(x,y,z,-.040,.98,0.,-.040,1.20,0.,.017,.017)-.005*math.cos(y*185); 
            if sp<d: g=.95
            d=smin(d,sp,.004)
        gut=9.; s=.5+.5*fbm(x,y,z,30)
        if v==1:
            for q2 in range(5):
                zz=-.05+.025*q2; gut=min(gut,cap(x,y,z,.010,1.06-.012*(q2%2),zz,.052,1.035-.018*(q2%3),zz+.02,.0135,.0125)); 
            gut=min(gut,cap(x,y,z,.050,1.04,-.02,.098,.965,-.012,.0125,.0120)); gut=min(gut,cap(x,y,z,.098,.965,-.012,.108,.880,-.030,.0120,.0110)); gut=min(gut,cap(x,y,z,.055,1.04,.03,.096,.975,.026,.0115,.0105))
        elif v==0: gut=min(ell(x,y,z,.02,1.25,.05,.05,.075,.055),ell(x,y,z,.03,1.19,.02,.04,.04,.05))
        else: gut=ell(x,y,z,.02,1.20,-.04,.05,.06,.05)
        gut+=(s-.5)*.010
        if gut<d: g=.52
        d=smin(d,gut,.003)
    if v==1 and z<0:            # one forearm is down to the two bones
        t=((x-EL[0])*(WR[0]-EL[0])+(y-EL[1])*(WR[1]-EL[1])+(az-EL[2])*(WR[2]-EL[2]))/.0659; fw=(abs(t-.55)-.27)*.258+fbm(x,y,z,40)*.02
        if fw<.02 and a<.05:
            d=smax(d,-max(fw,a-.03),.006); g=max(g,.5*clamp(1-fw/.008)); b1=cap(x,y,az,EL[0]+.006,EL[1],EL[2]-.010,WR[0]+.004,WR[1]+.004,WR[2]-.010,.0088,.0078); b2=cap(x,y,az,EL[0]-.004,EL[1]-.004,EL[2]+.010,WR[0]-.004,WR[1]-.002,WR[2]+.010,.0078,.0066); b1=min(b1,b2)+.0012*noise(x*60,y*60,z*60)
            if b1<d: g=.97
            d=smin(d,b1,.002)
    if d<.02 and g<.4:           # sores and splits
        w2=noise(x*23+fbm(x,y,z,40)*.5,y*19,z*23,11); k=clamp((w2-.72)/.06); d+=k*.0028; g=max(g,k*.5)
    return d,g
@F
def folds(x,y,z,s):
    wx=noise(x*7,y*7,z*7,s+20)*.05; wy=noise(x*7,y*7,z*7,s+21)*.05; a=ridge((x+wx)*13,(y+wy)*30,(z+wx)*13,s); b=ridge((x+wy)*27,(y+wx)*9,(z+wy)*27,s+3); return .0065*max(a,-.2)+.0045*max(b,-.2)+.0012*noise(x*110,y*110,z*110,s)+.0005*noise(x*320,y*320,z*320,s)
@F
def legs(x,y,z): return min(leg(x,y,z,0),leg(x,y,z,1))
@F
def rag(x,y,z,s):           # jagged tear, metres
    a=math.atan2(z,x+.02); return .050*noise(a*5,s*3.1,y*2,s)+.030*abs(noise(a*15,s*2.,y*5,s+1))+.014*noise(a*40,y*25,1.,s+2)
@F
def shirt(x,y,z,v):
    az=abs(z); t0=torso(x,y,z); f=folds(x,y,z,v)
    if v==1:                 # bare chest, one brace still over the shoulder
        c=z-.055-.02*step(1.2,1.4,y); d=max(abs(t0-.004)-.0045,abs(c)-.0165); d=max(d,max(y-1.60,.97-y)); return d+.0005*math.sin(c*900),0.
    if v==0:
        a=arm(x,y,az); up=((x-SH[0])*(EL[0]-SH[0])+(y-SH[1])*(EL[1]-SH[1])+(az-SH[2])*(EL[2]-SH[2]))/.0805; lo=((x-EL[0])*(WR[0]-EL[0])+(y-EL[1])*(WR[1]-EL[1])+(az-EL[2])*(WR[2]-EL[2]))/.0637; j=rag(y,x,z,3)*.8
        end=(up-.62)*.284+j if z>0 else (lo-.66)*.252+j; d=smin(t0-.008,max(a-.011,end),.05)-f; hem=.905+rag(x,y,z,4)*1.5; d=smax(d,hem-y,.004); nk=y-1.462+.35*max(x,0.)+.3*noise(x*20,y*20,z*20)*.03; d=smax(d,nk,.006); w=wound(x,y,z,v)-.020+noise(x*45,y*45,z*45,5)*.012; hl=.5
        d=smax(d,-w,.004); h=(noise(x*13,y*13,z*13,31)-.56)*.09+noise(x*80,y*80,z*80,1)*.004; return smax(d,h,.004),0.
    # the long coat, hanging open
    a=arm(x,y,az); lo=((x-EL[0])*(WR[0]-EL[0])+(y-EL[1])*(WR[1]-EL[1])+(az-EL[2])*(WR[2]-EL[2]))/.0637; d=smin(t0-.020,max(a-.022,(lo-.80)*.252+rag(y,x,z,8)*.6),.06); r=1+.55*step(1.05,.60,y); sk=(math.sqrt(((x+.01)/.125)**2+(z/.165)**2)-r)*.125; sk=max(sk,max(y-1.10,.50-y)); d=smin(d,sk,.05)-f*1.5; 
    d=max(d,-max(max((math.sqrt(((x+.01)/.125)**2+(z/.165)**2)-r)*.125+.013,y-.93),-9.)); d=smax(d,.60+rag(x,y,z,9)*2.2-y,.004); d=smin(d,abs(cap(x,y,z,.000,1.40,0.,.065,1.50,0.,.080,.088))-.007+max(0.,y-1.525-.1*(.03-x))*1.4+.004*noise(x*40,y*40,z*40),.02); d=smax(d,-cap(x,y,z,.00,1.40,0.,.12,1.60,0.,.070,.085),.008)
    gap=min(.022+.10*max(1.36-y,0.)+.030*noise(y*14,2.,3.,3)-az,x-.03); d=smax(d,gap,.006); w=wound(x,y,z,v)-.016+noise(x*45,y*45,z*45,5)*.012; d=smax(d,-w,.004); h=(noise(x*11,y*11,z*11,37)-.60)*.09+noise(x*80,y*80,z*80,1)*.004; return smax(d,h,.004),0.
@F
def trousers(x,y,z,v):
    f=folds(x,y,z,v+40); t0=torso(x,y,z); l=legs(x,y,z); d=smin(t0-.010,l-.013,.04)-f*1.25; top=y-.995+.012*noise(x*9,2.,z*9); d=smax(d,top,.004)
    b=max(abs(t0-.014)-.006,abs(y-.972+.05*x)-.0175); lo=.17+rag(x-AN[0][0] if z<0 else x-AN[1][0],y,z-AN[0][2] if z<0 else z-AN[1][2],v+12)*1.6+(.20 if v==1 and z>.03 else 0.); d=smax(d,lo-y,.004); k=KN[v%2]; h=ell(x,y,z,k[0]+.045,k[1]+.02,k[2],.045,.060,.042)+noise(x*30,y*30,z*30,2)*.020+noise(x*110,y*110,z*110,2)*.004; d=smax(d,-h,.004); h=(noise(x*12,y*12,z*12,51+v)-.60)*.09+noise(x*80,y*80,z*80,1)*.004; return min(smax(d,h,.004),b),0.
@F
def boots(x,y,z,v):
    d=9.
    for i in range(2):
        if v==1 and i==1: continue
        f=foot(x,y,z,i,.0475,.138); l=max(leg(x,y,z,i)-.017-.004*step(.24,.27,y),y-.285-.012*noise(x*20,0.,z*20)); q=smin(f,l,.03)-.0035*max(ridge(x*24,y*40,z*24,3),0.)*step(.05,.09,y); so=max(foot(x,y,z,i,.0535,.140),max(y-.028,-y+.001)); u=(x-AN[i][0])*TO[i][0]+(z-AN[i][2])*TO[i][1]; so+=.0025*(1 if math.sin(u*230)>0 else 0)*step(.024,.012,y); d=min(d,min(q,so))
    return d+.0004*noise(x*300,y*300,z*300),0.
def _hair():
    o=[]
    for v in range(3):
        r=np.random.default_rng(20+v); l=[]
        for i in range({0:95,1:26,2:70}[v]):
            a=r.uniform(-np.pi,np.pi); e=r.uniform(.05,1.35); d=np.array([np.cos(e)*np.cos(a),np.sin(e),np.cos(e)*np.sin(a)])
            if d[0]>.50 and d[1]<.80: continue
            q=np.array([-.012,.048,0])+d*np.array([.092,.078,.068]); L=r.uniform(.05,.15); u=d*.35+np.array([-.2,-.2,0])+r.normal(0,.16,3); pts=[q.copy()]
            for j in range(4):
                u=u+np.array([0,-.40,0]); u/=np.linalg.norm(u); q=q+u*L/4; k=(q-np.array([-.012,.048,0]))/np.array([.097,.083,.073]); n=np.linalg.norm(k)
                if n<1 and q[1]>-.03: q=np.array([-.012,.048,0])+k/n*np.array([.097,.083,.073])
                pts.append(q.copy())
            w=r.uniform(.0022,.0050)
            for j in range(4): l.append((*pts[j],*pts[j+1],w*(1-j*.2),w*(1-(j+1)*.2)))
        o.append(np.array(l))
    m=max(map(len,o)); out=np.full((3,m,8),50.)
    for v in range(3): out[v,:len(o[v])]=o[v]
    return out
HR=_hair()
@F
def sdf(p,v,x,y,z):
    if p==0: return flesh(x,y,z,v)
    if p==5: return shirt(x,y,z,v)
    if p==6: return trousers(x,y,z,v)
    if p==7: return boots(x,y,z,v)
    a=(x-HX)/HS; b=(y-HY)/HS; c=(z-HZ)/HS
    if p==1: d,g=jawf(a,b,c,v); return d*HS,g
    if p==4: return sph(a,b,abs(c),.0495,.002,.0325,.0122)*HS,0.
    d=9.
    if p==8:
        for i in range(HR.shape[1]):
            t=HR[v,i]
            if t[0]>9: break
            d=smin(d,cap(a,b,c,t[0],t[1],t[2],t[3],t[4],t[5],t[6],t[7]),.0022)
        return (d+.0006*noise(a*400,b*40,c*400))*HS,0.
    for i in range(12): t=TE[v,p-2,i]; d=min(d,cap(a,b,c,t[0],t[1],t[2],t[3],t[4],t[5],t[6],t[7]))
    return d*HS,0.
@njit(parallel=True,fastmath=True,cache=True)
def many(p,v,P):
    n=len(P); D=np.empty(n); G=np.empty(n)
    for i in prange(n): D[i],G[i]=sdf(p,v,P[i,0],P[i,1],P[i,2])
    return D,G
@njit(parallel=True,fastmath=True,cache=True)
def block(p,v,lo,n,h,m,r):          # dense grid, only worked out near the surface
    a,b,c=n[0],n[1],n[2]; D=np.empty((a,b,c),np.float32)
    for I in prange((a+m-1)//m):
        for Jj in range((b+m-1)//m):
            for K in range((c+m-1)//m):
                e=sdf(p,v,lo[0]+(I*m+m/2-.5)*h,lo[1]+(Jj*m+m/2-.5)*h,lo[2]+(K*m+m/2-.5)*h)[0]; near=abs(e)<m*h*.87*r+.004
                for i in range(I*m,min(a,I*m+m)):
                    for j in range(Jj*m,min(b,Jj*m+m)):
                        for k in range(K*m,min(c,K*m+m)): D[i,j,k]=sdf(p,v,lo[0]+i*h,lo[1]+j*h,lo[2]+k*h)[0] if near else e
    return D
