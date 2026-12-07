import math
import time
import json
from functools import lru_cache
from pathlib import Path
import pygame as pg
from native_render import raster_cache, Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import GAP, RIM, PX, HZ
from ultima import UltimaFX, ULTIMA_TICKS, numbers_state
from magical import MagicalFX, MAGICAL_TICKS, numbers_state as magical_numbers_state
from magical_procedural import ProceduralMagicalFX
from oblivion import OblivionFX
from oblivion_cine import CinePackage, CineFX, PACKAGE, availability
import zipfile
import zlib
from oblivion_scene import optics as oblivion_optics
from oblivion_light import illumination, tint_envelope, spread_radius, illuminated_copy, radial_wash, background_alpha, halo_layer, drop_tint_envelope, illuminated_drops
from effects import Effects, uv_glass
from optical_details import corona_visual_fade
from optical_details import RETICLE_COLORS, reticle_geometry
from cinematic_roles import preferences as cinematic_preferences
from optics import Optics, bokeh_sprite, mist_texture
from ocular_profiles import (field_color, reticle_add, spot_alpha, spot_rgb, adjustable_field,
    adjustable_spot, optical_blur, scaled_rgb, LENS_COLORS)
from bench_voltage import paint_supply
from bench_visuals import chamber_box, spray_phase, lamp_pixel, mist_pixel
PULSE_EFFECT_TICKS={'ultima':ULTIMA_TICKS,'magical':MAGICAL_TICKS}

BASE=Path(__file__).resolve().parent/'assets'
from ui_palette import MUTED, DIM
BG=(13,23,27); PANEL=(23,37,41); LINE=(57,76,77); TEXT=(238,234,217)
AMBER=(236,182,110); SEA=(117,208,190); SKY=(136,192,215); RED=(235,151,116)
W,H=1280,720
@lru_cache(None)
def font(size,face):
    files={'sans':'DejaVuSans.ttf','bold':'DejaVuSans-Bold.ttf','serif':'DejaVuSerif.ttf','mono':'DejaVuSansMono.ttf'}
    return pg.font.Font(str(BASE/files[face]),size)
@lru_cache(1700)
def glyph(s,size,color,face):
    return font(size,face).render(s,True,color)
def txt(sf,s,x,y,size=16,color=TEXT,face='sans',align='left'):
    if hasattr(sf,"native_text"):
        return sf.native_text(glyph,s,x,y,size,color,face,align)
    surf=glyph(str(s),size,color,face);r=surf.get_rect()
    if align=='right':r.topright=(x,y)
    elif align=='center':r.midtop=(x,y)
    else:r.topleft=(x,y)
    sf.blit(surf,r)
def rule(sf,a,b,color=LINE):
    if hasattr(sf,"native_rule"):return sf.native_rule(a,b,color)
    draw.line(sf,color,a,b)
def rect(sf,r,c,rad=0,width=0):
    if hasattr(sf,"native_rect"):return sf.native_rect(r,c,rad,width)
    draw.rect(sf,c,r,width,border_radius=rad)
def graph(sf,points,box,col=SEA):
    x,y,w,h=box
    for k in range(4):rule(sf,(x,y+k*h/3),(x+w,y+k*h/3),(44,62,65))
    if len(points)<2:return
    xs,ys=zip(*points);dx=max(xs)-min(xs) or 1;dy=max(ys)-min(ys) or 1e-9
    xmin,ymin=min(xs),min(ys)
    path=[(x+(a-xmin)/dx*w,y+h-(b-ymin)/dy*h) for a,b in points]
    draw.aalines(sf,col,False,path)
SOURCE_PULSE_TICKS = round(.85 * HZ)


@raster_cache(maxsize=49)
def ion_marker(age, lifetime):
    """A brief local brightening at the measured centre of the drop."""
    intensity = (1 - age/lifetime) ** 2
    sprite = raster_surface(pg, (7,7),pg.SRCALPHA)
    draw.circle(sprite,(213,242,255,round(165*intensity)),(3,3),3)
    draw.circle(sprite,(248,253,255,round(250*intensity)),(3,3),2)
    return sprite



@raster_cache(maxsize=12)
def bench_pulse_glass(kind, height):
    """Falso color de la cámara, con un único canal de opacidad espacial."""
    width = 174
    surf = raster_surface(pg, (width, height), pg.SRCALPHA)
    color = (188, 75, 250) if kind == 'magical' else (151, 57, 224) if kind == 'oblivion' else (76, 224, 187)
    # El centro queda iluminado y la corona se difumina hacia el borde.
    # Las elipses siguen la separación visible de las placas.
    for i in range(100, 0, -1):
        u = i/100
        w, h = max(1,round(width*u)), max(1,round(height*u))
        alpha = round(100*min(1., (1-u)/.24))
        draw.ellipse(surf, (*color, alpha), ((width-w)//2,(height-h)//2,w,h))
    return surf


@raster_cache(maxsize=48)
def bench_window(width,height,phase=None):
    """Capa pequeña precalculada por fase, ampliada una vez a la resolución nativa."""
    small=pg.Surface((116,56),pg.SRCALPHA)
    for y in range(56):
        v=(y+.5)/56
        for x in range(116):
            u=(x+.5)/116
            small.set_at((x,y),lamp_pixel(u,v) if phase is None else mist_pixel(u,v,phase))
    return raster_resize(pg,small,(width,height))


def bench_pulse_alpha(age, total):
    """Opacidad global temporal, independiente del reloj experimental."""
    if total <= 0 or not 0 <= age < total:
        return 0
    def ease(x):
        x = max(0.,min(1.,x))
        return x*x*(3-2*x)
    return round(255*ease(age/(.075*total))*ease((total-age)/(.16*total)))


def number_sprite(text,color,target):
    logical=glyph(text,22,color,'bold')
    if isinstance(target,NativeSurface):
        img=glyph(text,max(1,round(22*target.k)),color,'bold').copy()
        return NativeSurface(img,pg,logical.get_size(),target.k)
    return logical.copy()



def _smoothstep(a,b,x):
    if x<=a:return 0.
    if x>=b:return 1.
    u=(x-a)/(b-a)
    return u*u*(3-2*u)


def oblivion_overlay_levels(t):
    """Return (drop_alpha, reticle_alpha) in [0,255] for the optional integrated view.

    The integrated ocular now remains present deeper into the first scene, so the
    droplets and the reticle do not recover their ordinary appearance before the cut.
    """
    if t<0 or t>7.5:return 0,0
    if t<3.85:
        fade=1.0
    elif t<4.28:
        fade=1.0-_smoothstep(3.85,4.28,t)
    else:
        fade=0.0
    drops=round(184*fade)
    reticle=round(132*fade)
    if t>=6.15:
        reticle=max(reticle, round(108*_smoothstep(6.15,7.0,min(t,7.0))))
    return drops, reticle

class Art:
    def __init__(self):
        self.raster_scale=raster_scale()
        self.effects=Effects()
        self.optics=Optics()
        self.g=json.loads((BASE/'geometry.json').read_text())
        self.bench=pg.image.load(str(BASE/'bench.jpg')).convert()
        self.bulb=pg.image.load(str(BASE/'bulb.png')).convert_alpha()
        self.hero=self.bench.copy();self.hero.blit(self.bulb,self.g['bulb_box'][:2])
        # Optical field with a soft radial illumination, engraved rim and graticule.
        self.scope=raster_surface(pg, (502,502),pg.SRCALPHA)
        for r in range(249,0,-1):
            if r>=240:
                u=(r-240)/9;c=(int(55+32*math.sin(u*math.pi)),int(63+25*math.sin(u*math.pi)),int(60+17*math.sin(u*math.pi)))
            elif r>=234:c=(15,24,26)
            elif r==233:c=(120,108,78)
            else:
                z=(1-r/234)**.6;c=(int(7+8*z),int(15+14*z),int(20+12*z))
            draw.circle(self.scope,c,(251,251),r)
        for i in range(120):
            a=i*math.pi/60;ll=6 if i%5==0 else 3
            draw.aaline(self.scope,(65,75,70),(251+240*math.cos(a),251+240*math.sin(a)),(251+(240+ll)*math.cos(a),251+(240+ll)*math.sin(a)))
        self.scope_base=self.scope.copy()
        self.profile_scopes={}
        self.reticle_key=None
        self.sync_reticle()
        self.profile_motes={}
        # Draw the wave through the same circular aperture used for observations.
        self.dome = pg.image.load(str(BASE/"onda_azul.png")).convert_alpha()
        self.wave = raster_surface(pg, (2*RIM+1, 2*RIM+1), pg.SRCALPHA)
        self.aperture = raster_surface(pg, self.wave.get_size(), pg.SRCALPHA)
        draw.circle(self.aperture,(255,255,255,255),(RIM,RIM),RIM-1)
        self.uv_layer = raster_surface(pg, self.wave.get_size(),pg.SRCALPHA)
        self.mist_layer = raster_surface(pg, self.wave.get_size(),pg.SRCALPHA)
        self.drop_layer = raster_surface(pg, self.wave.get_size(),pg.SRCALPHA)
        self.oblivion_wash = radial_wash(pg,RIM)
        self.oblivion_reticle_mask = raster_surface(pg,self.reticle.get_size(),pg.SRCALPHA)
        draw.circle(self.oblivion_reticle_mask,(255,255,255,255),(251,251),RIM-1)
        self.lamp_glass = raster_surface(pg, self.wave.get_size(),pg.SRCALPHA)
        for rad in range(RIM-1,0,-1):
            draw.circle(self.lamp_glass,(217,193,145,round(4+17*(1-rad/RIM))),
                           (RIM,RIM),rad)
        self.uv_halo = raster_surface(pg, (17,17),pg.SRCALPHA)
        for radius in range(8,0,-1):
            draw.circle(self.uv_halo,(145,116,210,round(26*(1-radius/9))),
                           (8,8),radius)
        self.motes={}
        self.ultima=None;self.magical=None;self.oblivion=None
        self.magical_renderer="procedural"
        self.cinematic_preferences=cinematic_preferences()
        self.oblivion_renderer="auto"
        self.oblivion_status="Original"
        self.oblivion_error=""
        self.oblivion_signature=None
    def ultima_fx(self):
        if self.ultima is None:
            with rendering(self.raster_scale):self.ultima=UltimaFX()
        return self.ultima
    def magical_fx(self):
        procedural=self.magical_renderer=="procedural"
        if not procedural:
            now=time.monotonic()
            probe=getattr(self,'_magical_atlas_probe',None)
            if self.magical is None or probe is None or not 0<=now-probe[0]<1.0:
                from av_availability import available
                probe=(now,available('magical_atlas',root=BASE.parent))
                self._magical_atlas_probe=probe
            procedural=not probe[1]
        if self.magical is None or (self.magical_renderer=="atlas" and isinstance(self.magical,ProceduralMagicalFX)!=procedural):
            with rendering(self.raster_scale):
                self.magical=(ProceduralMagicalFX() if procedural else MagicalFX())
        return self.magical
    def refresh_oblivion(self):
        try:
            stat=PACKAGE.stat();signature=(stat.st_mtime_ns,stat.st_size)
        except OSError:signature=None
        if signature!=self.oblivion_signature:
            self.reset_oblivion()
            self.oblivion_signature=signature

    def oblivion_availability(self):
        return availability(self.oblivion_renderer,self.oblivion_status,self.oblivion_error,PACKAGE.is_file())

    def release_oblivion_reader(self):
        if isinstance(self.oblivion,CineFX):self.oblivion.package.close()

    def reset_oblivion(self):
        self.release_oblivion_reader()
        self.oblivion=None
        self.oblivion_status="Original"
        self.oblivion_error=""

    def oblivion_fx(self):
        if self.oblivion is None:
            if self.oblivion_renderer=="auto" and PACKAGE.is_file():
                try:
                    with rendering(self.raster_scale):self.oblivion=CineFX(CinePackage(PACKAGE),RIM)
                    self.oblivion_status="Cine · "+self.oblivion.package.profile
                except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,zlib.error,EOFError,pg.error,RuntimeError) as exc:
                    self.oblivion_error=str(exc)
            if self.oblivion is None:
                with rendering(self.raster_scale):self.oblivion=OblivionFX(RIM)
                self.oblivion_status="Original"
        return self.oblivion

    def render_oblivion(self,t):
        fx=self.oblivion_fx()
        try:return fx.render(t)
        except (OSError,ValueError,KeyError,zipfile.BadZipFile,zlib.error,EOFError,pg.error,RuntimeError) as exc:
            if not isinstance(fx,CineFX):raise
            fx.package.close()
            self.oblivion_error=str(exc)
            with rendering(self.raster_scale):self.oblivion=OblivionFX(RIM)
            self.oblivion_status="Original"
            return self.oblivion.render(t)

    def pulse_fx(self,effect):
        return self.magical_fx() if effect=='magical' else self.ultima_fx()
    def drop(self,s,pos,bright,r):
        key=(min(9,max(0,round(bright*9))),int(r>.78e-6))
        if key not in self.motes:
            strength=.28+key[0]/11;size=16;sp=raster_surface(pg, (size*2+1,)*2,pg.SRCALPHA)
            for rr in range(size,0,-1):
                a=min(255,int(210*strength*math.exp(-.65*(rr-1))))
                draw.circle(sp,(255,220+key[0]*2,160+key[0]*5,a),(size,size),rr)
            draw.circle(sp,(255,247,209,min(255,int(245*strength))),(size,size),1+key[1]);self.motes[key]=sp
        blit_anchor(s,self.motes[key],pos,(16,16))
    def sync_reticle(self):
        opts=self.effects.reticle_options
        key=tuple(opts.items())
        if self.reticle_key==key:return
        self.reticle_key=key
        self.reticle=raster_surface(pg,(502,502),pg.SRCALPHA)
        lines,ticks,numbers=reticle_geometry(PX,RIM,opts)
        rgb=RETICLE_COLORS[opts['color']][1]
        alpha=round(255*opts['intensity']/100)
        faint=tuple(round(v*.49) for v in rgb)
        for y,half,central in lines:
            draw.line(self.reticle,(*(rgb if central else faint),255),(251-half,251+y),(251+half,251+y))
        draw.line(self.reticle,(*faint,255),(251,251-RIM),(251,251+RIM))
        for y,half in ticks:
            draw.line(self.reticle,(*rgb,255),(251-half,251+y),(251+half,251+y))
        for y,number in numbers:
            txt(self.reticle,str(number),272,246+y,10,rgb,'mono')
        # Text and strokes share the same opacity; scale once, not twice.
        # txt draws glyphs opaque, so apply the factor to the entire surface.
        if alpha!=255:self.reticle.fill((255,255,255,alpha),special_flags=pg.BLEND_RGBA_MULT)
        self.scope=self.scope_base.copy();self.scope.blit(self.reticle,(0,0))
        self.profile_scopes.clear()
    def profile_scope(self,style,illumination,vignette,reticle, color=100,background=100,grid_level=100,edge=100,reflection=0,fringe=0):
        self.sync_reticle()
        if not (illumination or vignette or reticle or reflection or fringe) and background==100 and grid_level==100:
            return self.scope,self.reticle
        key=(style,illumination,vignette,reticle,color,background,grid_level,edge,reflection,fringe)
        if key not in self.profile_scopes:
            scope=self.scope_base.copy()
            if illumination or vignette or background!=100:
                for r in range(232,0,-1):
                    z=(1-r/234)**.6
                    draw.circle(scope,adjustable_field(z,r/234,style,illumination,vignette,color,background,edge),(251,251),r)
            if reflection or fringe:
                # Static translucent arcs only at the outer glass. No image displacement.
                glass=raster_surface(pg,(502,502),pg.SRCALPHA)
                if reflection:
                    tint=tuple(round(210+(c-210)*color/100) for c in LENS_COLORS[style])
                    for width,opacity in ((16,13),(10,19),(5,31),(2,45)):
                        draw.arc(glass,(*tint,round(opacity*reflection/100)),(39,39,424,424),1.80,2.72,width)
                        draw.arc(glass,(*tint,round(opacity*reflection/170)),(42,42,418,418),4.85,5.55,width)
                if fringe:
                    for inset,tint,start,end in ((28,(84,204,242),1.94,2.65),(31,(236,106,181),1.94,2.65),(28,(236,106,181),4.97,5.52),(31,(84,204,242),4.97,5.52)):
                        draw.arc(glass,(*tint,round(50*fringe/100)),(inset,inset,502-2*inset,502-2*inset),start,end,2)
                scope.blit(glass,(0,0))
            grid=self.reticle
            if reticle or grid_level!=100:
                grid=self.reticle.copy()
                if reticle:
                    rgb=scaled_rgb(reticle_add(style)[:3],color)
                    grid.fill((*rgb,0),special_flags=pg.BLEND_RGBA_ADD)
                if grid_level<100:
                    grid.fill((255,255,255,round(255*grid_level/100)),special_flags=pg.BLEND_RGBA_MULT)
                elif grid_level>100:
                    v=round(75*(grid_level-100)/200)
                    grid.fill((v,v,v,0),special_flags=pg.BLEND_RGBA_ADD)
            scope.blit(grid,(0,0))
            # At 1080p, eight pairs of surfaces remain bounded; no per-frame rebuild.
            if len(self.profile_scopes)>=8:self.profile_scopes.pop(next(iter(self.profile_scopes)))
            self.profile_scopes[key]=(scope,grid)
        return self.profile_scopes[key]
    def profile_drop(self,s,pos,bright,r,blur,style,color=100,gain=100):
        key=(style,min(9,max(0,round(bright*9))),int(r>.78e-6),blur,color,gain)
        if key not in self.profile_motes:
            strength=(.28+key[1]/11)*gain/100
            radius=(2.15 if style=='microscopy' else 2.95 if style=='thermal' else 2.8)+.45*key[2]+.85*blur
            half=math.ceil(3*radius);logical=(2*half+1,)*2
            sprite=raster_surface(pg,logical,pg.SRCALPHA)
            image=raw_surface(sprite);k=self.raster_scale;cx=round(half*k)
            for y in range(image.get_height()):
                for x in range(image.get_width()):
                    rho=math.hypot(x-cx,y-cx)/(radius*k)
                    alpha=spot_alpha(rho,strength,blur,style)
                    if alpha:image.set_at((x,y),(*adjustable_spot(rho,style,color),alpha))
            if len(self.profile_motes)>=160:self.profile_motes.pop(next(iter(self.profile_motes)))
            self.profile_motes[key]=(sprite,half)
        sprite,half=self.profile_motes[key]
        blit_anchor(s,sprite,pos,(half,half))
    def apparatus(self,lab,show_live=True):
        sf=raster_surface(pg, self.bench.get_size())
        if isinstance(sf,NativeSurface):sf.blit_source(self.bench,(0,0),self.bench.get_size())
        else:sf.blit(self.bench,(0,0))
        x,y,x1,y1=self.g['bulb_box'];c=lab.bulb_shape
        w=int((x1-x)*(1-.28*c));h=int((y1-y)*(1-.12*c))
        sf.blit(raster_resize(pg, self.bulb,(w,h)),(x+(x1-x-w)//2,y+(y1-y-h)//2))
        # Reflection across the window follows the lamp setting.
        light=self.optics.display_light(lab,self.effects.on('warmth'))
        refined=self.effects.on('bench_refined')
        if not refined:
            glow=raster_surface(pg, (205,122),pg.SRCALPHA)
            for rad in range(61,0,-3):
                draw.ellipse(glow,(244,208,124,round(18*light*(1-rad/65))), (102-rad*1.66,61-rad,rad*3.32,rad*2))
            sf.blit(glow,(496,270))
        gx,gy=self.g['source']
        draw.line(sf,(153,120,76),(gx-23,gy),(gx+25,gy),4)
        rect(sf,(int(gx-21+(24 if lab.source else 0)),int(gy-6),22,11),(159,126,72),3)
        gx,yt = self.g['top']
        _,base_y = self.g['bottom']
        yb = yt + (base_y-yt)*lab.gap/GAP
        if refined:
            bx,by,bw,bh=chamber_box(yt,yb)
            if bh>0 and light>0:
                beam=bench_window(bw,bh)
                beam.set_alpha(round(255*min(1.,light)))
                sf.blit(beam,(bx,by))
                # La película del pulverizador ya tiene su propia niebla.
                phase=spray_phase(lab.tick,lab.discharge_start,HZ) if show_live and self.effects.on('mist') else None
                if phase is not None and lab.discharge_volume>0:
                    cloud=bench_window(bw,bh,phase)
                    cloud.set_alpha(round(255*min(1.,light)*min(1.,lab.discharge_volume)))
                    sf.blit(cloud,(bx,by))
        lift = round(base_y-yb)
        if lift:
            # A telescoping electrode rises out of the existing lower support.
            plate = pg.Rect(563,383-lift,74,25)
            stem = pg.Rect(589,plate.centery,21,lift)
            draw.rect(sf,(101,83,54),stem)
            draw.rect(sf,(190,163,116),(stem.x+4,stem.y,5,lift))
            draw.ellipse(sf,(122,106,75),plate.move(0,3))
            draw.ellipse(sf,(213,203,175),plate)
            draw.ellipse(sf,(245,230,193),plate,1)
        if self.effects.uv_active(lab):
            wash=uv_glass(True).copy()
            wash.set_alpha(round(255*self.effects.ion_visual_options['uv_intensity']/100))
            sf.blit(wash,(round(gx)-87,round((yt+yb)/2)-60))
        if lab.pulse is not None and self.effects.on('pulse'):
            kind = lab.pulse.get('style','ultima')
            opacity = (round(220*oblivion_optics(lab.pulse_age/HZ).white) if kind=='oblivion'
                       else bench_pulse_alpha(lab.pulse_age, PULSE_EFFECT_TICKS.get(kind,0)))
            if opacity:
                height = max(1, min(120, round(yb-yt)-12))
                wash = bench_pulse_glass(kind,height)
                wash.set_alpha(opacity)
                sf.blit(wash,(round(gx)-87,round((yt+yb)/2-height/2)))
        if self.effects.xray_active(lab):
            sx,sy=self.g['source']
            draw.circle(sf,(32,44,49),(round(sx+36),round(sy)),6)
            draw.circle(sf,self.effects.indicator_color(lab.tick),(round(sx+36),round(sy)),4)
        self.effects.electrodes(sf,lab,gx,yt,yb)
        for edge,xm,vol in lab.deposits:
            gy=yt if edge else yb;width=min(31,4+(vol/1e-18)**(1/3)*2)
            draw.ellipse(sf,(161,121,67),(gx+xm*85000-width/2,gy-1,width,3))
        for i in (lab.live if show_live else ()):
            d=lab.drops[i]
            self.drop(sf,(round(gx+d.x*85000),round(yb-(yb-yt)*d.y/lab.gap)),.75,d.r)
        paint_supply(sf,draw,txt,lab,gx,yt,yb)
        return sf
    def ocular(self,s,lab,cx,cy,trace,selected=True,source_age=None,effect='dome',after_drops=None):
        """effect: 'dome' (cúpula azul del paso 10), 'ultima' (6.95 s), 'magical' (7.42 s) o 'none'."""
        prefs=self.effects.ocular_profiles
        glow,illumination_on,vignette,soft_blur,high_reticle=prefs.appearance(self.effects.flags['master'])
        style=prefs.active
        levels=prefs.render_levels(self.effects.flags['master'])
        scope,reticle=self.profile_scope(style,illumination_on,vignette,high_reticle,
            levels['color'],levels['background'],levels['grid'],levels['edge'],levels['reflection'],levels['fringe'])
        blit_anchor(s,scope,(cx,cy),(251,251))
        warmth=self.effects.on('warmth')
        light=self.optics.display_light(lab,warmth)
        mist=self.optics.mist(lab) if self.effects.on('mist') else None
        ultraviolet=self.effects.uv_active(lab)
        origin=(cx-RIM,cy-RIM)
        if warmth:
            self.lamp_glass.set_alpha(min(255,round(255*light*levels['background']/100)))
            blit_anchor(s,self.lamp_glass,(cx,cy),(RIM,RIM))
        if ultraviolet:
            self.uv_layer.fill((0,0,0,0))
            self.uv_layer.blit(uv_glass(),(0,0))
            for u,v in lab.visible.values():
                self.uv_layer.blit(self.uv_halo,(RIM+u-8,RIM+v-8))
            self.uv_layer.blit(self.aperture,(0,0),special_flags=pg.BLEND_RGBA_MULT)
            self.uv_layer.set_alpha(round(255*self.effects.ion_visual_options['uv_intensity']/100))
            blit_anchor(s,self.uv_layer,(cx,cy),(RIM,RIM))
        if mist:
            phase,alpha=mist
            self.mist_layer.fill((0,0,0,0))
            self.mist_layer.blit(mist_texture(),self.optics.mist_offset(lab))
            self.mist_layer.blit(self.aperture,(0,0),special_flags=pg.BLEND_RGBA_MULT)
            self.mist_layer.set_alpha(alpha)
            blit_anchor(s,self.mist_layer,(cx,cy),(RIM,RIM))
        if warmth or ultraviolet or mist:
            blit_anchor(s,reticle,(cx,cy),(251,251))
        if effect in PULSE_EFFECT_TICKS and source_age is not None and 0 <= source_age < PULSE_EFFECT_TICKS[effect]:
            fx=self.pulse_fx(effect)
            out=fx.render(source_age/HZ)
            if out:
                layer,veil=out
                if veil:
                    fx.veil.set_alpha(veil)
                    blit_anchor(s,fx.veil,(cx,cy),(RIM,RIM))
                blit_anchor(s,layer,(cx,cy),(RIM,RIM),pg.BLEND_RGB_ADD)
                blit_anchor(s,reticle,(cx,cy),(251,251))
        if effect=='dome' and source_age is not None and 0 <= source_age < SOURCE_PULSE_TICKS:
            phase = source_age / SOURCE_PULSE_TICKS
            # Start below the optical axis. Ease the outward stroke, then dissolve.
            radius = 12 + RIM * (1 - (1-phase)**1.6)
            width = round(2*radius)
            height = round(width*self.dome.get_height()/self.dome.get_width())
            shell = raster_resize(pg, self.dome,(width,height))
            fade = min(1.,phase/.065,(1-phase)/.32)
            shell.set_alpha(round(235 * max(0.,fade)))
            self.wave.fill((0,0,0,0))
            foot = round(RIM*1.52)
            self.wave.blit(shell,(RIM-width//2,foot-round(height*285/312)))
            self.wave.blit(self.aperture,(0,0),special_flags=pg.BLEND_RGBA_MULT)
            blit_anchor(s,self.wave,(cx,cy),(RIM,RIM))
            blit_anchor(s,reticle,(cx,cy),(251,251))
        self.effects.ocular_field(s,lab,cx,cy,reticle)
        if lab.tracks.enabled:
            visible=lab.tracks.visible_labels(lab.visible)
            chosen_labels = {label for label,drop in visible.items() if drop in lab.tracks.chosen} if lab.tracks.chosen_only else set()
            paths={}
            for tick,i,x,y,V,field,seg,*_ in lab.tracks.recent:
                if tick<lab.tick-1440 or i in lab.tracks.hidden:continue
                if lab.tracks.chosen_only and i not in chosen_labels:continue
                dx,dy=round(x*PX),round((lab.center-y)*PX)
                if dx*dx+dy*dy<=RIM*RIM:
                    paths.setdefault((i,seg),[]).append((cx+dx,cy+dy))
            for (i,seg),path in paths.items():
                if len(path)>1:draw.aalines(s,AMBER if i in lab.tracks.pinned else SEA,False,path)
            for i in (lab.tracks.pinned-chosen_labels) & visible.keys():
                if i in lab.tracks.hidden:continue
                u,v=lab.visible[visible[i]]
                draw.circle(s,AMBER,(cx+u,cy+v),8,1)
                if visible[i]!=lab.selected:txt(s,f'{i:02}',cx+u+9,cy+v-9,12,AMBER,'mono')
        if trace and lab.selected:
            seg=[]
            # Preserve missing samples as gaps; use at most the last 12 seconds.
            def paint():
                if len(seg)>1:draw.aalines(s,(88,169,152),False,seg)
            for tick,i,x,y in lab.samples[-720:]:
                if i!=lab.selected or x is None or tick<lab.tick-1440:
                    paint();seg=[];continue
                a,b=round(x*PX),round((lab.center-y)*PX)
                if a*a+b*b>RIM**2:paint();seg=[];continue
                seg.append((cx+a,cy+b))
            paint()
        self.drop_layer.fill((0,0,0,0))
        oblivion_centers=[] if effect=='oblivion' and source_age is not None and self.effects.on('oblivion_overlay') else None
        use_bokeh=self.effects.on('bokeh')
        for i in lab.live:
            d=lab.drops[i];a,b=lab.project(d);br=lab.brightness(d)
            if a*a+b*b>RIM**2 or br<.12:continue
            brightness=br*(.1+.9*light)/(.1+.9*lab.light)
            blur=min(7,round(abs(d.depth-lab.focus)*16)) if use_bokeh else 0
            pos=(RIM+a,RIM+b)
            if levels['drops']==0:continue
            blur=optical_blur(blur,levels['softness'])
            if oblivion_centers is not None:oblivion_centers.append((*pos,blur,int(d.r>.78e-6)))
            if (glow and not blur) or (soft_blur and blur):
                self.profile_drop(self.drop_layer,pos,brightness,d.r,blur,style,levels['color'],max(100,levels['drops']))
            elif blur:
                sprite=bokeh_sprite(min(9,round(brightness*max(100,levels['drops'])/100*9)),blur,d.r>.78e-6)
                blit_anchor(self.drop_layer,sprite,pos,(sprite.get_width()//2,sprite.get_height()//2))
            else:self.drop(self.drop_layer,pos,brightness*max(100,levels['drops'])/100,d.r)
        if levels['drops']<100:
            self.drop_layer.fill((255,255,255,round(255*levels['drops']/100)),special_flags=pg.BLEND_RGBA_MULT)
        self.drop_layer.blit(self.aperture,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        blit_anchor(s,self.drop_layer,(cx,cy),(RIM,RIM))
        choosing = lab.tracks.enabled and lab.tracks.chosen_only
        if choosing:
            for label in chosen_labels:
                a,b=lab.visible[visible[label]]
                draw.circle(s,AMBER,(cx+a,cy+b),9,1)
                txt(s,f'{label:02}',cx+a+12,cy+b-9,12,AMBER,'mono')
        if selected and lab.selected in lab.visible and not (choosing and lab.selected in lab.tracks.chosen):
            a,b=lab.visible[lab.selected]
            draw.circle(s,SEA,(cx+a,cy+b),10,1)
            label = lab.tracks.labels.get(lab.selected) if lab.tracks.by_observation else lab.selected
            if label is not None:txt(s,f'{label:02}',cx+a+13,cy+b-9,12,SEA,'mono')
        if effect in PULSE_EFFECT_TICKS and source_age is not None and 0 <= source_age < PULSE_EFFECT_TICKS[effect]:
            self.ultima_numbers(s,lab,cx,cy,source_age/HZ,effect)
        if after_drops is not None:
            after_drops(s,cx,cy)
        # Sobreexposición óptica: debe ser la última capa del campo visible,
        # incluso después de los marcadores locales de ionización de App.
        if effect == 'oblivion' and source_age is not None:
            t=source_age/HZ
            layer=self.render_oblivion(t)
            if layer is not None:blit_anchor(s,layer,(cx,cy),(RIM,RIM))
            if self.effects.on('oblivion_overlay'):
                drop_alpha,reticle_alpha=oblivion_overlay_levels(t)
                levels=self.effects.oblivion_light_levels
                tint=tint_envelope(t)
                power=illumination(t)
                width=spread_radius(t,levels['spread'])
                if power and levels['background']:
                    self.oblivion_wash.set_alpha(background_alpha(power*levels['background']/100,light))
                    blit_anchor(s,self.oblivion_wash,(cx,cy),(RIM,RIM))
                if drop_alpha:
                    strength=drop_tint_envelope(t)*levels['drops']/100
                    # Keep a strong colored core while the whole layer fades.
                    alpha=min(255,round(drop_alpha*(1+.35*min(2.,strength))))
                    drops=illuminated_drops(pg,self.drop_layer,strength,oblivion_centers or ())
                    glow=halo_layer(pg,drops,self.aperture,width,strength,alpha)
                    if glow is not None:blit_anchor(s,glow,(cx,cy),(RIM,RIM),pg.BLEND_RGB_ADD)
                    drops.set_alpha(alpha)
                    blit_anchor(s,drops,(cx,cy),(RIM,RIM))
                if reticle_alpha:
                    strength=tint*levels['reticle']/100
                    alpha=min(255,round(reticle_alpha*(1+.48*min(2.,strength))))
                    reticle=illuminated_copy(pg,self.reticle,strength)
                    glow=halo_layer(pg,reticle,self.oblivion_reticle_mask,width,strength,alpha)
                    if glow is not None:blit_anchor(s,glow,(cx,cy),(251,251),pg.BLEND_RGB_ADD)
                    reticle.set_alpha(alpha)
                    blit_anchor(s,reticle,(cx,cy),(251,251))
        if effect == 'magical' and source_age is not None:
            flash = self.magical_fx().whiteout(source_age/HZ)
            if flash is not None:
                blit_anchor(s,flash,(cx,cy),(RIM,RIM))
        if effect=='corona' and source_age is not None and self.effects.on('corona'):
            # Optical indicator only: no charge or field parameters are changed.
            fade=corona_visual_fade(source_age,self.effects.ion_visual_options,HZ)
            self.wave.fill((0,0,0,0))
            for i in range(5):
                draw.circle(self.wave,(175,146,255,round(90*fade*(1-i/5))),(RIM,RIM),RIM-3-i*4,4)
            self.wave.blit(self.aperture,(0,0),special_flags=pg.BLEND_RGBA_MULT)
            blit_anchor(s,self.wave,(cx,cy),(RIM,RIM))
        self.effects.ocular_xray_edge(s,lab,cx,cy)
    def ultima_numbers(self,s,lab,cx,cy,t,effect='ultima'):
        """Cifras flotantes (estilo daño) con el ID de cada gota visible. No leen ni alteran la física."""
        alpha,rise=(magical_numbers_state if effect=='magical' else numbers_state)(t)
        outline=(32,8,44) if effect=='magical' else (12,28,22)
        if alpha<=0:return
        for i,(u,v) in lab.visible.items():
            if u*u+v*v>RIM**2:continue
            label=lab.tracks.labels.get(i) if lab.tracks.by_observation else i
            if label is None:continue
            text=f'{label:02}'
            white=number_sprite(text,(255,255,255),s);white.set_alpha(round(255*alpha))
            dark=number_sprite(text,outline,s);dark.set_alpha(round(255*alpha))
            x=cx+u-white.get_width()//2;y=cy+v-30-round(rise)
            for ox,oy in ((-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1),(-1,1),(1,-1)):s.blit(dark,(x+ox,y+oy))
            s.blit(white,(x,y))
