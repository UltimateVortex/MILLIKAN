"""Oil-drop experiment in SI units. Positive y and positive field point upwards."""
import math
import random
from dataclasses import dataclass, asdict
from functools import cached_property
from errors import UserError
from tracking import Tracks
from cinematic_roles import STYLES as CINEMATIC_STYLES, ROLES as CINEMATIC_ROLES, SCOPES as CINEMATIC_SCOPES
from oblivion_scene import PURGE_TIME, DURATION as OBLIVION_DURATION

E = 1.602176634e-19
G = 9.80665
KB = 1.380649e-23
TEMP = 293.15
PRESSURE = 101325.0
AIR = 1.204
ETA = 1.81e-5
SLIP = 8.2e-3 / PRESSURE  # historical linear model
SLIP_MODELS = ('linear_v1', 'allen_raabe_1982')
SLIP_DEFAULT = SLIP_MODELS[1]
LAMBDA_REF, LAMBDA_T_REF, LAMBDA_P_REF = 67.3e-9, 296.15, 101300.0
SLIP_A1, SLIP_A2, SLIP_A3 = 1.155, .471, .596
GAP = .008
GAP_MIN = .004
PRIME_TICKS = 24
DISCHARGE_TICKS = 20
HZ = 120
DT = 1 / HZ
VMAX = 2000
T_RANGE = (273.15, 313.15)
P_RANGE = (60000., 110000.)
M_AIR = 0.02897
R_GAS = 8.31446261815324

# --- Fuentes ionizantes (paso 12) -------------------------------------------------
# Ultima sigue disponible internamente para las demostraciones históricas.
SOURCE_KINDS = ('xray', 'uv', 'corona')
CORONA_RANGES = {'corona_mean': (1,100), 'corona_spread': (0,30), 'corona_probability': (0,100)}
CORONA_DEFAULTS = {'corona_mean':30,'corona_spread':10,'corona_probability':100, 'corona_sign':'mixed','corona_size':'none'}
# Modelos fenomenológicos de carga de nacimiento, independientes del radio.
BIRTH_CHARGE_MODELS = ('uniform','gaussian','legacy')
BIRTH_CHARGE_DEFAULTS = {'birth_charge_model':'uniform','birth_charge_limit':10,'birth_charge_sigma':2.5}
BIRTH_CHARGE_RANGES = {'birth_charge_limit':(1,20),'birth_charge_sigma':(.5,10.)}
LEGACY_BIRTH_CHARGES = (1,2,3,4,5,6,-2,-3)
CORONA_SIGNS = ('positive','negative','mixed')
CORONA_SIZES = ('none','area')
PULSE_STYLES = ('ultima', 'magical')    # estilo del pulso (paso 38): cada uno trae su audio y sus tiempos
ULTIMA_MODES = ('neutral', 'random', 'restore')
ULTIMA_SIZES = ('none', 'area')
ION_SCALINGS = ('area', 'fixed')
CHOICES = {'birth_charge_model':BIRTH_CHARGE_MODELS, 'source_kind': SOURCE_KINDS+('ultima',), 'corona_sign':CORONA_SIGNS, 'corona_size':CORONA_SIZES, 'pulse_style': PULSE_STYLES, 'ultima_mode': ULTIMA_MODES,
           'ultima_size': ULTIMA_SIZES, 'ion_scaling': ION_SCALINGS}
# Saltos de carga por segundo y por gota con el radio de referencia R_REF (convención del
# simulador). Rayos X conserva la frecuencia del paso 11; UV es menos frecuente y casi
# siempre arranca electrones (la gota se vuelve más positiva).
ION_RATE = {'xray': .38, 'uv': .12}
ION_PLUS = {'xray': .5, 'uv': .9}      # probabilidad de que un salto sea +1
ION_DEFAULTS = {f'{kind}_{param}': value for kind in ION_RATE for param,value in (('rate',ION_RATE[kind]),('plus',ION_PLUS[kind]),('scaling','area'))}
ION_RANGES = {f'{kind}_{param}': bounds for kind in ION_RATE for param,bounds in (('rate',(0.,2.)),('plus',(0.,1.)))}
R_MIN = .52e-6                          # menor radio candidato al nacer
R_MAX = .96e-6                          # mayor radio candidato al nacer
R_REF = (R_MIN + R_MAX)/2                # media de los candidatos; referencia de ionización
# Pulso Ultima: carga previa, onda que cruza el ocular y duración total de la animación.
ULTIMA_FIRE = 3.0                       # s desde el disparo hasta la detonación
ULTIMA_WAVE = .62                       # s que tarda la onda en cruzar el ocular
ULTIMA_TOTAL = 6.95                     # s de animación (= assets/ultima.wav)
ULTIMA_CORE = .30                       # fracción de RIM con efecto pleno
ULTIMA_REACH = 1.10                     # fracción de RIM donde el efecto llega a cero
# Tiempos de cada estilo: (segundos hasta la detonación, segundos que tarda la onda, duración total).
# Magical Splash Flare: la detonación del audio original está en 4.54 s y dura 7.42 s (assets/magical.wav).
PULSE_TIMING = {'ultima': (ULTIMA_FIRE, ULTIMA_WAVE, ULTIMA_TOTAL), 'magical': (4.54, .9, 7.42)}
MAGICAL_WHITE_DELAY = 1.06  # shared with the optical compositor

@dataclass(frozen=True)
class Air:
    temperature_K: float = TEMP
    pressure_Pa: float = PRESSURE
    legacy: bool = False
    slip_model: str = SLIP_DEFAULT

    def __post_init__(self):
        for value, bounds, unit in ((self.temperature_K, T_RANGE, 'K'),
                                    (self.pressure_Pa, P_RANGE, 'Pa')):
            if type(value) not in (int, float) or not bounds[0] <= value <= bounds[1]:
                raise UserError(f'Condición ambiental fuera del intervalo {bounds[0]}–{bounds[1]} {unit}.')
        if type(self.legacy) is not bool or (self.legacy and
                (self.temperature_K != TEMP or self.pressure_Pa != PRESSURE)):
            raise UserError('Modelo ambiental histórico inválido.')
        if self.slip_model not in SLIP_MODELS:
            raise UserError('Modelo de Cunningham inválido.')
        if self.legacy:
            object.__setattr__(self, 'slip_model', SLIP_MODELS[0])

    @cached_property
    def density(self):
        return AIR if self.legacy else self.pressure_Pa * M_AIR / (R_GAS * self.temperature_K)

    @cached_property
    def eta(self):
        t = self.temperature_K
        return ETA * (t / TEMP)**1.5 * ((TEMP + 110.4) / (t + 110.4))

    @cached_property
    def slip(self):
        return 8.2e-3 / self.pressure_Pa

    @cached_property
    def mean_free_path(self):
        t = self.temperature_K
        return LAMBDA_REF * (t/LAMBDA_T_REF) * (LAMBDA_P_REF/self.pressure_Pa) * ((1+110.4/LAMBDA_T_REF)/(1+110.4/t))

    def data(self):
        return dict(temperature_K=self.temperature_K, pressure_Pa=self.pressure_Pa, legacy=self.legacy, slip_model=self.slip_model)

    @classmethod
    def from_data(cls, data):
        # All pre-53B serialized atmospheres used the linear correction.
        return cls(**dict({'slip_model': SLIP_MODELS[0]}, **data))

STANDARD = Air()
HISTORICAL = Air(legacy=True)

def recorded_air(row):
    return Air.from_data(row['air']) if 'air' in row else HISTORICAL

def take_air(take, tick):
    for start, data in reversed(take.get('air_changes', [])):
        if start <= tick:
            return Air.from_data(data)
    return HISTORICAL


def clean(k, v):
    """Normaliza controles: volts entero en [0, VMAX]; light y focus en [0, 1]."""
    if k == 'volts':
        try:
            return int(max(0, min(VMAX, round(float(v)))))
        except (TypeError, ValueError, OverflowError):
            return 0
    if k == 'sign':
        if type(v) is not int or v not in (-1, 1):
            raise UserError('Polaridad inválida: debe ser +1 o -1.')
        return v
    if k == 'field':
        # Historical JSON may encode a switch as an integer 0 or 1.
        if type(v) is bool or (type(v) is int and v in (0, 1)):
            return bool(v)
        raise UserError('Estado del campo inválido: debe ser ON u OFF.')
    if k in BIRTH_CHARGE_RANGES:
        lo,hi=BIRTH_CHARGE_RANGES[k]
        try:
            if isinstance(v,bool) or not math.isfinite(float(v)):return BIRTH_CHARGE_DEFAULTS[k]
            value=max(lo,min(hi,float(v)))
            return round(value) if k=='birth_charge_limit' else round(value,1)
        except (TypeError,ValueError,OverflowError):return BIRTH_CHARGE_DEFAULTS[k]
    if k in CORONA_RANGES:
        lo,hi=CORONA_RANGES[k]
        try:return max(lo,min(hi,round(float(v)))) if not isinstance(v,bool) else CORONA_DEFAULTS[k]
        except (TypeError,ValueError,OverflowError):return CORONA_DEFAULTS[k]
    if k in ION_DEFAULTS:
        if v is None:return None  # historical shared settings / reference constants
        if k.endswith('_scaling'):return v if v in ION_SCALINGS else None
        try:
            if isinstance(v,bool) or not math.isfinite(float(v)):return None
            lo,hi=ION_RANGES[k];return round(max(lo,min(hi,float(v))),2)
        except (TypeError,ValueError,OverflowError):return None
    if k=='corona_sign' and v not in CORONA_SIGNS:return CORONA_DEFAULTS[k]
    if k in CHOICES:
        return v if isinstance(v, str) and v in CHOICES[k] else CHOICES[k][0]
    if k in ('light', 'focus'):
        try:
            f = float(v)
        except (TypeError, ValueError):
            return .5
        return .5 if f != f else max(0., min(1., f))
    return v
OILS = {"Mineral": 886., "Silicona": 960., "Ricino": 955.}
PX = 230000.  # logical pixels per metre
RIM = 229
# The full circular optical field must stay inside the physical gap.
# Round the projected radius outward to 0.05 mm, plus a 0.05 mm clearance.
OPTICAL_MARGIN = (math.ceil((RIM / PX) / .00005) + 1) * .00005
INITIAL_FOCUS = GAP - OPTICAL_MARGIN
# Initial condition for droplets entering through the upper plate: 15–40 µm
# beneath the surface, outside the uppermost optical field (clearance ~54 µm).
INLET_NEAR = .000015
INLET_FAR = .000040

def optical_bounds(gap):
    return OPTICAL_MARGIN, gap - OPTICAL_MARGIN

def optical_center(gap, height):
    lo, hi = optical_bounds(gap)
    return min(hi, max(lo, height))
ULTIMA_FIRE_TICKS = round(ULTIMA_FIRE * HZ)
ULTIMA_WAVE_TICKS = round(ULTIMA_WAVE * HZ)
ULTIMA_TICKS = round(ULTIMA_TOTAL * HZ)

def pulse_ticks(style='ultima'):
    """(ticks hasta la detonación, ticks de la onda, ticks totales) del estilo de pulso."""
    if style == 'oblivion':
        return round(PURGE_TIME*HZ), 0, round(OBLIVION_DURATION*HZ)
    fire, wave, total = PULSE_TIMING.get(style, PULSE_TIMING['ultima'])
    return round(fire * HZ), round(wave * HZ), round(total * HZ)

def cinematic_action_tick(style, mode):
    """Apply purge at Magical's complete whiteout; other actions at detonation."""
    if style == 'magical' and mode == 'purge':
        return round((PULSE_TIMING[style][0] + MAGICAL_WHITE_DELAY)*HZ)
    return pulse_ticks(style)[0]


def wave_radius(age, style='ultima'):
    """Radio en píxeles del frente de la onda, `age` segundos después de la detonación.
    Las animaciones (ultima.py, magical.py) dibujan el frente con esta misma función."""
    u = max(0., min(1., age / PULSE_TIMING.get(style, PULSE_TIMING['ultima'])[1]))
    return 22 + RIM * 1.85 * (1 - (1 - u)**2.2)

def pulse_strength(dist_px, r, size='none'):
    """Intensidad (0–1) del pulso sobre una gota a `dist_px` del centro del ocular.
    Efecto pleno hasta ULTIMA_CORE·RIM y caída suave hasta cero en ULTIMA_REACH·RIM.
    Con size='area' se multiplica por (r/R_MAX)²: las gotas grandes cambian más."""
    r0, r1 = ULTIMA_CORE * RIM, ULTIMA_REACH * RIM
    t = max(0., min(1., (dist_px - r0) / (r1 - r0)))
    s = 1 - t * t * (3 - 2 * t)
    if size == 'area':
        s *= min(1., (r / R_MAX)**2)
    return s

def cunningham(r, air=STANDARD):
    if air.slip_model == SLIP_MODELS[0]:
        return 1 + air.slip/r
    kn = air.mean_free_path/r
    return 1 + kn*(SLIP_A1 + SLIP_A2*math.exp(-SLIP_A3/kn))

def drag(r, air=STANDARD):
    return 6 * math.pi * air.eta * r / cunningham(r, air)

def weight(r, rho, air=STANDARD):
    return (4/3) * math.pi * r**3 * (rho - air.density) * G

def velocity(r, oil, n, voltage, air=STANDARD, gap=GAP):
    return (n * E * voltage / gap - weight(r, OILS[oil], air)) / drag(r, air)

def infer_radius(v0, rho, air=STANDARD):
    """Invert zero-field terminal drift in SI; no birth-radius prior."""
    if not math.isfinite(v0) or v0 >= 0:
        raise UserError("La caída sin campo debe tener pendiente negativa y finita.")
    contrast = rho - air.density
    if not math.isfinite(contrast) or contrast <= 0:
        raise UserError("La densidad de la gota debe superar la del aire.")
    k = -v0 * (9 * air.eta / (2 * contrast * G))
    if not math.isfinite(k) or k <= 0:
        raise UserError("La caída excede el intervalo numérico del cálculo de radio.")
    if air.slip_model == SLIP_MODELS[0]:
        # v = C r(r+s); rationalized positive root avoids cancellation.
        radius = k / (math.hypot(air.slip/2, math.sqrt(k)) + air.slip/2)
    else:
        # r² Cc = r² + λr(A1 + A2 exp(-A3 r/λ)). Both terms are positive.
        # A tighter upper bound also avoids loss of relative precision for tiny K.
        lam = air.mean_free_path
        lo, hi = 0., min(math.sqrt(k), k/(lam*SLIP_A1))
        for _ in range(64):
            mid = lo+(hi-lo)/2
            if mid == lo or mid == hi:
                break
            value = mid*mid + lam*mid*(SLIP_A1+SLIP_A2*math.exp(-SLIP_A3*mid/lam))
            if value > k:
                hi = mid
            else:
                lo = mid
        radius = lo+(hi-lo)/2
    if not math.isfinite(radius) or radius <= 0:
        raise UserError("No se obtuvo un radio positivo y finito.")
    return radius

def regress(points, manual=False):
    if len(points) < 2:
        raise UserError("Marca un tramo visible de al menos 0.25 s.")
    duration=points[-1][0]-points[0][0]
    if not math.isfinite(duration) or (duration < .25 and not math.isclose(duration,.25,rel_tol=0.,abs_tol=1e-12)):
        raise UserError("Marca un tramo visible de al menos 0.25 s.")
    if manual:
        a,b = points[0],points[-1]
        if not all(math.isfinite(value) for point in (a,b) for value in point):
            raise UserError("Los extremos de la lectura deben ser finitos.")
        return (b[1]-a[1])/duration, None
    if not all(math.isfinite(t) and math.isfinite(y) for t,y in points):
        raise UserError("Todas las muestras del ajuste deben ser finitas.")
    if any(b[0]<=a[0] for a,b in zip(points,points[1:])):
        raise UserError("Los tiempos del ajuste deben ser estrictamente crecientes.")
    # Work in local coordinates before centering, especially for imported
    # trajectories with large absolute time or position origins.
    t0,y0=points[0]
    local=[(t-t0,y-y0) for t,y in points]
    try:
        mt=math.fsum(t for t,y in local)/len(local)
        my=math.fsum(y for t,y in local)/len(local)
        xx=math.fsum((t-mt)**2 for t,y in local)
        v=math.fsum((t-mt)*(y-my) for t,y in local)/xx
        rms=math.sqrt(math.fsum((y-my-v*(t-mt))**2 for t,y in local)/len(local))
    except (OverflowError,ValueError,ZeroDivisionError) as exc:
        raise UserError("El ajuste excede el intervalo numérico válido.") from exc
    if not math.isfinite(v) or not math.isfinite(rms):
        raise UserError("El ajuste no produjo resultados finitos.")
    return v, rms

def force_voltage_fit(oil, gap, radius, readings):
    """Signed charge and diagnostics in SI, equal weight per distinct voltage.

    Intercept is free; RMS describes force-group residuals, not uncertainty.
    No reference charge or elementary charge is used.
    """
    from statistics import mean
    if oil not in OILS or not math.isfinite(gap) or gap <= 0 or not math.isfinite(radius) or radius <= 0:
        raise UserError('Aceite, separación o radio inválidos para el ajuste de carga.')
    forces={}
    try:
        for volts,air,v in readings:
            if not math.isfinite(volts) or not math.isfinite(v):
                raise UserError('Voltaje y velocidad deben ser finitos.')
            force=drag(radius,air)*v+weight(radius,OILS[oil],air)
            if not math.isfinite(force):
                raise UserError('La fuerza reconstruida no es finita.')
            forces.setdefault(volts,[]).append(force)
        if len(forces)<2:return None
        voltages=list(forces)
        means=[mean(forces[v]) for v in voltages]
        av,bv=mean(voltages),mean(means)
        dv=[v-av for v in voltages]
        scale=max(abs(v) for v in dv)
        z=[v/scale for v in dv]
        slope_scaled=math.fsum(v*(f-bv) for v,f in zip(z,means))/math.fsum(v*v for v in z)
        slope=slope_scaled/scale
        q=gap*slope
        intercept=bv-slope*av
        residuals=[f-bv-slope_scaled*v for v,f in zip(z,means)]
        rms=math.hypot(*residuals)/math.sqrt(len(residuals))
    except (OverflowError, ValueError, ZeroDivisionError) as exc:
        raise UserError('El ajuste de carga excede el intervalo numérico válido.') from exc
    if not all(math.isfinite(x) for x in (q,intercept,rms)):
        raise UserError('El ajuste de carga no produjo resultados finitos.')
    return dict(q_C=q,intercept_N=intercept,rms_N=rms,voltage_count=len(forces),
                reading_count=sum(map(len,forces.values())))



def velocity_voltage_fit(readings, *, sigma_v=None):
    """55A: free-intercept fit of signed terminal velocity versus effective V.

    readings: (V, Air, v in m/s), one physical drop and one charge epoch.
    Identical recorded Air is required. Equal weight per reading unless all
    positive finite standard velocity uncertainties are explicitly supplied.
    No uncertainty is inferred from RMS or from the residuals of a two-point fit.
    """
    rows = list(readings)
    if len(rows) < 2:
        raise UserError('Se necesitan al menos dos lecturas a voltajes distintos.')
    if any(not isinstance(row, (tuple, list)) or len(row) != 3 for row in rows):
        raise UserError('Cada lectura debe contener voltaje, atmósfera y velocidad.')
    air = rows[0][1]
    if not isinstance(air, Air) or any(not isinstance(a, Air) or a != air for _, a, _ in rows):
        raise UserError('La regresión lineal requiere una atmósfera y modelo de Cunningham constantes.')
    def finite(x):
        return type(x) in (int, float) and math.isfinite(x)
    if any(not finite(V) or not finite(v) for V, _, v in rows):
        raise UserError('Voltajes y velocidades deben ser finitos.')
    volts = [float(V) for V, _, _ in rows]
    velocities = [float(v) for _, _, v in rows]
    lo, hi = min(volts), max(volts)
    if lo == hi:
        raise UserError('Se necesitan al menos dos voltajes efectivos distintos.')
    if sigma_v is None:
        w = [1.] * len(rows)
        weighting = 'equal_readings'
    else:
        sigmas = list(sigma_v)
        if len(sigmas) != len(rows) or any(not finite(s) or s <= 0 for s in sigmas):
            raise UserError('Proporciona una incertidumbre de velocidad positiva y finita por lectura.')
        smin = min(sigmas)
        w = [(smin/s)**2 for s in sigmas]
        if any(x == 0 for x in w):
            raise UserError('Las incertidumbres exceden el rango numérico de ponderación.')
        weighting = 'inverse_variance'
    try:
        # Local, scaled voltages: avoid an ill-scaled normal-equation matrix.
        span = hi - lo
        if not math.isfinite(span):
            raise ValueError('span')
        x = [(V-lo)/span for V in volts]
        sw = math.fsum(w)
        mx = math.fsum(wi*xi for wi, xi in zip(w, x))/sw
        my = math.fsum(wi*yi for wi, yi in zip(w, velocities))/sw
        sxx = math.fsum(wi*(xi-mx)**2 for wi, xi in zip(w, x))
        k = math.fsum(wi*(xi-mx)*(yi-my) for wi, xi, yi in zip(w, x, velocities))/sxx
        slope = k/span
        b = math.fsum((my, -k*mx, -slope*lo))
        residuals = [math.fsum((yi, -my, -k*(xi-mx))) for xi, yi in zip(x, velocities)]
        rms = math.hypot(*residuals)/math.sqrt(len(rows))
        wrms = math.hypot(*(math.sqrt(wi/sw)*ri for wi, ri in zip(w, residuals)))
    except (OverflowError, ValueError, ZeroDivisionError) as exc:
        raise UserError('La regresión velocidad–voltaje no es numéricamente resoluble.') from exc
    if not all(math.isfinite(x) for x in (slope, b, rms, wrms)):
        raise UserError('La regresión velocidad–voltaje no produjo resultados finitos.')
    zero_count = sum(V == 0 for V in volts)
    origin = 'measured' if zero_count else ('interpolated' if lo < 0 < hi else 'extrapolated')
    return dict(slope_m_s_V=slope, intercept_m_s=b, rms_m_s=rms,
                weighted_rms_m_s=wrms, voltage_count=len(set(volts)),
                reading_count=len(rows), zero_count=zero_count,
                voltage_min_V=lo, voltage_max_V=hi, origin=origin,
                weighting=weighting, residual_dof=len(rows)-2)


def general_charge_fit(oil, gap, readings, *, sigma_v=None):
    """55A: infer r and signed q from the same v(V) line, without a 0 V requirement.

    Caller must ensure same drop, stable charge epoch, terminal velocities,
    constant gap and oil. No reference charge or true radius is consulted.
    This is a point-estimate API, not yet the notebook's active estimator.
    """
    if oil not in OILS or type(gap) not in (int, float) or not math.isfinite(gap) or gap <= 0:
        raise UserError('Aceite o separación inválidos para la reconstrucción general.')
    rows = list(readings)
    fit = velocity_voltage_fit(rows, sigma_v=sigma_v)
    b = fit['intercept_m_s']
    if b >= 0:
        raise UserError('Radio no resuelto: el intercepto de velocidad debe ser descendente.')
    air = rows[0][1]
    radius = infer_radius(b, OILS[oil], air)
    beta = drag(radius, air)
    q = beta * gap * fit['slope_m_s_V']
    if not all(math.isfinite(x) for x in (beta, q)) or beta <= 0:
        raise UserError('La reconstrucción general no produjo una carga finita.')
    return dict(fit, r_m=radius, q_C=q, beta_kg_s=beta,
                estimator='velocity_voltage_v1')


def charge_from_velocities(oil, gap, falls, readings):
    """Infer radius from zero-field drift and charge from force versus voltage."""
    from statistics import mean
    by_air={}
    for air,v in falls:
        if not math.isfinite(v):
            raise UserError('La velocidad de caída debe ser finita.')
        by_air.setdefault(air,[]).append(v)
    if not by_air:return None,None
    if oil not in OILS:
        raise UserError('Aceite inválido para la reconstrucción.')
    radii=[(infer_radius(mean(v),OILS[oil],air),len(v))
           for air,v in by_air.items() if mean(v)<0]
    if not radii:return None,None
    radius=sum(r*n for r,n in radii)/sum(n for _,n in radii)
    fit=force_voltage_fit(oil,gap,radius,readings)
    return radius,fit['q_C'] if fit is not None else None


def bridge_hit_fraction(a, b, variance, rng):
    """First-passage fraction conditioned on one boundary being hit.

    a > 0: starting distance; b: signed endpoint distance; variance = 2 D dt.
    The transformed time u=f/(1-f) is inverse Gaussian (or Levy at b=0).
    """
    shape=a*a/variance
    z2=rng.gauss(0.,1.)**2
    if b==0.:
        return shape/(shape+z2)
    inv_mu=abs(b)/a
    w=z2/(2*shape)
    u=1/(inv_mu+w+math.sqrt(w*w+2*w*inv_mu))
    # Stable form of the inverse-Gaussian sampler.
    if rng.random()>1/(1+u*inv_mu):
        u=1/(inv_mu*inv_mu*u)
    return u/(1+u)


def plate_hit(y, dy, r, gap, variance, rng):
    """Return (plate plane, center at contact, time fraction), or None.

    Brownian bridge, conditioned on the proposed free endpoint. Single-wall
    first passage; simultaneous opposite-wall excursions are negligible at
    the supported gap and diffusion scales.
    """
    lo,hi=r,gap-r
    if y<=lo:return 0.,lo,0.
    if y>=hi:return gap,hi,0.
    end=y+dy
    if not variance:
        if end<=lo:return 0.,lo,(lo-y)/dy
        if end>=hi:return gap,hi,(hi-y)/dy
        return None
    if end<=lo:edge,center,a,b=0.,lo,y-lo,end-lo
    elif end>=hi:edge,center,a,b=gap,hi,hi-y,hi-end
    else:
        p_lo=math.exp(-2*(y-lo)*(end-lo)/variance)
        p_hi=math.exp(-2*(hi-y)*(hi-end)/variance)
        if p_lo+p_hi==0.:return None
        u=rng.random()
        if u<p_lo:edge,center,a,b=0.,lo,y-lo,end-lo
        elif u<p_lo+p_hi:edge,center,a,b=gap,hi,hi-y,hi-end
        else:return None
    return edge,center,bridge_hit_fraction(a,b,variance,rng)


@dataclass
class Drop:
    id:int
    x:float
    y:float
    r:float
    oil:str
    n:int
    depth:float
    birth:int
    epoch:int=0
    alive:bool=True
    n0:int|None=None      # carga con la que nació la gota (la usa el modo «Restaurar»)
    def __post_init__(self):
        if self.n0 is None:self.n0=self.n

class Lab:
    pixels_per_m = PX

    def __init__(self, seed=None, guided=False, *, reconstruction_mode='legacy'):
        if reconstruction_mode not in ('legacy','general','general_shared','general_weighted'):
            raise UserError('Método de reconstrucción inválido.')
        self.reconstruction_mode=reconstruction_mode
        self.tracks=Tracks()
        self.seed = random.SystemRandom().getrandbits(52) if seed is None else seed
        self.rng = random.Random(self.seed)
        self.guided = guided
        self.air = STANDARD
        self.tick = 0
        self.volts, self.sign, self.field = 300,1,False
        self.oil, self.light, self.focus = "Mineral", .8,.5
        self.source, self.brown = False, True
        self.source_kind = SOURCE_KINDS[0]
        for key,value in CORONA_DEFAULTS.items():setattr(self,key,value)
        for key,value in BIRTH_CHARGE_DEFAULTS.items():setattr(self,key,value)
        if guided:self.birth_charge_model='legacy'
        self.corona_armed=False
        self.corona_count=0
        self.corona_last_tick=None
        self.pulse_style = PULSE_STYLES[0]
        self.ultima_mode = ULTIMA_MODES[0]
        self.ultima_size = ULTIMA_SIZES[0]
        self.ion_scaling = ION_SCALINGS[0]
        for key in ION_DEFAULTS:setattr(self,key,None)
        self.pulse = None            # pulso Ultima en curso (también guía la animación)
        self.ultima_shot = None      # valor de `shots` en que se lanzó el último pulso (solo informativo; ya no limita el uso)
        self.ultima_count = 0
        self.oblivion_count = 0
        self.gap = GAP
        self.center = INITIAL_FOCUS
        self.primed = False
        self.prime_left = 0
        self.discharge_start = None
        self.discharge_volume = 0.
        self.held, self.compression = False,0.
        self.drops, self.live, self.deposits = {},[],[]
        self.inlet = []  # serialized droplets in transit, not yet in the chamber
        self.events, self.samples, self.readings, self.frames = [],[],[],[]
        self.dose=0.
        self.suction=0.
        self.captures=[]
        self.reference_track=[]
        self.shots=0
        self.selected=None
        self.record=None
        self.visible={}
        self.candidate=None
        self.spacing_note=None
        self.guide_level=0
        self.last_msg=""
    @property
    def voltage(self):
        return self.volts*self.sign if self.field else 0
    def electrical_state(self):
        """Public electrical conditions, independent of visual effects."""
        return dict(volts=self.volts, sign=self.sign, field=self.field,
                    voltage_V=self.voltage, placas_m=self.gap,
                    campo_V_m=self.voltage/self.gap)
    @property
    def time(self):
        return self.tick/HZ
    def log(self,what,**data):
        self.events.append(dict(tick=self.tick,event=what,**data))
    def set_air(self, temperature_K, pressure_Pa):
        new = Air(temperature_K, pressure_Pa, slip_model=self.air.slip_model)
        if self.air != new:
            self.finish()
            self.tracks.split()
            self.air = new
            self.log('atmosfera', air=new.data())

    def change(self,k,v):
        v=clean(k,v)
        if k=='center':v=optical_center(self.gap,v)
        if getattr(self,k)==v:return
        if k=='source' and v and self.source_kind not in ION_RATE:
            raise UserError('Esta fuente no es continua. Elige Rayos X o UV.')
        if k=='source_kind':
            if v not in ION_RATE and self.source:self.change('source',False)
            if self.corona_armed:self.arm_corona(False)
        if k in ('volts','sign','field','source','source_kind','brown','center','light','focus'):
            self.finish()
        if k in ('volts','field','sign','center','brown'):self.tracks.split()
        setattr(self,k,v)
        if k in ('volts','sign','field'):
            self.log(k,value=v,**self.electrical_state())
        else:self.log(k,value=v)
        if k in ('center','focus','light'):self.observe(False)
    @property
    def mounting_locked(self):
        return bool(self.shots or self.drops or self.held or self.readings)

    @property
    def reconstruction_locked(self):
        return bool(self.mounting_locked or self.tracks.rows or self.captures or self.record is not None)

    def set_reconstruction_mode(self, mode):
        if mode not in ('legacy','general','general_shared','general_weighted'):
            raise UserError('Método de reconstrucción inválido.')
        if mode==self.reconstruction_mode:return
        if self.reconstruction_locked:
            raise UserError('Reconstrucción fijada; inicia un experimento nuevo.')
        self.reconstruction_mode=mode
        self.candidate=None
        self.spacing_note=None
        self.__dict__.pop('_track_results',None)

    def set_gap(self, gap):
        if self.mounting_locked:
            raise UserError('El montaje está fijado. Elige la separación en una partida nueva.')
        if not GAP_MIN <= gap <= GAP:
            raise UserError('Elige una separación entre 4 y 8 mm.')
        if gap != self.gap:
            self.center = optical_center(gap, self.center + gap - self.gap)
            self.gap = gap
            self.log('montaje', placas_m=gap)

    @property
    def bulb_shape(self):
        """Fraction of the visible bulb stroke, from relaxed to fully squeezed."""
        if self.held:
            if self.prime_left:
                return 1 - self.prime_left / PRIME_TICKS
            return 1 - self.compression
        if self.discharge_start is not None:
            remaining = max(0., 1 - (self.tick-self.discharge_start)/DISCHARGE_TICKS)
            return 1 - remaining * self.discharge_volume
        return float(self.primed)

    def press(self):
        if self.cinematic_locked:
            raise UserError('Espera a que termine la cinemática.')
        if not self.held:
            self.held=True
            self.prime_left = 0 if self.primed else PRIME_TICKS
            self.discharge_start = None
            self.compression=0.
            self.dose=0.;self.suction=0.
            self.log('compresion')
    def arm_corona(self, enabled=True):
        """One manual request, consumed by the next nonempty aerosol batch."""
        if enabled and (self.source_kind!='corona' or self.cinematic_locked):
            raise UserError('Selecciona Corona antes de preparar la descarga.')
        enabled=bool(enabled)
        if enabled!=self.corona_armed:
            self.corona_armed=enabled;self.log('corona_preparada' if enabled else 'corona_cancelada')
    def birth_charge_options(self):
        return {k:getattr(self,k) for k in BIRTH_CHARGE_DEFAULTS}
    def sample_birth_charge(self):
        """Integer charge before any nozzle corona; zero is a valid state."""
        if self.birth_charge_model=='legacy':return self.rng.choice(LEGACY_BIRTH_CHARGES)
        nmax=self.birth_charge_limit
        if self.birth_charge_model=='uniform':return self.rng.randint(-nmax,nmax)
        states=range(-nmax,nmax+1)
        weights=[math.exp(-.5*(n/self.birth_charge_sigma)**2) for n in states]
        return self.rng.choices(states,weights=weights,k=1)[0]
    def corona_delta(self,r):
        if self.rng.random()>=self.corona_probability/100:return 0
        scale=(r/R_REF)**2 if self.corona_size=='area' else 1.
        magnitude=max(1,min(200,round(self.rng.gauss(self.corona_mean,self.corona_spread)*scale)))
        sign=self.rng.choice((-1,1)) if self.corona_sign=='mixed' else -1 if self.corona_sign=='negative' else 1
        return sign*magnitude
    def fire_chamber_corona(self):
        """Idealized single discharge on existing suspended drops, not nozzle charging.

        Applied after the observation at the current tick; no physical step or
        sample is produced here. Keep the original aerosol Corona unchanged.
        """
        if self.source_kind!='corona' or self.cinematic_locked or self.pulse is not None or self.held:
            raise UserError('Selecciona Corona y termina cualquier pulso previo.')
        if self.tracks.enabled or self.record is not None:
            raise UserError('Detén la medición antes del pulso en cámara.')
        if not self.live:
            raise UserError('No hay gotas suspendidas para ionizar.')
        self.corona_count+=1
        self.arm_corona(False)
        self.corona_last_tick=self.tick
        affected=[]
        for i in tuple(self.live):
            d=self.drops[i];dn=self.corona_delta(d.r)
            if dn and self.set_charge(d,d.n+dn,fuente='corona',descarga=self.corona_count,
                                       ion_t_s=self.time,sample_order='after_tick_sample',
                                       ion_model='corona_chamber_idealized_v1'):
                affected.append(i)
        self.log('corona_descarga',descarga=self.corona_count,afectadas=len(affected),
                 total=len(self.live),modo='camara_idealizada',**{k:getattr(self,k) for k in CORONA_DEFAULTS})
        return affected

    def release(self, entry_delay=0):
        if not self.held:return []
        s=self.compression
        dose=self.dose
        self.dose=0.;self.suction=0.
        self.held=False
        self.compression=0.
        self.prime_left = 0
        if s<=0:return []
        self.discharge_start = self.tick
        self.discharge_volume = s
        self.shots+=1
        # A small, random fraction of the retained oil enters the observed volume.
        # Candidate radii are uniform; the finite budget can bias the admitted sample.
        # Stop at the first candidate that does not fit; do not resize or resample it.
        budget=dose*self.rng.uniform(.00032,.00048)
        available=budget
        min_volume=4*math.pi*R_MIN**3/3
        ids=[]
        corona=self.source_kind=='corona' and self.corona_armed
        affected=0
        while available >= min_volume:
            r=self.rng.uniform(R_MIN,R_MAX)
            volume=4*math.pi*r**3/3
            if volume>available:break
            available-=volume
            i=len(self.drops)+len(self.inlet)+1
            n=self.sample_birth_charge()
            if corona:
                dn=self.corona_delta(r)
                if dn:
                    n+=dn;affected+=1
                    self.log('corona_carga',id=i,n=n,dn=dn,fuente='corona',descarga=self.corona_count+1)
            d=Drop(i,self.rng.uniform(-.58e-3,.58e-3),self.rng.uniform(self.gap-INLET_FAR,self.gap-INLET_NEAR),
                   r,self.oil,n,self.rng.uniform(.24,.76),self.tick+max(0,int(entry_delay)))
            if entry_delay>0:self.inlet.append(asdict(d))
            else:self._admit_drop(d)
            ids.append(i)
        if corona and ids:
            self.corona_count+=1;self.corona_armed=False;self.corona_last_tick=self.tick
            self.log('corona_descarga',descarga=self.corona_count,afectadas=affected,total=len(ids),**{k:getattr(self,k) for k in CORONA_DEFAULTS})
        self.log('pulverizacion',compression=s,retained_m3=dose,count=len(ids),
                 admitted_budget_m3=budget,allocated_m3=budget-available,unused_budget_m3=available,
                 radius_model='uniform_stop_v1',**self.birth_charge_options())
        self.observe(False)
        return ids
    def _admit_drop(self,d):
        d.birth=self.tick
        self.drops[d.id]=d;self.live.append(d.id)
        self.log('gota',id=d.id,oil=d.oil,r_m=d.r,n=d.n,x_m=d.x,y_m=d.y)

    def admit_inlet(self,force=False):
        """The film visualizes transit; only admitted droplets enter dynamics/measurement."""
        if not self.inlet:return []
        remaining=[];ids=[]
        for data in self.inlet:
            if force or data['birth']<=self.tick:
                d=Drop(**data);self._admit_drop(d);ids.append(d.id)
            else:remaining.append(data)
        self.inlet=remaining
        if ids:self.observe(False)
        return ids

    def spray_radius(self,i):
        if i in self.drops:return self.drops[i].r
        return next(data['r'] for data in self.inlet if data['id']==i)

    def purge_chamber(self):
        """Retira todas las gotas suspendidas, sin reiniciar el experimento.

        Operación auxiliar idealizada, no un mecanismo de radiación ionizante.
        El núcleo privado permite reutilizar la operación en una futura cinemática.
        """
        if self.pulse is not None or self.held:
            raise UserError('Espera a que termine el pulso o la pulverización antes de limpiar.')
        return self._purge_active_drops()

    @property
    def oblivion_active(self):
        return self.pulse is not None and self.pulse.get('style') == 'oblivion'

    @property
    def dedicated_cinematic(self):
        return self.pulse is not None and self.pulse.get('dedicated') is True

    @property
    def cinematic_locked(self):
        return self.oblivion_active or self.dedicated_cinematic

    def fire_cinematic(self, style, mode, scope='all'):
        """Idealized auxiliary tool; independent of the experimental source selector."""
        if style not in CINEMATIC_STYLES or mode not in CINEMATIC_ROLES or scope not in CINEMATIC_SCOPES:
            raise UserError('Configuración de cinemática inválida.')
        if self.pulse is not None or self.held:
            raise UserError('Espera a que termine el pulso o la pulverización.')
        if not self.live and mode != 'visual':
            raise UserError('La cámara está vacía. Pulveriza primero.')
        if style == 'oblivion':
            self.oblivion_count += 1
            count = self.oblivion_count
        else:
            self.ultima_count += 1
            count = self.ultima_count
        self.pulse = dict(id=count, start=self.tick, age=0, mode=mode, size='none',
                          hit=[], changed=0, closed=False, style=style, dedicated=True, scope=scope)
        self.log('cinematica_inicio', pulso=count, estilo=style, modo=mode, alcance=scope,
                 gotas_vivas=len(self.live))

    def _apply_cinematic(self, p):
        mode, style = p['mode'], p['style']
        if mode == 'purge':
            p['changed'] = self._purge_active_drops()
        elif mode != 'visual':
            for i in sorted(self.live):
                d = self.drops[i]
                if p['scope'] == 'ocular':
                    strength = pulse_strength(self.distance_px(d), d.r)
                    if strength <= 0:continue
                    self.pulse_hit(d, strength, p)
                else:
                    if mode == 'neutral':new = 0
                    elif mode == 'restore':new = d.n0 if d.n0 is not None else d.n
                    else:new = self.rng.choice((-1,1))*self.rng.randint(1,6)
                    if self.set_charge(d,new,fuente='ultima',modo=mode,pulso=p['id'],
                                       intensidad=1.,pulso_tick=p['age'],cinematica=style):
                        p['changed'] += 1
                p['hit'].append(i)
        p['closed'] = True
        self.log('cinematica_aplicada', pulso=p['id'], estilo=style, modo=mode,
                 cantidad=p['changed'], pulso_tick=p['age'])

    def fire_oblivion(self):
        """Purga idealizada cinematográfica, independiente de la fuente ionizante."""
        if self.pulse is not None or self.held:
            raise UserError('Espera a que termine el pulso o la pulverización antes de limpiar.')
        if not self.live:
            raise UserError('La cámara ya está vacía.')
        self.oblivion_count += 1
        self.pulse=dict(id=self.oblivion_count,start=self.tick,age=0,mode='purge',size='none',
                        hit=[],changed=0,closed=False,style='oblivion')
        self.log('oblivion_inicio',pulso=self.oblivion_count,gotas_vivas=len(self.live))

    def _purge_active_drops(self):
        ids=tuple(sorted(self.live))
        if not ids:
            return 0
        self.finish()
        self.tracks.split()
        self.tracks.labels.clear()
        self.tracks.chosen.clear()
        self.tracks.recent.clear()  # solo caché visual, nunca las filas de medición
        for i in ids:
            self.drops[i].alive=False
        self.live.clear()
        self.visible.clear()
        self.selected=None
        # No generar contactos ficticios con las placas ni reciclar los IDs.
        self.log('purga_camara',cantidad=len(ids),ids=list(ids))
        return len(ids)

    def project(self,d):
        return round(d.x*PX),round((self.center-d.y)*PX)
    def brightness(self,d):
        return math.exp(-4.8*abs(d.depth-self.focus))*(.1+.9*self.light)
    def optical_projection(self):
        """Current visible positions, without mutating any experimental state."""
        pts={}
        blocked=set()
        cells={}
        for i in self.live:
            d=self.drops[i]
            x,y=self.project(d)
            if x*x+y*y>RIM**2 or self.brightness(d)<.12:continue
            pts[i]=(x,y)
            cell=(x//5,y//5)
            for cx in range(cell[0]-1,cell[0]+2):
                for cy in range(cell[1]-1,cell[1]+2):
                    for j in cells.get((cx,cy),()):
                        u,v=pts[j]
                        if (u-x)**2+(v-y)**2<16:blocked.update((i,j))
            cells.setdefault(cell,[]).append(i)
        return {i:p for i,p in pts.items() if i not in blocked}
    def observe(self,save=True):
        self.visible=self.optical_projection()
        if self.tracks.enabled and self.tracks.by_observation and self.selected is not None and self.selected not in self.visible:
            self.finish()
            self.selected = None
        self.tracks.sample(self,save)
        i=self.selected
        if save and i is not None and self.drops[i].alive:
            xy=self.visible.get(i)
            x,y=(xy[0]/PX,self.center-xy[1]/PX) if xy else (None,None)
            self.samples.append([self.tick,i,x,y])
            d=self.drops[i]
            self.reference_track.append([self.tick,i,d.x,d.y,d.r,d.n*E])
            if (self.record and self.record['id']==i and xy
                    and self.time>self.record['points'][-1][0]):
                self.record['points'].append((self.time,y))
    def advance_bulb(self):
        """One actuator step; no experimental tick, noise or sampling."""
        if self.held and self.prime_left:
            self.prime_left -= 1
            if self.prime_left == 0:
                self.primed = True
        elif self.held:
            old=self.compression
            self.compression=min(1.,old+DT/.95)
            travel=self.compression-old
            # The recovered stroke sets the simulated oil dose of the next discharge.
            self.suction=(travel/(DT/.95))**2
            self.dose=min(60e-15,self.dose+60e-15*travel*math.sqrt(self.suction))

    def step(self):
        # El reloj del pulso es independiente del tiempo experimental.
        # No integrar, muestrear ni consumir ruido browniano durante la cinemática.
        if self.pulse is not None:
            self.pulse_step()
            return
        self.tick+=1
        self.advance_bulb()
        for i in self.live.copy():
            d=self.drops[i]
            if self.source and self.source_kind in ION_RATE:
                self.advance_ionizing(d)
            else:
                self.advance_drop(d, DT, 0.)
        self.admit_inlet()
        if self.tick%2==0:self.observe()

    def advance_drop(self,d,dt,elapsed):
        """Integrate a constant-charge interval; absorb at first plate contact."""
        dy=velocity(d.r,d.oil,d.n,self.voltage,self.air,self.gap)*dt
        dx=0.;variance=0.
        if self.brown:
            variance=2*KB*self.air.temperature_K/drag(d.r,self.air)*dt
            sigma=math.sqrt(variance)
            dx=self.rng.gauss(0,sigma);dy+=self.rng.gauss(0,sigma)
        hit=plate_hit(d.y,dy,d.r,self.gap,variance,self.rng)
        if hit is None:
            d.x+=dx;d.y+=dy
            return True
        edge,center,f=hit
        d.x+=dx*f
        if variance and 0.<f<1.:
            d.x+=self.rng.gauss(0.,math.sqrt(variance*f*(1-f)))
        d.y=center;d.alive=False
        i=d.id
        self.live.remove(i)
        if i==self.selected:
            self.finish();self.selected=None
        self.tracks.split(i)
        self.visible.pop(i,None)
        vol=4*math.pi*d.r**3/3
        for stain in self.deposits:
            if stain[0]==edge and abs(stain[1]-d.x)<.00010:
                stain[1]=(stain[1]*stain[2]+d.x*vol)/(stain[2]+vol)
                stain[2]+=vol;break
        else:self.deposits.append([edge,d.x,vol])
        self.log('contacto',id=i,y_m=edge,x_m=d.x,center_y_m=center,
                 impact_t_s=(self.tick-1)*DT+elapsed+f*dt,volume_m3=vol,
                 boundary_model='finite_radius_bridge_v1')
        return False

    # ---- fuentes ionizantes -------------------------------------------------
    def advance_ionizing(self,d):
        """Exponential waiting times, with motion and absorption before each jump.

        Memorylessness permits drawing afresh at the start of each tick. No
        persistent event queue is needed when sources are switched or restored.
        """
        rate=self.ion_rate(d)
        kind=self.source_kind
        if rate<=0:
            self.advance_drop(d,DT,0.)
            return
        elapsed=0.
        while elapsed<DT:
            remaining=DT-elapsed
            wait=self.rng.expovariate(rate)
            if wait>=remaining:
                self.advance_drop(d,remaining,elapsed)
                return
            if wait>0. and not self.advance_drop(d,wait,elapsed):
                return
            # A zero waiting time is possible only at the RNG endpoint; test
            # the boundary even then, so a deposited drop cannot ionize.
            if wait==0. and not self.advance_drop(d,0.,elapsed):
                return
            elapsed+=wait
            plus=self.ion_parameters(kind)['plus']
            dn=self.rng.choice([-1,1]) if kind=='xray' and plus==.5 else (1 if self.rng.random()<plus else -1)
            # A zero wait at the beginning of a tick is after the previous
            # observation, even though the physical timestamp is identical.
            order={'sample_order':'after_tick_sample'} if elapsed==0. else {}
            self.set_charge(d,d.n+dn,fuente=kind,
                            ion_t_s=(self.tick-1)/HZ if elapsed==0. else (self.tick-1)*DT+elapsed,
                            ion_model='poisson_v1',**order)

    def ion_rate(self,d):
        """Saltos de carga por segundo de la gota `d` con la fuente continua elegida."""
        p=self.ion_parameters(self.source_kind)
        return p['rate']*(d.r/R_REF)**2 if p['scaling']=='area' else p['rate']

    def ion_parameters(self,kind):
        defaults={'rate':ION_RATE[kind],'plus':ION_PLUS[kind],'scaling':self.ion_scaling}
        return {p: defaults[p] if getattr(self,f'{kind}_{p}',None) is None else getattr(self,f'{kind}_{p}') for p in defaults}

    def reset_ion_parameters(self,kind):
        for key,value in ION_DEFAULTS.items():
            if key.startswith(kind+'_'):self.change(key,value)
    def charge_history(self):
        """Actual charge changes by physical drop ID; birth is not a change."""
        history={}
        for ev in self.events:
            if ev['event']=='ionizacion':
                history.setdefault(ev['id'],[]).append(ev)
        # Historical logs did not store epoch_after. Recover it only when
        # the number and ordering of changes are consistent with the drop.
        for i,events in history.items():
            d=self.drops.get(i)
            if d is not None and len(events)==d.epoch and all(
                    ev.get('epoch_after',j)==j for j,ev in enumerate(events,1)):
                history[i]=[dict(ev,epoch_after=j) for j,ev in enumerate(events,1)]
        return history

    @staticmethod
    def crosses_charge(events,t0,t1,ambiguous_endpoints=False,*,epoch=None):
        """True if a charge change is known inside an observation interval.

        Poisson events precede the end-of-tick observation. Legacy events only
        have a tick: endpoints are ambiguous without stored epoch metadata.
        """
        for ev in events:
            if 'ion_t_s' in ev:
                t=ev['ion_t_s']
                after=ev.get('epoch_after')
                known=type(epoch) is int and type(after) is int
                if ev.get('sample_order')=='after_tick_sample':
                    if t0 < t < t1:return True
                    # A new measurement can start after a manual pulse at
                    # the same experimental tick. Epoch resolves the tie.
                    if t==t0 and t<t1 and (not known or epoch<after):return True
                elif t0 < t <= t1:return True
                elif t==t0 and t<t1 and known and epoch<after:return True
            else:
                t=ev['tick']/HZ
                if t0<t<t1 or (ambiguous_endpoints and t0<=t<=t1):return True
        return False

    def set_charge(self,d,new,**data):
        """Cambia la carga de una gota: cierra la lectura, parte la traza, abre otra época y lo registra."""
        if new==d.n:return False
        if self.record and self.record['id']==d.id:self.finish()
        self.tracks.split(d.id)
        dn=new-d.n
        d.n=new;d.epoch+=1
        self.log('ionizacion',id=d.id,n=d.n,dn=dn,epoch_after=d.epoch,**data)
        return True
    def distance_px(self,d):
        """Distancia de la gota al centro del ocular, en píxeles lógicos."""
        return math.hypot(d.x*PX,(self.center-d.y)*PX)
    @property
    def pulse_age(self):
        """Ticks de cinemática; no forman parte del tiempo experimental."""
        p=self.pulse
        return p.get('age', max(0,self.tick-p['start'])) if p is not None else 0

    def ultima_state(self):
        p=self.pulse
        if p is not None:
            # El pulso sigue "en curso" mientras dure su animación (ULTIMA_TICKS), aunque la onda ya haya cruzado.
            return 'cargando' if self.pulse_age<pulse_ticks(p.get('style','ultima'))[0] else 'onda'
        if not self.shots:return 'sin_spray'
        if not self.live:return 'sin_gotas'
        return 'listo'
    def ultima_eta(self):
        """Segundos que faltan para la detonación (0 si no hay pulso cargándose)."""
        p=self.pulse
        if p is None or p['closed']:return 0.
        return max(0.,(pulse_ticks(p.get('style','ultima'))[0]-self.pulse_age)/HZ)
    def fire_ultima(self):
        """Lanza el pulso. Se puede repetir las veces que se quiera: solo no puede solaparse con otro pulso en curso."""
        if self.source_kind!='ultima':
            raise UserError('Elige el pulso (tecla 3) antes de lanzarlo.')
        state=self.ultima_state()
        if state!='listo':
            raise UserError({'cargando':'El pulso ya está cargándose.','onda':'La onda ya está en curso.',
                'sin_spray':'Primero pulveriza: el pulso actúa sobre las gotas del campo.',
                'sin_gotas':'No quedan gotas en el campo.'}[state])
        self.ultima_count+=1
        self.pulse=dict(id=self.ultima_count,start=self.tick,age=0,mode=self.ultima_mode,size=self.ultima_size,
                        hit=[],changed=0,closed=False,style=self.pulse_style)
        self.ultima_shot=self.shots
        self.log('ultima_disparo',pulso=self.ultima_count,estilo=self.pulse_style,modo=self.ultima_mode,tamano=self.ultima_size,
                 centro_m=self.center,gotas_vivas=len(self.live))
    def pulse_step(self):
        """Avanza el pulso: tras ULTIMA_FIRE la onda cruza el ocular y cada gota recibe el efecto cuando el frente la alcanza."""
        p=self.pulse
        if p is None:return
        style=p.get('style','ultima')
        fire,wave,total=pulse_ticks(style)
        age=self.pulse_age+1
        p['age']=age
        if age>=total:
            self.pulse=None;return
        action=cinematic_action_tick(style,p['mode']) if p.get('dedicated') is True else fire
        if p['closed'] or age<action:return
        if p.get('dedicated') is True:
            self._apply_cinematic(p)
            return
        if style=='oblivion':
            p['changed']=self._purge_active_drops()
            p['closed']=True
            self.log('oblivion_purga',pulso=p['id'],cantidad=p['changed'],pulso_tick=age)
            return
        radius=wave_radius((age-fire)/HZ,style)
        seen=set(p['hit'])
        for i in sorted(self.live):
            d=self.drops[i]
            if i in seen:continue
            dist=self.distance_px(d)
            if dist>radius:continue
            p['hit'].append(i)
            strength=pulse_strength(dist,d.r,p['size'])
            if strength>0:self.pulse_hit(d,strength,p)
        if age>=fire+wave:
            p['closed']=True
            self.log('ultima_fin',pulso=p['id'],estilo=style,modo=p['mode'],afectadas=p['changed'],pulso_tick=age)
    def pulse_hit(self,d,strength,p):
        """Aplica el modo del pulso a una gota. La carga es discreta: cada electrón se trata por separado."""
        rng,mode,n=self.rng,p['mode'],d.n
        if mode=='random':
            new=rng.choice((-1,1))*rng.randint(1,6) if rng.random()<strength else n
        else:
            target=0 if mode=='neutral' else (d.n0 if d.n0 is not None else n)
            gap=target-n
            steps=sum(rng.random()<strength for _ in range(abs(gap)))
            new=n+(steps if gap>0 else -steps)
        extra={'cinematica':p['style']} if p.get('dedicated') is True else {}
        if self.set_charge(d,new,fuente='ultima',modo=mode,pulso=p['id'],intensidad=round(strength,3),pulso_tick=p.get('age',0),**extra):
            p['changed']+=1
    def select(self,i):
        self.finish()
        self.selected=i
        self.log('seleccion',id=i)
    def begin(self,method):
        if self.record:return self.finish(observe_end=True)
        # Use a current optical observation even when the last periodic sample
        # was at the previous (even) tick. Do not add periodic samples here.
        self.observe(False)
        i=self.selected
        if i not in self.visible:raise UserError("Selecciona una gota visible en el ocular.")
        d=self.drops[i]
        self.record=dict(id=i,epoch=d.epoch,n_ref=d.n,V=self.voltage,method=method,oil=d.oil,air=self.air.data(),placas_m=self.gap,
                         points=[(self.time,self.center-self.visible[i][1]/PX)],
                         noise_model=dict(brown=self.brown,pixel_m=1/PX))
        self.last_msg="Lectura iniciada. Pulsa otra vez para cerrar el tramo."
    def finish(self,observe_end=False):
        if not self.record:return
        rec=self.record;self.record=None
        p=rec['points']
        # Only an explicit operator stop may observe a new endpoint. Automatic
        # closures can occur inside a tick, before all drops have advanced.
        if observe_end and rec['method'] in ('Manual','Asistido'):
            self.observe(False)
            i=rec['id'];xy=self.visible.get(i)
            if xy is None or self.selected!=i:
                self.last_msg="Tramo no guardado: la gota no es visible al cerrar."
                return
            if self.time>p[-1][0]:
                p.append((self.time,self.center-xy[1]/PX))
        try:self.add_reading(rec,p)
        except UserError as err:self.last_msg=str(err)
    def add_reading(self,meta,p):
        slope,rms=regress(p,meta['method']=='Manual')
        if self.crosses_charge(self.charge_history().get(meta['id'],()),p[0][0],p[-1][0],epoch=meta['epoch']):
            raise UserError('El tramo contiene un cambio de carga; selecciona una sola época.')
        row={k:meta[k] for k in ('id','epoch','V','method','oil','n_ref')}
        row['placas_m'] = meta.get('placas_m', self.gap)
        row['air'] = meta.get('air', self.air.data())
        row.update(t0_s=p[0][0],t1_s=p[-1][0],y0_m=p[0][1],y1_m=p[-1][1],v_m_s=slope,rms_m=rms,
                   count=len(p),rid=len(self.readings)+1)
        if 'external' in meta:
            row['external']=meta['external']
            if 'tracker_import' in meta:row['tracker_import']=dict(meta['tracker_import'])
        else:
            row['observed']=list(p)
            if 'noise_model' in meta:row['noise_model']=dict(meta['noise_model'])
        self.readings.append(row)
        self.last_msg='Tramo %02d guardado · %+.1f µm/s'%(row['rid'],slope*1e6)
        return row
    def results(self, *, reading_ids=None, estimator=None):
        """Reconstruct from all readings, or an explicit non-destructive subset of RIDs.

        Both the zero-field radius pool and charge fits use the same subset.
        This is an analysis API; it does not change stored readings or UI selection.
        """
        mode=self.reconstruction_mode if estimator is None else estimator
        if mode not in ('legacy','general','general_shared','general_weighted'):raise UserError('Estimador inválido.')
        if reading_ids is not None:
            ids=list(reading_ids)
            known={r.get('rid') for r in self.readings}
            if any(type(i) is not int or i not in known for i in ids):
                raise UserError('Identificador de lectura desconocido o inválido.')
            selected=set(ids)
        else:
            selected=None
        groups={}
        history=self.charge_history()
        valid=[r for r in self.readings if (selected is None or r.get('rid') in selected)
               and not self.crosses_charge(history.get(r['id'],()),r['t0_s'],r['t1_s'],epoch=r['epoch'])]
        for r in valid:
            groups.setdefault((r['id'],r['epoch'],r['method']),[]).append(r)
        out=[]; pooled={}
        for (i,epoch,method),rows in groups.items():
            if mode!='legacy':
                from session_reconstruction import reconstruct
                fields=[(r['V'],recorded_air(r),r['v_m_s']) for r in rows]
                info=reconstruct(rows[0]['oil'],self.gap,fields,
                    oils=[r['oil'] for r in rows],gaps=[r.get('placas_m',self.gap) for r in rows],
                    intervals=[(r['t0_s'],r['t1_s']) for r in rows],
                    weighted=mode=='general_weighted',
                    profiles=[dict(points=r.get('observed',[]),manual=method=='Manual',noise=r.get('noise_model')) for r in rows] if mode=='general_weighted' else ())
                result=dict(id=i,epoch=epoch,method=method,n_ref=rows[0]['n_ref'],
                                reading_ids=[r['rid'] for r in rows],**info)
                out.append(result)
                if mode=='general_shared':
                    pooled.setdefault((i,method),[]).append((result,fields,[r['oil'] for r in rows],
                        [r.get('placas_m',self.gap) for r in rows],[(r['t0_s'],r['t1_s']) for r in rows]))
                continue
            falls = [(recorded_air(r),r['v_m_s']) for r in valid
                     if r['id']==i and r['method']==method and r['V']==0]
            readings = [(r['V'],recorded_air(r),r['v_m_s']) for r in rows]
            rad,q = charge_from_velocities(rows[0]['oil'],self.gap,falls,readings)
            if rad is None:continue
            out.append(dict(id=i,epoch=epoch,method=method,r_m=rad,q_C=q,n_ref=rows[0]['n_ref']))
        if pooled:
            from session_reconstruction import pool_epochs
            for entries in pooled.values():pool_epochs(entries,self.gap)
        return out
    def track_excluded(self):
        return getattr(self,'_excluded_track_segments',frozenset())

    def set_track_excluded(self, excluded):
        """Analysis only: raw optical observations and segment boundaries are unchanged."""
        known={row[6] for row in self.tracks.rows}
        chosen=frozenset(i for i in excluded if type(i) is int and i in known)
        if chosen==self.track_excluded():return False
        self._excluded_track_segments=chosen
        self.__dict__.pop('_track_results',None)
        self.candidate=None
        self.spacing_note='Selección modificada; vuelve a ajustar.'
        return True

    def track_results(self, *, estimator=None):
        # The notebook pauses the experiment. Reopening it or exporting should
        # read the same estimates, including the last, still-open segment.
        mode=self.reconstruction_mode if estimator is None else estimator
        if mode not in ('legacy','general','general_shared','general_weighted'):raise UserError('Estimador inválido.')
        tr=self.tracks
        cached=getattr(self,'_track_results',None) if estimator is None else None
        excluded=self.track_excluded()
        key=(tr,len(tr.rows),len(self.events),len(tr.context),self.gap,excluded,mode)
        if cached and cached[0]==key:
            return cached[1]
        from tracking import segment_slopes
        first={};last={};points={}
        history=self.charge_history()
        for row in tr.rows:
            first.setdefault(row[6],row)
            last[row[6]]=row
            if mode=='general_weighted':points.setdefault(row[6],[]).append((row[0]/HZ,row[3]))
        fits={seg:(n,vy) for _,seg,n,_,vy in segment_slopes(tr.rows)}
        slopes={seg:vy for seg,(n,vy) in fits.items() if n>=4}
        groups={}
        for seg,row in first.items():
            if seg in excluded:continue
            label,volts=row[1],row[4]
            context=tr.context.get(seg)
            epoch=context[1] if context else None
            group=groups.setdefault((label,epoch,context[0] if context else None),dict(id=label,epoch=epoch,method='Rastreo múltiple',
                drop_id=context[0] if context else None,segments=[],used=[],fields=[]))
            group['segments'].append(seg)
            crossed=context and self.crosses_charge(history.get(context[0],()),row[0]/HZ,last[seg][0]/HZ,epoch=epoch)
            if crossed:group['invalid_charge']=True
            if context and not tr.by_observation and context[0]!=label:
                group['invalid_segment']=True
                continue
            if context and seg not in fits and first[seg] is not last[seg]:
                group['invalid_segment']=True
            if context and seg in slopes and not crossed:
                group['used'].append(seg)
                group['fields'].append((volts,Air.from_data(context[3]),slopes[seg]))
                group['oil']=context[2]
                if mode!='legacy':
                    group.setdefault('_oils',[]).append(context[2])
                    group.setdefault('_intervals',[]).append((row[0]/HZ,last[seg][0]/HZ))
        pooled={}
        for group in groups.values():
            fields=group.pop('fields')
            falls=[(air,vy) for v,air,vy in fields if v==0]
            if mode!='legacy':
                from session_reconstruction import reconstruct
                oils=group.pop('_oils',[]); intervals=group.pop('_intervals',[])
                info=reconstruct(group.get('oil'),self.gap,fields,oils=oils,intervals=intervals,weighted=mode=='general_weighted',
                    profiles=[dict(points=points[s],manual=False,noise=tr.noise_context.get(s)) for s in group['used']] if mode=='general_weighted' else ())
                group.update(zero=len(falls),on=len(fields)-len(falls),**info)
                if group['epoch'] is None:group['status']='Sin contexto histórico'
                elif mode=='general_shared' and group['drop_id'] is not None:
                    pooled.setdefault((group['id'],group['drop_id']),[]).append((group,fields,oils,[],intervals))
                continue
            r,q=charge_from_velocities(group.get('oil'),self.gap,falls,fields)
            group.update(r_m=r,q_C=q,zero=len(falls),on=len(fields)-len(falls))
            if group['epoch'] is None: status='Sin contexto histórico'
            elif not fields: status=('Cambio de carga dentro del tramo' if group.get('invalid_charge') else
                'Tramo inconsistente' if group.get('invalid_segment') else 'Tramos muy cortos')
            elif not falls: status='Falta caída a 0 V'
            elif r is None: status='Caída no descendente'
            elif q is None: status='Falta tramo con campo'
            else: status='Completa'
            group['status']=status
        if pooled:
            from session_reconstruction import pool_epochs
            for entries in pooled.values():pool_epochs(entries,self.gap)
        results=list(groups.values())
        if estimator is None:self._track_results=(key,results)
        return results

    def recover_track_context(self):
        # Older sessions stored segment boundaries but no per-segment metadata.
        # Recover only identifiable epochs and documented atmospheric conditions.
        from bisect import bisect_right
        tr=self.tracks
        if not tr.rows:return
        labels={label:i for i,label in tr.labels.items()}
        changes=self.charge_history()
        times=[]
        atmospheres=[]
        for event in self.events:
            if event['event']=='atmosfera':
                times.append(event['tick'])
                atmospheres.append(event['air'])
        bounds={}
        for tick,label,_,_,_,_,seg,*_ in tr.rows:
            interval=bounds.setdefault(seg,[tick,tick,label])
            interval[1]=tick
        for seg,(start,end,label) in bounds.items():
            physical=labels.get(label) if tr.by_observation else label
            drop=self.drops.get(physical)
            if drop is None:continue
            mid=(start+end)/2
            position=bisect_right(times,mid)
            if times and not position:continue  # initial atmosphere was not logged
            if any(start<=t<=end for t in times):continue  # ambiguous historical boundary
            air=atmospheres[position-1] if times else self.air.data()
            history=changes.get(physical,[])
            # An old segment without metadata cannot be assigned an epoch if
            # it crosses a jump or a legacy jump has an ambiguous endpoint.
            if self.crosses_charge(history,start/HZ,end/HZ,ambiguous_endpoints=True):continue
            epoch=drop.epoch-sum(ev.get('ion_t_s',ev['tick']/HZ)>start/HZ for ev in history)
            if epoch<0:continue
            tr.context[seg]=(physical,epoch,drop.oil,air)
        # Never extend a historical segment whose original context is uncertain.
        tr.split()
        self.__dict__.pop('_track_results',None)

    def snapshot(self):
        s={k:v for k,v in vars(self).items() if not k.startswith('_') and k not in ('rng','drops','visible')}
        s.update(tracks=self.tracks.snapshot(),track_rows=self.tracks.rows,air=self.air.data(),rng=self.rng.getstate(),drops=[asdict(d) for d in self.drops.values()])
        return s
    @classmethod
    def restore(cls,s):
        def tuples(o):
            return tuple(map(tuples,o)) if isinstance(o,list) else o
        s=dict(s)
        legacy='ion_scaling' not in s      # sesiones anteriores: frecuencia fija por gota
        lab=cls(s['seed'])
        track_meta=s.pop('tracks',None)
        lab.tracks=Tracks.restore(track_meta,s.pop('track_rows',[]),s['tick'])
        lab.air=recorded_air(s)
        s.pop('air', None)
        lab.rng.setstate(tuples(s.pop('rng')))
        # Sesiones anteriores no guardaban la carga original: se toma del registro de nacimientos.
        births={e['id']:e['n'] for e in s.get('events',[]) if e.get('event')=='gota'}
        lab.drops={d['id']:Drop(**dict(d,n0=d.get('n0',births.get(d['id'],d['n'])))) for d in s.pop('drops')}
        vars(lab).update(s)
        if lab.reconstruction_mode not in ('legacy','general','general_shared','general_weighted'):
            raise UserError('Método de reconstrucción inválido en la sesión.')
        # A prior session can continue with its original generator; new labs default to uniform.
        if 'birth_charge_model' not in s:lab.birth_charge_model='legacy'
        for k in BIRTH_CHARGE_RANGES:setattr(lab,k,clean(k,getattr(lab,k)))
        if 'spacing_note' not in s and lab.candidate is not None:
            if lab.readings or lab.tracks.rows:
                lab.spacing_note='Propuesta anterior. Pulsa Ajustar separación para recalcular.'
            else:
                lab.candidate=None

        if legacy:lab.ion_scaling='fixed'
        for k in ION_DEFAULTS:setattr(lab,k,clean(k,getattr(lab,k)))
        for k in CHOICES:setattr(lab,k,clean(k,getattr(lab,k)))
        # Existing measurements and in-progress legacy cinematics remain unchanged.
        if lab.source_kind=='ultima':lab.source_kind='corona'
        if lab.source_kind not in ION_RATE:lab.source=False
        for k in CORONA_RANGES:setattr(lab,k,clean(k,getattr(lab,k)))
        lab.corona_armed=lab.corona_armed is True and lab.source_kind=='corona'
        lab.corona_count=max(0,lab.corona_count) if type(lab.corona_count) is int else 0
        if type(lab.corona_last_tick) is not int or not 0<=lab.corona_last_tick<=lab.tick:lab.corona_last_tick=None
        p=lab.pulse
        if p is not None and not (isinstance(p,dict) and all(k in p for k in ('id','start','mode','size','hit','changed','closed'))
                                  and p['size'] in ULTIMA_SIZES
                                  and ((p.get('dedicated') is True and p.get('style') in CINEMATIC_STYLES
                                        and p['mode'] in CINEMATIC_ROLES and p.get('scope') in CINEMATIC_SCOPES)
                                       or (p.get('dedicated') is not True and p.get('style','ultima') in PULSE_STYLES and p['mode'] in ULTIMA_MODES)
                                       or (p.get('dedicated') is not True and p.get('style')=='oblivion' and p['mode']=='purge' and p['size']=='none'))):
            lab.pulse=None
        elif p is not None:
            # Migrar partidas anteriores, cuyo pulso avanzaba con lab.tick.
            age=p.get('age', lab.tick-p['start'])
            total=pulse_ticks(p.get('style','ultima'))[2]
            if not isinstance(age,int) or not 0 <= age < total:
                lab.pulse=None
            else:
                lab.pulse=dict(p,age=age,hit=list(p['hit']))
        if not GAP_MIN <= lab.gap <= GAP:
            raise UserError("Separación de placas inválida en la sesión.")
        lab.primed = s.get("primed", bool(lab.shots))
        lab.prime_left = 0
        # Older versions used a rounded air density at fixed sea-level conditions.
        for row in lab.readings:
            row.setdefault('placas_m', lab.gap)
            row['air'] = recorded_air(row).data()
        if lab.record is not None:
            lab.record['air'] = recorded_air(lab.record).data()
        for k in ('volts','sign','field','light','focus'):setattr(lab,k,clean(k,getattr(lab,k)))
        if not track_meta or 'context' not in track_meta:lab.recover_track_context()
        # Migrate only the current view, not stored positions or capture centres.
        lab.change('center',optical_center(lab.gap,lab.center))
        # Las trazas históricas siguen en el cuaderno; no reaparecen sobre el ocular
        # tras cargar una sesión purgada. Las muestras futuras usan IDs nuevos.
        last_purge=next((e['tick'] for e in reversed(lab.events) if e.get('event')=='purga_camara'),None)
        if last_purge is not None:
            tr=lab.tracks
            recent=[row for row in tr.recent if row[0]>last_purge]
            tr.recent.clear();tr.recent.extend(recent)
        lab.held=False;lab.compression=0;lab.dose=0;lab.suction=0;lab.observe(False)
        return lab
