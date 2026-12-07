"""Pygame renderer of Oblivion; visual only, connected through Art."""
from pathlib import Path
import pygame as pg
from native_render import surface, raw, raster_scale
from oblivion_scene import FEATHERS, CUT_END, poses, veil
from oblivion_cache import (RasterCache, rotation_key, warm_rotation_plan,
                            ROTATION_BUDGET, OPTICAL_BUDGET, SCALE_BUDGET)

ASSETS = Path(__file__).resolve().parent / 'assets' / 'oblivion'


class OblivionFeatherFX:
    """One circular transparent overlay in logical coordinates.

    Construct during visual preparation (and again on raster scale changes).
    Render never loads assets or accesses the model or experimental clock.
    """
    def __init__(self, radius=229):
        self.radius=radius
        self.k=raster_scale()
        self.layer=surface(pg,(2*radius+1,)*2,pg.SRCALPHA)
        dst=raw(self.layer)
        self.center=(round(radius*self.k),)*2
        self.r=round((radius-1)*self.k)
        self.mask=pg.Surface(dst.get_size(),pg.SRCALPHA)
        pg.draw.circle(self.mask,(255,255,255,255),self.center,self.r)
        self.sprites={}
        for f in range(8):
            for violet in (False,True):
                name=f'feather_{f:02}_{"violet" if violet else "dark"}.png'
                self.sprites[f,violet]=pg.image.load(str(ASSETS/name)).convert_alpha()
        self.scaled_cache=RasterCache(SCALE_BUDGET)
        self.rotated_cache=RasterCache(ROTATION_BUDGET)
        self._last_t=None
        for f in FEATHERS:
            size=max(1,round(f.size*self.r))
            for violet in (False,True):
                self._scaled(f.sprite,violet,size)
        for key in warm_rotation_plan(self.r):
            self.rotated_cache.get(key,self._rotate)

    def _scaled(self,*key):
        return self.scaled_cache.get(key,self._scale)

    def _scale(self,sprite,violet,size):
        return pg.transform.smoothscale(self.sprites[sprite,violet],(size,size))

    def _rotate(self,sprite,violet,size,angle):
        return pg.transform.rotozoom(self._scaled(sprite,violet,size),angle,1.)

    def render(self,t):
        if not 0<=t<=CUT_END: return None
        if t==self._last_t:return self.layer
        self._last_t=t
        dst=raw(self.layer)
        dst.fill((0,0,0,0))
        pg.draw.circle(dst,(5,2,9,round(255*veil(t))),self.center,self.r)
        for p in poses(t):
            # Quantize the rotation only to reduce raster work and keep cache bounded.
            image=self.rotated_cache.get(rotation_key(p,self.r),self._rotate)
            image.set_alpha(round(p.opacity*255))
            center=(round(self.center[0]+p.x*self.r),round(self.center[1]+p.y*self.r))
            dst.blit(image,image.get_rect(center=center))
        dst.blit(self.mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        return self.layer


class OblivionFX(OblivionFeatherFX):
    """Complete optical cinematic; the caller owns pulse time and purge event."""
    def __init__(self,radius=229):
        super().__init__(radius)
        self.optical={name:pg.image.load(str(ASSETS/'optics'/f'optical_{name}.png')).convert_alpha()
                      for name in ('bloom','ghost','flare','core','white')}
        self.optical_cache=RasterCache(OPTICAL_BUDGET)
        # Prepare fixed lens ghosts and initial point before playback.
        from oblivion_scene import optics, CUT_END
        for layer in optics(CUT_END+.25).layers:
            self._opt_scaled(layer.asset,*self._dimensions(layer))

    def _opt_scaled(self,*key):
        return self.optical_cache.get(key,self._scale_optical)

    def cache_bytes(self):
        return sum(c.bytes for c in (self.scaled_cache,self.rotated_cache,self.optical_cache))

    def _dimensions(self,layer):
        return tuple(max(1,round(d*self.r/4)*4) for d in (layer.width,layer.height))

    def _scale_optical(self,asset,w,h):
        return pg.transform.smoothscale(self.optical[asset],(w,h))

    def render(self,t):
        from oblivion_scene import optics, DURATION
        if not 0<=t<=DURATION:return None
        if t<=CUT_END:return super().render(t)
        if t==self._last_t:return self.layer
        self._last_t=t
        dst=raw(self.layer)
        dst.fill((0,0,0,0))
        frame=optics(t)
        if frame.dark:
            pg.draw.circle(dst,(5,2,9,round(255*frame.dark)),self.center,self.r)
        for layer in frame.layers:
            if not layer.opacity:continue
            image=self._opt_scaled(layer.asset,*self._dimensions(layer))
            image.set_alpha(round(255*layer.opacity))
            center=(round(self.center[0]+layer.x*self.r),round(self.center[1]+layer.y*self.r))
            dst.blit(image,image.get_rect(center=center))
        if frame.white:
            pg.draw.circle(dst,(255,255,255,round(255*frame.white)),self.center,self.r)
        dst.blit(self.mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        return self.layer
