"""Paso 40D: native procedural Magical; no atlas, no new runtime dependencies."""
from functools import lru_cache
import pygame as pg
from physics import RIM, PULSE_TIMING
from native_render import surface, raw, raster_scale, blit_anchor
from magical import veil_alpha
from magical_whiteout import whiteout_state
from magical_scene import scene
from magical_sprite_cache import source_bytes

DURATION = PULSE_TIMING['magical'][2]


class ProceduralMagicalFX:
    def __init__(self):
        self.R=RIM;self.S=2*RIM+1;self.c=(RIM,RIM);self.fx_c=self.c
        self.k=raster_scale()
        size=(self.S,self.S)
        self.layer=surface(pg,size).convert()
        self.mask=surface(pg,size).convert()
        self.veil=surface(pg,size,pg.SRCALPHA)
        self.flash=surface(pg,size,pg.SRCALPHA)
        self.flash_mask=surface(pg,size,pg.SRCALPHA)
        self.geometry=surface(pg,size).convert()
        self.bloom=surface(pg,size).convert()
        actual=raw(self.geometry).get_size()
        self.bloom_small=pg.Surface(tuple(max(1,v//9) for v in actual)).convert()
        self.bloom_soft=pg.Surface(actual).convert()
        self.full_flash=surface(pg,size,pg.SRCALPHA)
        self.center=(round(RIM*self.k),)*2
        self.radius=round((RIM-1)*self.k)
        for target,color in ((self.mask,(255,255,255)),(self.veil,(6,0,12,255)),
                             (self.flash_mask,(255,255,255,255)),(self.full_flash,(255,255,255,255))):
            raw(target).fill((0,0,0,0) if target is not self.mask else (0,0,0))
            pg.draw.circle(raw(target),color,self.center,self.radius)
        self.sprites={}
        for name in ('glow','core','whiteout',*(f'cloud{i}' for i in range(6))):
            n,data=source_bytes(name)
            self.sprites[name]=pg.image.frombytes(data,(n,n),'RGBA').convert_alpha()
        self._scaled=lru_cache(maxsize=96)(self._make_scaled)

    def _make_scaled(self,name,size):
        return pg.transform.smoothscale(self.sprites[name],(size,size))

    def point(self,x,y):
        return (round(self.center[0]+x*self.radius),round(self.center[1]+y*self.radius))

    def render(self,t):
        if not 0<=t<=DURATION:return None
        layer=raw(self.layer);geometry=raw(self.geometry)
        layer.fill((0,0,0));geometry.fill((0,0,0))
        bloom=raw(self.bloom);bloom.fill((0,0,0))
        # Alpha sprites are soft volumes; the sharp ring/beam geometry
        # is drawn directly at output resolution, never scaled from 720p.
        # Separate glow from lines so the thin ring contours remain visible over plasma.
        commands=scene(t)
        for command in commands:
            if command[0]!='sprite':continue
            _,name,x,y,r,a=command
            size=max(4,round(2*r*self.radius/8)*8)
            image=self._scaled(name,size);image.set_alpha(round(a*255))
            layer.blit(image,image.get_rect(center=self.point(x,y)))
        for command in commands:
            if command[0]=='line':
                _,points,color,width=command
                pts=[self.point(x,y) for x,y in points]
                w=max(1,round(width*self.radius))
                target=bloom if width>=.018 else geometry
                if w>1:pg.draw.lines(target,color,False,pts,w)
                else:pg.draw.aalines(target,color,False,pts)
            elif command[0]=='spark':
                _,x,y,r,color=command
                pg.draw.circle(geometry,color,self.point(x,y),max(1,round(r*self.radius)))
        pg.transform.smoothscale(bloom,self.bloom_small.get_size(),self.bloom_small)
        pg.transform.smoothscale(self.bloom_small,self.bloom_soft.get_size(),self.bloom_soft)
        layer.blit(self.bloom_soft,(0,0),special_flags=pg.BLEND_RGB_ADD)
        layer.blit(geometry,(0,0),special_flags=pg.BLEND_RGB_ADD)
        layer.blit(raw(self.mask),(0,0),special_flags=pg.BLEND_RGB_MULT)
        return self.layer,veil_alpha(t)

    def whiteout(self,t):
        phase,reach,opacity=whiteout_state(t)
        if phase=='off':return None
        if phase!='grow':
            self.full_flash.set_alpha(round(255*opacity));return self.full_flash
        radius=max(1,round(RIM*self.k*reach))
        # White RGB stays white. Organic front is a procedural opacity field.
        sprite=pg.transform.smoothscale(self.sprites['whiteout'],(2*radius+1,)*2)
        sprite.fill((255,255,255,round(255*opacity)),special_flags=pg.BLEND_RGBA_MULT)
        f=raw(self.flash);f.fill((0,0,0,0))
        f.blit(sprite,sprite.get_rect(center=self.center),special_flags=pg.BLEND_RGBA_MAX)
        f.blit(raw(self.flash_mask),(0,0),special_flags=pg.BLEND_RGBA_MULT)
        return self.flash
