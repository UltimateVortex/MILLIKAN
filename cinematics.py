"""Camera direction in simulation ticks. Geometry refers to the 1200 × 675 bench.

Todo el dibujo es función pura del reloj de la simulación (los ticks), de una semilla propia y, solo para leer, de la
posición de las gotas medidas: pausar, reanudar o reabrir la sesión no cambia nada y nada de aquí altera el estado físico.

Plano a plano (segundos desde que se suelta el bulbo). Paso 24: el recorrido sigue el camino del aceite.
  0.00 – 0.80   1 · Banco. El bulbo se relaja, el pulso sube por el tubo y la cámara termina sobre la boquilla.
  0.80 – 1.90   2 · Boquilla. CORTE POR COINCIDENCIA: empieza con la boquilla en el mismo punto del cuadro y a la misma
                escala con que terminó el plano 1; la cámara sigue entrando. El aceite sale y se rompe en niebla.
  1.90 – 3.10   3 · Orificio. Macro de la placa: las gotas llegan al orificio y la cámara se hunde en él, a oscuras.
  3.10 – 4.40   4 · Haz. Se emerge entre las placas: las gotas salen del orificio y se encienden al cruzar el haz.
  4.40 – 5.15   5 · Ocular. El mundo se apaga, solo quedan las gotas medidas y el iris se cierra sobre el campo del
                ocular, con cada gota medida en el lugar exacto donde la verás al tomar el control.

Iluminación: la lámpara solo alumbra el espacio entre las dos placas (plano 4). Por encima de la placa superior
(planos 2 y 3) las gotas casi no se ven; se encienden al cruzar el haz.
"""
from dataclasses import dataclass
from functools import lru_cache
import math
import random
import pygame as pg
from native_render import raw as raw_surface
from physics import HZ, PX, RIM

@dataclass(frozen=True)
class Shot:
    duration: float
    center: tuple
    zoom: float
    easing: str
    sound: str | None

SHOTS = (
    Shot(.80, (606,115), 3.6, 'smooth', 'spray'),     # 1 banco: el pulso sube por el tubo y la cámara llega a la boquilla
    Shot(1.10, (606,115), 3.6, 'smooth', None),       # 2 boquilla: arranca en la pose en que terminó el plano 1
    Shot(1.20, (595,261), 2.6, 'smooth', None),       # 3 orificio de la placa
    Shot(1.30, (595,200), 2.0, 'smooth', None),       # 4 haz entre placas
    Shot(.75, (595,200), 2.0, 'linear', None),        # 5 hacia el ocular
)
LENGTH = sum(round(s.duration*HZ) for s in SHOTS)
FLASH_TICKS = round(.4*HZ)

def _starts():
    out=[];acc=0
    for s in SHOTS:
        out.append(acc/HZ);acc+=round(s.duration*HZ)
    return tuple(out),acc/HZ
STARTS,TOTAL = _starts()
# Escenas: 0 banco · 1 boquilla · 2 placa (orificio) · 3 cámara (planos 4 y 5 comparten escena: solo cambia el iris)
SCENE_START = (STARTS[0], STARTS[1], STARTS[2], STARTS[3])
SCENE_LEN = (SHOTS[0].duration, SHOTS[1].duration, SHOTS[2].duration, SHOTS[3].duration+SHOTS[4].duration)
XFADE = .20               # s: fundido encadenado entre escenas
CUT = .08                 # s: el corte por coincidencia 1→2 casi no tiene fundido, solo lo justo para suavizar la nitidez
DIVE = .55                # s: al final del plano 3 la cámara se hunde en el orificio
DIVE_ZOOM = 3.6           # acercamiento extra de esa inmersión
PUSH_AT = STARTS[2]+SHOTS[2].duration-DIVE      # compatibilidad: instante en que empieza la inmersión
LETTERBOX = .068          # fracción de alto de cada banda negra

# Corte por coincidencia 1→2. MATCH_POINT es la punta del tubo en el render del banco (coordenadas de 1200×675).
# Al final del plano 1 ese punto está en MOUTH_AT (fracción del cuadro) con el zoom MATCH_ZOOM; el plano 2 dibuja su
# boquilla exactamente ahí y con el mismo grosor de tubo (NOZZLE_SCALE), y la cámara sigue entrando desde esa pose.
MATCH_POINT = (606,115)
MATCH_ZOOM = 3.6
MOUTH_AT = (.34,.36)
NOZZLE_SCALE = .60        # tamaño de la boquilla procedural en el cuadro de partida (tubo ≈ .044 del ancho)
NOZZLE_ANGLE = 35         # grados respecto de la vertical; el tubo del banco entra a ~50–55° bajo la horizontal
NOZZLE_PUSH = .60         # acercamiento adicional del plano 2
# Cierre sobre el ocular, en fracciones del cuadro de la película (824×463 en app.py: ocular centrado en (418,408)
# de la pantalla, el cuadro empieza en (26,166); radio del vidrio 251 px). Si cambias el cuadro, ajusta estas tres.
EYE_AT = (392/824, 242/463)
EYE_R = 251/824
HAND = (1.2, .8)          # s dentro de la escena 4: las gotas medidas empiezan a viajar a su lugar en el ocular y tardan esto
BG = (13,23,27)           # fondo de la interfaz: el iris se cierra sobre ese color

JET = 260                 # gotas finas del chorro
WISPS = 10                # manchas de niebla muy tenues
CHAMBER = 240             # gotas flotando en la cámara (entra una nube pequeña por el orificio, no una tormenta)
LANDING = 70              # gotas decorativas del macro (además de las medidas, hasta 8)
R = 1.5                   # resolución de las escenas procedurales respecto de la pantalla
MARGIN = .15              # margen del mundo alrededor del cuadro, para poder mover la cámara
# Recorrido del aceite por el tubo (coordenadas del banco): manguera, depósito, tubo ascendente y boquilla.
OIL_PATH = ((196,441),(236,424),(250,380),(262,345),(318,336),(323,300),(324,220),(338,140),(395,86),(470,64),(540,78),(588,100),(606,115))

def smooth(t):
    t = min(1., max(0., t))
    return t*t*(3-2*t)

@lru_cache(maxsize=900)
def glow(radius, level):
    """Mancha luminosa para mezcla aditiva. level 1..8 es su intensidad."""
    radius = max(1, radius)
    s = pg.Surface((2*radius+1,)*2)
    k = level/8
    for rr in range(radius, 0, -1):
        u = rr/radius
        v = math.exp(-4.4*u*u)*k
        core = max(0., 1.4*v-.35*k)
        color = (min(255, round(255*v+60*core)), min(255, round(212*v+90*core)), min(255, round(112*v+120*core)))
        pg.draw.circle(s, color, (radius,radius), rr)
    return s

def spot(surface, x, y, radius, level):
    radius = max(1, round(radius))
    level = round(level)
    if level < 1:
        return
    sprite = glow(radius, min(8, level))
    surface.blit(sprite, (round(x)-radius, round(y)-radius), special_flags=pg.BLEND_RGB_ADD)

def soft(surface, x, y, radius, level):
    """Como spot, pero admite intensidades fraccionarias (pasos de 0.25) y redondea el radio a pasos de 3 px para no
    llenar la caché con radios casi iguales. Sirve para brumas muy tenues."""
    radius = max(1, round(radius))
    if radius > 6:
        radius = 3*round(radius/3)
    level = round(level*4)/4
    if level < .25:
        return
    surface.blit(glow(radius, min(8, level)), (round(x)-radius, round(y)-radius), special_flags=pg.BLEND_RGB_ADD)

@lru_cache(maxsize=1)
def vignette(size):
    """Viñeta suave: se calcula en miniatura y se amplía, para no dejar bandas."""
    small=pg.Surface((48,27),pg.SRCALPHA)
    for y in range(27):
        for x in range(48):
            d=math.hypot((x+.5)/48-.5,(y+.5)/27-.5)/.7071
            small.set_at((x,y),(0,0,0,round(165*max(0.,d-.45)**2/.3025)))
    return pg.transform.smoothscale(small,size)

def gradient(size, top, bottom):
    s=pg.Surface(size);h=size[1]
    for y in range(h):
        t=y/max(1,h-1)
        pg.draw.line(s,tuple(round(a+(b-a)*t) for a,b in zip(top,bottom)),(0,y),(size[0],y))
    return s

def bezier(p0,p1,p2,p3,n=70):
    out=[]
    for i in range(n+1):
        t=i/n;m=1-t
        out.append((m**3*p0[0]+3*m*m*t*p1[0]+3*m*t*t*p2[0]+t**3*p3[0],
                    m**3*p0[1]+3*m*m*t*p1[1]+3*m*t*t*p2[1]+t**3*p3[1]))
    return out

def strip(surface, pts, widths, ramp, n=30):
    """Cilindro visto de lado: líneas paralelas a la directriz, cada una con el tono que da la rampa de luz."""
    normals=[]
    for i in range(len(pts)):
        a=pts[max(0,i-1)];b=pts[min(len(pts)-1,i+1)]
        dx,dy=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dy) or 1
        normals.append((-dy/l,dx/l))
    thick=math.ceil(max(widths)/n)+2
    for k in range(n):
        f=-1+2*(k+.5)/n
        line=[(p[0]+nx*f*w/2,p[1]+ny*f*w/2) for p,(nx,ny),w in zip(pts,normals,widths)]
        pg.draw.lines(surface,ramp(f),False,line,thick)

def brass(f):
    """Rampa de latón: luz clave arriba a la izquierda, reflejo verdoso del banco en el borde opuesto."""
    key=.20+.80*math.exp(-((f+.45)/.30)**2)
    rim=.26*math.exp(-((f-.80)/.14)**2)
    spec=math.exp(-((f+.52)/.07)**2)
    i=key+rim
    return (min(255,round(232*i+90*spec)),min(255,round(158*i+80*spec)),min(255,round(84*i+60*spec+34*rim)))

def steel(f):
    key=.18+.82*math.exp(-((f+.40)/.34)**2)
    rim=.30*math.exp(-((f-.78)/.16)**2)
    i=key+rim
    return (round(70*i+8),round(98*i+12),round(104*i+14))



class Director:
    def __init__(self):
        self.start=None
        self.count=0
        self.radii=()
        self.ids=()
        self.jet=()
        self.wisps=()
        self.chamber=()
        self.emerge=()
        self.landing=()
        self.plates={}
        self.bases={}

    def begin(self,tick,count,radii=(),ids=()):
        self.start=tick
        self.count=min(count,8)
        self.radii=tuple(radii[:self.count])
        self.ids=tuple(ids[:self.count])      # gotas medidas: el cierre sobre el ocular lee dónde estarán en el vidrio
        rng=random.Random(tick*2654435761 % 2**32)       # semilla propia: independiente de la física
        # Chorro: (emisión, desvío angular, velocidad, tamaño, vida, fase). Las primeras salen más rápidas.
        jet=[]
        for _ in range(JET):
            te=min(.95,.08+abs(rng.gauss(0,.24)))
            jet.append((te, rng.gauss(0,.24), rng.uniform(260,1000)*(1.12-.45*te), rng.uniform(.7,2.0),
                        rng.uniform(1.0,1.6), rng.uniform(0,6.28)))
        self.jet=tuple(jet)
        # Manchas de niebla: (emisión, desvío, velocidad, radio inicial, radio final, fase)
        self.wisps=tuple((rng.uniform(.16,.60), rng.gauss(0,.20), rng.uniform(320,820), rng.uniform(24,38),
                          rng.uniform(70,110), rng.uniform(0,6.28)) for _ in range(WISPS))
        # Cámara: (x, y, profundidad 0..1, velocidad de caída px/s, amplitud, frecuencia, fase, tamaño, ¿medida?)
        # Las primeras `count` son las gotas medidas: algo más grandes y brillantes, cerca del haz de la lámpara.
        # `emerge` va en paralelo: (instante en que sale del orificio, duración del recorrido hasta su lugar).
        ch=[];em=[]
        for i in range(self.count):
            r=self.radii[i] if i<len(self.radii) else .7e-6
            ch.append((rng.gauss(.5,.055), rng.uniform(.40,.62), rng.uniform(.45,.8), rng.uniform(34,52),
                       rng.uniform(3,7), rng.uniform(.5,1.1), rng.uniform(0,6.28), 1.6+r/1e-6*1.5, True))
            em.append((.10+.05*i, rng.uniform(.70,.90)))
        for _ in range(CHAMBER):
            u=rng.random()**1.25
            y=.10+.82*u
            spread=.05+.20*u
            z=rng.random()
            ch.append((rng.gauss(.5,spread), y, z, 22+42*z+rng.uniform(-6,6), rng.uniform(3,9),
                       rng.uniform(.4,1.2), rng.uniform(0,6.28), .8+2.2*z**1.3, False))
            em.append((rng.uniform(.10,.95), rng.uniform(.80,1.30)))
        self.chamber=tuple(ch)
        self.emerge=tuple(em)
        # Macro: posición normalizada sobre la elipse de la placa (u,v), tamaño, inicio, duración, ¿entra por el orificio?
        # Las medidas llegan ya en camino (inicio negativo): la niebla del plano 2 sigue cayendo, no empieza de cero.
        macro=[]
        for i in range(self.count):
            macro.append((rng.uniform(-.05,.05), rng.uniform(-.05,.05), 1.9+rng.uniform(0,1.2), -.35+.06*i, rng.uniform(.80,1.0), True))
        for _ in range(LANDING):
            while True:
                u,v=rng.uniform(-1,1),rng.uniform(-1,1)
                if u*u+v*v<=.8 and (abs(u)>.09 or abs(v)>.2):break
            macro.append((u, v, rng.uniform(1.2,2.9), rng.uniform(-.30,.55), rng.uniform(.85,1.35), False))
        self.landing=tuple(macro)


    def sample(self,tick):
        elapsed=(tick-self.start)/HZ
        center,zoom=(600,337.5),1.
        for index,shot in enumerate(SHOTS):
            if elapsed <= shot.duration or index==len(SHOTS)-1:
                t=min(1.,max(0.,elapsed/shot.duration))
                u=t*t*(3-2*t) if shot.easing=='smooth' else t
                cx,cy=[a+(b-a)*u for a,b in zip(center,shot.center)]
                z=zoom+(shot.zoom-zoom)*u
                return index,t,(cx,cy),z
            elapsed-=shot.duration
            center,zoom=shot.center,shot.zoom


    # ------------------------------------------------------------------ plano 1 · banco
    def bench_camera(self,lt,sw,sh):
        """Cámara del plano 1: del banco entero a la boquilla, en una curva suave. Termina en la pose del corte."""
        crop_h=sh/MATCH_ZOOM
        end=(MATCH_POINT[0]+(.5-MOUTH_AT[0])*sw/MATCH_ZOOM, MATCH_POINT[1]+(.5-MOUTH_AT[1])*crop_h, math.log(MATCH_ZOOM))
        start=(sw/2,sh/2,0.)
        mid=(sw*.36,sh*.35,math.log(1.9))              # el camino pasa por el tubo: se ve el pulso subir
        e=smooth(lt/SHOTS[0].duration)
        a,b,c=(1-e)**2,2*e*(1-e),e*e
        cx,cy,lz=(a*start[i]+b*mid[i]+c*end[i] for i in range(3))
        return cx,cy,math.exp(lz)

    def bench_crop(self,lt,sw,sh):
        cx,cy,z=self.bench_camera(lt,sw,sh)
        crop=pg.Rect(0,0,round(sw/z),round(sh/z))
        crop.center=(round(cx),round(cy));crop.clamp_ip(pg.Rect(0,0,sw,sh))
        return crop

    def bench_mouth(self,size,scene=(1200,675)):
        """Dónde cae la punta del tubo en pantalla en el último instante del plano 1 (para probar el corte)."""
        crop=self.bench_crop(SHOTS[0].duration,*scene)
        return (MATCH_POINT[0]-crop.x)*size[0]/crop.w,(MATCH_POINT[1]-crop.y)*size[1]/crop.h

    def bench(self,surface,art,lab,lt):
        """La foto del banco con el aceite subiendo por el tubo. Aquí no hay niebla: llega en el plano siguiente."""
        d0=SHOTS[0].duration
        scene=art.apparatus(lab,show_live=False)
        sw,sh=scene.get_size()
        crop=self.bench_crop(lt,sw,sh)
        surface.blit(pg.transform.smoothscale(raw_surface(scene.subsurface(crop)),surface.get_size()),(0,0))
        W,H=surface.get_size();sx,sy=W/crop.w,H/crop.h
        to_screen=lambda x,y:((x-crop.x)*sx,(y-crop.y)*sy)
        # pulso de aceite: cabeza brillante con cola que se apaga
        lengths=[0.]
        for a,b in zip(OIL_PATH,OIL_PATH[1:]):lengths.append(lengths[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
        total=lengths[-1]
        def along(s):
            s=min(total,max(0.,s))
            for i in range(1,len(lengths)):
                if s<=lengths[i]:
                    f=(s-lengths[i-1])/(lengths[i]-lengths[i-1]) if lengths[i]>lengths[i-1] else 0
                    a,b=OIL_PATH[i-1],OIL_PATH[i]
                    return a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f
            return OIL_PATH[-1]
        run=smooth((lt-.04)/(d0-.12))
        head=run*total
        if 0<run<1.0 or lt>d0-.10:
            for back in range(14):
                sp=head-back*9
                if sp<0:break
                x,y=to_screen(*along(sp))
                spot(surface,x,y,(15-back*.7)*sx,(7-back*.45)*(1-.04*back))
        k=smooth((lt-(d0-.14))/.14)
        if k>0:                                            # llega a la boquilla: el chorro nace en el plano siguiente
            nx,ny=to_screen(*OIL_PATH[-1])
            spot(surface,nx,ny,34*sx,8*k)


    # ------------------------------------------------------------------ plano 2 · boquilla
    def base_nozzle(self,size):
        key=('nozzle',size)
        if key in self.bases:return self.bases[key]
        W,H=size
        ox,oy=-MARGIN*W,-MARGIN*H
        bw,bh=round(W*(1+2*MARGIN)*R),round(H*(1+2*MARGIN)*R)
        s=gradient((bw,bh),(5,11,14),(13,26,31))
        W_=lambda x,y:((x-ox)*R,(y-oy)*R)
        u=NOZZLE_SCALE*W                                   # unidad de tamaño de la boquilla
        ang=math.radians(NOZZLE_ANGLE);d=(math.sin(ang),math.cos(ang))
        mouth=(MOUTH_AT[0]*W,MOUTH_AT[1]*H)                # aquí cae la punta del tubo al terminar el plano 1
        tip=(mouth[0]+d[0]*.045*u,mouth[1]+d[1]*.045*u)
        body=(tip[0]-d[0]*.095*u,tip[1]-d[1]*.095*u)
        feed=(body[0]-d[0]*.16*u,body[1]-d[1]*.16*u)
        # el tubo entra por la izquierda, casi horizontal, como en el banco, y se curva hacia la boquilla
        pts=bezier((-.10*W,mouth[1]-.22*H),(.10*W,mouth[1]-.26*H),feed,body)
        widths=[(.074-.012*i/70)*u*R for i in range(71)]
        strip(s,[W_(*p) for p in pts],widths,brass,34)
        collar=[W_(body[0]-d[0]*.014*u+d[0]*.046*u*i/10,body[1]-d[1]*.014*u+d[1]*.046*u*i/10) for i in range(11)]
        strip(s,collar,[.084*u*R]*11,brass,34)                # anillo de latón
        tipbody=[W_(body[0]+d[0]*(.05*u)*i/12,body[1]+d[1]*(.05*u)*i/12) for i in range(13)]
        strip(s,tipbody,[(.060-.024*i/12)*u*R for i in range(13)],steel,26)   # boquilla de acero que se estrecha
        tx,ty=W_(*mouth)
        rx=.018*u*R
        orifice=[]
        for j in range(24):                                  # cara oblicua de la boquilla, con el orificio al centro
            a=j/24*6.2832
            px,py=math.cos(a)*rx,math.sin(a)*rx*.38
            orifice.append((tx+px*math.cos(ang)-py*math.sin(ang),ty+px*math.sin(ang)*-1+py*math.cos(ang)))
        pg.draw.polygon(s,(26,36,38),orifice)
        pg.draw.polygon(s,(120,150,152),orifice,max(1,round(2*R/1.5)))
        inner=[(tx+(x-tx)*.42,ty+(y-ty)*.42) for x,y in orifice]
        pg.draw.polygon(s,(3,5,6),inner)
        self.bases[key]=(s,ox,oy,tip,d,mouth)
        return self.bases[key]

    def nozzle(self,surface,lt):
        W,H=surface.get_size()
        base,ox,oy,_,d,mouth=self.base_nozzle((W,H))
        u=smooth(lt/(SHOTS[1].duration+XFADE))
        zf=1.0+NOZZLE_PUSH*u                                  # arranca a escala 1: la de la última toma del banco
        mx,my=mouth
        px,py=W*(MOUTH_AT[0]-.04*u),H*(MOUTH_AT[1]-.02*u)     # la boquilla se corre un poco para dar sitio al chorro
        rect=pg.Rect(round((mx-px/zf-ox)*R),round((my-py/zf-oy)*R),round(W/zf*R),round(H/zf*R))
        rect.clamp_ip(base.get_rect())
        surface.blit(pg.transform.smoothscale(base.subsurface(rect),(W,H)),(0,0))
        to_screen=lambda x,y:((x-mx)*zf+px,(y-my)*zf+py)

        axis=math.atan2(d[0],d[1])
        # destello de salida
        # niebla muy tenue: manchas grandes que crecen con el frente del chorro
        k=2.6
        for te,ang,v0,r0,r1,ph in self.wisps:
            tt=lt-te
            if tt<0 or tt>1.4:continue
            s=v0*(1-math.exp(-k*tt))/k*.85
            a=axis+ang
            x=mx+math.sin(a)*s+math.sin(tt*2+ph)*4
            y=my+math.cos(a)*s+16*tt*tt
            f=min(1.,tt/.25)*min(1.,(1.4-tt)/.7)
            r=(r0+(r1-r0)*smooth(tt/1.0))*zf
            sx,sy=to_screen(x,y)
            pass
        # núcleo denso del chorro: sale a presión y se rompe casi enseguida
        if lt<.50:
            fade=(1-lt/.50)**1.5
            length=min(1.,lt/.05)*(46+34*min(1.,lt/.12))
            for i in range(14):
                s=length*i/13
                x,y=to_screen(mx+math.sin(axis)*s,my+math.cos(axis)*s)
                spot(surface,x,y,(5+s*.12)*zf,max(1,3.4-i*.16)*fade)
        # gotas finas: salen rápido, frenan por la resistencia del aire y después flotan hacia abajo
        for te,ang,v0,size,life,ph in self.jet:
            tt=lt-te
            if tt<0 or tt>life:continue
            s=v0*(1-math.exp(-k*tt))/k
            a=axis+ang
            x=mx+math.sin(a)*s+math.sin(tt*5+ph)*2.2*min(1.,tt)
            y=my+math.cos(a)*s+26*tt**1.5
            fade=min(1.,tt/.05)*min(1.,(life-tt)/(life*.45))
            sx,sy=to_screen(x,y)
            if tt<.07:                                       # estela corta mientras sale rápido
                bx,by=to_screen(x-math.sin(a)*v0*.022,y-math.cos(a)*v0*.022)
                pg.draw.aaline(surface,(round(52*fade),round(40*fade),round(20*fade)),(bx,by),(sx,sy))
            spot(surface,sx,sy,max(2.,(size+.8)*zf*1.25),2*fade)
            spot(surface,sx,sy,max(1.,size*.5*zf),2*fade)       # fuera de la cámara no hay lámpara: solo un rastro apenas visible

    # ------------------------------------------------------------------ plano 4 · haz entre placas
    def base_chamber(self,size):
        key=('chamber',size)
        if key in self.bases:return self.bases[key]
        W,H=size
        ox,oy=-MARGIN*W,-MARGIN*H
        bw,bh=round(W*(1+2*MARGIN)*R),round(H*(1+2*MARGIN)*R)
        s=gradient((bw,bh),(4,9,12),(11,22,26))
        W_=lambda x,y:((x-ox)*R,(y-oy)*R)
        # columnas de latón, fuera de foco
        cols=pg.Surface((bw,bh),pg.SRCALPHA)
        for xf,wd,a in ((.07,.05,200),(.93,.05,200),(.27,.032,120),(.73,.032,120)):
            pts=[W_(xf*W,y) for y in (-MARGIN*H,(1+MARGIN)*H)]
            strip(cols,pts,[wd*W*R]*2,lambda f:tuple(round(c*.5) for c in brass(f))+(a,),22)
        small=pg.transform.smoothscale(cols,(bw//7,bh//7))
        s.blit(pg.transform.smoothscale(small,(bw,bh)),(0,0))
        # haz de la lámpara, entra por la izquierda y se abre un poco
        beam=pg.Surface((96,54))
        for yy in range(54):
            for xx in range(96):
                x=xx/95;y=yy/53
                yc=.53+.02*x;hw=.10+.05*x
                v=max(0.,1-abs(y-yc)/hw)
                v=v*v*(3-2*v)*(1-.55*x)
                beam.set_at((xx,yy),(round(70*v),round(55*v),round(30*v)))
        s.blit(pg.transform.smoothscale(beam,(round(W*R),round(H*R))),W_(0,0),special_flags=pg.BLEND_RGB_ADD)
        spot(s,W_(-.04*W,.53*H)[0],W_(-.04*W,.53*H)[1],.16*W*R,5)
        # placa superior (por debajo) con el orificio, y placa inferior (por encima)
        top=gradient((bw,round((.10*H-oy)*R)),(20,15,9),(62,44,25))
        s.blit(top,(0,0))
        y1=round((.10*H-oy)*R)
        pg.draw.line(s,(206,152,82),(0,y1),(bw,y1),max(2,round(3*R/1.5)))
        pg.draw.line(s,(120,84,44),(0,y1-max(3,round(5*R/1.5))),(bw,y1-max(3,round(5*R/1.5))),max(2,round(3*R/1.5)))
        hx,hy=W_(.5*W,.10*H)
        gap=round(.034*W*R)
        pg.draw.rect(s,(5,10,13),(hx-gap,y1-round(22*R),2*gap,round(22*R)+max(2,round(3*R/1.5))))
        y2=round((.915*H-oy)*R)
        bottom=gradient((bw,bh-y2),(70,50,28),(9,12,14))
        s.blit(bottom,(0,y2))
        pg.draw.line(s,(236,178,100),(0,y2),(bw,y2),max(2,round(3*R/1.5)))
        self.bases[key]=(s,ox,oy)
        return self.bases[key]


    def veil(self,size,color=(8,17,21)):
        key=('veil',size,color)
        if key not in self.bases:
            v=pg.Surface(size);v.fill(color);self.bases[key]=v
        return self.bases[key]

    def eye_target(self,lab,i,W,H):
        """Dónde verá el ocular a la gota medida `i`, en el cuadro de la película. None si no se puede."""
        d=lab.drops.get(i)
        if d is None or not d.alive or i not in lab.visible:return None
        u,v=lab.project(d)
        if u*u+v*v>RIM*RIM:return None
        return EYE_AT[0]*W+u*W/824,EYE_AT[1]*H+v*W/824

    def chamber_scene(self,surface,lab,lt,auto_eye=True):
        W,H=surface.get_size()
        base,ox,oy=self.base_chamber((W,H))
        u=smooth(lt/(SHOTS[3].duration+XFADE))
        zf=1.0+.06*u
        cx,cy=W*.5,H*(.50+.035*u)
        wx,wy=W/zf,H/zf
        rect=pg.Rect(round((cx-wx/2-ox)*R),round((cy-wy/2-oy)*R),round(wx*R),round(wy*R))
        rect.clamp_ip(base.get_rect())
        surface.blit(pg.transform.smoothscale(base.subsurface(rect),(W,H)),(0,0))
        d4=SHOTS[3].duration
        dark=smooth((lt-d4)/(SHOTS[4].duration*.8)) if auto_eye else 0.              # plano 5: el mundo se apaga y queda el campo oscuro
        if dark>0:
            v=self.veil((W,H),(15,26,30));v.set_alpha(round(238*dark));surface.blit(v,(0,0))   # color del vidrio del ocular
        to_screen=lambda x,y:((x-cx)*zf+W/2,(y-cy)*zf+H/2)
        hx,hy=to_screen(.5*W,.105*H)                           # el orificio de la placa superior, por donde entran
        hero_i=0
        # Las gotas salen del orificio y se frenan hasta su sitio (como las del chorro frenan en el aire); después
        # siguen cayendo despacio. A oscuras hasta que cruzan el haz.
        order=sorted(range(len(self.chamber)),key=lambda j:self.chamber[j][2])
        t=lt+.9
        for j in order:
            x,y,z,vy,amp,fr,ph,size,hero=self.chamber[j]
            e0,dur=self.emerge[j] if j<len(self.emerge) else (0.,.9)
            tau=lt-e0
            if tau<0:continue
            f=min(1.,tau/dur);f=(1-math.exp(-4.2*f))/(1-math.exp(-4.2))
            px=x*W+math.sin(t*fr+ph)*amp+math.sin(t*fr*2.3+ph*1.7)*amp*.35
            py=y*H+vy*lt+math.cos(t*fr*.8+ph)*amp*.5
            sx,sy=to_screen(px,py)
            sx,sy=hx+(sx-hx)*f,hy+(sy-hy)*f
            hand=0.;visibility=1.
            if hero and auto_eye and j<self.count and j<len(self.ids):
                tgt=self.eye_target(lab,self.ids[j],W,H)
                if tgt is None:visibility=1.-dark
                else:
                    hand=smooth((lt-HAND[0])/HAND[1])
                    sx,sy=sx+(tgt[0]-sx)*hand,sy+(tgt[1]-sy)*hand
            if (sy>.90*H or sy<.105*H*.8) and hand<.95:continue
            fadeb=max(hand,min(1.,max(0.,(.90*H-sy)/(.06*H)))*min(1.,tau/.12))*visibility
            beam=math.exp(-((sy/H-(.53+.02*sx/W))/.12)**2)*(1-.45*sx/W)
            twinkle=.78+.22*math.sin(t*5.3+ph*3)
            if hero:
                lit=max(7.5*beam,5.5*dark)                     # en el campo oscuro las medidas se ven aunque ya no haya haz
                spot(surface,sx,sy,size*zf*4.2,2*max(beam,.7*dark)*fadeb)
                spot(surface,sx,sy,size*zf*1.9,lit*twinkle*fadeb)
            elif beam<.08:                                   # fuera del haz las gotas están a oscuras
                continue
            elif z>.82:                                      # primer plano fuera de foco: bokeh grande, solo dentro del haz
                soft(surface,sx,sy,(5+10*(z-.82)/.18)*zf,(.5+3*beam)*fadeb*(1-dark))
            else:
                lvl=(6.5*beam)*(.55+.45*z)*twinkle*fadeb*(1-dark)
                spot(surface,sx,sy,max(1.,size*.9*zf),lvl)
                if beam>.35:soft(surface,sx,sy,size*zf*2.6,beam*1.8*fadeb*(1-dark))

    # ------------------------------------------------------------------ plano 3 · orificio (macro de la placa)
    def plate(self,size):
        """Placa en vista cenital inclinada. Se dibuja una vez a 3× y se reduce, para que los bordes no se pixelen al acercarse."""
        if size in self.plates:return self.plates[size]
        S=3
        w,h=size[0]*S,size[1]*S
        s=pg.Surface((w,h))
        for y in range(h):
            t=y/h
            pg.draw.line(s,(round(4+9*t),round(9+17*t),round(12+18*t)),(0,y),(w,y))
        cx,cy,rx,ry=w*.5,h*.64,w*.43,h*.185
        edge=28*S
        for d in range(edge,0,-1):                    # canto de la placa
            m=1-d/edge
            pg.draw.ellipse(s,(round(66+34*m),round(43+22*m),round(24+13*m)),(cx-rx,cy-ry+d,2*rx,2*ry))
        steps=60
        for i in range(steps):                        # cara superior con brillo desplazado hacia la luz
            u=1-i/steps
            b=.52+.48*(1-u)**1.4
            rect=(cx-rx*u-(1-u)*rx*.10,cy-ry*u-(1-u)*ry*.12,2*rx*u,2*ry*u)
            pg.draw.ellipse(s,(round(226*b),round(158*b),round(90*b)),rect)
        for u in (.30,.55,.78,.93):                   # marcas de mecanizado
            pg.draw.ellipse(s,(150,104,60),(cx-rx*u,cy-ry*u,2*rx*u,2*ry*u),S)
        pg.draw.arc(s,(255,230,178),(cx-rx*.97,cy-ry*.97,2*rx*.97,2*ry*.97),2.25,3.05,3*S)
        holes=((0,0,.030),(-.28,.05,.011),(.30,-.12,.010),(-.12,-.40,.009),(.16,.34,.010))
        for u,v,r in holes:                           # orificios: el central y varios pequeños
            hx,hy,hr=cx+u*rx,cy+v*ry,w*r
            pg.draw.ellipse(s,(255,222,160),(hx-hr*1.25,hy-hr*.625,2*hr*1.25,hr*1.25))
            pg.draw.ellipse(s,(10,14,16),(hx-hr,hy-hr*.46,2*hr,2*hr*.46))
            for j in range(10):                       # profundidad: el fondo se oscurece hacia dentro
                k=1-j/10
                pg.draw.ellipse(s,(round(10*k),round(14*k),round(16*k)),
                                (hx-hr*.9*k,hy-hr*.46*k+hr*.10*(1-k),1.8*hr*k,.92*hr*.46*k*2))
        base1=pg.transform.smoothscale(s,size)
        self.plates[size]=(base1,s,S,(cx/S,cy/S,rx/S,ry/S))
        return self.plates[size]

    def macro(self,surface,art,lt,alpha,push,auto_eye):
        """Macro de la placa. lt son los segundos desde que empieza el plano 3. Devuelve la posición en pantalla del orificio."""
        w,h=surface.get_size()
        base1,base3,S,(cx,cy,rx,ry)=self.plate((w,h))
        drift=1.+.10*smooth(lt/SHOTS[2].duration)          # la cámara se acerca despacio mientras las gotas bajan
        push=min(1.,max(0.,push))
        mz=drift*(1.+DIVE_ZOOM*smooth(push))
        pan=smooth(push*1.15)
        hole=(cx,cy)
        center=(hole[0]+(w*.5-hole[0])*pan,hole[1]+(h*.5-hole[1])*pan)
        cw,ch=w/mz,h/mz
        x0,y0=hole[0]-center[0]/mz,hole[1]-center[1]/mz
        res=S if mz>1.3 else 1                       # lejos basta la versión reducida; cerca se recorta de la de 3×
        base=base3 if res>1 else base1
        canvas=pg.Surface((max(1,round(cw*res)),max(1,round(ch*res))))
        canvas.fill((4,9,12))
        canvas.blit(base,(-round(x0*res),-round(y0*res)))
        surface.blit(pg.transform.smoothscale(canvas,(w,h)),(0,0))
        def to_screen(x,y):
            return center[0]+(x-hole[0])*mz,center[1]+(y-hole[1])*mz
        m=lt
        for u,v,size,t0,dur,through in self.landing:
            tl=t0+dur
            lx,ly=cx+u*rx*.9,cy+v*ry*.9
            if through:
                lx,ly=cx+u*rx,cy+v*ry*.5
            if m<t0:continue
            sx,sy=to_screen(lx,ly)
            if m<tl:
                f=(m-t0)/dur
                fall=h*(.26+.10*(size%1))
                g=.65*f+.35*smooth(f)                # velocidad casi constante, con un arranque y un asentamiento suaves
                y=ly-fall*(1-g)
                x=lx+math.sin(f*4+size)*2.5*(1-f)    # vaivén que se apaga al acercarse a la placa
                sxx,syy=to_screen(x,y)
                sc=mz*(.55+.45*f)
                a=alpha*min(1.,(m-t0)/.18)           # aparecen sin sobresaltos
                spot(surface,sxx,syy,max(1.,size*1.2*sc),(2+2.5*f**3)*a)     # sin lámpara aquí: casi a oscuras
            else:
                age=m-tl
                if through:                            # entra por el orificio: se achica y se apaga dentro
                    k=min(1.,age/.55)
                    spot(surface,sx,sy+k*ry*.35*mz,size*mz*(1-.6*k)*2.0,7*(1-k)*alpha)
                    continue
                ring=min(1.,age/.50)
                if ring<1:                             # onda de impacto, lenta y suave
                    rw=round((size*4+ring*size*9)*mz)
                    glowring=pg.Surface((2*rw+2,rw+2))
                    pg.draw.ellipse(glowring,(round(50*(1-ring)*alpha),round(38*(1-ring)*alpha),round(20*(1-ring)*alpha)),
                                    (1,1,2*rw,rw*.9),1)
                    surface.blit(glowring,(round(sx-rw-1),round(sy-rw*.5)),special_flags=pg.BLEND_RGB_ADD)
                wet=size*mz*(1.3+ring*.8)
                spot(surface,sx,sy,wet*1.4,(1+1*(1-ring))*alpha)
        fall=smooth((push-.35)/.65)                       # al caer por el orificio todo se va a negro
        if fall>0:
            v=self.veil((w,h));v.set_alpha(round(255*fall**1.2));surface.blit(v,(0,0))
        return to_screen(*hole)


    # ------------------------------------------------------------------ plano completo
    def scene(self,surface,index,art,lab,lt,auto_eye):
        """Dibuja una escena completa en `surface`. Devuelve donde está el orificio (solo la placa lo usa)."""
        W,H=surface.get_size()
        if index==0:
            self.bench(surface,art,lab,lt)
        elif index==1:
            self.nozzle(surface,lt)
        elif index==2:
            return self.macro(surface,art,lt,1.,(lt-(SHOTS[2].duration-DIVE))/DIVE,auto_eye)
        else:
            self.chamber_scene(surface,lab,lt,auto_eye)
        return (W/2,H/2)

    def warm(self,size):
        """Dibuja de a uno, mientras se ve el banco, los fondos que las escenas siguientes necesitan. Así no hay tirones al cortar."""
        for key,build in (('nozzle',self.base_nozzle),('chamber',self.base_chamber),('plate',self.plate)):
            if key=='plate':
                if size not in self.plates:build(size);return
            elif (key,size) not in self.bases:
                build(size);return


    def view(self,surface,art,lab,auto_eye):
        index,t,(cx,cy),z=self.sample(lab.tick)
        elapsed=(lab.tick-self.start)/HZ
        W,H=surface.get_size()
        if elapsed<SCENE_START[1]-XFADE:self.warm((W,H))
        k=max(i for i in range(4) if elapsed>=SCENE_START[i]-1e-9) if elapsed>=0 else 0
        lt=elapsed-SCENE_START[k]
        self.scene(surface,k,art,lab,lt,auto_eye)
        fade=CUT if k==1 else XFADE                       # 1→2 es un corte por coincidencia; los demás son fundidos
        if k>0 and lt<fade:                               # la escena anterior sigue su curso mientras se apaga
            layer=pg.Surface((W,H))
            self.scene(layer,k-1,art,lab,SCENE_LEN[k-1]+lt,auto_eye)
            layer.set_alpha(round(255*(1-smooth(lt/fade))))
            surface.blit(layer,(0,0))
        surface.blit(vignette((W,H)),(0,0))
        bar=round(H*LETTERBOX*smooth(elapsed/.35)*smooth((TOTAL-elapsed)/.25))
        if bar:
            pg.draw.rect(surface,(0,0,0),(0,0,W,bar))
            pg.draw.rect(surface,(0,0,0),(0,H-bar,W,bar))
        if index==len(SHOTS)-1 and auto_eye:
            # El iris se cierra hasta el radio y el centro del vidrio del ocular, no hasta cero: el último cuadro de la
            # película es el primero del ocular, con las gotas medidas ya en su sitio.
            ex,ey=round(EYE_AT[0]*W),round(EYE_AT[1]*H);er=EYE_R*W
            u=smooth(t)
            radius=er+(math.hypot(W,H)-er)*(1-u)
            mask=pg.Surface((W,H),pg.SRCALPHA)
            mask.fill((*BG,255))
            pg.draw.circle(mask,(0,0,0,0),(ex,ey),round(radius))
            surface.blit(mask,(0,0))
            rk=u*u
            if rk>.01:                                    # borde del vidrio, como el del ocular, que aparece al cerrarse
                pg.draw.circle(surface,tuple(round(c*rk) for c in (66,76,70)),(ex,ey),round(radius*.974),max(1,round(9*W/824)))
                pg.draw.circle(surface,tuple(round(c*rk) for c in (120,108,78)),(ex,ey),round(radius*.928),max(1,round(W/824)))

