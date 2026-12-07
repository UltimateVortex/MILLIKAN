"""Paso 39B: Magical Splash Flare basado en la referencia visual de 16 cuadros.

El atlas contiene cuadros intermedios por flujo óptico; se interpola por tiempo
real de la simulación. El audio, el cambio de cargas y la onda física conservan
sus tiempos del paso 38. No se usa el RNG ni se modifica el laboratorio.
"""
from pathlib import Path
import math
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
from physics import HZ, RIM, PULSE_TIMING, wave_radius
from ultima import clamp, smooth
from magical_whiteout import whiteout_state

T_BANG, WAVE, DURATION = PULSE_TIMING['magical']
MAGICAL_TICKS = round(DURATION*HZ)
T_NUM0, T_NUM1 = T_BANG+1.35, T_BANG+2.55
T_FADE = DURATION-.55
ATLAS_DIR = Path(__file__).resolve().parent/'assets'/'magical38b'
FRAME_SIZE, PER_PAGE, FRAME_COUNT = 768, 16, 91
# (segundos del juego, segundos de la referencia); el cuadro 08 coincide con el golpe.
TIME_MAP = ((0., 0.), (.72, .24), (1.35, .48), (2.20, .72), (3.20, 1.20),
            (T_BANG-.39, 1.44), (T_BANG, 1.68), (T_BANG+.24, 2.45), (T_BANG+.96, 2.64),
            (6.20, 3.12), (DURATION-.42, 3.60), (DURATION, 3.60))


def frame_position(t):
    t = clamp(t, 0., DURATION)
    for (a, x), (b, y) in zip(TIME_MAP, TIME_MAP[1:]):
        if t <= b:
            return clamp((x+(y-x)*(t-a)/(b-a))*25, 0., FRAME_COUNT-1)
    return float(FRAME_COUNT-1)


def numbers_state(t):
    if not T_NUM0 <= t <= T_NUM1:
        return 0., 0.
    alpha = smooth((t-T_NUM0)/.12)*(1-smooth((t-(T_NUM1-.45))/.45))
    return alpha, 16*smooth((t-T_NUM0)/.6)


def veil_alpha(t):
    if t < T_BANG:
        return round(150*smooth(t/.75))
    return round(150*(1-smooth((t-T_BANG)/.50)))


class MagicalFX:
    def __init__(self):
        self.R = RIM
        self.S = size = 2*RIM+1
        self.c = (RIM, RIM)
        # Atlas HQ recalibrado fuera del juego: 768 px por cuadro, con el
        # núcleo alineado al centro geométrico. No desplazar las capas ni el
        # borde del ocular.
        self.fx_c = self.c
        self.layer = raster_surface(pg, (size, size)).convert()
        self.mask = raster_surface(pg, (size, size)).convert()
        self.mask.fill((0, 0, 0))
        draw.circle(self.mask, (255, 255, 255), self.c, RIM-1)
        self.veil = raster_surface(pg, (size, size), pg.SRCALPHA)
        draw.circle(self.veil, (6, 0, 12, 255), self.c, RIM-1)
        self.mix = pg.Surface((FRAME_SIZE, FRAME_SIZE)).convert()
        self.wave = raster_surface(pg, (size, size)).convert()
        self.rings = raster_surface(pg, (size, size), pg.SRCALPHA)
        self.flash = raster_surface(pg, (size, size), pg.SRCALPHA)
        self.flash_mask = raster_surface(pg, (size, size), pg.SRCALPHA)
        draw.circle(self.flash_mask, (255, 255, 255, 255), self.c, RIM-1)
        self.full_flash = self.flash_mask.copy()
        self.flash_sprite = pg.image.load(str(ATLAS_DIR/'whiteout.png')).convert_alpha()
        self.frames = []
        # Se decodifica una vez, antes de iniciar el sonido y el reloj del pulso.
        for first in range(0, FRAME_COUNT, PER_PAGE):
            page = pg.image.load(str(ATLAS_DIR/f'page_{first//PER_PAGE:02}.png')).convert()
            for k in range(min(PER_PAGE, FRAME_COUNT-first)):
                rect = pg.Rect((k%4)*FRAME_SIZE, (k//4)*FRAME_SIZE, FRAME_SIZE, FRAME_SIZE)
                self.frames.append(page.subsurface(rect))

    def render(self, t):
        """Devuelve una capa RGB aditiva enmascarada y la opacidad del velo."""
        if not 0 <= t <= DURATION:
            return None
        p = frame_position(t)
        i = int(p)
        j = min(i+1, FRAME_COUNT-1)
        self.mix.blit(self.frames[i], (0, 0))
        weight = round(255*(p-i))
        if j != i and weight:
            next_frame = self.frames[j]
            next_frame.set_alpha(weight)
            self.mix.blit(next_frame, (0, 0))
            next_frame.set_alpha(None)  # no deja estado entre llamadas
        raster_resize(pg, self.mix, (self.S, self.S), self.layer)
        # Refuerzo continuo: anillos/columna centrados en el ocular.
        self._charge_rings(t)
        age = t-T_BANG
        if 0 <= age < WAVE:
            self._shockwave(age)
        fade = 1-smooth((t-T_FADE)/(DURATION-T_FADE)) if t > T_FADE else 1
        gain = (.18 + .82*smooth(t/.28)) * fade
        if gain < 1:
            k = round(255*gain)
            self.layer.fill((k, k, k), special_flags=pg.BLEND_RGB_MULT)
        self.layer.blit(self.mask, (0, 0), special_flags=pg.BLEND_RGB_MULT)
        return self.layer, veil_alpha(t)

    def _charge_rings(self, t):
        # Aporta continuidad aun entre cuadros interpolados del atlas.
        self.rings.fill((0, 0, 0, 0))
        if t >= DURATION-.15:
            return
        charge = smooth(min(t, T_BANG)/max(.001, T_BANG))
        post = 1-smooth((t-T_BANG-.85)/.95) if t > T_BANG+.85 else 1
        alpha = charge * max(0., post)
        if alpha <= 0:
            return
        pulse = .70 + .30*math.sin(2*math.pi*(.52*t+.08))
        beam = round(44*alpha*(.85+.15*pulse))
        if beam:
            for width, a in ((18, .18), (10, .38), (4, 1.0)):
                rect = pg.Rect(0, 0, width, self.S-6)
                rect.center = self.fx_c
                draw.rect(self.rings, (255, 180, 255, round(beam*a)), rect, border_radius=width//2)
        y_scale = .78 + .22*charge
        stretch = .55 + .45*charge
        levels = [(-96, 84), (-56, 66), (-18, 52), (18, 44), (54, 34), (88, 26)]
        for idx, (dy, rx) in enumerate(levels):
            ry = max(3, round((4+idx)*stretch))
            w = 1 if idx > 3 else 2
            ring_alpha = round((88-idx*7) * alpha * (.88+.12*pulse))
            rect = pg.Rect(0, 0, 2*rx, 2*ry)
            rect.center = (self.fx_c[0], round(self.fx_c[1] + dy*y_scale))
            draw.ellipse(self.rings, (255, 146, 255, ring_alpha), rect, w)
        self.layer.blit(self.rings, (0, 0))

    def whiteout(self, t):
        """Capa RGBA final, por encima de retícula, gotas, campo y números.

        El blanco invade el ocular con un frente orgánico y difuso. Durante el
        máximo es exactamente blanco; después pierde opacidad sin encogerse,
        dejando reaparecer el plasma animado que sigue debajo.
        """
        phase, reach, opacity = whiteout_state(t)
        if phase == 'off':
            return None
        if phase != 'grow':
            self.full_flash.set_alpha(round(255*opacity))
            return self.full_flash
        radius = max(1, round(self.R*reach))
        sprite = raster_resize(pg, self.flash_sprite, (2*radius+1,)*2)
        # Multiplica la opacidad sin mezclar RGB ni recortar el interior blanco.
        sprite.fill((255, 255, 255, round(255*opacity)), special_flags=pg.BLEND_RGBA_MULT)
        self.flash.fill((0, 0, 0, 0))
        # Copiar RGBA, no componer sobre negro: así no se oscurece la corona.
        blit_anchor(self.flash,sprite,self.fx_c,(radius,radius),pg.BLEND_RGBA_MAX)
        self.flash.blit(self.flash_mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        return self.flash

    def _shockwave(self, age):
        visual_age = age * WAVE / .24
        radius = round(wave_radius(visual_age, 'magical'))
        if radius > self.R+12:
            return
        strength = smooth(age/.035)*(1-smooth(visual_age/WAVE))
        self.wave.fill((0, 0, 0))
        for width, color in ((13, (30, 3, 53)), (5, (66, 12, 90)), (1, (100, 43, 126))):
            draw.circle(self.wave, tuple(round(v*strength) for v in color), self.fx_c, radius, width)
        self.layer.blit(self.wave, (0, 0), special_flags=pg.BLEND_RGB_ADD)
