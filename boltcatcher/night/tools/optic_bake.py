import bpy,sys,math,json,base64,numpy as np
from PIL import Image
RES=2048; bpy.ops.wm.open_mainfile(filepath='optic.blend'); sc=bpy.context.scene; C=bpy.context
obs=[o for o in sc.objects if o.type=='MESH']
P={'Rubber':((.012,.012,.013),0,.78,.15),'Steel':((.075,.085,.105),1,.36,1.),'Black':((.007,.007,.008),0,.72,.25),'Brass':((.42,.25,.085),1,.36,.5),'Enamel':((.034,.043,.058),.35,.44,1.),'Bare':((.36,.36,.38),1,.33,.4),'Lens':((.03,.02,.06),1,.08,0),'Glow':((1,1,1),0,.5,0),'Ink':((.62,.60,.55),0,.6,.0)}
for o in bpy.data.objects: o.select_set(o in obs)
C.view_layer.objects.active=obs[0]
names=[m.name for m in bpy.data.materials]
bpy.ops.object.join(); o=C.object; me=o.data
bm_uv=me.uv_layers.new(name='uv'); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.uv.smart_project(angle_limit=math.radians(60),island_margin=.0015,area_weight=.2,scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
img={k:bpy.data.images.new(k,RES,RES,float_buffer=True) for k in('col','rm','ao','glow')}
for im in img.values(): im.colorspace_settings.name='Non-Color'
def build(m,mode):
    m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); N=nt.nodes.new; L=nt.links.new; col,me_,ro,we=P[m.name]; out=N('ShaderNodeOutputMaterial'); t=N('ShaderNodeTexImage'); t.image=img[{'col':'col','rm':'rm','ao':'ao','glow':'glow'}[mode]]; nt.nodes.active=t; t.select=True
    def val(x): n=N('ShaderNodeValue'); n.outputs[0].default_value=x; return n.outputs[0]
    def ma(op,a,b=None,c=None,clamp=False):
        n=N('ShaderNodeMath'); n.operation=op; n.use_clamp=clamp
        for i,x in enumerate((a,b,c)):
            if x is None: continue
            if isinstance(x,(int,float)): n.inputs[i].default_value=x
            else: L(x,n.inputs[i])
        return n.outputs[0]
    def step(x,a,b): n=N('ShaderNodeMapRange'); n.interpolation_type='SMOOTHSTEP'; L(x,n.inputs[0]); n.inputs[1].default_value=a; n.inputs[2].default_value=b; return n.outputs[0]
    geo=N('ShaderNodeNewGeometry'); tc=N('ShaderNodeTexCoord')
    def noise(sc_,det=4,stretch=None):
        n=N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sc_; n.inputs['Detail'].default_value=det; v=tc.outputs['Object']
        if stretch: mp=N('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; mp.inputs['Rotation'].default_value=(.3,.5,.4); L(v,mp.inputs[0]); v=mp.outputs[0]
        L(v,n.inputs[0]); return n.outputs[0]
    if mode=='glow':
        if m.name=='Glow': e=N('ShaderNodeEmission'); e.inputs[1].default_value=6; L(e.outputs[0],out.inputs[0])
        else: d=N('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(.8,.8,.8,1); L(d.outputs[0],out.inputs[0])
        return
    if mode=='ao':
        d=N('ShaderNodeBsdfDiffuse'); L(d.outputs[0],out.inputs[0]); return
    bv=N('ShaderNodeBevel'); bv.samples=8; bv.inputs[0].default_value=.0009; dot=N('ShaderNodeVectorMath'); dot.operation='DOT_PRODUCT'; L(bv.outputs[0],dot.inputs[0]); L(geo.outputs['True Normal'],dot.inputs[1])
    edge=step(ma('SUBTRACT',1,dot.outputs['Value']),.004,.075)
    ao=N('ShaderNodeAmbientOcclusion'); ao.samples=16; ao.inputs['Distance'].default_value=.0045; cav=step(ao.outputs['AO'],.75,.25)
    conv=step(ao.outputs['AO'],.55,.95)
    big=noise(95,5); fine=noise(900,3); scr=noise(300,2,(1,14,1)); scr2=noise(240,2,(13,1,2))
    wear=ma('MULTIPLY',ma('MULTIPLY',edge,conv),step(ma('ADD',ma('MULTIPLY',big,.7),ma('MULTIPLY',fine,.3)),.40,.60)); wear=ma('MULTIPLY',wear,we)
    chips=ma('MULTIPLY',step(ma('ADD',ma('MULTIPLY',noise(260,6),.8),ma('MULTIPLY',big,.2)),.660,.685),we*.8)
    scratch=ma('MULTIPLY',ma('MAXIMUM',step(scr,.70,.74),step(scr2,.71,.75)),.35*we)
    w=ma('MAXIMUM',ma('MAXIMUM',wear,chips),scratch)
    dust=ma('MULTIPLY',cav,step(big,.35,.65)); up=N('ShaderNodeSeparateXYZ'); L(geo.outputs['Normal'],up.inputs[0])
    frost=ma('MULTIPLY',ma('MULTIPLY',step(up.outputs[2],.15,.9),step(ma('ADD',ma('MULTIPLY',noise(140,6),.75),ma('MULTIPLY',cav,.30)),.47,.62)),.75 if m.name not in('Glow','Ink') else 0)
    if mode=='col':
        def mix(a,b,f):
            n=N('ShaderNodeMix'); n.data_type='RGBA'; L(f,n.inputs[0]) if not isinstance(f,float) else None
            for i,x in((6,a),(7,b)):
                if isinstance(x,tuple): n.inputs[i].default_value=(*x,1)
                else: L(x,n.inputs[i])
            return n.outputs[2]
        c=mix(tuple(x*.78 for x in col),tuple(min(1,x*1.22) for x in col),big)
        c=mix(c,(.40,.40,.41) if m.name!='Brass' else (.75,.55,.28),w); c=mix(c,(.050,.032,.018),ma('MULTIPLY',dust,.75)); c=mix(c,(.62,.70,.80),frost)
        e=N('ShaderNodeEmission'); L(c,e.inputs[0]); L(e.outputs[0],out.inputs[0])
    else:
        r=ma('ADD',ma('ADD',ro,ma('MULTIPLY',ma('SUBTRACT',big,.5),.30)),ma('MULTIPLY',ma('SUBTRACT',fine,.5),.18)); r=ma('SUBTRACT',r,ma('MULTIPLY',w,.10)); r=ma('ADD',r,ma('MULTIPLY',dust,.35)); r=ma('MAXIMUM',r,ma('MULTIPLY',frost,.85),clamp=True)
        mt=ma('MULTIPLY',ma('MAXIMUM',me_,w),ma('SUBTRACT',1,ma('MAXIMUM',ma('MULTIPLY',dust,.7),frost)),clamp=True); cb=N('ShaderNodeCombineXYZ'); L(r,cb.inputs[0]); L(mt,cb.inputs[1]); L(frost,cb.inputs[2]); e=N('ShaderNodeEmission'); L(cb.outputs[0],e.inputs[0]); L(e.outputs[0],out.inputs[0])
sc.render.engine='CYCLES'; sc.render.threads_mode='FIXED'; sc.render.threads=3; sc.render.bake.margin=6; w=bpy.data.worlds.new('w'); sc.world=w; w.color=(0,0,0)
res={}
for mode,typ,n in(('col','EMIT',3),('rm','EMIT',3),('ao','AO',24),('glow','DIFFUSE',32)):
    for m in bpy.data.materials: build(m,mode) if m.name in P else None
    sc.cycles.samples=n
    if mode=='ao': w.light_settings.distance=.03
    kw={'pass_filter':{'DIRECT','INDIRECT'}} if typ=='DIFFUSE' else {}
    bpy.ops.object.bake(type=typ,**kw); a=np.array(img[mode].pixels[:],dtype=np.float32).reshape(RES,RES,4)[::-1,:,:3]; res[mode]=a; print(mode,a.mean(),a.max(),flush=True)
def srgb(x): x=np.clip(x,0,1); return np.where(x<.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def save(a,f,q,size=RES): Image.fromarray((np.clip(a,0,1)*255+.5).astype('uint8')).resize((size,size),Image.LANCZOS).save(f,quality=q,method=6)
from PIL import ImageFilter
save(srgb(res['col']),'optic_c.webp',88); save(np.stack([res['ao'][...,0],res['rm'][...,0],res['rm'][...,1]],-1),'optic_r.webp',84,1024)
g=np.clip(res['glow'][...,0]*.6,0,None); g=np.sqrt(np.clip(g,0,1)); im=Image.fromarray((g*255).astype('uint8')).filter(ImageFilter.MedianFilter(5)).resize((512,512),Image.LANCZOS); im.save('optic_g.webp',quality=80)
# --- mesh out, in the gun's axes (x forward, y up, z right)
me.calc_loop_triangles(); uv=me.uv_layers.active.data; V={};pos=[];nor=[];tex=[];kind=[];idx=[]
mats=[m.name for m in me.materials]; cn=me.corner_normals
for t in me.loop_triangles:
    mk=mats[t.material_index]; k=1 if mk=='Glow' else 2 if mk=='Lens' else 0
    for li in t.loops:
        v=me.vertices[me.loops[li].vertex_index].co; n=cn[li].vector; u=uv[li].uv; key=(round(v.x,6),round(v.y,6),round(v.z,6),round(n.x,2),round(n.y,2),round(n.z,2),round(u.x,4),round(u.y,4),k)
        if key not in V: V[key]=len(pos)//3; pos+=[v.x,v.z,-v.y]; nor+=[n.x,n.z,-n.y]; tex+=[u.x,1-u.y]; kind.append(k)
        idx.append(V[key])
p=np.array(pos,dtype='f4').reshape(-1,3); lo=p.min(0); hi=p.max(0); q=np.round((p-lo)/(hi-lo)*65535).astype('<u2'); nn=np.round(np.array(nor).reshape(-1,3)*127).astype('i1'); tt=np.round(np.clip(np.array(tex).reshape(-1,2),0,1)*65535).astype('<u2')
b=lambda a:base64.b64encode(a.tobytes()).decode()
json.dump({'n':len(p),'lo':lo.tolist(),'size':(hi-lo).tolist(),'p':b(q),'nor':b(nn),'uv':b(tt),'k':b(np.array(kind,dtype='u1')),'i':b(np.array(idx,dtype='<u2'))},open('optic.json','w')); print('verts',len(p),'tris',len(idx)//3)
