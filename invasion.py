"""Arcade de rescate con un campo eléctrico común y el motor de gotas del banco."""
from functools import lru_cache
import pygame as pg
from native_render import raster_cache, Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import Drop, GAP_MIN, HZ, Lab
from visual import AMBER, DIM, LINE, MUTED, PANEL, RED, SEA, SKY, TEXT, rect, rule, txt

# x e y iniciales en mm, radio en µm, carga en unidades de e, objetivo de rescate.
WAVES = (
    (7, ((-1.95,2.85,.76,-2,False), (0,.46,.70,2,True), (1.95,2.55,.78,2,False))),
    (10, ((-2.65,2.6,.68,3,False), (-1.3,.55,.70,2,True), (0,1.8,.78,2,False),
          (1.3,3.42,.70,-2,True), (2.65,2.7,.82,-3,False))),
    (12, ((-2.85,2.75,.82,-3,False), (-1.9,.42,.70,2,True), (-.95,2.8,.78,2,False),
          (0,2.25,.76,2,True), (.95,1.3,.68,3,False), (1.9,3.5,.70,-2,True),
          (2.85,2.55,.82,-3,False))),
)
SPEED = 2
VOLTAGE = 800
BOARD = pg.Rect(52,237,750,384)


@raster_cache(maxsize=4)
def sprite(positive, frame):
    """Silueta de gota en píxeles con el signo grabado en la parte iluminada."""
    s=raster_surface(pg, (32,36),pg.SRCALPHA)
    color=AMBER if positive else SKY
    shape=((13,1),(19,1),(19,5),(22,5),(22,10),(26,10),(26,14),(29,14),
           (29,26),(25,26),(25,30),(7,30),(7,26),(3,26),(3,14),(6,14),(6,10),(10,10),(10,5),(13,5))
    draw.polygon(s,color,shape)
    for x in (6,21):
        draw.rect(s,color,(x+(2 if frame else 0),30,5,3 if frame else 5))
    draw.rect(s,(41,47,49),(9,18,14,3))
    if positive:draw.rect(s,(41,47,49),(15,13,3,13))
    draw.rect(s,TEXT,(10,11,3,4))
    return s


class Invasion:
    def __init__(self):
        self.wave=0
        self.score=0
        self.prepare()

    def prepare(self):
        self.duration, specs=WAVES[self.wave]
        self.lab=lab=Lab(250+self.wave)
        lab.set_gap(GAP_MIN)
        lab.brown=False
        lab.volts=VOLTAGE
        self.targets=set()
        for i,(x,y,r,n,marked) in enumerate(specs,1):
            lab.drops[i]=Drop(i,x*.001,y*.001,r*1e-6,'Mineral',n,lab.focus,0)
            lab.live.append(i)
            if marked:self.targets.add(i)
        lab.observe(False)
        self.phase='ready'
        self.impacts={}
        self.lost_id=None

    def command(self, sign):
        if self.phase not in ('ready','playing'):return
        if sign:self.lab.change('sign',sign)
        self.lab.change('field',bool(sign))

    def step(self):
        if self.phase!='playing':return
        lab=self.lab
        for _ in range(SPEED):
            before=len(lab.events)
            lab.step()
            for event in lab.events[before:]:
                if event['event']=='contacto':
                    self.impacts[event['id']]=lab.tick
                    if event['id'] in self.targets:self.lost_id=event['id']
            if self.lost_id is not None:
                self.phase='lost'
                return
            if lab.tick>=self.duration*HZ*SPEED:
                self.score+=100*len(self.targets)
                self.phase='won' if self.wave+1==len(WAVES) else 'cleared'
                return

    def next_wave(self):
        if self.phase=='cleared':
            self.wave+=1
            self.prepare()

    def draw(self,app):
        s=app.s
        rect(s,(0,0,1280,68),PANEL)
        txt(s,'MILLIKAN',44,15,26,TEXT,'serif')
        txt(s,'RETOS   /   ARCADE',232,24,14,AMBER,'mono')
        app.button('challenge_back','Volver a retos',1037,15,199,38,'plain','Esc')
        txt(s,'Invasión de gotas',47,82,42,TEXT,'serif')
        txt(s,'Mantén las gotas marcadas entre las placas hasta que termine la cuenta.',50,145,18,MUTED)
        txt(s,f'OLEADA  {self.wave+1:02} / 03',54,201,16,TEXT,'mono')
        txt(s,f'{self.score:04} PTS',800,201,16,AMBER,'mono','right')
        self.draw_board(s)
        txt(s,'Marcas verdes = objetivos     ·     + y − indican el signo de cada gota',54,650,14,MUTED,'mono')
        rect(s,(842,192,389,490),PANEL,12)
        x=863
        left=max(0.,self.duration-self.lab.tick/(SPEED*HZ))
        txt(s,'Tiempo de oleada',x,213,18,TEXT)
        txt(s,f'{left:04.1f} s',x,242,36,SEA,'mono')
        rule(s,(x,303),(1207,303))
        voltage=self.lab.voltage
        desc='↑ hacia arriba' if voltage>0 else '↓ hacia abajo' if voltage<0 else 'apagado'
        txt(s,'Campo '+desc,x,319,19,TEXT)
        txt(s,f'{voltage:+d} V     ·     4.00 mm',x,354,15,MUTED,'mono')
        if self.phase in ('ready','playing'):
            for j,(sign,label,hotkey) in enumerate(((1,'Arriba','↑'),(-1,'Abajo','↓'),(0,'Apagar','F'))):
                app.button(('arc_field',sign),label,x+j*117,394,108,38,'on' if voltage==sign*VOLTAGE else 'normal',hotkey if sign else None)
        states={'ready':('Preparada','El campo actúa sobre todas las gotas.'),
                'playing':('Rescate en curso','P invierte la polaridad. F conmuta el campo.'),
                'paused':('En pausa','El reloj de la oleada está detenido.'),
                'cleared':('Oleada superada',f'{100*len(self.targets)} puntos por el rescate.'),
                'won':('Rescate completo','Sobreviviste a las tres oleadas.'),
                'lost':('Objetivo perdido','Una gota marcada tocó una placa.')}
        title,hint=states[self.phase]
        txt(s,title,x,461,24,RED if self.phase=='lost' else SEA,'serif')
        txt(s,hint,x,505,14,MUTED)
        if self.phase in ('ready','playing'):
            txt(s,'El campo empuja las gotas positivas en su',x,537,14,MUTED)
            txt(s,'sentido y las negativas en sentido opuesto.',x,557,14,MUTED)
        label={'ready':'Comenzar oleada','playing':'Pausar','paused':'Continuar','lost':'Reintentar oleada',
               'cleared':'Siguiente oleada','won':'Jugar de nuevo'}[self.phase]
        app.button('arc_main',label,x,612,345,43,'normal' if self.phase=='playing' else 'primary',
                   'Espacio' if self.phase in ('playing','paused') else '↵')

    def draw_board(self,s):
        box=BOARD
        rect(s,box,(10,21,29),7)
        for x in range(box.x+24,box.right,30):
            for y in range(box.y+18,box.bottom,30):
                s.set_at((x,y),(32,47,54))
        lab=self.lab
        top,btm=box.y+17,box.bottom-17
        for y,direction in ((top,-1),(btm,1)):
            pole=direction*lab.sign if lab.field else 0
            color=AMBER if pole>0 else SKY if pole<0 else DIM
            draw.line(s,color,(box.x+38,y),(box.right-14,y),3)
            txt(s,'+' if pole>0 else '−' if pole<0 else '·',box.x+13,y-11,17,color,'bold')
        scale=(btm-top)/lab.gap
        for d in lab.drops.values():
            x=round(box.centerx+d.x*scale)
            y=round(btm-d.y*scale)
            if not d.alive:
                age=lab.tick-self.impacts.get(d.id,lab.tick)
                if age<HZ or d.id==self.lost_id:
                    for dx in (-1,1):
                        rule(s,(x-7,y-7*dx),(x+7,y+7*dx),RED)
                continue
            icon=sprite(d.n>0,(lab.tick//22)%2)
            s.blit(icon,icon.get_rect(center=(x,y)))
            if d.id in self.targets:
                for dx in (-1,1):
                    for dy in (-1,1):
                        px,py=x+dx*22,y+dy*22
                        draw.lines(s,SEA,False,[(px-6*dx,py),(px,py),(px,py-6*dy)],2)
