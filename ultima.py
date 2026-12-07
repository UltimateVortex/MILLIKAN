"""Efecto visual de la fuente ionizante, sincronizado con assets/ultima.wav (6.95 s).

Las marcas de tiempo salen de la envolvente de volumen del audio:
  0.00-0.65 s  silencio previo: el ocular se oscurece y asoman las primeras chispas
  0.65-3.00 s  invocación y concentración: aura verde, chispas, líneas que convergen y esfera
  3.00 s       pico del sonido: detonación (onda verde/cian/blanca, destellos geométricos, blanco total)
  3.40-4.10 s  el blanco se repliega y deja una franja verde que se abre de arriba a abajo
  4.10-5.20 s  campo verde que fluye de derecha a izquierda
  5.20-5.80 s  el campo se disipa mientras el sonido decae
  5.30-6.60 s  cifras flotantes sobre cada gota visible (su ID de observación)

Todo se calcula solo a partir del tiempo transcurrido. No usa el generador aleatorio del
laboratorio ni modifica el estado físico; las chispas y los fragmentos tienen su propia semilla.
"""
import math
import random
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import HZ, RIM, ULTIMA_FIRE, ULTIMA_TOTAL, wave_radius

DURATION = ULTIMA_TOTAL
ULTIMA_TICKS = round(DURATION*HZ)
T_SOUND, T_CORE, T_BANG = .65, 1.7, ULTIMA_FIRE
T_WHITE_END, T_BAND_END = 3.4, 4.1
T_FADE, T_GONE = 5.2, 5.8
T_NUM0, T_NUM1 = 5.3, 6.6
FLOW = -1          # -1: el campo avanza de derecha a izquierda; +1: de izquierda a derecha
FLOW_SPEED = 60    # píxeles de textura por segundo
ADD, MULT, SUB = pg.BLEND_RGB_ADD, pg.BLEND_RGB_MULT, pg.BLEND_RGB_SUB


def clamp(x, lo=0., hi=1.):
    return lo if x < lo else hi if x > hi else x


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def veil_alpha(t):
    """Oscurecimiento ligero del ocular antes de la detonación (0-255)."""
    if t < T_BANG:
        return round(88*smooth(t/1.3))
    return round(88*(1-smooth((t-T_BANG)/.2)))


def numbers_state(t):
    """Opacidad (0-1) y ascenso en píxeles de las cifras flotantes."""
    if not T_NUM0 <= t <= T_NUM1:
        return 0., 0.
    alpha = smooth((t-T_NUM0)/.12)*(1-smooth((t-(T_NUM1-.45))/.45))
    return alpha, 16*smooth((t-T_NUM0)/.6)


class UltimaFX:
    def __init__(self):
        self.R = RIM
        self.S = size = 2*RIM+1
        self.c = (RIM, RIM)
        self.layer = raster_surface(pg, (size, size))
        self.work = raster_surface(pg, (size, size))
        self.mask = raster_surface(pg, (size, size))
        draw.circle(self.mask, (255, 255, 255), self.c, RIM-1)
        self.veil = raster_surface(pg, (size, size), pg.SRCALPHA)
        draw.circle(self.veil, (0, 5, 3, 255), self.c, RIM-1)
        self._glow = {}
        self._stars = {}
        self.plasma = None
        rng = random.Random(777)
        self.sparks = [self._spark(rng, 0.35, 3.0, 1.) for _ in range(95)]
        self.late = [self._spark(rng, 3.7, 5.0, .8) for _ in range(55)]
        self.streaks = [(rng.uniform(0, 2*math.pi), rng.random(), rng.uniform(.8, 1.25)) for _ in range(30)]
        palette = ((255, 255, 255), (150, 255, 240), (60, 255, 140))
        self.shards = [(rng.uniform(0, 2*math.pi), rng.uniform(170, 520), rng.uniform(5, 14),
                        rng.uniform(0, 6.28), rng.choice((3, 4)), rng.choice(palette)) for _ in range(34)]

    def _spark(self, rng, t0, t1, reach):
        angle = rng.uniform(0, 2*math.pi)
        radius = self.R*.88*reach*rng.random()**.75
        size = rng.choices((5, 8, 12, 17), (4, 4, 2, 1))[0]
        return dict(x=self.c[0]+math.cos(angle)*radius, y=self.c[1]+math.sin(angle)*radius,
                    t0=rng.uniform(t0, t1), life=rng.uniform(.55, 1.2), size=size,
                    rise=rng.uniform(10, 42), seed=rng.uniform(1, 90))

    # ---- recursos cacheados -------------------------------------------------
    def glow(self, color, radius, level):
        """Resplandor radial aditivo. Devuelve una superficie lista para BLEND_RGB_ADD."""
        base = self._glow.get(color)
        if base is None:
            base = raster_surface(pg, (256, 256))
            for r in range(128, 0, -1):
                v = (1-r/128)**2
                draw.circle(base, tuple(round(k*v) for k in color), (128, 128), r)
            self._glow[color] = base
        radius = max(2, round(radius))
        out = raster_resize(pg, base, (2*radius, 2*radius))
        k = round(255*clamp(level))
        out.fill((k, k, k), special_flags=MULT)
        return out

    def star(self, half, level):
        key = (half, level)
        sprite = self._stars.get(key)
        if sprite is None:
            k = level/7
            sprite = raster_surface(pg, (2*half+1, 2*half+1))
            for rr in range(half, 0, -1):
                a = math.exp(-3.2*rr/half)*k*.75
                draw.circle(sprite, (round(40*a), round(255*a), round(95*a)), (half, half), rr)
            spike = (round(210*k), round(255*k), round(220*k))
            draw.polygon(sprite, spike, [(0, half), (half, half-1), (2*half, half), (half, half+1)])
            draw.polygon(sprite, spike, [(half, 0), (half+1, half), (half, 2*half), (half-1, half)])
            draw.circle(sprite, (round(255*k),)*3, (half, half), max(1, half//4))
            self._stars[key] = sprite
        return sprite

    def _build_plasma(self):
        width, height = self.S+260, self.S
        rng = random.Random(4242)
        gray = raster_surface(pg, (width, height))
        gray.fill((0, 0, 0))
        for w, h, weight in ((5, 4, .42), (11, 8, .28), (22, 16, .18), (48, 36, .12)):
            small = pg.Surface((w, h))
            for x in range(w):
                for y in range(h):
                    v = rng.randrange(256)
                    small.set_at((x, y), (v, v, v))
            big = raster_resize(pg, small, (width, height))
            k = round(255*weight)
            big.fill((k, k, k), special_flags=MULT)
            gray.blit(big, (0, 0), special_flags=ADD)
        gray.fill((58, 58, 58), special_flags=SUB)
        gray.blit(gray.copy(), (0, 0), special_flags=ADD)
        tex = gray.copy()
        tex.fill((0, 255, 62), special_flags=MULT)
        tex.fill((0, 72, 10), special_flags=ADD)
        high = gray.copy()
        high.fill((185, 185, 185), special_flags=SUB)
        high.blit(high.copy(), (0, 0), special_flags=ADD)
        high.fill((60, 255, 215), special_flags=MULT)
        tex.blit(high, (0, 0), special_flags=ADD)
        self.plasma = tex

    # ---- dibujo -------------------------------------------------------------
    def _sparks(self, layer, items, t, tmax, drift):
        for sp in items:
            if t < sp['t0']:
                continue
            n = (t-sp['t0'])/sp['life']
            cycle, phase = int(n), n % 1
            hash_ = math.sin(sp['seed']*12.9898+cycle*78.233)*43758.5453
            jitter = hash_-math.floor(hash_)
            if sp['t0']+cycle*sp['life'] > tmax:
                continue
            level = round(7*math.sin(math.pi*phase)**.8)
            if level < 1:
                continue
            x = sp['x']+(jitter-.5)*70+drift*FLOW*(t-sp['t0'])
            y = sp['y']+(math.sin(jitter*40)*.5)*60-sp['rise']*phase*sp['life']
            half = sp['size']
            layer.blit(self.star(half, level), (round(x)-half, round(y)-half), special_flags=ADD)

    def render(self, t):
        """Devuelve (capa_aditiva, opacidad_del_velo) para el instante t, o None fuera del efecto."""
        if not 0 <= t <= DURATION:
            return None
        layer, (cx, cy), S, R = self.layer, self.c, self.S, self.R
        layer.fill((0, 0, 0))
        if t < T_BANG+.15:
            self._invocation(layer, t)
        if T_BANG <= t < T_BANG+.65:
            self._shockwave(layer, t)
        if T_BANG <= t < T_WHITE_END:
            self._flash(layer, t)
        if t >= T_WHITE_END:
            self._field(layer, t)
        if T_BANG <= t < T_BANG+.9:
            self._shards(layer, t)
        if t < T_BANG+.2:
            self._sparks(layer, self.sparks, t, T_BANG, 0)
        if T_BANG+.5 <= t < T_GONE:
            late = 1-smooth((t-T_FADE)/(T_GONE-T_FADE))
            tmp = raster_surface(pg, (S, S))
            self._sparks(tmp, self.late, t, T_FADE, 70)
            k = round(255*late)
            tmp.fill((k, k, k), special_flags=MULT)
            layer.blit(tmp, (0, 0), special_flags=ADD)
        # La pantalla vibra tras la detonación y poco antes de las cifras.
        shake = 0.
        if T_BANG <= t < T_BANG+.9:
            shake = 5*(1-(t-T_BANG)/.9)
        elif 5.0 <= t < 5.4:
            shake = 2.5*math.sin(math.pi*(t-5.0)/.4)
        dx, dy = round(shake*math.sin(t*95)), round(shake*math.cos(t*83))
        self.work.fill((0, 0, 0))
        self.work.blit(layer, (dx, dy))
        self.work.blit(self.mask, (0, 0), special_flags=MULT)
        return self.work, veil_alpha(t)

    def _invocation(self, layer, t):
        cx, cy = self.c
        R = self.R
        ramp = smooth((t-.3)/.6)
        u = smooth((t-.4)/2.6)
        pulse = .07*math.sin(t*9)
        layer.blit(self.glow((20, 255, 90), R*(.25+.38*u), ramp*(.28+.34*u+pulse)),
                   (cx-round(R*(.25+.38*u)), cy-round(R*(.25+.38*u))), special_flags=ADD)
        if t >= T_CORE-.2:
            gain = smooth((t-(T_CORE-.2))/.5)
            core_t = clamp((t-T_CORE)/(T_BANG-T_CORE))
            core_r = 3+30*core_t**1.5
            for angle, offset, speed in self.streaks:
                p = (t*1.1*speed+offset) % 1
                r_out = core_r+(R*.95-core_r)*(1-p)
                length = 8+26*(1-p)
                v = round(215*math.sin(math.pi*p)*gain)
                if v < 12:
                    continue
                ca, sa = math.cos(angle), math.sin(angle)
                draw.line(layer, (round(v*.65), v, round(v*.8)),
                             (cx+ca*r_out, cy+sa*r_out), (cx+ca*(r_out+length), cy+sa*(r_out+length)))
            big = round(core_r*3.4)
            layer.blit(self.glow((40, 255, 120), big, .95*gain), (cx-big, cy-big), special_flags=ADD)
            small = round(core_r*1.9)
            layer.blit(self.glow((255, 255, 255), small, gain), (cx-small, cy-small), special_flags=ADD)
            draw.circle(layer, (140, 255, 175), (cx, cy), round(core_r))
            draw.circle(layer, (255, 255, 255), (cx, cy), max(1, round(core_r*.6)))

    def _flash(self, layer, t):
        cx, cy = self.c
        S = self.S
        u = smooth((t-T_BANG)/.25)
        green = round(255*.55*smooth((t-T_BANG)/.12)*(1-smooth((t-(T_BANG+.2))/.2)))
        layer.fill((round(green*.45), green, round(green*.55)), special_flags=ADD)
        radius = max(2, round(S*u))
        layer.blit(self.glow((255, 255, 255), radius, 1.), (cx-radius, cy-radius), special_flags=ADD)
        white = round(255*smooth((t-(T_BANG+.14))/.14))
        layer.fill((white, white, white), special_flags=ADD)

    def _shockwave(self, layer, t):
        cx, cy = self.c
        u = clamp((t-T_BANG)/.62)
        f = (1-u)**1.3
        radius = round(wave_radius(t-T_BANG))
        draw.circle(layer, (0, round(230*f), round(110*f)), (cx, cy), radius, round(30*(1-.5*u))+2)
        draw.circle(layer, (round(120*f), round(255*f), round(240*f)), (cx, cy), radius, 14)
        draw.circle(layer, (round(255*f),)*3, (cx, cy), radius, 6)

    def _shards(self, layer, t):
        """Destellos geométricos: fragmentos de color pleno que se encogen al alejarse."""
        cx, cy = self.c
        age = t-T_BANG
        life = 1-age/.9
        if life <= 0:
            return
        for angle, speed, size, spin, sides, color in self.shards:
            if color == (255, 255, 255):
                color = (120, 255, 190)
            dist = speed*age*(1-.35*age)
            px, py = cx+math.cos(angle)*dist, cy+math.sin(angle)*dist
            rot = spin+age*6
            r = size*life
            pts = [(px+math.cos(rot+k*2*math.pi/sides)*r*(1.7 if k == 0 else 1),
                    py+math.sin(rot+k*2*math.pi/sides)*r*(1.7 if k == 0 else 1)) for k in range(sides)]
            draw.polygon(layer, color, pts)

    def _field(self, layer, t):
        if self.plasma is None:
            self._build_plasma()
        cx, cy = self.c
        S = self.S
        u = clamp((t-T_WHITE_END)/(T_BAND_END-T_WHITE_END))
        half = round(self.R*1.02*(1-(1-u)**3))
        strip = 1-smooth((t-3.75)/.45)
        if strip > 0 and half < S//2:
            v = round(255*strip)
            if cy-half > 0:
                layer.fill((v, v, v), (0, 0, S, cy-half), special_flags=ADD)
            if cy+half < S:
                layer.fill((v, v, v), (0, cy+half, S, S-cy-half), special_flags=ADD)
        if half <= 0:
            return
        level = 1-smooth((t-T_FADE)/(T_GONE-T_FADE))
        if level <= 0:
            return
        offset = round(clamp((t-T_WHITE_END)*FLOW_SPEED, 0, 255))
        if FLOW > 0:
            offset = 255-offset
        region = pg.Rect(0, cy-half, S, 2*half)
        layer.blit(self.plasma, region.topleft, pg.Rect(offset, region.y, S, region.h))
        k = round(255*level)
        if k < 255:
            layer.fill((k, k, k), region, special_flags=MULT)
        # Borde luminoso de la franja mientras se abre.
        if half < self.R-10:
            for j in range(12):
                v = (1-j/12)**2*level
                edge = (round(90*v), round(255*v), round(235*v))
                layer.fill(edge, (0, cy-half+j, S, 1), special_flags=ADD)
                layer.fill(edge, (0, cy+half-j-1, S, 1), special_flags=ADD)
