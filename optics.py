"""Display response of the lamp and eyepiece, independent of the observation model."""
from functools import lru_cache
import math

import pygame as pg
from native_render import raster_cache, raster_scale, NativeSurface, pixels, smoothscale as raster_resize

from physics import HZ, RIM

WARM_TICKS = round(.40*HZ)
MIST_TICKS = round(.95*HZ)


class Optics:
    def __init__(self):
        self.reset(.8)

    def reset(self, light):
        self.lamp_from = self.lamp_target = light
        self.lamp_tick = 0
        self.cloud_tick = None
        self.cloud_ids = ()

    def lamp_at(self, tick):
        t = max(0., min(1., (tick-self.lamp_tick)/WARM_TICKS))
        return self.lamp_target + (self.lamp_from-self.lamp_target)*(1-t)**2

    def set_lamp(self, target, tick):
        if target != self.lamp_target:
            current = self.lamp_at(tick)
            self.lamp_from = min(current, target)
            self.lamp_target = target
            self.lamp_tick = tick

    def settle_lamp(self,target,tick):
        """Update presentation only while physics is frozen; preserve mist state."""
        self.lamp_from = self.lamp_target = target
        self.lamp_tick = tick

    def display_light(self, lab, warming):
        self.set_lamp(lab.light, lab.tick)
        return self.lamp_at(lab.tick) if warming else lab.light

    def spray(self, ids, tick):
        self.cloud_ids = tuple(ids)
        self.cloud_tick = tick if ids else None

    def handoff(self, tick):
        # During a camera shot the start is scheduled at the cut into the eyepiece.
        if self.cloud_tick is not None and tick < self.cloud_tick:
            self.cloud_tick = tick

    def mist(self, lab):
        if self.cloud_tick is None:
            return None
        age = lab.tick-self.cloud_tick
        if not (0 <= age < MIST_TICKS):
            return None
        if not any(i in lab.visible for i in self.cloud_ids):
            return None
        t = age/MIST_TICKS
        gain = min(1., .43+.07*len(self.cloud_ids))
        return t, round(178*gain*(1-t)**1.45)

    def mist_offset(self, lab):
        """Anchor the decorative haze to the physical spray, not the eyepiece centre.

        Texture peak is at (0.49, 0.27); use the current cloud centroid, including
        live drops just outside the field, so moving the ocular never moves the cloud.
        """
        points=[lab.project(lab.drops[i]) for i in self.cloud_ids
                if i in lab.drops and lab.drops[i].alive]
        if not points:return (0,0)
        n=len(points);size=2*RIM+1
        return (round(RIM+sum(x for x,y in points)/n-.49*size),
                round(RIM+sum(y for x,y in points)/n-.27*size))


@raster_cache(maxsize=160)
def bokeh_sprite(light_bin, blur, large):
    """Soft, centred circle of confusion in display pixels. The colour encodes light only."""
    radius = 2 + blur + int(large)
    half = radius+2
    k=raster_scale()
    logical=(2*half+1,)*2
    image=pg.Surface(pixels(logical,k),pg.SRCALPHA)
    center=round(half*k)
    # As the spot spreads, its maximum intensity falls. The soft outer edge
    # represents the finite aperture rather than resolving the physical drop.
    peak = (92+14*light_bin)/(1+.26*blur)
    for y in range(image.get_height()):
        for x in range(image.get_width()):
            rho = math.hypot(x-center,y-center)/(radius*k)
            edge = min(1., max(0., (1.15-rho)/.32))
            alpha = round(peak*(.56+.44*math.exp(-3*rho*rho))*edge)
            if alpha:
                image.set_at((x,y),(255,232,188,alpha))
    return image if k==1 else NativeSurface(image,pg,logical,k)


@raster_cache(maxsize=1)
def mist_texture():
    """Precompute a softly varying plume. No point particles or simulation RNG."""
    grid = 120
    small = pg.Surface((grid,grid),pg.SRCALPHA)
    for y in range(grid):
        v=(y+.5)/grid
        for x in range(grid):
            u=(x+.5)/grid
            middle=.49+.13*math.sin(5.8*v+.6)
            width=.08+.24*v
            plume=math.exp(-((u-middle)/width)**2-((v-.27)/.58)**2)
            folds=.71+.17*math.sin(13*u+8*v)+.12*math.cos(17*v-7*u)
            small.set_at((x,y),(168,184,190,round(89*plume*folds)))
    return raster_resize(pg,small,(2*RIM+1,)*2)
