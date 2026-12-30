# The KR-4's optic. x forward, z up, y left; metres, the optic's own axis at the origin. Writes optic.blend
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix
bpy.ops.wm.read_factory_settings(use_empty=True); C=bpy.context; col=C.scene.collection
TAU=math.tau; objs=[]
def mat(n):
    return bpy.data.materials.get(n) or bpy.data.materials.new(n)
def put(me,name,m,bev=0,seg=2,smooth=True,angle=32):
    o=bpy.data.objects.new(name,me); col.objects.link(o); me.materials.clear(); me.materials.append(mat(m)); objs.append(o)
    C.view_layer.objects.active=o; [x.select_set(False) for x in bpy.data.objects]; o.select_set(True)
    o['bev']=bev; o['seg']=seg; return o
def finish(o):
    C.view_layer.objects.active=o; [x.select_set(False) for x in bpy.data.objects]; o.select_set(True)
    if o['bev']:
        b=o.modifiers.new('b','BEVEL'); b.width=o['bev']; b.segments=int(o['seg']); b.limit_method='ANGLE'; b.angle_limit=math.radians(34); b.harden_normals=False; b.use_clamp_overlap=True
        bpy.ops.object.modifier_apply(modifier='b')
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
def mesh(v,f,name='m'):
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.update(); bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-7); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me); bm.free(); return me
def lathe(prof,seg,name,m,at=(0,0,0),ax='x',mod=None,closed=True,bev=0,phase=0):
    v=[];f=[];n=len(prof)
    for i,(a,r) in enumerate(prof):
        for s in range(seg):
            t=TAU*(s+phase)/seg; k=mod(i,s,t) if mod else 1; p=(a,r*k*math.cos(t),r*k*math.sin(t))
            p={'x':p,'z':(p[1],p[2],p[0]),'y':(p[2],p[0],p[1])}[ax]; v.append(tuple(p[j]+at[j] for j in range(3)))
    for i in range(n if closed else n-1):
        j=(i+1)%n
        for s in range(seg):
            q=(s+1)%seg; f.append((i*seg+s,i*seg+q,j*seg+q,j*seg+s))
    return put(mesh(v,f,name),name,m,bev)
def disc_cap(prof): return prof
def box(c,s,name,m,bev=.0007,seg=2,rot=None,taper=None):
    v=[(x*s[0]/2,y*s[1]/2,z*s[2]/2) for x in(-1,1) for y in(-1,1) for z in(-1,1)]
    if taper: v=[taper(*p) for p in v]
    if rot: R=Matrix.Rotation(rot[0],3,rot[1]); v=[tuple(R@Vector(p)) for p in v]
    v=[tuple(p[i]+c[i] for i in range(3)) for p in v]
    return put(mesh(v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],name),name,m,bev,seg)
def cut(o,cutter):
    C.view_layer.objects.active=o; [x.select_set(False) for x in bpy.data.objects]; o.select_set(True)
    b=o.modifiers.new('c','BOOLEAN'); b.operation='DIFFERENCE'; b.object=cutter; b.solver='EXACT'; bpy.ops.object.modifier_apply(modifier='c'); objs.remove(cutter); bpy.data.objects.remove(cutter)
def loft(secs,name,m,bev=.0007,seg=2,caps=True):
    v=[p for s in secs for p in s]; n=len(secs[0]); f=[]
    for i in range(len(secs)-1):
        for k in range(n): f.append((i*n+k,i*n+(k+1)%n,(i+1)*n+(k+1)%n,(i+1)*n+k))
    if caps: f.append(tuple(range(n))); f.append(tuple(range((len(secs)-1)*n,len(secs)*n)))
    return put(mesh(v,f,name),name,m,bev,seg)
def octo(x,w,h,c,zo=0,cb=None):
    cb=cb or c
    return [(x,w,h-c+zo),(x,w-c,h+zo),(x,-w+c,h+zo),(x,-w,h-c+zo),(x,-w,-h+cb+zo),(x,-w+cb,-h+zo),(x,w-cb,-h+zo),(x,w,-h+cb+zo)]
R0=.0200                      # clear glass
# --- eyepiece: rubber lip, a knurled ring, a stepped black throat down to the glass
def flutes(n,d,lo,hi):
    return lambda i,s,t: 1-d*max(0,math.cos(t*n))**.6 if lo<=i<=hi else 1
lathe([(-.0065,R0+.0006),(-.0105,R0+.0012),(-.0132,R0+.0022),(-.0136,R0+.0031),(-.0130,R0+.0040),(-.0100,R0+.0043),(-.0094,R0+.0037),(-.0065,R0+.0037)],72,'lip','Rubber')
lathe([(-.0094,R0+.0034),(-.0094,R0+.0054),(-.0088,R0+.0060),(-.0080,R0+.0060),(-.0077,R0+.0057),(-.0020,R0+.0057),(-.0017,R0+.0060),(-.0012,R0+.0060),(-.0008,R0+.0055),(-.0008,R0+.0030)],288,'diopter','Steel',mod=lambda i,s,t: (1,1,1,.978,.972,.978)[s%6] if 4<=i<=5 else 1)
lathe([(-.0108,R0+.0013),(-.0070,R0+.0007),(-.0070,R0+.0002),(-.0050,R0+.0002),(-.0050,R0-.0004),(-.0034,R0-.0004),(-.0034,R0+.0030),(-.0100,R0+.0034)],72,'throat','Black')
lathe([(-.0010,R0+.0026),(-.0010,R0+.0032),(.0022,R0+.0032),(.0022,R0+.0026)],72,'neck','Black')
# --- body: one milled block, chamfered, stepped where the tubes meet it
W,H=.0300,.0262
body=loft([octo(.0016,W-.0030,H-.0024,.0100),octo(.0036,W-.0004,H,.0092),octo(.0300,W-.0004,H,.0092),octo(.0326,W-.0026,H-.0020,.0088),octo(.0520,W-.0026,H-.0020,.0088),octo(.0560,W-.0058,H-.0044,.0090)],'body','Enamel',.0008,2)
for zz in (-.0075,-.0015,.0045):          # vents on the left, lit from inside
    cut(body,box((.0415,.0290,zz),(.0150,.0080,.0030),'c','Black',0))
cut(body,box((.0178,.0318,-.0010),(.0190,.0060,.0200),'c','Black',0))        # recessed panel, left
cut(body,box((.0165,-.0318,-.0050),(.0200,.0060,.0120),'c','Black',0))       # and right
cut(body,box((.0178,0,H+.0006),(.0270,.0120,.0044),'c','Black',0))            # a slot along the top
lathe([(-.02,.0001),(-.02,R0+.0010),(.10,R0+.0010),(.10,.0001)],64,'bore','Black'); cut(body,objs[-1])
box((.0415,.0245,-.0015),(.0165,.0006,.0170),'core','Glow',0)
box((.0178,.0286,-.0010),(.0168,.0010,.0178),'plateL','Steel',.0004)
for dx in (-.0068,.0068):
    for dz in (-.0074,.0074): lathe([(0,.00005),(0,.0010),(.0008,.0012),(.0011,.0010),(.0011,.0006),(.0007,.0005),(.0007,.00005)],14,'screw','Bare',at=(.0178+dx,.0289,-.0010+dz),ax='y',closed=False)
box((.0165,-.0287,-.0050),(.0180,.0010,.0100),'plateR','Steel',.0004)
# rear face furniture: four screws and the small machined light bar the heat shows in
for sy in (-1,1):
    for sz in (-1,1): lathe([(.0019,.00005),(.0003,.0011),(.0003,.0016),(.0009,.0019),(.0024,.0019),(.0024,.00005)][1:],14,'fscrew','Bare',at=(0,sy*.0232,sz*.0174),closed=False)
# --- turrets
def turret(at,ax,r,h,name):
    lathe([(0,r*.92),(.0012,r*.92),(.0014,r*1.10),(.0024,r*1.10),(.0026,r*.86),(.0034,r*.86),(.0036,r),(.0036+h,r),(.0043+h,r*.93),(.0046+h,r*.84),(.0046+h,r*.40),(.0038+h,r*.36),(.0038+h,.00005)],96,name,'Steel',at=at,ax=ax,closed=False,mod=lambda i,s,t:1-.055*(s%4 in(0,1)) if i in(6,7) else 1)
turret((.0178,0,H-.0022),'z',.0085,.0052,'elev')
o=turret((0,0,0),'y',.0078,.0050,'wind'); w=objs[-1]
for v in w.data.vertices: v.co=(v.co.x+.0178,-(v.co.y)-W+.0024,v.co.z+.0070)
w.data.flip_normals()
# --- objective: a flared hood, cut back at the top
hood=lathe([(.0500,R0+.0022),(.0560,R0+.0034),(.0600,R0+.0046),(.0625,R0+.0068),(.0635,R0+.0074),(.0900,R0+.0074),(.0908,R0+.0066),(.0908,R0+.0044),(.0700,R0+.0040),(.0690,R0+.0010),(.0500,R0+.0004)],72,'hood','Enamel')
box((.1010,0,.0350),(.0400,.0800,.0300),'c','Black',0,rot=(math.radians(26),'Y')); cut(hood,objs[-1])
lathe([(.0650,R0+.0072),(.0650,R0+.0086),(.0668,R0+.0090),(.0690,R0+.0090),(.0706,R0+.0086),(.0706,R0+.0072)],96,'band','Brass',mod=flutes(48,.012,1,4))
lathe([(.0688,.00005),(.0690,.010),(.0696,R0+.0012)],48,'front','Lens',closed=False)
# --- a slim power cell down the left side, caged, fed by a pipe
cy,cz=.0362,-.0150
lathe([(.0000,.00005),(.0000,.0040),(.0006,.0052),(.0040,.0056),(.0060,.0056),(.0066,.0050),(.0066,.00005)],36,'capA','Steel',at=(0,cy,cz),closed=False)
lathe([(-.0004,.00005),(-.0006,.0022),(-.0002,.0030),(.0004,.0032)],28,'capG','Glow',at=(0,cy,cz),closed=False)
lathe([(.0066,.0036),(.0420,.0036)],24,'tube','Glow',at=(0,cy,cz),closed=False)
lathe([(.0420,.00005),(.0420,.0050),(.0426,.0056),(.0500,.0056),(.0520,.0040),(.0560,.0024),(.0560,.00005)],36,'capB','Steel',at=(0,cy,cz),closed=False)
for k in range(5):
    a=TAU*k/5+.3; box((.0243,cy+math.cos(a)*.0049,cz+math.sin(a)*.0049),(.0372,.0014,.0014),'cage','Bare',.0003,1)
for x in (.0150,.0245,.0340): lathe([(x,.0042),(x,.0058),(x+.0016,.0058),(x+.0016,.0042)],30,'hoop','Steel',at=(0,cy,cz))
box((.0110,.0318,-.0150),(.0060,.0100,.0050),'armA','Steel'); box((.0440,.0312,-.0150),(.0060,.0110,.0050),'armB','Steel')
# --- mount: a saddle on two legs, cross bolts, a lever
drop=.0322                     # axis to the top of the rail
def leg(x0,x1):
    n=lambda x,w: [(x,w,-H+.0040),(x,w*1.0,-H-.0010),(x,.0110,-drop+.0008),(x,.0110,-drop-.0052),(x,-.0110,-drop-.0052),(x,-.0110,-drop+.0008),(x,-w,-H-.0010),(x,-w,-H+.0040)]
    loft([n(x0+.0012,.0180),n(x0+.0014,.0190),n(x1-.0014,.0190),n(x1-.0012,.0180)],'leg','Enamel',.0007,2)
leg(.0040,.0200); leg(.0370,.0540)
box((.0290,0,-drop+.0010),(.0600,.0210,.0036),'shoe','Steel',.0007)
for x in (.0120,.0455):
    lathe([(0,.00005),(0,.0030),(.0004,.0034),(.0020,.0034),(.0024,.0029),(.0024,.0017),(.0014,.0016),(.0014,.00005)],24,'bolt','Bare',at=(x,.0108,-drop-.0022),ax='y',closed=False)
box((.0280,-.0128,-drop-.0020),(.0360,.0022,.0052),'lever','Steel',.0006,rot=None); box((.0120,-.0142,-drop-.0020),(.0070,.0040,.0040),'thumb','Steel',.0006)
# --- markings: painted letters and turret ticks, a hair above the metal
def text(t,size,at,ex,ey,name='ink'):          # ex, ey: the directions of writing and of up
    c=bpy.data.curves.new('t','FONT'); c.body=t; c.size=size; c.align_x='CENTER'; c.align_y='CENTER'; c.resolution_u=2; o=bpy.data.objects.new('t',c); col.objects.link(o); me=bpy.data.meshes.new_from_object(o.evaluated_get(C.evaluated_depsgraph_get())); bpy.data.objects.remove(o); ex,ey=Vector(ex),Vector(ey); at=Vector(at)
    for v in me.vertices: v.co=at+ex*v.co.x+ey*v.co.y
    put(me,name,'Ink')
text('KR-4',.0058,(.0178,.02919,-.0010+.0012),(-1,0,0),(0,0,1)); text('CELL 2.5',.0026,(.0178,.02919,-.0050),(-1,0,0),(0,0,1))
text('SKARN SURVEY',.0021,(.0165,-.02925,-.0033),(1,0,0),(0,0,1)); text('NO. 0419',.0021,(.0165,-.02925,-.0068),(1,0,0),(0,0,1))
text('2.5x',.0042,(.00352,-.0236,-.0216+.0125*0),(0,-.7,.7),(0,.7,.7)) if 0 else None
def tick(a,l,r,z): # on the elevation drum's skirt ring, read from behind
    c,s=math.cos(a),math.sin(a); w=.00022; p=lambda rr,q:(.0178+rr*c-q*s,rr*s+q*c,z); return [p(r-l,-w),p(r,-w),p(r,w),p(r-l,w)]
v=[];f=[]
for k in range(40):
    f.append(tuple(range(len(v),len(v)+4))); v+=tick(TAU*k/40,.0016 if k%5==0 else .0009,.0079,H-.0022+.00822+.00004)
put(mesh(v,f,'ticks'),'ticks','Ink')
v=[];f=[]                      # an arc of index marks on the rear face, round the ring
for k in range(-6,7):
    a=math.pi/2+k*.085; 
    for r0,r1 in [(.0262,.0262+(.0016 if k%3==0 else .0009))]:
        w=.00016; c,s=math.cos(a),math.sin(a); f.append(tuple(range(len(v),len(v)+4))); v+=[(-.00005+.0016-.0001,r*c-q*s,r*s+q*c) for r,q in((r0,-w),(r1,-w),(r1,w),(r0,w))]
for o in objs: finish(o)
n=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in objs); print('tris',n,'objs',len(objs))
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
