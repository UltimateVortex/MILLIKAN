"""Observación ciega de un cambio de carga bajo campo uniforme."""
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import Drop, HZ, Lab, PX
from visual import AMBER, DIM, LINE, MUTED, PANEL, SEA, SKY, TEXT, rect, rule, txt


COLORS = {1: AMBER, 2: SEA, 3: SKY}
DURATION = 10
SAMPLE_TICKS = HZ // 10
END = DURATION * HZ
TOLERANCE = HZ // 2


class IntruderChallenge:
    def __init__(self, seed=None):
        self.lab = lab = Lab(seed)
        lab.field = True
        lab.volts = 470
        lab.brown = False
        lab.center = lab.gap / 2
        self.target = lab.rng.randint(1, 3)
        self.switch_tick = lab.rng.randint(30, 70) * SAMPLE_TICKS
        self.delta = lab.rng.choice((-1, 1))
        radii = [.76e-6, .80e-6, .84e-6]
        lab.rng.shuffle(radii)
        for i, radius in enumerate(radii, 1):
            drop = Drop(i, (i-2)*.00042, lab.center+(i-2)*.00018,
                        radius, 'Mineral', 2, lab.focus, 0)
            lab.drops[i] = drop
            lab.live.append(i)
        lab.observe(False)
        self.frames = [dict(lab.visible)]
        self.phase = 'ready'
        self.choice = None
        self.mark = None

    def step(self):
        if self.phase != 'playing':
            return
        lab = self.lab
        if lab.tick == self.switch_tick:
            drop = lab.drops[self.target]
            lab.set_charge(drop, drop.n+self.delta, fuente='reto')
        lab.step()
        if lab.tick % SAMPLE_TICKS == 0:
            self.frames.append(dict(lab.visible))
        if lab.tick == END:
            self.phase = 'review'

    def seek(self, fraction):
        if self.phase == 'review':
            self.mark = round(max(0.,min(1.,fraction))*DURATION*10)*SAMPLE_TICKS

    @property
    def correct(self):
        return self.choice == self.target and self.mark is not None and abs(self.mark-self.switch_tick) <= TOLERANCE

    def submit(self):
        if self.phase == 'review' and self.choice is not None and self.mark is not None:
            self.phase = 'result'

    def draw(self, app):
        s = app.s
        rect(s,(0,0,1280,68),PANEL)
        txt(s,'MILLIKAN',44,15,26,TEXT,'serif')
        rule(s,(208,21),(208,49),LINE)
        txt(s,'RETOS',228,24,14,AMBER,'mono')
        app.button('challenge_back','Volver a retos',1037,15,199,38,'plain','Esc')
        txt(s,'Gota intrusa',47,82,42,TEXT,'serif')
        txt(s,'El voltaje permanece fijo. Identifica qué gota cambia de velocidad y en qué instante.',50,144,17,MUTED)
        cx, cy = 315, 429
        s.blit(app.art.scope,(cx-251,cy-251))
        points = self.lab.visible if self.mark is None else self.frames[self.mark//SAMPLE_TICKS]
        for i,(dx,dy) in points.items():
            pos = cx+dx, cy+dy
            app.art.drop(s,pos,1.,self.lab.drops[i].r)
            draw.circle(s,COLORS[i],pos,10 if self.choice==i else 7,1)
            txt(s,str(i),pos[0]+13,pos[1]-10,14,COLORS[i],'bold')
        tick = self.lab.tick if self.mark is None else self.mark
        txt(s,f'{tick/HZ:04.1f} s     +470 V     ↑ 58.8 kV/m',cx,678,15,MUTED,'mono','center')

        rect(s,(599,189,634,494),PANEL,12)
        txt(s,'Altura respecto al centro (mm)',623,208,19,TEXT)
        self.draw_graph(app)
        if self.phase in ('ready','playing','paused'):
            for i in COLORS:
                txt(s,f'● Gota {i}',632+(i-1)*126,484,16,COLORS[i])
            if self.phase == 'ready':
                txt(s,'Observa 10 segundos. Después podrás recorrer la toma.',624,542,17,MUTED)
                app.button('intruder_start','Comenzar',624,603,250,45,'primary','↵')
            else:
                status = 'En pausa' if self.phase=='paused' else 'Observando'
                txt(s,f'{status}    {self.lab.tick/HZ:04.1f} / 10.0 s',624,541,18,TEXT,'mono')
                app.button('intruder_pause','Continuar' if self.phase=='paused' else 'Pausar',624,603,250,45,'normal','Espacio')
            return
        if self.phase == 'result':
            heading = 'Identificación correcta' if self.correct else (
                'Gota correcta · revisa el instante' if self.choice==self.target else 'Revisa la gota elegida')
            txt(s,heading,624,490,23,SEA if self.correct else AMBER,'serif')
            txt(s,f'Tu respuesta     Gota {self.choice} a los {self.mark/HZ:.1f} s',624,530,16,TEXT,'mono')
            charge = '+e' if self.delta>0 else '−e'
            txt(s,f'Cambio real      Gota {self.target} a los {self.switch_tick/HZ:.1f} s   (Δq = {charge})',624,561,15,MUTED,'mono')
            app.button('intruder_new','Nuevo caso',624,610,245,43,'primary','↵')
            return
        for i in COLORS:
            app.button(('suspect',i),f'Gota {i}',624+(i-1)*138,483,126,34,'on' if self.choice==i else 'normal',str(i))
        label = 'Elige el instante en la gráfica' if self.mark is None else f'Instante marcado    {self.mark/HZ:.1f} s'
        txt(s,label,624,537,17,TEXT)
        txt(s,'Margen de acierto ±0.5 s',624,571,14,MUTED)
        if self.choice is not None and self.mark is not None:
            app.button('intruder_submit','Comprobar',624,610,245,43,'primary','↵')

    def draw_graph(self, app):
        s=app.s
        x,y,w,h=694,253,500,183
        # Escala común en saltos de 0.20 mm para que el quiebre sea legible en el ocular pequeño.
        extent=max(abs(dy) for frame in self.frames for _,dy in frame.values())/PX*1000
        bound=.2 if extent<=.195 else .4 if extent<=.39 else .6
        for j in range(5):
            py=y+j*h/4
            rule(s,(x,py),(x+w,py),LINE)
            txt(s,f'{bound*(1-j/2):+.2f}',x-9,py-8,12,MUTED,'mono','right')
        for second in range(0,DURATION+1,2):
            px=x+w*second/DURATION
            txt(s,str(second),px,y+h+7,12,MUTED,'mono','center')
        txt(s,'t (s)',x+w-3,y+h+21,12,DIM,'mono','right')
        for i,color in COLORS.items():
            path=[(x+j*w/(DURATION*10), y+h*(.5+frame[i][1]*1000/(2*PX*bound)))
                  for j,frame in enumerate(self.frames) if i in frame]
            if len(path)>1:
                draw.aalines(s,color,False,path)
            if path:
                # Las etiquetas al inicio permanecen separadas incluso si dos trayectorias se cruzan.
                txt(s,str(i),x+3,path[0][1]-17,13,color,'bold')
        if self.mark is not None:
            px=x+w*self.mark/END
            draw.line(s,TEXT,(px,y),(px,y+h))
        if self.phase=='result':
            px=x+w*self.switch_tick/END
            for dy in range(0,h,10):
                draw.line(s,AMBER,(px,y+dy),(px,y+min(h,dy+5)),2)
        if self.phase=='review':
            app.zone(('slider','intruder_time',x,w),(x-6,y-4,w+12,h+26))
