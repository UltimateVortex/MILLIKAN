"""Offscreen OpenGL renderer; never changes SDL display mode."""
import math
import numpy as np
import moderngl as gl
from . import geometry as g
from .animation import Animation, bulb_transform, meshes as effect_meshes
from .shading import FINISH, DEFAULT_FINISH
from .interaction import target, MODULE
from .instruments import sprayer_opacity

VS='''#version 330
in vec3 aPos; in vec3 aNormal;
uniform vec3 right,up,forward,center,origin;
uniform vec2 scale; uniform vec2 rotation;
uniform vec3 stretch,pivot;
out vec3 vN; out vec3 vP;
vec3 rotate(vec3 p){return vec3(rotation.x*p.x-rotation.y*p.y,rotation.y*p.x+rotation.x*p.y,p.z);}
void main(){vec3 pos=(aPos-pivot)*stretch+pivot;vec3 p=rotate(pos)+origin-center;gl_Position=vec4(dot(p,right)*scale.x,dot(p,up)*scale.y,dot(p,forward)/800.,1.);vN=rotate(aNormal/stretch);vP=rotate(pos)+origin;}
'''
FS='''#version 330
uniform vec3 color,forward;
uniform float alpha,unlit,contact,edge_strength;
uniform vec3 edge_color;
uniform vec3 finish;
uniform vec4 aux0,aux1; // xy centre, cos(angle), sin(angle)
uniform vec2 foot0,foot1,foot2;
uniform int surface;
in vec3 vN; in vec3 vP;out vec4 frag;
float ellipse(vec2 p,vec2 radii){return 1.-smoothstep(.65,1.3,length(p/radii));}
float footprint(vec2 p,vec4 a,vec2 radii){vec2 d=p-a.xy;return ellipse(vec2(dot(d,a.zw),dot(d,vec2(-a.w,a.z))),radii);}
void main(){
    vec3 n=normalize(vN);vec3 v=normalize(-forward);
    vec3 l=normalize(vec3(-.45,-.7,1.1));vec3 fill=normalize(vec3(.8,.4,.65));
    float k=max(dot(n,l),0.);float f=max(dot(n,fill),0.);
    float diffuse=.49+.37*k+.14*f+.07*max(n.z,0.);
    float highlight=finish.x*(pow(max(dot(n,normalize(l+v)),0.),finish.y)*step(.001,k)+.40*pow(max(dot(n,normalize(fill+v)),0.),max(8.,finish.y*.48))*step(.001,f));
    vec3 c=color*diffuse+highlight*mix(vec3(.96,.98,1.),mix(vec3(.7),color,.65),finish.z);
    if(surface==1){ // Floor only: analytic soft contact shadows and edge fade.
        float r=length(vP.xy);
        float shadow=max(1.-smoothstep(103.,133.,r),max(footprint(vP.xy,aux0,vec2(40.,32.)),footprint(vP.xy,aux1,vec2(48.,34.))));
        c=mix(vec3(.085,.125,.16),color*.94,1.-smoothstep(205.,300.,r));
        c*=1.-contact*.40*shadow;
    }else if(surface==2 && n.z>.7){ // On the optical deck only.
        float sh=max(1.-smoothstep(38.,52.,length(vP.xy)),max(ellipse(vP.xy-foot0,vec2(23.)),max(ellipse(vP.xy-foot1,vec2(23.)),ellipse(vP.xy-foot2,vec2(23.)))));
        c*=1.-contact*.22*sh;
    }
    vec3 shaded=mix(c,color,unlit);
    float edge=pow(1.-abs(dot(n,v)),3.);
    shaded=mix(shaded,edge_color,edge_strength*edge);
    frag=vec4(clamp(shaded,0.,1.),alpha);
}
'''
VIEWS={'Principal' :(-57,26,1.95,(0,0,-12)),'Superior':(-90,89.9,1.68,(0,0,-25)),'Frontal':(-90,2,1.85,(0,0,-12)),'Lateral':(0,2,1.85,(0,0,-12)),'Cámara':(-57,19,4.2,(0,0,0))}
class Camera:
    def __init__(self):self.set('Principal')
    def set(self,v):self.name=v;self.az,self.el,self.zoom,self.center=VIEWS[v]
    def basis(self):
        az,el=map(math.radians,(self.az,self.el));t=np.array([math.cos(el)*math.cos(az),math.cos(el)*math.sin(az),math.sin(el)])
        r=g.unit(np.cross([0,0,1],t));u=g.unit(np.cross(t,r));return r,u,-t
class Renderer:
    def __init__(self):
        self.ctx=gl.create_standalone_context(require=330);self.ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        self.prog=self.ctx.program(vertex_shader=VS,fragment_shader=FS)
        self.cache={};self.dynamic=[];self.objects=[];self.pick_groups={}
        self.fx_objects=[];self.fx_buffers=[];self.fx_key=None
        self.target=None;self.resolve=None;self.scene_tex=None;self.attachments=[];self.target_key=None;self.samples=0
    def free_targets(self):
        if self.target is not None:self.target.release()
        if self.resolve is not None:self.resolve.release()
        for obj in self.attachments:obj.release()
        self.target=self.resolve=self.scene_tex=None;self.attachments=[];self.target_key=None
    def prepare_targets(self,size,requested):
        key=(size,requested)
        if self.target_key==key:return
        self.free_targets();ctx=self.ctx
        # The resolved texture is always single-sample; UI is drawn at native pixels.
        for samples in [n for n in (8,4,2,0) if n<=requested]:
            created=[]
            try:
                tex=ctx.texture(size,4);created.append(tex);tex.filter=(gl.NEAREST,gl.NEAREST)
                depth=ctx.depth_renderbuffer(size,samples=samples);created.append(depth)
                if samples:
                    color=ctx.renderbuffer(size,components=4,samples=samples);created.append(color)
                    target=ctx.framebuffer(color_attachments=[color],depth_attachment=depth);created.append(target)
                    resolve=ctx.framebuffer(color_attachments=[tex]);created.append(resolve)
                else:
                    target=ctx.framebuffer(color_attachments=[tex],depth_attachment=depth);created.append(target);resolve=None
                self.target,self.resolve,self.scene_tex=target,resolve,tex
                self.attachments=[obj for obj in created if obj is not target and obj is not resolve]
                self.samples=samples;self.target_key=key;return
            except (gl.Error,ValueError):
                for obj in reversed(created):obj.release()
        raise RuntimeError('No fue posible crear el framebuffer nativo.')
    def upload(self,m):
        buf=self.ctx.buffer(m.data.tobytes());vao=self.ctx.vertex_array(self.prog,[(buf,'3f 3f','aPos','aNormal')]);return buf,vao
    def scene(self,meshes):
        for b,v in self.dynamic:v.release();b.release()
        self.dynamic=[];self.objects=[];self.pick_groups={}
        for m in meshes:
            self.pick_groups[id(m)]=target(m)
            if m.asset:
                if m.asset not in self.cache:self.cache[m.asset]=self.upload(m)
                b,v=self.cache[m.asset]
            else:b,v=self.upload(m);self.dynamic.append((b,v))
            self.objects.append((m,v,m.center if m.alpha<1 else None))
    def update_effects(self,p,state):
        key=(tuple(p.a),tuple(p.aux),p.d,state.spray,state.dose,state.light,state.field,state.gain,state.flow,state.inspection)
        if self.fx_key==key:return
        self.fx_key=None
        for b,v in self.fx_buffers:v.release();b.release()
        self.fx_buffers=[];self.fx_objects=[]
        for m in effect_meshes(p,state):
            b,v=self.upload(m);self.fx_buffers.append((b,v));self.fx_objects.append((m,v,m.center))
        self.fx_key=key
    def draw(self,cam,p,size,stage,requested=4,contact=True,instruments=None,animation=None,highlight=None,moving=False):
        animation=animation or Animation();self.update_effects(p,animation)
        w,h=size;x,y,sw,sh=stage;ctx=self.ctx;self.prepare_targets(size,requested);self.target.use();self.target.depth_mask=True;ctx.viewport=(0,0,w,h);ctx.clear(.085,.125,.16,1);ctx.viewport=(x,h-y-sh,sw,sh)
        ctx.enable_only(gl.DEPTH_TEST|gl.BLEND);r,u,f=cam.basis();s=cam.zoom*min(sw,sh)/650
        for n,v in [('right',r),('up',u),('forward',f),('center',cam.center),('scale',(2*s/sw,2*s/sh))]:self.prog[n].value=tuple(v)
        pal=g.META['graymap' if p.gray else 'palette']
        self.prog['contact'].value=float(contact)
        for i,(a,rad,turn) in enumerate(zip(p.aux,(157,151),(0,90))):
            q=g.world(a,rad);theta=math.radians(a+turn);self.prog[f'aux{i}'].value=(*q[:2],math.cos(theta),math.sin(theta))
        for i,a in enumerate(p.a):self.prog[f'foot{i}'].value=tuple(g.world(a,78)[:2])
        def draw_one(obj):
            m,v,_=obj; group=self.pick_groups.get(id(m)); active=highlight is not None and (group==highlight or (moving and group in MODULE and MODULE.get(group)==MODULE.get(highlight)));self.prog['edge_strength'].value=.85 if active else 0.;self.prog['edge_color'].value=(.94,.67,.29) if moving else (.35,.85,.75); a=math.radians(m.angle);self.prog['rotation'].value=(math.cos(a),math.sin(a));self.prog['origin'].value=m.origin;color,unlit=pal[m.key],m.unlit;
            if instruments is not None:color,unlit=instruments.appearance(m.asset,pal,color,unlit)
            stretch,pivot=bulb_transform(animation,m.asset);self.prog['stretch'].value=stretch;self.prog['pivot'].value=pivot
            self.prog['color'].value=tuple(color);self.prog['alpha'].value=.38 if m.key=='aerosol' and m.asset is None and animation.spray>=0 else sprayer_opacity(m.asset,m.alpha);self.prog['unlit'].value=unlit;self.prog['finish'].value=FINISH.get(m.key,DEFAULT_FINISH);self.prog['surface'].value=1 if m.key=='floor' else 2 if m.asset in ('base_3','base_4') else 0;v.render(gl.TRIANGLES)
        for obj in self.objects:
            if obj[0].alpha>=1:draw_one(obj)
        self.target.depth_mask=False
        for obj in sorted([o for o in self.objects if o[0].alpha<1]+self.fx_objects,key=lambda o:float(np.dot(o[2],f)),reverse=True):draw_one(obj)
        self.target.depth_mask=True
        if self.resolve is not None:ctx.copy_framebuffer(self.resolve,self.target)
    @property
    def final(self):return self.resolve if self.resolve is not None else self.target
    def release(self):
        for buf,vao in list(self.cache.values())+self.dynamic+self.fx_buffers:vao.release();buf.release()
        self.free_targets();self.prog.release();self.ctx.release()
