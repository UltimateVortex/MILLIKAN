"""Reto de confinamiento de una gota. Las distancias del modelo están en metros."""
import math
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)

from physics import Drop, HZ, Lab, PX, RIM, velocity
from visual import AMBER, BG, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, rule, txt


class BalanceChallenge:
    required_ticks = 5 * HZ
    band_height = .00020

    def __init__(self):
        self.lab = lab = Lab(22)
        lab.center = lab.gap / 2
        lab.brown = False
        lab.field = True
        self.drop = Drop(1, -.00026, lab.center-.00028, .82e-6, 'Mineral', 2, lab.focus, 0)
        lab.drops[1] = self.drop
        lab.live.append(1)
        lab.observe(False)
        self.phase = 'ready'
        self.held_ticks = 0

    @property
    def in_band(self):
        return self.lab.center <= self.drop.y <= self.lab.center + self.band_height

    def step(self):
        if self.phase != 'playing':
            return
        was_inside = self.in_band
        self.lab.step()
        x, y = self.lab.project(self.drop)
        if not self.drop.alive or x*x+y*y > RIM**2:
            self.phase = 'lost'
            self.held_ticks = 0
        elif self.in_band and was_inside:
            self.held_ticks += 1
            if self.held_ticks >= self.required_ticks:
                self.phase = 'won'
        else:
            self.held_ticks = 0

    def draw(self, app, slider_position):
        s, lab = app.s, self.lab
        rect(s,(0,0,1280,68),PANEL)
        txt(s,'MILLIKAN',44,15,26,TEXT,'serif')
        rule(s,(208,21),(208,49),LINE)
        txt(s,'RETOS',228,24,14,AMBER,'mono')
        app.button('challenge_back','Volver a retos',1037,15,199,38,'plain','Esc')
        txt(s,'Gota en equilibrio',47,83,42,TEXT,'serif')
        txt(s,'Ajusta el voltaje para mantener la gota entre las dos líneas durante 5 segundos.',50,144,17,MUTED)
        cx,cy = 355,430
        s.blit(app.art.scope,(cx-251,cy-251))
        top = -round(self.band_height*PX)
        tone = SEA if self.in_band else AMBER
        for dy in (top,0):
            half = round(math.sqrt((RIM-2)**2-dy**2))
            draw.line(s,tone,(cx-half,cy+dy),(cx+half,cy+dy),1)
            for end in (-1,1):
                x = cx+end*(half-5)
                draw.line(s,tone,(x,cy+dy),(x,cy+dy+(6 if dy==top else -6)),2)
        dx,dy = lab.project(self.drop)
        if self.phase != 'lost':
            pos = (cx+dx,cy+dy)
            draw.circle(s,tone,pos,10,1)
            app.art.drop(s,pos,1.,self.drop.r)
        txt(s,'0.20 mm / división',cx,680,13,DIM,'mono','center')

        rect(s,(670,191,564,470),PANEL,12)
        x = 699
        txt(s,'Tiempo continuo en la franja',x,214,18,TEXT)
        txt(s,f'{self.held_ticks/HZ:.2f} / 5.00 s',x,244,31,SEA,'mono')
        rect(s,(x,294,504,6),LINE,3)
        fill=round(504*self.held_ticks/self.required_ticks)
        if fill:
            rect(s,(x,294,fill,6),SEA,3)
        status = {'ready':'La gota comienza debajo de la franja.',
                  'paused':'En pausa', 'won':'Reto completado', 'lost':'La gota salió del ocular.'}
        if self.phase == 'playing':
            message = 'Dentro de la franja' if self.in_band else ('Por debajo de la franja' if self.drop.y<lab.center else 'Por encima de la franja')
        else:
            message = status[self.phase]
        txt(s,message,x,316,18,tone)
        rule(s,(x,359),(1203,359))
        interactive = self.phase in ('ready','playing')
        if interactive:
            app.slider('balance_volt','Tensión ajustada',slider_position,x,381,496,f'{lab.volts} V')
            app.button('balance_sign','Polaridad  '+('+' if lab.sign>0 else '−'),x,438,205,39,'normal','P')
        else:
            txt(s,f'Tensión aplicada    {lab.voltage:+d} V',x,383,18,TEXT,'mono')
        drift=velocity(self.drop.r,self.drop.oil,self.drop.n,lab.voltage,lab.air,lab.gap)*1e6
        if self.phase == 'playing':
            txt(s,f'Velocidad vertical   {drift:+.1f} µm/s',x,493,16,MUTED,'mono')
        elif self.phase == 'lost':
            txt(s,'Prueba una tensión que la haga subir hacia la franja.',x,451,16,MUTED)
        elif self.phase == 'won':
            txt(s,'La gota permaneció 5 segundos seguidos en la franja.',x,451,16,MUTED)
        if interactive:
            txt(s,'↑ / ↓ o rueda ±10 V    ·    Con Mayús ±1 V',x,526,14,MUTED,'mono')
        if self.phase == 'ready':
            app.button('balance_start','Comenzar',x,585,235,46,'primary','↵')
        elif self.phase in ('playing','paused'):
            app.button('balance_pause','Pausar' if self.phase=='playing' else 'Continuar',x,585,235,46,'normal','Espacio')
            app.button('balance_retry','Reintentar',952,585,248,46,'normal','R')
        else:
            app.button('balance_retry','Reintentar',x,585,235,46,'primary','R')
