"""Optional 3D bench, isolated from the physical model and SDL display mode."""
import math
import json
import os
import time
import sys
from pathlib import Path
from .instruments import Instruments, read_angles

ROOT=Path(__file__).resolve().parent.parent
NAMES=('Microscopio','Ionizante','LED','Pulverizador','Alto voltaje')
AREA=(26,166,824,428)
DOUBLE=.48
HOLD=.32
MOVE_HOLD=.20
SLOP=7
DOUBLE_SLOP=24
COVER_FPS=15
CUT_SECONDS=.45
CUT_POSE=(-90.,2.,5.25,(0.,0.,0.))

def read_preference(path):
    if path is not None:
        try:
            value=json.loads(Path(path).read_text(encoding='utf-8'))
            if isinstance(value,dict) and type(value.get('enabled')) is bool:return value['enabled']
        except (OSError,ValueError,UnicodeError):pass
    return True

def read_cover_preference(path):
    if path is not None:
        try:
            value=json.loads(Path(path).read_text(encoding='utf-8'))
            if isinstance(value,dict) and type(value.get('cover_animated')) is bool:
                return value['cover_animated']
        except (OSError,ValueError,UnicodeError):pass
    return True


def write_preference(path,enabled,cover_animated=None):
    if path is None:return
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    if cover_animated is None:cover_animated=read_cover_preference(path)
    tmp.write_text(json.dumps({'enabled':bool(enabled),'cover_animated':bool(cover_animated)})+'\n',encoding='utf-8')
    os.replace(tmp,path)


class Bench3D:
    def __init__(self,preference_path=None):
        self.preference_path=preference_path;self.preferred=read_preference(preference_path)
        self.cover_animated=read_cover_preference(preference_path)
        self.enabled=self.preferred; self.selected=0; self.drag=None; self.renderer=None
        self.image=None; self.signature=None; self.scene_key=None; self.last_error=None
        self.a=[0,120,240]; self.aux=[180,300]; self.az=-57.; self.el=26.; self.zoom=2.45
        self.instruments=Instruments(); self.animation=None; self.cut=False; self.center=(0,0,-12); self.assets=None; self.labels=[]; self.warnings=[]; self.film_compositor=None
        self.film_failed_start=None;self.last_film_error=None
        self.cover_image=None;self.cover_key=None;self.cover_at=-float('inf');self.cover_epoch=None;self.cover_elapsed=0.;self.cover_tick=None;self.cover_animating=False
        self.load_times={}
        self.cut_previous=None;self.cut_transition=None
        self.pending=None;self.hover=None;self.pointer=None;self.picker=None;self.pick_meshes=[]
        self.focus_target=None;self.focus_until=0.;self.lamp_previous=1.
        self.tutorial_orbits=0;self.tutorial_zooms=0
    def available(self,app):
        return (app.page=='lab' and not app.modal and not getattr(app,'reference_open',False)
                and (not app.live.active or getattr(app,'live_guided',False))
                and app.guided_demo is None and app.director.start is None
                and not app.lab.cinematic_locked)
    def active(self,app):return self.enabled and self.available(app)
    def film_available(self,app):
        # The ordinary spray director is the sole owner of the film lifecycle.
        # Only the academic A04 handoff may use the 3D film inside a live session.
        runner=getattr(app,'action_runner',None)
        academic=bool(getattr(app,'live_guided',False) and getattr(runner,'academic',False)
                      and getattr(getattr(getattr(runner,'current',None),'spec',None),'id',None)=='A04')
        return (self.enabled and app.page=='lab' and app.director.start is not None
                and not getattr(app,'reference_open',False) and (not app.live.active or academic)
                and app.guided_demo is None and not app.lab.cinematic_locked)
    def film_frame(self,app,length,hz,aspect=824/463):
        from .cinematic import frame, Pose
        home=Pose(self.az,self.el,self.zoom,self.center)
        return frame(app.lab.tick-app.director.start,length,hz,self.a+self.aux,home,self.cut,app.auto_eye,aspect)
    def draw_film(self,app,pg,destination,length,hz):
        if not self.film_available(app):return None
        if self.film_failed_start==app.director.start:return None
        try:
            w,h=destination.get_size() if destination is not None else (824,463)
            shot=self.film_frame(app,length,hz,w/max(1,h))
            if self.film_compositor is None:
                from .film_composite import HybridFilm
                self.film_compositor=HybridFilm()
            if not self.film_compositor.draw(self,app,pg,destination,hz,shot):
                raise RuntimeError('No se pudo componer el plano híbrido')
            return shot
        except Exception as e:
            # A film-only error must not turn off a working 3D bench.
            self.last_film_error=f'{type(e).__name__}: {e}'
            self.film_failed_start=app.director.start
            self.close()
            app.fail(e)
            app.note('Cinemática 3D: '+self.last_film_error+' · clásico solo en este pulso')
            return None
    def modules(self):
        deps=ROOT/'.bench3d_deps'
        if deps.is_dir() and str(deps) not in sys.path:sys.path.append(str(deps))
        from . import geometry as g
        from .render import Renderer, Camera
        return g,Renderer,Camera
    def load(self):
        start=time.perf_counter();g,Renderer,Camera=self.modules()
        if self.assets is None:
            self.assets=g.Assets();self.load_times['mallas_ms']=(time.perf_counter()-start)*1000
        if self.renderer is None:
            start=time.perf_counter();self.renderer=Renderer();self.load_times['opengl_ms']=(time.perf_counter()-start)*1000
        return g,Camera
    def warm_step(self,app):
        """One initialization phase on the SDL/main thread, after the first menu frame."""
        if not self.enabled or self.renderer is not None:return
        try:
            if self.assets is None:
                start=time.perf_counter();g,_,_=self.modules();self.assets=g.Assets()
                self.load_times['mallas_ms']=(time.perf_counter()-start)*1000
            else:self.load()
        except Exception as error:self.fallback(app,error)
    def close(self):
        renderer,self.renderer=self.renderer,None
        self.image=None;self.signature=None;self.scene_key=None;self.drag=None;self.film_compositor=None
        self.pending=None;self.hover=None;self.pointer=None;self.picker=None;self.pick_meshes=[];self.focus_target=None
        self.cut_transition=None
        self.cover_image=None;self.cover_key=None;self.cover_at=-float('inf');self.cover_epoch=None;self.cover_elapsed=0.;self.cover_tick=None;self.cover_animating=False
        if renderer is not None:
            try:renderer.release()
            except Exception:pass
    def set_preference(self,app,enabled):
        self.preferred=bool(enabled)
        try:write_preference(self.preference_path,self.preferred,self.cover_animated)
        except OSError as e:app.fail(e);app.note('No se pudo guardar la preferencia 3D.')
        self.enabled=self.preferred
        if not self.enabled:self.close();return
        self.last_error=None;self.film_failed_start=None;self.last_film_error=None
        # The next menu warm step or lab draw initializes on the main thread.
    def set_cover_preference(self,app,animated):
        self.cover_animated=bool(animated)
        try:write_preference(self.preference_path,self.preferred,self.cover_animated)
        except OSError as e:app.fail(e);app.note('No se pudo guardar la preferencia de portada.')
        # Independent of the lab camera and the existing GPU context.
        self.cover_image=None;self.cover_key=None;self.cover_at=-float('inf')
        self.cover_epoch=None;self.cover_elapsed=0.;self.cover_tick=None;self.cover_animating=False
    def toggle(self,app):
        if not self.available(app):return
        self.set_preference(app,not self.enabled)
        if self.enabled:
            try:self.load()
            except Exception as e:self.fallback(app,e)
    def fallback(self,app,error):
        # Failure is transient, not a user preference. No retry each frame.
        self.enabled=False;self.last_error=str(error);self.close()
        app.fail(error)
        app.note('3D no disponible. Usa INSTALAR_3D.bat; montaje clásico conservado.')
    def ensure_scene(self,g,p):
        key=(tuple(p.a),tuple(p.aux),p.d,p.cut)
        if self.scene_key!=key:
            start=time.perf_counter();meshes,self.labels=g.build(p,self.assets,live_instruments=True)
            self.renderer.scene(meshes);self.pick_meshes=meshes;self.scene_key=key;self.warnings=p.warnings()
            self.load_times['escena_ms']=(time.perf_counter()-start)*1000
        return key
    def draw_cover(self,app,pg,destination,animate=True,now=None):
        """Same GPU scene, independent camera and cached software cover. No Lab writes."""
        if not self.enabled or self.renderer is None:return False
        now=time.monotonic() if now is None else now
        try:
            g,Camera=self.load();from .animation import Animation
            p=g.Params(a=list(self.a),aux=list(self.aux),d=float(app.lab.gap)*1000)
            size=destination.get_size();key=(tuple(p.a),tuple(p.aux),p.d,size)
            fresh=self.cover_image is None or self.cover_key!=key
            if self.cover_tick is not None and animate and self.cover_animating:
                dt=now-self.cover_tick
                if 0. <= dt <= .25:self.cover_elapsed+=dt
            self.cover_tick=now;self.cover_animating=bool(animate)
            if fresh or (animate and now-self.cover_at>=1/COVER_FPS):
                if self.cover_epoch is None:self.cover_epoch=now
                self.ensure_scene(g,p)
                ramp=min(1.,self.cover_elapsed);ramp=ramp*ramp*(3.-2.*ramp)
                cam=Camera();cam.az=-57+12*math.sin(self.cover_elapsed*.22)*ramp;cam.el=26;cam.zoom=2.45;cam.center=(0,0,-20)
                start=time.perf_counter()
                self.renderer.draw(cam,p,size,(0,0,*size),4,True,instruments=Instruments(),animation=Animation())
                data=self.renderer.final.read(components=3,alignment=1)
                self.cover_image=pg.transform.flip(pg.image.frombytes(data,size,'RGB'),False,True)
                self.cover_key=key;self.cover_at=now
                if fresh:self.load_times['portada_ms']=(time.perf_counter()-start)*1000
            destination.blit(self.cover_image,(0,0));return True
        except Exception as e:self.fallback(app,e);return False
    def export_layout(self):return {'angles':list(self.a+self.aux)}
    def restore_layout(self,value=None):
        a=read_angles(value);self.a=list(a[:3]);self.aux=list(a[3:]);self.drag=None;self.cut=False;self.reset()
        self.signature=None;self.cut=False;self.cut_previous=None;self.film_failed_start=None;self.last_film_error=None
        self.pending=None;self.hover=None;self.pointer=None;self.focus_target=None;self.lamp_previous=1.
    def pose(self):return self.az,self.el,self.zoom,tuple(self.center)
    def set_pose(self,pose):self.az,self.el,self.zoom,self.center=pose
    def step_cut(self,now):
        if self.cut_transition is None:return
        start,source,dest=self.cut_transition
        t=max(0.,min(1.,(now-start)/CUT_SECONDS));u=t*t*(3.-2.*t)
        if t>=1.:
            self.set_pose(dest);self.cut_transition=None;return
        mix=lambda a,b:a+(b-a)*u
        az=source[0]+((dest[0]-source[0]+180)%360-180)*u
        self.set_pose((az,mix(source[1],dest[1]),mix(source[2],dest[2]),tuple(mix(a,b) for a,b in zip(source[3],dest[3]))))
    def toggle_cut(self,now=None):
        now=time.monotonic() if now is None else now
        self.step_cut(now);source=self.pose()
        if not self.cut:
            self.cut_previous=source;dest=CUT_POSE
        else:
            dest=self.cut_previous or (-57.,26.,2.45,(0.,0.,-12.));self.cut_previous=None
        self.cut=not self.cut;self.cut_transition=(now,source,dest)
        self.hover=None;self.pointer=None
    def reset(self):
        self.cut_transition=None
        self.set_pose(CUT_POSE if self.cut else (-57.,26.,2.45,(0,0,-12)))
    def rotate(self,delta):
        values=self.a if self.selected<3 else self.aux
        i=self.selected if self.selected<3 else self.selected-3
        values[i]=(values[i]+delta)%360
    def angle(self):return (self.a+self.aux)[self.selected]
    def preset(self,name):
        from .render import VIEWS
        self.cut_transition=None
        if self.cut and name=='Cámara':self.set_pose(CUT_POSE);return
        self.az,self.el,z,self.center=VIEWS[name];self.zoom=z*1.25
    def project(self,point):
        az,el=map(math.radians,(self.az,self.el));x,y,z=(v-c for v,c in zip(point,self.center))
        right=-math.sin(az)*x+math.cos(az)*y
        up=-math.sin(el)*math.cos(az)*x-math.sin(el)*math.sin(az)*y+math.cos(el)*z
        ax,ay,w,h=AREA;s=self.zoom*min(w,h)/650
        return ax+w/2+right*s,ay+h/2-up*s
    def pick(self,pos):
        if not self.pick_meshes or self.animation is None:return None
        from .interaction import Picker
        if self.picker is None:self.picker=Picker()
        self.picker.prepare(self.pick_meshes,self.animation,self.scene_key,self.az,self.el,self.zoom,self.center,AREA)
        return self.picker.hit(pos)
    def tutorial_bulb_bounds(self):
        """Projected mesh bounds, clipped to the stage; omit if occluded."""
        if not self.pick_meshes or self.animation is None:return None
        import numpy as np
        from .interaction import Picker
        if self.picker is None:self.picker=Picker()
        self.picker.prepare(self.pick_meshes,self.animation,self.scene_key,self.az,self.el,self.zoom,self.center,AREA)
        p=self.picker;key=p.key
        cached=getattr(self,"_tutorial_bulb_cache",None)
        if cached and cached[0]==key:return cached[1]
        idx=np.flatnonzero(np.asarray(p.groups, dtype=object)=="bulb")
        result=None
        if len(idx):
            lo=p.lo[idx].min(axis=0);hi=p.hi[idx].max(axis=0)
            x,y,w,h=AREA
            a,b=max(x,lo[0]),max(y,lo[1]);c,d=min(x+w,hi[0]),min(y+h,hi[1])
            if c>a and d>b and any(p.hit((u,v))=="bulb" for u in np.linspace(a,c,5)[1:-1] for v in np.linspace(b,d,5)[1:-1]):
                result=(round(a),round(b),max(1,round(c-a)),max(1,round(d-b)))
        self._tutorial_bulb_cache=(key,result)
        return result

    def inside(self,pos):
        x,y,w,h=AREA;return x<=pos[0]<x+w and y<=pos[1]<y+h
    def clear_gesture(self,app):
        # Never release a physical pulse on focus loss/navigation.
        if self.drag and self.drag['mode']=='bulb' and app.lab.held:app.cancel_press()
        if self.drag and self.drag.get('sticky'):self.rotate(self.drag['initial']-self.angle())
        self.drag=None;self.pending=None;self.hover=None;self.pointer=None
    def use(self,app,target,now):
        if target=='microscope':app.activate_control('eye')
        elif target=='oil':app.activate_control('oil')
        elif target=='camera':app.activate_control('bench3d_cut')
        elif target=='led':
            l=app.lab
            if l.light>0:self.lamp_previous=l.light;value=0.
            else:value=self.lamp_previous
            l.change('light',value);app.art.optics.set_lamp(l.light,l.tick)
        elif target in ('voltage','ionizer','sprayer'):
            self.focus_target=target;self.focus_until=now+2.
    def update_gesture(self,app,now=None):
        now=time.monotonic() if now is None else now
        if not self.active(app):
            self.clear_gesture(app);return
        self.step_cut(now)
        if self.drag and self.drag['mode']=='armed' and now-self.drag['at']>=MOVE_HOLD:
            self.drag['mode']='move'
        if self.drag and self.drag['mode']=='wait' and self.drag['target']=='bulb' and now-self.drag['at']>=HOLD:
            if not app.lab.held:
                app.activate_control('press')
                self.drag['mode']='bulb' if app.lab.held else 'ignore'
        if self.pending and now-self.pending[1]>=DOUBLE:
            target,_,_=self.pending;self.pending=None
            if not self.drag and not app.lab.held:self.use(app,target,now)
    def drag_angle(self,pos,last,drag,shift=False):
        from .interaction import cursor_angle
        current=cursor_angle(pos,self.az,self.el,self.zoom,self.center,AREA,drag['z'])
        prior=drag['angle']
        if current is not None and prior is not None:delta=(current-prior+180)%360-180
        else:delta=(pos[0]-last[0])*.75
        drag['angle']=current
        drag['raw']=(drag['raw']+delta)%360
        value=round(drag['raw']/5)*5 if shift else drag['raw']
        self.rotate(value-self.angle())
    def event(self,app,e,pg,now=None):
        from .interaction import MODULE
        now=time.monotonic() if now is None else now
        if e.type==pg.WINDOWFOCUSLOST:
            self.clear_gesture(app);return False
        if not self.active(app):
            self.clear_gesture(app);return False
        pos=app.mouse
        if self.drag and self.drag.get('sticky') and e.type==getattr(pg,'KEYDOWN',-1):
            k=getattr(e,'key',None)
            if k==getattr(pg,'K_ESCAPE',-2):self.clear_gesture(app);return True
            if k not in (getattr(pg,'K_LSHIFT',-3),getattr(pg,'K_RSHIFT',-4)):
                self.clear_gesture(app);return False
        mods=getattr(getattr(pg,'key',None),'get_mods',lambda:0)()
        shift=bool(mods&getattr(pg,'KMOD_SHIFT',0))
        if e.type==pg.MOUSEBUTTONDOWN and e.button in (1,3):
            if self.drag:
                if self.drag.get('sticky') and self.drag['button'] is None:
                    if not self.inside(pos):self.rotate(self.drag['initial']-self.angle())
                    self.drag.update(mode='confirm',button=e.button,sticky=False);self.hover=None;self.pointer=None
                return True
            if not self.inside(pos) or app.lab.held or getattr(app,'drag',None):
                self.pending=None;return False
            target=self.pick(pos);module=MODULE.get(target)
            double=False
            if e.button==1 and self.pending is not None and now-self.pending[1]<=DOUBLE:
                previous=MODULE.get(self.pending[0]);distance=math.dist(pos,self.pending[2])
                double=previous is not None and ((module==previous and (target==self.pending[0] or distance<=DOUBLE_SLOP)) or (target is None and distance<=DOUBLE_SLOP))
                if double:target=self.pending[0];module=previous
            self.pending=None
            if module is not None:self.selected=module
            mode='armed' if double else 'move' if module is not None and (e.button==3 or shift) else 'wait' if e.button==1 else 'ignore'
            self.drag=dict(button=e.button,start=pos,last=pos,target=target,mode=mode,at=now)
            self.hover=target
            if mode in ('move','armed'):
                self.cut_transition=None
                from .interaction import cursor_angle
                z=(22,24,22,16,-18)[module]
                self.drag.update(z=z,angle=cursor_angle(pos,self.az,self.el,self.zoom,self.center,AREA,z),raw=self.angle(),initial=self.angle(),sticky=double)
            return True
        if self.drag and e.type==pg.MOUSEMOTION:
            d=self.drag;last=d['last'];dx=pos[0]-last[0];dy=pos[1]-last[1]
            if d['mode']=='wait' and math.dist(pos,d['start'])>=SLOP:
                d['mode']='orbit';dx=pos[0]-d['start'][0];dy=pos[1]-d['start'][1]
            if d['mode']=='armed' and (now-d['at']>=MOVE_HOLD or math.dist(pos,d['start'])>=SLOP):d['mode']='move'
            if d['mode']=='orbit':
                self.cut_transition=None
                self.az=(self.az-dx*.45)%360;self.el=max(2,min(89.9,self.el+dy*.40));self.hover=None
            elif d['mode']=='move' and self.inside(pos):
                if d.pop('outside',False):
                    from .interaction import cursor_angle
                    d['angle']=cursor_angle(pos,self.az,self.el,self.zoom,self.center,AREA,d['z'])
                else:self.drag_angle(pos,last,d,shift)
            elif d['mode']=='move':
                # Re-anchor after leaving the viewport; never jump across the UI.
                d['angle']=None;d['outside']=True;d['last']=pos;return True
            d['last']=pos;return True
        if self.drag and e.type==pg.MOUSEBUTTONUP and e.button==self.drag['button']:
            d=self.drag
            if d.get('sticky') and d['mode'] in ('armed','move'):
                from .interaction import cursor_angle
                d.update(mode='move',button=None,last=pos,angle=cursor_angle(pos,self.az,self.el,self.zoom,self.center,AREA,d['z']))
                return True
            self.drag=None
            if d['mode']=='orbit' and math.dist(pos,d['start'])>=SLOP:self.tutorial_orbits+=1
            if d['mode']=='bulb':app.release()
            elif d['mode']=='wait' and d['target'] is not None and math.dist(pos,d['start'])<SLOP:
                self.pending=(d['target'],now,pos)
            self.hover=None;self.pointer=None
            return True
        if e.type==pg.MOUSEMOTION:
            if not self.inside(pos):self.hover=None;self.pointer=None;return False
            if self.pointer!=pos:self.pointer=pos;self.hover=self.pick(pos)
            return False
        if e.type==pg.MOUSEWHEEL and self.inside(pos) and not getattr(app,'drag',None):
            if self.drag:return True
            self.pending=None;self.hover=None;self.pointer=None;self.cut_transition=None
            old=self.zoom;self.zoom=max(.7,min(8,self.zoom*math.exp(e.y*.12)))
            if self.zoom!=old:self.tutorial_zooms+=1
            return True
        return False
    def draw(self,app,pg,destination,hz=120,film=None):
        """Draw only to supplied software surface, in its real raster resolution."""
        try:
            g,Camera=self.load()
            # The existing Lab remains the only source of physical state.
            gap=float(app.lab.gap)*1000
            self.instruments=Instruments.read(app.lab)
            from .animation import Animation
            effects=getattr(getattr(app,'art',None),'effects',None)
            self.animation=Animation.read(app.lab,hz,effects.on if effects is not None else lambda k:True)
            if film is not None and film.index==0:
                from dataclasses import replace
                from .animation import BINS, clamp
                from .cinematic import ease
                phase=.58*ease(film.local/.80)
                dose=clamp(getattr(app.lab,'discharge_volume',0.))
                if effects is not None and not effects.on('mist'):dose=0.
                self.animation=replace(self.animation,spray=min(BINS-1,int(phase*BINS)) if dose else -1,dose=round(dose,2))
            cut=film.cut if film else self.cut
            if cut and film is None:
                from dataclasses import replace
                self.animation=replace(self.animation,inspection=True)
            pose=film.pose if film else None
            az,el,zoom,center=(pose.az,pose.el,pose.zoom,pose.center) if pose else (self.az,self.el,self.zoom,self.center)
            p=g.Params(a=list(self.a),aux=list(self.aux),d=gap,lamp=False,cut=cut)
            key=self.ensure_scene(g,p)
            size=destination.get_size();highlight=None if film else self.hover
            moving=bool(not film and self.drag and self.drag['mode']=='move')
            sig=(key,az,el,zoom,center,size,self.instruments,self.animation,highlight,moving)
            if self.signature!=sig or self.image is None:
                cam=Camera();cam.az=az;cam.el=el;cam.zoom=zoom;cam.center=center
                self.renderer.draw(cam,p,size,(0,0,*size),4,True,instruments=self.instruments,animation=self.animation,highlight=highlight,moving=moving)
                data=self.renderer.final.read(components=3,alignment=1)
                # OpenGL readback is bottom-up. Copy so no temporary bytes are retained.
                self.image=pg.transform.flip(pg.image.frombytes(data,size,'RGB'),False,True)
                self.signature=sig
            destination.blit(self.image,(0,0));return True
        except Exception as e:
            if film is not None:raise
            self.fallback(app,e);return False
