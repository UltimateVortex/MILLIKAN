"""Paso 38C: reloj de sobreexposición, independiente de Pygame y de la física."""
from physics import PULSE_TIMING, MAGICAL_WHITE_DELAY

T_BANG = PULSE_TIMING['magical'][0]
T_WHITE = T_BANG + MAGICAL_WHITE_DELAY
T_WHITE_END = T_WHITE + .22
T_CLEAR = 6.68
# Visual impulse only. T_WHITE remains the model-compatible purge boundary.
T_IMPACT = T_BANG + .24
IMPACT_OPACITY = .94


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def whiteout_state(t):
    """(fase, radio exterior/RIM, opacidad global). No contrae el frente al disiparse."""
    if t <= T_BANG or t >= T_CLEAR:
        return 'off', 0., 0.
    if t < T_IMPACT:
        # Rapid ease-out: the organic front crosses the aperture in a few frames.
        u = max(0., min(1., (t-T_BANG)/(T_IMPACT-T_BANG)))
        reach = .16+1.64*(1-(1-u)**3)
        opacity = IMPACT_OPACITY*ease(u/.72)
        return 'grow', reach, opacity
    if t < T_WHITE:
        # The front no longer grows. A faint plasma is visible underneath until
        # the original, exact white synchronization boundary.
        opacity = IMPACT_OPACITY+(1-IMPACT_OPACITY)*ease((t-T_IMPACT)/(T_WHITE-T_IMPACT))
        return 'wash', 1.8, opacity
    if t <= T_WHITE_END:
        return 'full', 1.8, 1.
    return 'dissolve', 1.8, 1-ease((t-T_WHITE_END)/(T_CLEAR-T_WHITE_END))
