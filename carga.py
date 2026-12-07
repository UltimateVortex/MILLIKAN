"""Reto de medición de una carga entera a partir de observaciones en el ocular."""
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import Drop, E, HZ, Lab, PX, drag
from visual import AMBER, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, rule, txt


CHARGES = (-3, -2, -1, 1, 2, 3)
VOLTAGES = (0, 400, -400)
LIMIT = 3


class ChargeChallenge:
    def __init__(self, seed=None):
        self.lab = lab = Lab(seed)
        lab.center = lab.gap/2
        lab.brown = False
        radius = lab.rng.uniform(.68e-6,.90e-6)
        self.drop = Drop(1,-.00018,lab.center,radius,'Mineral',lab.rng.choice(CHARGES),lab.focus,0)
        lab.drops[1] = self.drop
        lab.live.append(1)
        lab.observe(False)
        lab.select(1)
        self.phase = 'plan'
        self.voltage = 0
        self.method = None
        self.start_tick = 0
        self.answer = None
        self.hint = ''

    @property
    def elapsed(self):
        return self.lab.tick-self.start_tick

    def begin(self, method):
        if self.phase!='plan' or len(self.lab.readings)>=LIMIT or self.method not in (None,method):
            return
        lab=self.lab
        self.method=method
        lab.change('center',self.drop.y)
        lab.change('volts',abs(self.voltage))
        lab.change('sign',-1 if self.voltage<0 else 1)
        lab.change('field',self.voltage!=0)
        lab.begin(method)
        self.start_tick=lab.tick
        self.phase='playing'
        self.hint=''

    def finish(self):
        if self.phase!='playing':
            return
        if self.elapsed < 3*HZ//2:
            self.hint='Deja transcurrir al menos 1.5 s.'
            return
        self.lab.finish()
        self.phase='plan'
        self.hint=''

    def step(self):
        if self.phase=='playing':
            self.lab.step()
            if self.elapsed>=3*HZ:
                self.finish()

    def submit(self):
        if self.phase=='plan' and len(self.lab.readings)>=2 and self.answer in CHARGES:
            self.phase='result'

    def draw(self, app):
        s,lab=app.s,self.lab
        rect(s,(0,0,1280,68),PANEL)
        txt(s,'MILLIKAN',44,15,26,TEXT,'serif')
        rule(s,(208,21),(208,49),LINE)
        txt(s,'RETOS',228,24,14,AMBER,'mono')
        app.button('challenge_back','Volver a retos',1037,15,199,38,'plain','Esc')
        txt(s,'Carga desconocida',47,80,40,TEXT,'serif')
        txt(s,'Determina el signo y el número de cargas elementales con un máximo de tres mediciones.',49,139,17,MUTED)
        cx,cy=303,423
        s.blit(app.art.scope,(cx-251,cy-251))
        dx,dy=lab.project(self.drop)
        draw.circle(s,SEA,(cx+dx,cy+dy),9,1)
        app.art.drop(s,(cx+dx,cy+dy),1.,self.drop.r)
        txt(s,'0.20 mm / división     ·     Aire estándar',cx,678,13,MUTED,'mono','center')
        rect(s,(583,176,650,520),PANEL,12)
        x=607
        rows=lab.readings
        txt(s,f'Cuaderno del reto    {len(rows)} / {LIMIT}',x,194,22,TEXT,'serif')
        for xx,label in ((x,'Tensión'),(749,'Método'),(912,'Δt (s)'),(1020,'vᵧ (µm/s)')):
            txt(s,label,xx,239,14,MUTED)
        rule(s,(x,264),(1207,264))
        for j,row in enumerate(rows):
            y=273+j*24
            values=(f"{row['V']:+d} V",row['method'],f"{row['t1_s']-row['t0_s']:.2f}",f"{row['v_m_s']*1e6:+.2f}")
            for xx,value in zip((x,749,912,1020),values):
                txt(s,value,xx,y,15,TEXT,'mono')
        if not rows:
            txt(s,'Elige la tensión y empieza el primer tramo.',x,282,16,MUTED)
        rule(s,(x,349),(1207,349))
        results=lab.results()
        estimate=results[0] if results else None
        if self.phase=='result':
            won=self.answer==self.drop.n
            txt(s,'Carga identificada' if won else 'Resultado de la medición',x,370,26,SEA if won else AMBER,'serif')
            txt(s,f'Tu respuesta   {self.answer:+d}e      Carga real   {self.drop.n:+d}e',x,423,18,TEXT,'mono')
            if estimate and estimate['q_C'] is not None:
                txt(s,f"Ajuste de tus lecturas   q/e = {estimate['q_C']/E:+.2f}",x,475,17,SEA,'mono')
                txt(s,f"Radio inferido   {estimate['r_m']*1e6:.3f} µm",x,510,16,MUTED,'mono')
            else:
                txt(s,'Para calcular q con este método, mide a 0 V y con campo.',x,474,16,MUTED)
            app.button('charge_new','Nuevo caso',x,615,230,42,'primary','↵')
            return
        if self.phase in ('playing','paused'):
            elapsed=self.elapsed/HZ
            txt(s,f"{'En pausa' if self.phase=='paused' else 'Midiendo'}    {self.voltage:+d} V    {elapsed:.2f} s",x,375,23,TEXT,'mono')
            rect(s,(x,429,573,5),LINE,3)
            width=round(573*self.elapsed/(3*HZ))
            if width:rect(s,(x,429,width,5),SEA,3)
            txt(s,self.hint or 'Puedes cerrar desde 1.5 s. El tramo termina a los 3 s.',x,466,16,MUTED)
            if self.phase=='playing':
                app.button('charge_finish','Terminar medición',x,558,267,42,'primary','M' if self.method=='Manual' else 'G')
            app.button('charge_pause','Continuar' if self.phase=='paused' else 'Pausar',904,558,267,42,'normal','Espacio')
            return

        if len(rows)<LIMIT:
            for j,v in enumerate(VOLTAGES):
                app.button(('charge_voltage',v),f'{v:+d} V' if v else 'Sin campo',x+j*158,365,146,35,'on' if self.voltage==v else 'normal')
            for j,(method,label,key) in enumerate((('Manual','Medir con cronómetro','M'),('Asistido','Medir por ajuste','G'))):
                if self.method in (None,method):
                    app.button(('charge_measure',method),label,x+j*286,413,270,38,'normal',key)
        else:
            txt(s,'Has usado los tres tramos. Elige tu carga.',x,381,19,TEXT)
        if estimate:
            unit=E*400/(lab.gap*drag(estimate['r_m'],lab.air))*1e6
            txt(s,f'Con +400 V, cada +e cambia vᵧ en +{unit:.1f} µm/s',x,475,16,SEA)
            txt(s,'respecto a la caída sin campo. A −400 V se invierte el cambio.',x,501,15,MUTED)
        else:
            txt(s,'La caída a 0 V permite estimar el radio. Con campo,',x,475,16,MUTED)
            txt(s,'el cambio de velocidad permite deducir la carga.',x,501,16,MUTED)
        if len(rows)>=2:
            for j,n in enumerate(CHARGES):
                app.button(('charge_answer',n),f'{n:+d}e',x+j*95,552,80,35,'on' if n==self.answer else 'normal')
            if self.answer is not None:
                app.button('charge_submit','Comprobar',x,615,230,42,'primary','↵')
        else:
            txt(s,'Podrás responder después de dos tramos.',x,563,15,DIM)
            if not rows:
                txt(s,'El primer tramo fija el método para toda la ronda.',x,594,15,MUTED)
