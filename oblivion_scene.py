"""Oblivion, escena de plumas. Tiempo visual en segundos; no modifica Lab.
Coordenadas normalizadas respecto al radio del ocular, y positiva hacia abajo.
"""
from dataclasses import dataclass
from math import sin

SWITCH = 3.0
FADE_START = 3.4
FADE_END = 4.0
CUT_END = 4.3
FLASH_START = 5.5
PURGE_TIME = 5.9
WHITE_END = 6.05
DURATION = 7.5


def clamp(x):
    return max(0., min(1., x))


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


@dataclass(frozen=True)
class Feather:
    sprite: int
    x: float
    y: float
    size: float  # ancho del lienzo cuadrado en radios, no altura de silueta
    angle: float
    delay: float
    rise: float
    drift: float
    sway: float
    phase: float


# Composición dirigida, escalas y tiempos independientes. No coordenadas polares.
FEATHERS = (
    Feather(5,-.18,-.21,.37,-32,.08,.15,-.07,.018,1.1),
    Feather(2,.21,-.16,.46,39,.19,.13,.09,.022,2.6),
    Feather(4,-.34,.06,.44,48,.12,.16,-.10,.024,.4),
    Feather(7,.32,.13,.40,-47,.26,.12,.09,.026,2.0),
    Feather(3,-.06,-.04,.47,-11,.04,.14,.02,.019,3.0),
    Feather(6,.03,.27,.62,61,.22,.16,.04,.029,1.3),
    Feather(1,-.32,.29,.56,-48,.31,.12,-.09,.026,.8),
    Feather(0,.30,.35,.78,38,.13,.17,.07,.032,2.3),
    Feather(2,-.13,.15,.92,-37,.00,.14,-.035,.027,1.9),
    Feather(5,.09,-.36,.29,76,.33,.095,.04,.013,2.9),
    Feather(7,-.43,.21,.33,-65,.38,.105,-.07,.015,3.4),
)


@dataclass(frozen=True)
class Pose:
    sprite: int
    x: float
    y: float
    size: float
    angle: float
    opacity: float
    violet: bool


def poses(t):
    """Pure sampling; no accumulated state, deterministic under reverse/seek."""
    if not 0 <= t < FADE_END:
        return ()
    result=[]
    for f in FEATHERS:
        u=max(0.,t-f.delay)
        appear=smooth(u/.62)
        fade=1-smooth((t-FADE_START)/(FADE_END-FADE_START))
        a=appear*fade
        if a<=0: continue
        # Vertical position is strictly rising; lateral oscillation is small.
        x=f.x+f.drift*u+f.sway*(sin(1.55*u+f.phase)-sin(f.phase))
        y=f.y-f.rise*u
        angle=f.angle+9*(sin(1.18*u+f.phase)-sin(f.phase))
        result.append(Pose(f.sprite,x,y,f.size,angle,a,t>=SWITCH))
    return tuple(result)


def veil(t):
    """Soft dimming on the real ocular, then a clean dark cut at 4.0 s."""
    if not 0<=t<=CUT_END: return 0.
    return .30*smooth(t/.65)+.70*smooth((t-FADE_START)/(FADE_END-FADE_START))


@dataclass(frozen=True)
class OpticalLayer:
    asset: str
    x: float
    y: float
    width: float  # diámetros en unidades de radio
    height: float
    opacity: float


@dataclass(frozen=True)
class OpticalFrame:
    dark: float
    layers: tuple
    white: float


def optics(t):
    """Escena óptica pura: ninguna modificación física ni acumulación temporal.

    PURGE_TIME es el marcador para la futura integración, no ejecuta la purga.
    """
    if t < CUT_END or t > DURATION:
        return OpticalFrame(0., (), 0.)
    if t >= PURGE_TIME:
        # En la transición blanca desaparece el fondo oscuro, no se vuelve a él.
        white = 1-smooth((t-WHITE_END)/(DURATION-WHITE_END))
        return OpticalFrame(0., (), white)
    u = smooth((t-CUT_END)/(FLASH_START-CUT_END))
    f = smooth((t-FLASH_START)/(PURGE_TIME-FLASH_START))
    ignition = smooth((t-CUT_END)/.20)
    # Bloom y reflejos ópticos de una fuente puntual; sin geometría de rayos.
    layers = [
        OpticalLayer('bloom',0,0,.85+1.85*u,.85+1.85*u,ignition*(.40+.60*u)),
        OpticalLayer('ghost',-.48,.28,.38,.38,ignition*.19*u*(1-f)),
        OpticalLayer('ghost',.34,-.20,.19,.19,ignition*.23*u*(1-f)),
        OpticalLayer('ghost',.65,-.38,.31,.31,ignition*.13*u*(1-f)),
        OpticalLayer('flare',0,0,.45+1.48*u,.055+.09*u,ignition*(.26+.46*u)*(1-f)),
        OpticalLayer('core',0,0,.035+.29*u,.035+.29*u,ignition),
    ]
    if t>=FLASH_START:
        # El disco opaco alcanza todo el ocular antes del marcador de purga.
        diameter=.22+3.15*f
        layers.append(OpticalLayer('white',0,0,diameter,diameter,1.))
    return OpticalFrame(1.,tuple(layers),0.)
