"""Decoración del banco: coordenadas de bench.jpg (1200 × 675).
No modifica el reloj, las gotas, el RNG ni las observaciones del laboratorio.
"""
import math

# Ventanas libres entre los tres soportes del render estático.
LEFT, RIGHT = 480, 710
TOP_MARGIN, BOTTOM_MARGIN = 17, 13
SPRAY_SECONDS = .95
PHASE_BINS = 20


def clamp(x):
    return max(0., min(1., x))


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def chamber_box(top, bottom):
    y = round(top) + TOP_MARGIN
    return LEFT, y, RIGHT-LEFT, max(0, round(bottom)-BOTTOM_MARGIN-y)


def spray_phase(tick, start, hz):
    if start is None or hz <= 0:
        return None
    t = (tick-start)/(hz*SPRAY_SECONDS)
    return min(PHASE_BINS-1, int(t*PHASE_BINS)) if 0 <= t < 1 else None


def window_mask(u, v):
    # Desvanecimiento cerca de los bordes, y oclusión del poste central.
    x = LEFT + (RIGHT-LEFT)*u
    edge = smooth(u/.045)*smooth((1-u)/.045)*smooth(v/.10)*smooth((1-v)/.10)
    post = smooth((abs(x-583)-9)/7)
    return edge*post


def lamp_pixel(u, v):
    # Haz horizontal suave, iluminado desde el lado de la lámpara.
    beam = math.exp(-((v-.48)/.15)**2)
    broad = math.exp(-((v-.48)/.32)**2)
    fall = .65+.35*(1-u)
    alpha = round(36*(.76*beam+.24*broad)*fall*window_mask(u,v))
    return (245,220,167,alpha)


def mist_pixel(u, v, phase):
    # Nube breve de aceite difuso, no gotas medibles; se ensancha al bajar.
    t = (phase+.5)/PHASE_BINS
    center = .14+.62*t
    width = .055+.23*t
    env = smooth(t/.13)*(1-smooth((t-.42)/.58))
    plume = math.exp(-((u-.54-.045*math.sin(5*t+v*4))/width)**2-((v-center)/(.18+.14*t))**2)
    folds = .82+.18*math.cos(18*u+6*v-5*t)
    beam = .20+.80*math.exp(-((v-.48)/.29)**2)
    alpha = round(100*env*plume*folds*beam*window_mask(u,v))
    return (230,218,185,alpha)
