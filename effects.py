"""Presentation of the apparatus. All distances used by the renderer are screen pixels."""
import math
from functools import lru_cache

import pygame as pg
from native_render import raster_cache, Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)

from physics import GAP_MIN, HZ, RIM, VMAX
from ocular_profiles import OcularProfiles
from optical_details import reticle_preferences, xray_preferences, xray_flashes, ion_visual_preferences

# key, short control label, help text, default
OPTIONS = (
    ('field', 'Campo entre placas', 'Flechas entre electrodos y un indicador fuera de la retícula.', True),
    ('uv', 'Iluminación UV', 'Tinte violeta de la cámara al encender la fuente UV.', True),
    ('xray', 'Testigo de rayos X', 'Testigo exterior. Parpadea si una gota visible cambia de carga por rayos X.', True),
    ('ions', 'Destello de la gota', 'Un destello blanco señala una ionización continua observada.', True),
    ('pulse', 'Animación del pulso clásico', 'Compatibilidad con demostraciones antiguas.', True),
    ('corona', 'Destello de Corona', 'Halo breve en el ocular después de la descarga del aerosol.', True),
    ('hum', 'Zumbido del campo', 'Tono suave mientras hay tensión. Requiere audio del aparato.', False),
    ('bokeh', 'Desenfoque óptico', 'Amplía y suaviza el disco de las gotas alejadas del plano focal.', True),
    ('warmth', 'Respuesta de la lámpara', 'Al subir la luz, la lámpara alcanza el nuevo nivel en 0.40 s.', True),
    ('mist', 'Niebla al pulverizar', 'Velo breve al observar gotas de una pulverización reciente.', True),
    ('book', 'Cuaderno animado', 'Anima las lecturas nuevas, sus cargas y la rejilla del ajuste.', True),
    ('ocular_field', 'Campo en el ocular', 'Muestra la polaridad y las flechas del campo cuando hay tensión.', True),
    ('ocular_spin', 'Giro de polaridad', 'Anima los signos al invertir. Elige la vista del giro abajo. Apagado, el cambio es instantáneo.', True),
    ('ocular_trail', 'Estela de las cargas', 'Rastro de color tras cada signo durante el giro: rojizo para +, azul para −.', True),
    ('ocular_flow', 'Flujo del campo', 'Pulsos de luz del + al − sobre las líneas, más rápidos con más tensión, y un halo en cada carga.', True),
    ('ocular_edge_lines', 'Girar líneas de canto', 'En la vista De canto, las líneas acompañan a los signos. El indicador lateral muestra el campo aplicado.', False),
    ('bench_refined', 'Banco refinado', 'Haz suave y niebla breve entre placas. OFF conserva el dibujo anterior.', True),
)
VIEWS = {'flat': 'Plano', 'tilted': 'Inclinado', 'edge': 'De canto'}
POSITIVE = (242, 123, 112)
NEGATIVE = (112, 174, 246)
FIELD_MAX = VMAX / GAP_MIN
SWAP_TICKS = round(.32 * HZ)
OCULAR_SWAP_TICKS = round(.50 * HZ)      # duración de media vuelta (180°) en el ocular
TRAIL_TICKS = round(.34 * HZ)            # longitud temporal de la estela
TRAIL_DOTS = 16
TAU = math.tau
# Paso 16 · giro sobre un eje y flujo del campo
AXIS_SWAP_TICKS = round(.70 * HZ)        # media vuelta con el giro 3D (un poco más lenta: hay que verla girar)
AXIS_TILT = math.radians(20)             # inclinación máxima del eje respecto al horizontal de la pantalla
AXIS_DEPTH = 7                           # distancia del observador en radios del ocular: perspectiva suave
BURST_TICKS = round(.55 * HZ)            # duración del destello cuando las cargas se cruzan en el centro
FLOW_SPEED = (.30, .75)                  # cuerdas por segundo con la tensión mínima y con la máxima
FLOW_TAIL = .14                          # longitud de la cola de cada pulso, como fracción de la cuerda
FLOW_FRACTIONS = (-.60, -.20, .20, .60)  # posición horizontal de las líneas de campo, como fracción de RIM
LAYER = 2*RIM + 40                       # lado de las capas auxiliares (aditiva, máscara, estela)
BG = (17, 30, 36)                        # relleno de los discos de carga


def _turn(v, phi, alpha):
    """Rota v = (X, Y, Z) un ángulo phi alrededor del eje n = (cos α, 0, sen α) (fórmula de Rodrigues).

    X apunta a la derecha, Y hacia arriba y Z hacia el observador. Con α = 0 el eje es el horizontal de la pantalla:
    visto de frente, un punto de la vertical solo sube o baja (y pasa por delante o por detrás)."""
    x, y, z = v
    c, s = math.cos(phi), math.sin(phi)
    nx, nz = math.cos(alpha), math.sin(alpha)
    dot = nx*x + nz*z
    return (x*c - nz*y*s + nx*dot*(1-c),
            y*c + (nz*x - nx*z)*s,
            z*c + nx*y*s + nz*dot*(1-c))


def axis_tilt(phi):
    """Inclinación del eje en el instante phi: máxima a mitad de cada media vuelta y cero en reposo (phi = kπ).

    Así el patrón de reposo reaparece exacto al final del giro, sin salto."""
    return AXIS_TILT * math.sin(phi)**2


def axis_point(v, phi):
    """Proyecta v tras el giro sobre un eje. Devuelve (x, y, z, k) respecto al centro, con y hacia abajo en pantalla.

    k = 1/(1 − Z/D) es la perspectiva: >1 lo que se acerca al observador y <1 lo que se aleja."""
    X, Y, Z = _turn(v, phi, axis_tilt(phi))
    k = 1 / (1 - Z/(AXIS_DEPTH*RIM))
    return k*X, -k*Y, Z, k


def shade(color, factor):
    return tuple(max(0, min(255, round(c*factor))) for c in color)


def depth_light(z):
    """Factor de brillo según la profundidad: lo que queda detrás se apaga más de lo que se aclara lo de delante."""
    u = max(-1., min(1., z/RIM))
    return 1 + .3*u if u > 0 else 1 + .45*u


@raster_cache(maxsize=64)
def _halo_sprite(radius, color):
    sprite = raster_surface(pg, (2*radius+1, 2*radius+1))
    sprite.fill((0, 0, 0))
    for r in range(radius, 0, -1):
        f = (1 - r/radius)**2
        draw.circle(sprite, tuple(round(c*f) for c in color), (radius, radius), r)
    return sprite


def glow(surface, center, radius, color, intensity):
    """Resplandor aditivo (suma luz, nunca oscurece). El sprite en caché no se modifica: se escala una copia."""
    if intensity <= 0 or radius < 2:
        return
    sprite = _halo_sprite(radius, color)
    level = round(255*min(1., intensity))
    if level < 255:
        sprite = sprite.copy()
        sprite.fill((level, level, level), special_flags=pg.BLEND_RGB_MULT)
    surface.blit(sprite, (round(center[0])-radius, round(center[1])-radius), special_flags=pg.BLEND_RGB_ADD)



from oblivion_light import normalize_levels

OBLIVION_OVERLAY_STRENGTHS=(('Suave',0.75),('Media',1.0),('Intensa',1.40),('Máxima',1.80))

def strength(lab):
    return min(1., math.sqrt(abs(lab.voltage) / lab.gap / FIELD_MAX))


class Effects:
    def __init__(self):
        self.load(None)
        self.reset()

    def restore_factory(self):
        self.load({'ocular_profiles': {'active': 'refined'}, 'oblivion_confirm': True})
        self.reset()

    def load(self, saved):
        defaults = {'master': True, 'oblivion_sound': True, 'oblivion_confirm': False, 'oblivion_overlay': True, 'ultima_sound': True, 'magical_sound': True, 'ultima_confirm': False, 'magical_confirm': False, **{key: default for key, _, _, default in OPTIONS}}
        saved = saved if isinstance(saved, dict) else {}
        self.ocular_profiles=OcularProfiles(saved.get('ocular_profiles'))
        self.reticle_options=reticle_preferences(saved.get('reticle_options'))
        self.xray_edge_options=xray_preferences(saved.get('xray_edge_options'))
        self.ion_visual_options=ion_visual_preferences(saved.get('ion_visual_options'))
        # A legacy shared switch migrates to two independent switches.
        legacy_ions=saved.get('ions') if type(saved.get('ions')) is bool else True
        defaults.update(ions_xray=legacy_ions,ions_uv=legacy_ions)
        legacy_view = 'tilted' if saved.get('ocular_axis') is True else 'flat'
        view = saved.get('ocular_view')
        self.ocular_view = view if isinstance(view, str) and view in VIEWS else legacy_view
        if type(saved.get('field')) is bool:
            defaults['ocular_field'] = saved['field']
        self.flags = {key: saved[key] if type(saved.get(key)) is bool else default
                      for key, default in defaults.items()}
        self.flags['ions']=True  # legacy runtime gate; per-source preferences are authoritative
        self.oblivion_light_levels=normalize_levels(saved.get('oblivion_light_levels'))
        level=saved.get('oblivion_overlay_strength',1)
        self.oblivion_overlay_strength = level if isinstance(level,int) and 0 <= level < len(OBLIVION_OVERLAY_STRENGTHS) else 1

    def on(self, key):
        return self.flags['master'] and self.flags[key]

    def overlay_strength_label(self):
        return OBLIVION_OVERLAY_STRENGTHS[self.oblivion_overlay_strength][0]

    def overlay_strength_scale(self):
        return OBLIVION_OVERLAY_STRENGTHS[self.oblivion_overlay_strength][1]

    def cycle_overlay_strength(self):
        self.oblivion_overlay_strength=(self.oblivion_overlay_strength+1)%len(OBLIVION_OVERLAY_STRENGTHS)

    def reset(self):
        self.swap_tick = None
        self.swap_from = 0.
        self.xray_tick = None
        # Giro del ocular: ángulo acumulado φ (0 = el + arriba, π = el + abajo). Siempre crece (antihorario).
        self.phi_from = 0.
        self.phi_to = None
        self.phi_ticks = OCULAR_SWAP_TICKS
        self.linear_turn = False
        self._trail = None
        self._add = None                    # capa aditiva (flujo y destello), del tamaño de la lente
        self._mask = None                   # máscara circular que recorta esa capa a la lente

    def positive_position(self, tick, sign, *, ocular=False):
        """0 at the upper contact, 1 at the lower. Signed voltage is positive upwards."""
        target = float(sign > 0)
        if self.swap_tick is None:
            return target
        start = self.ocular_from if ocular else self.swap_from
        duration = OCULAR_SWAP_TICKS if ocular else SWAP_TICKS
        t = max(0., min(1., (tick - self.swap_tick) / duration))
        return start + (target-start) * t*t*(3-2*t)

    def flip(self, lab):
        """Se llama justo ANTES de invertir lab.sign. La física cambia al instante; esto solo prepara el dibujo."""
        self.swap_from = self.positive_position(lab.tick, lab.sign)
        current = self.ocular_angle(lab.tick, lab.sign)
        goal = 0. if lab.sign > 0 else math.pi           # polaridad que tendrá lab.sign tras invertirse
        active = self.swap_tick is not None and lab.tick-self.swap_tick < self.phi_ticks and self.phi_to != self.phi_from
        self.linear_turn = self.ocular_view == 'edge'
        self.phi_from = current % TAU
        if not lab.voltage or not self.on('ocular_spin'):
            self.phi_from = self.phi_to = goal
            self.phi_ticks = 1
        elif self.linear_turn:
            # Inversión interrumpida: volver al polo solicitado por el arco más corto.
            # En reposo, cada media vuelta completa alterna el signo que pasa por delante.
            distance = math.remainder(goal-self.phi_from, TAU) if active else math.pi
            self.phi_to = self.phi_from + distance
            self.phi_ticks = max(1, round(AXIS_SWAP_TICKS * abs(distance) / math.pi))
        else:
            distance = (goal-self.phi_from) % TAU
            if distance < 1e-6:
                distance = TAU
            self.phi_to = self.phi_from + distance
            swap = AXIS_SWAP_TICKS if self.ocular_view != 'flat' else OCULAR_SWAP_TICKS
            self.phi_ticks = max(swap // 2, round(swap * distance / math.pi))
        self.swap_tick = lab.tick

    def ocular_angle(self, tick, sign):
        """Ángulo φ del signo + en el ocular. El + está en (−RIM·sen φ, −RIM·cos φ): φ crece en sentido antihorario."""
        goal = math.pi if sign > 0 else 0.
        if self.phi_to is None or abs((self.phi_to - goal + math.pi) % TAU - math.pi) > 1e-6:
            return goal                                   # sesión recién abierta o polaridad fijada sin pasar por flip()
        t = max(0., min(1., (tick - self.swap_tick) / self.phi_ticks))
        fraction = t if self.linear_turn else t*t*(3-2*t)
        return self.phi_from + (self.phi_to - self.phi_from) * fraction

    def ocular_progress(self, tick):
        """0 en reposo, 0..1 durante el giro."""
        if self.phi_to is None or self.swap_tick is None:
            return 0.
        t = (tick - self.swap_tick) / self.phi_ticks
        return t if 0 <= t < 1 else 0.

    def charge_points(self, phi, view):
        """[(x, y, z, k, color, positive)] respecto al centro del ocular, ordenadas de lo más lejano a lo más cercano.

        El − es siempre el antípoda del +. Plano: ambos en el borde, a distancia RIM del centro. Sobre un eje: el
        recorrido 3D proyectado con perspectiva (k escala el tamaño del disco)."""
        if view == 'flat':
            x, y = -RIM*math.sin(phi), -RIM*math.cos(phi)
            return [(x, y, 0., 1., POSITIVE, True), (-x, -y, 0., 1., NEGATIVE, False)]
        points = []
        for sign, color, positive in ((1, POSITIVE, True), (-1, NEGATIVE, False)):
            if view == 'edge':
                # Proyección de canto. La profundidad modifica el disco, no su centro en pantalla.
                x, y = 0., -sign*RIM*math.cos(phi)
                z = sign*RIM*math.sin(phi)
                k = 1 + .48*z/RIM
            else:
                x, y, z, k = axis_point((0., sign*RIM, 0.), phi)
            points.append((x, y, z, k, color, positive))
        return sorted(points, key=lambda point: point[2])

    def mapper(self, phi, axis, cx, cy):
        """Función (a, b) → (x, y, z) que lleva el patrón de reposo (a a la derecha, b hacia ABAJO, respecto al centro)
        a la pantalla en el ángulo phi. Plano: giro antihorario de ángulo phi. Sobre un eje: el mismo ángulo, pero el
        patrón se voltea en 3D como una tarjeta, y z indica cuánto se acerca al observador."""
        if not axis:
            sin, cos = math.sin(phi), math.cos(phi)

            def at(a, b):
                return cx + a*cos + b*sin, cy - a*sin + b*cos, 0.
            return at

        def at(a, b):
            x, y, z, _ = axis_point((a, -b, 0.), phi)
            return cx + x, cy + y, z
        return at

    @staticmethod
    def edge_mapper(phi, cx, cy):
        sine, cosine = math.sin(phi), math.cos(phi)
        def at(a, b):
            return cx+a, cy+b*cosine, -b*sine
        return at

    def layer(self):
        """Capa negra para luz aditiva, y su máscara circular (se crean al primer uso)."""
        if self._add is None:
            self._add = raster_surface(pg, (LAYER, LAYER))
            self._mask = raster_surface(pg, (LAYER, LAYER))
            self._mask.fill((0, 0, 0))
            draw.circle(self._mask, (255, 255, 255), (LAYER//2, LAYER//2), RIM-1)
        self._add.fill((0, 0, 0))
        return self._add

    def crossings(self):
        """Instantes, en fracción del giro en curso, en que el + y el − se cruzan en el centro (φ = π/2 mod π).

        Se resuelve la inversa del suavizado t²(3−2t) por bisección; vale también para un giro interrumpido."""
        if self.phi_to is None or self.swap_tick is None or self.phi_to == self.phi_from:
            return []
        found = []
        lower, upper = sorted((self.phi_from,self.phi_to))
        k = math.ceil((lower - math.pi/2) / math.pi)
        crossing = math.pi/2 + k*math.pi
        while crossing <= upper + 1e-9:
            goal = (crossing - self.phi_from) / (self.phi_to - self.phi_from)
            if 0 < goal <= 1:
                if self.linear_turn:
                    found.append(goal)
                else:
                    lo, hi = 0., 1.
                    for _ in range(24):
                        mid = (lo+hi) / 2
                        if mid*mid*(3-2*mid) < goal:
                            lo = mid
                        else:
                            hi = mid
                    found.append((lo+hi) / 2)
            crossing += math.pi
        found.sort()
        return found

    def burst_phase(self, lab):
        """0..1 durante el destello del cruce más reciente; None si no hay ninguno en curso."""
        best = None
        for fraction in self.crossings():
            age = lab.tick - self.swap_tick - fraction*self.phi_ticks
            if 0 <= age < BURST_TICKS:
                best = age / BURST_TICKS
        return best

    def ocular_field(self, surface, lab, cx, cy, reticle):
        """Anotaciones de placa alrededor de la lente. Solo dibuja: no lee ni altera el estado físico.

        En las vistas plana e inclinada, las líneas de campo giran el mismo ángulo φ que los signos, de modo que
        siempre apuntan del + al −. La física, el indicador lateral y el REC cambian al instante: este giro es una
        representación estilizada de unas décimas de segundo. De canto las flechas indican siempre el campo aplicado.

        Paso 16: con «Giro sobre un eje» el patrón se voltea en 3D; con «Flujo del campo» unos pulsos de luz recorren
        las líneas del + al − y cada carga lleva un halo. Todo lo nuevo se dibuja sobre una capa aditiva recortada a
        la lente, de modo que nunca oscurece ni sale del vidrio."""
        if not self.on('ocular_field') or not lab.voltage:
            return
        spin = self.on('ocular_spin')
        goal = math.pi if lab.sign > 0 else 0.
        phi = self.ocular_angle(lab.tick, lab.sign) if spin else goal
        progress = self.ocular_progress(lab.tick) if spin else 0.
        moving = progress > 0
        view = self.ocular_view if spin else 'flat'
        tilted = view == 'tilted'
        axis = tilted and self.swap_tick is not None and 0 <= lab.tick-self.swap_tick < self.phi_ticks
        edge_lines = view == 'edge' and self.on('ocular_edge_lines')
        field_phi = goal if view == 'edge' else phi
        flow = self.on('ocular_flow')
        gain = strength(lab)
        glow_level = .45 * math.sin(math.pi * progress) if moving else 0.
        shaft = (round(45+20*gain), round(68+27*gain), round(75+30*gain))
        head = (round(91+35*gain), round(133+39*gain), round(141+40*gain))
        if glow_level:
            shaft = tuple(round(a + (b-a)*glow_level) for a, b in zip(shaft, head))
            head = tuple(min(255, round(c + 70*glow_level)) for c in head)
        def field_map(x, y):
            if edge_lines:
                return self.edge_mapper(phi, x, y)
            return self.mapper(field_phi, axis, x, y)
        at = field_map(cx, cy)

        def line(p, q, color):
            if moving:
                draw.aaline(surface, color, p[:2], q[:2])
            else:
                draw.line(surface, color, (round(p[0]), round(p[1])), (round(q[0]), round(q[1])))

        for fraction in FLOW_FRACTIONS:
            a = round(RIM*fraction)
            inner = round(math.sqrt((.72*RIM)**2 - a*a))
            outer = round(math.sqrt((RIM-16)**2 - a*a))
            for side in (-1, 1):
                b = side*round(inner+.37*(outer-inner))
                tip = at(a, b)
                line_color, head_color = shaft, head
                if axis or edge_lines:                     # lo que se acerca brilla más y lo que se aleja se apaga
                    light = depth_light(tip[2])
                    line_color, head_color = shade(shaft, light), shade(head, light)
                line(at(a, side*inner), at(a, side*outer), line_color)
                points = [at(a-4, b-4), tip, at(a+4, b-4)]      # la punta apunta en el sentido del campo
                if moving:
                    draw.aalines(surface, head_color, False, [p[:2] for p in points])
                else:
                    draw.aalines(surface, head_color, False, [(round(p[0]), round(p[1])) for p in points])
        burst = self.burst_phase(lab) if tilted else None
        if flow or burst is not None:
            layer = self.layer()
            centre = LAYER // 2
            if flow:
                self.pulses(layer, lab, field_map(centre, centre), gain)
            if burst is not None:
                self.burst(layer, burst)
            layer.blit(self._mask, (0, 0), special_flags=pg.BLEND_RGB_MULT)
            surface.blit(layer, (cx-centre, cy-centre), special_flags=pg.BLEND_RGB_ADD)
        blit_anchor(surface,reticle,(cx,cy),(reticle.get_width()//2,reticle.get_height()//2))
        if spin and self.on('ocular_trail'):
            self.trail(surface, lab, cx, cy)
        for x, y, z, k, color, positive in self.charge_points(phi, view):
            f = depth_light(z)
            tone = shade(color, f) if f != 1. else color
            x, y = round(cx+x), round(cy+y)
            radius, arm = round(8*k), max(2, round(4*k))
            if flow:
                glow(surface, (x, y), round(22*k), color, (.85 + .15*math.sin(math.pi*progress)) * min(1., f))
            draw.circle(surface, BG, (x, y), radius)
            draw.aacircle(surface, tone, (x, y), radius, 1)
            draw.line(surface, tone, (x-arm, y), (x+arm, y), 2)
            if positive:
                draw.line(surface, tone, (x, y-arm), (x, y+arm), 2)

    def pulses(self, layer, lab, at, gain):
        """Pulsos de luz que viajan de un extremo al otro de cada línea de campo, en el sentido del campo (+ → −).

        Se calculan en las coordenadas del patrón de reposo y se pasan por la misma transformación que las flechas:
        al girar o voltearse el patrón, los pulsos van con él y siguen yendo del + al −. Solo se ven en los tramos
        dibujados de la línea: la zona central, reservada para seguir las gotas, queda despejada."""
        speed = FLOW_SPEED[0] + (FLOW_SPEED[1]-FLOW_SPEED[0])*gain
        clock = lab.tick / HZ * speed
        tint = (round(105+95*gain), round(200+40*gain), round(205+40*gain))
        steps = 7
        for fraction in FLOW_FRACTIONS:
            a = round(RIM*fraction)
            inner = math.sqrt((.72*RIM)**2 - a*a)
            outer = math.sqrt((RIM-16)**2 - a*a)
            # La fase solo depende de |a|: con el giro sobre un eje, la línea de a acaba en el lugar de la de −a (el patrón
            # se refleja en vez de rotar 180°), y así los pulsos no saltan al terminar el giro.
            shift = .27 if abs(fraction) < .5 else 0.
            for n in range(2):
                head = (clock + shift + .5*n) % 1.
                previous = None
                for m in range(steps+1):
                    u = head - FLOW_TAIL*m/steps
                    if u < 0:
                        break
                    b = -outer + 2*outer*u
                    reach = abs(b)
                    visible = max(0., min(1., (reach-inner)/26., (outer-reach)/12.))
                    level = (1 - m/steps)**1.7 * visible
                    point = at(a, b)[:2]
                    if previous is not None and max(previous[1], level) > .03:
                        mean = (previous[1] + level) / 2
                        draw.aaline(layer, tuple(round(c*mean) for c in tint), previous[0], point)
                    if m == 0 and level > .2:
                        draw.circle(layer, tuple(min(255, round((c+60)*level)) for c in tint),
                                       (round(point[0]), round(point[1])), 2)
                    previous = (point, level)

    def burst(self, layer, phase):
        """Destello cuando el + y el − se cruzan en el centro: un anillo que se abre y un fogonazo breve."""
        centre = LAYER // 2
        fade = (1 - phase)**1.6
        radius = round(8 + .58*RIM*(1 - (1-phase)**2))
        draw.aacircle(layer, tuple(round(c*fade) for c in (200, 238, 236)), (centre, centre), radius, 2)
        glow(layer, (centre, centre), 34, (255, 255, 255), .9*(1-phase)**3)

    def trail(self, surface, lab, cx, cy):
        """Estela: posiciones pasadas de cada signo, más tenues y pequeñas cuanto más antiguas."""
        if self.phi_to is None or self.swap_tick is None:
            return
        view = self.ocular_view
        # La estela de canto cruza la regla graduada. Un rastro corto deja visibles las divisiones.
        trail_ticks = round(.14*HZ) if view == 'edge' else TRAIL_TICKS
        if lab.tick - self.swap_tick > self.phi_ticks + trail_ticks:
            return
        if self._trail is None:
            self._trail = raster_surface(pg, (LAYER, LAYER), pg.SRCALPHA)
        layer = self._trail
        layer.fill((0, 0, 0, 0))
        centre = LAYER // 2
        drawn = False
        previous = None
        for k in range(TRAIL_DOTS):
            age = TRAIL_DOTS - k                            # el punto más antiguo es k = 0
            tick = lab.tick - round(trail_ticks * age / TRAIL_DOTS)
            if tick < self.swap_tick:
                continue
            charges = self.charge_points(self.ocular_angle(tick, lab.sign), view)
            first = next(c for c in charges if c[5])
            point = (round(first[0]), round(first[1]))
            if point == previous:
                continue
            previous = point
            u = k / TRAIL_DOTS
            if view == 'edge':
                alpha = round(165*u**1.3)
                radius = 1 + round(3*u)
            else:
                alpha = round(170*u**1.4)
                radius = 2 + round(5*u)
            for x, y, z, scale, color, positive in charges:
                tone = shade(color, depth_light(z)) if view == 'edge' else color
                draw.circle(layer, (*tone, alpha), (centre+round(x), centre+round(y)), max(1, round(radius*scale)))
            drawn = True
        if drawn:
            surface.blit(layer, (cx-centre, cy-centre))

    def electrodes(self, surface, lab, x, top, bottom):
        if not self.on('field') or not lab.voltage:
            return
        gain = strength(lab)
        upper, lower = (NEGATIVE, POSITIVE) if lab.sign > 0 else (POSITIVE, NEGATIVE)
        x, top, bottom = round(x), round(top), round(bottom)
        for y, color in ((top, upper), (bottom, lower)):
            draw.line(surface, color, (x-26, y), (x+26, y), 2)
        count = 3 + round(4*gain)
        # The guide lines stay fixed. Each chevron moves from + to −.
        phase = (lab.tick/HZ * (.33+.8*gain)) % 1.
        travel = (1-phase) if lab.sign > 0 else phase
        yy = round(top+9 + (bottom-top-18)*travel)
        direction = -lab.sign
        line = (round(107+49*gain), round(151+48*gain), round(158+44*gain))
        for j in range(count):
            xx = x-23+round(46*j/(count-1))
            draw.aaline(surface, line, (xx, top+5), (xx, bottom-5))
            draw.lines(surface, (202,222,218), False,
                          [(xx-3, yy-3*direction), (xx, yy), (xx+3, yy-3*direction)], 2)
        f = self.positive_position(lab.tick, lab.sign)
        # Paso 41: acercar los distintivos ± al eje de las placas para que se
        # perciban mejor centrados en el capacitor, pero conservando un pequeño
        # desvío durante la inversión de polaridad para que ambos sigan legibles.
        badge_offset = 18
        bend = round(6*math.sin(math.pi*f))
        for pos, dx, color, positive in ((f, bend, POSITIVE, True), (1-f, -bend, NEGATIVE, False)):
            xx, yy = x+badge_offset+dx, round(top+(bottom-top)*pos)
            draw.circle(surface, (32,42,46), (xx,yy), 8)
            draw.circle(surface, color, (xx,yy), 8, 2)
            draw.line(surface, color, (xx-4,yy), (xx+4,yy), 2)
            if positive:
                draw.line(surface, color, (xx,yy-4), (xx,yy+4), 2)

    def uv_active(self, lab):
        return self.on('uv') and lab.source and lab.source_kind == 'uv'

    def xray_active(self, lab):
        return self.on('xray') and lab.source and lab.source_kind == 'xray'

    def ocular_xray_edge(self,surface,lab,cx,cy):
        opts=self.xray_edge_options
        flashes=xray_flashes(lab.tick,HZ,opts,self.flags['master'] and lab.source and lab.source_kind=='xray')
        if not flashes:return
        # All extra light is clipped to the optical rim (never to the droplets).
        layer=raster_surface(pg,(502,502));layer.fill((0,0,0))
        radius=round(RIM*opts['extent']/100)
        for angle,level in flashes:
            center=(251+244*math.cos(angle),251+244*math.sin(angle))
            glow(layer,center,radius,(135,211,255),level)
        layer.blit(xray_ring_mask(),(0,0),special_flags=pg.BLEND_RGB_MULT)
        blit_anchor(surface,layer,(cx,cy),(251,251),pg.BLEND_RGB_ADD)

    def indicator_color(self, tick):
        age = tick - self.xray_tick if self.xray_tick is not None else HZ
        return (217, 241, 255) if 0 <= age < HZ//9 else (123, 174, 200)


@raster_cache(maxsize=2)
def xray_ring_mask():
    mask=raster_surface(pg,(502,502));mask.fill((0,0,0))
    draw.circle(mask,(255,255,255),(251,251),249)
    draw.circle(mask,(0,0,0),(251,251),232)
    return mask


@raster_cache(maxsize=2)
def uv_glass(bench=False):
    """A static false-colour wash. The reticle is engraved above this layer."""
    size = 2*RIM+1
    surf = raster_surface(pg, (size, size), pg.SRCALPHA)
    for radius in range(RIM-1, 0, -1):
        u = radius/RIM
        alpha = round(12 + 38*u**3)
        draw.circle(surf, (105,68,178,alpha), (RIM,RIM), radius)
    return raster_resize(pg, surf, (174,120)) if bench else surf
