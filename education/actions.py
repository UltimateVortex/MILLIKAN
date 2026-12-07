"""Reusable tutorial pieces. Observe real UI/Lab state; never fabricate input.
The physical clock is owned by the caller (ActionClock, 55R). No SDL here.
"""
from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType
from typing import Callable, Mapping


@dataclass(frozen=True)
class Observation:
    page: str
    volts: int
    field: bool
    sign: int
    bench: bool = False
    orbits: int = 0
    zooms: int = 0
    shots: int = 0
    light: int = 80
    focus: int = 50
    reticle: bool = True
    selected: int | None = None
    visible: frozenset = frozenset()
    chosen_only: bool = False
    dragging: str | None = None
    manual: bool = False
    recording_method: str | None = None
    readings: int = 0
    tracking: bool = False
    track_rows: int = 0
    book_tab: str = ''
    segment: int | None = None
    segment_valid: bool = False
    track_mode: str = ''
    interaction: tuple = (0, '')
    candidate: float | None = None
    quant_mode: str = ''
    corona_count: int = 0
    source_kind: str = "xray"
    corona_armed: bool = False

    @classmethod
    def from_app(cls, app):
        lab = app.lab
        b = getattr(app, "bench3d", None)
        drag=getattr(app,'drag',None)
        dragging=drag[1] if isinstance(drag,tuple) and len(drag)>1 and drag[0]=='slider' else None
        book=getattr(app,'track_book',None)
        rec=getattr(lab,'record',None)
        seg=getattr(book,'selected',None)
        plot=getattr(book,'plot',None)
        return cls(app.page, lab.volts, lab.field, lab.sign,
                   bool(b and b.enabled), getattr(b, "tutorial_orbits", 0),
                   getattr(b, "tutorial_zooms", 0), lab.shots,
                   round(100*lab.light), round(100*lab.focus),
                   reticle_visible(getattr(app, 'art', None)), lab.selected,
                   frozenset(lab.visible), bool(lab.tracks.enabled and lab.tracks.chosen_only), dragging,
                   bool(rec and rec['method']=='Manual'), rec['method'] if rec else None,
                   len(lab.readings), lab.tracks.enabled, len(lab.tracks.rows),
                   getattr(app,'book_tab',''), seg, bool(plot and plot.get('fit')),
                   getattr(book,'mode',''), getattr(app,'tutorial_interaction',(0,'')), lab.candidate, getattr(app,'quant_mode',''), getattr(lab,'corona_count',0), getattr(lab,'source_kind','xray'), getattr(lab,'corona_armed',False))


@dataclass(frozen=True)
class ActionSpec:
    id: str
    title: str
    seconds: float
    physical: bool
    instruction: Callable
    targets: tuple
    validate: Callable  # params -> normalized mapping (or ValueError)
    requirement: Callable  # (observation, params) -> error or None
    detected: Callable  # (initial, current, params) -> bool


@dataclass(frozen=True)
class ActionStep:
    action: str
    seconds: float | None = None
    params: Mapping = field(default_factory=dict)
    guide: str = "complete"


@dataclass(frozen=True)
class PreparedAction:
    spec: ActionSpec
    seconds: float
    params: Mapping
    guide: str = "complete"

    @property
    def instruction(self):
        return self.spec.instruction(self.params)


def no_params(params):
    if params:
        raise ValueError('Esta acción no admite parámetros.')
    return {}


def voltage_params(params):
    from physics import VMAX
    if set(params) != {'voltage'} or type(params['voltage']) is not int or not 0 <= params['voltage'] <= VMAX:
        raise ValueError(f'Indica un voltaje entero entre 0 y {VMAX} V.')
    return dict(params)


def reticle_visible(art):
    return bool(getattr(getattr(art, 'effects', None), 'reticle_options', {}).get('intensity', 100))


def set_reticle_visible(art, visible):
    """Reuse actual reticle intensity, restoring its previous nonzero value."""
    opts = art.effects.reticle_options
    if visible and not opts['intensity']:
        opts['intensity'] = max(1, min(100, getattr(art, '_tutorial_reticle_level', 100)))
    elif not visible and opts['intensity']:
        art._tutorial_reticle_level = opts['intensity']
        opts['intensity'] = 0


def percent_params(p):
    if set(p) != {'percent'} or type(p['percent']) is not int or not 0 <= p['percent'] <= 100:
        raise ValueError('Indica un porcentaje entero de 0 a 100.')
    return dict(p)


def reticle_params(p):
    if set(p) != {'visible'} or type(p['visible']) is not bool:
        raise ValueError('Indica si la retícula debe mostrarse u ocultarse.')
    return dict(p)


def eye_required(s, p):
    return None if s.page == 'eye' else 'Abre el ocular.'


def percent_required(attr):
    return lambda s,p: eye_required(s,p) or ('El control ya está en el valor solicitado.' if getattr(s,attr)==p['percent'] else None)


def reticle_required(s,p):
    return eye_required(s,p) or ('La retícula ya está en el estado solicitado.' if s.reticle==p['visible'] else None)


def select_required(s,p):
    return (eye_required(s,p) or ('Desactiva el rastreo de gotas elegidas.' if s.chosen_only else None)
            or ('No hay gotas visibles. Genera u observa gotas en modo libre.' if not s.visible else None)
            or ('La única gota visible ya está seleccionada.' if s.visible=={s.selected} else None))


def off_required(s,p):
    return None if instrument(s) and s.field else 'Abre el banco o el ocular con el campo activado.'


def instrument(s):
    return s.page in ('lab', 'eye')


def lab_required(s, p):
    return None if s.page == 'lab' else 'Abre el banco experimental.'


def bench_required(s, p):
    return lab_required(s, p) or (None if s.bench else "Activa el montaje 3D en Ajustes → Pantalla → Banco experimental.")


def voltage_required(s, p):
    if not instrument(s):
        return 'Abre el banco o el ocular.'
    if s.volts == p['voltage']:
        return 'La tensión ya está ajustada al valor solicitado.'


def field_required(s, p):
    if not instrument(s):
        return 'Abre el banco o el ocular.'
    if s.field:
        return 'El campo debe estar apagado al iniciar esta acción.'


def polarity_required(s, p):
    if not instrument(s) or not s.field:
        return 'Abre el banco o el ocular con el campo activado.'


def eye_manual_start(s,p):
    return eye_required(s,p) or ('Cierra la lectura activa antes de iniciar otra.' if s.recording_method else None) or ('Selecciona una gota visible.' if s.selected not in s.visible else None)


def eye_manual_stop(s,p):
    return eye_required(s,p) or ('Inicia una lectura manual antes de cerrarla.' if not s.manual else None)


def track_required(s,p):
    return eye_required(s,p) or ('Activa el rastreo múltiple.' if not s.tracking else None)


def registration_required(s,p):
    return track_required(s,p) or ('No hay gotas visibles para registrar.' if not s.visible else None)


def corona_required(s,p):
    return eye_required(s,p) or ('Detén el rastreo y cierra cualquier lectura.' if s.tracking or s.recording_method else None) or ('No hay gotas visibles para observar el pulso.' if not s.visible else None)


GUIDES = ('complete', 'visual', 'silent')
GUIDE_LABELS = {'complete':'Completa','visual':'Visual','silent':'Silenciosa'}
CORONA_CHAIN = ('A38','A39','A40')


def aerosol_required(s,p):
    return eye_required(s,p) or ('Detén el rastreo y cierra cualquier lectura.' if s.tracking or s.recording_method else None) or ('Activa el campo eléctrico.' if not s.field or not s.volts else None)


def prepare_corona_required(s,p):
    return aerosol_required(s,p) or ('Selecciona Corona primero.' if s.source_kind!='corona' else None)


def spray_corona_required(s,p):
    return prepare_corona_required(s,p) or ('Prepara Corona con R.' if not s.corona_armed else None)


def book_required(s,p):
    return None if s.page=='book' else 'Abre el cuaderno experimental.'


def samples_required(s,p):
    return book_required(s,p) or ('Aún no hay muestras de rastreo.' if not s.track_rows else None)


def readings_required(s,p):
    return book_required(s,p) or ('Aún no hay lecturas ni muestras.' if not (s.track_rows or s.readings) else None)


def segment_required(s,p):
    return samples_required(s,p) or ('Abre Rastreo → Segmentos.' if s.book_tab!='tracking' else None)


def fit_required(s,p):
    return segment_required(s,p) or ('Selecciona un segmento con al menos cuatro muestras y ajuste válido.' if not s.segment_valid else None)


def clicked(a,b,key):
    return b.interaction[0]>a.interaction[0] and b.interaction[1]==key


def book_clicked(tab,key):
    return lambda a,b,p: b.page=='book' and b.book_tab==tab and clicked(a,b,key)


def new_valid_samples(rows, voltage=None):
    from tracking import segment_slopes
    # Same continuity, identity, electrical-state and finite-fit checks as the notebook.
    if voltage is not None:rows=[r for r in rows if r[4]==voltage]
    return any(n>=4 for _,_,n,_,_ in segment_slopes(rows))


# IDs are the approved library IDs, not ordinal positions in a sequence.
CATALOG = MappingProxyType({s.id: s for s in (
    ActionSpec('A05', 'Entrar al ocular', 3., False,
               lambda p: 'Abre el ocular con Tab o el control del microscopio.', ('eye',),
               no_params, lab_required, lambda a,b,p: a.page == 'lab' and b.page == 'eye'),
    ActionSpec('A10', 'Ajustar voltaje', 4., False,
               lambda p: f"Ajusta la tensión a {p['voltage']} V.", (('slider','volt'),),
               voltage_params, voltage_required,
               lambda a,b,p: instrument(b) and a.volts != b.volts == p['voltage']),
    ActionSpec('A11', 'Activar campo eléctrico', 5., True,
               lambda p: 'Activa el campo eléctrico con F o su botón.', ('field',),
               no_params, field_required, lambda a,b,p: instrument(b) and not a.field and b.field),
    ActionSpec('A13', 'Invertir polaridad', 5., True,
               lambda p: 'Invierte la polaridad con P o su botón.', ('sign',),
               no_params, polarity_required,
               lambda a,b,p: instrument(b) and b.field and b.sign == -a.sign),
    ActionSpec('A02', 'Rotar el montaje', 4., False,
               lambda p: 'Arrastra sobre el montaje 3D para girar la cámara.', ('tutorial_bench',),
               no_params, bench_required, lambda a,b,p: b.page == 'lab' and b.bench and b.orbits > a.orbits),
    ActionSpec('A03', 'Acercar o alejar la cámara', 3., False,
               lambda p: 'Usa la rueda sobre el montaje 3D para cambiar el zoom.', ('tutorial_bench',),
               no_params, bench_required, lambda a,b,p: b.page == 'lab' and b.bench and b.zooms > a.zooms),
    ActionSpec('A04', 'Pulverizar aceite', 5., True,
               lambda p: 'Mantén presionado A, el botón o el bulbo. Suelta para pulverizar.', ('press','tutorial_bulb'),
               no_params, lab_required, lambda a,b,p: b.page == 'lab' and b.shots > a.shots),
    ActionSpec('A06', 'Ajustar iluminación', 3., False,
               lambda p: f"Ajusta la lámpara al {p['percent']} %.", (('slider','light'),),
               percent_params, percent_required('light'), lambda a,b,p: b.page=='eye' and b.dragging!='light' and a.light!=b.light==p['percent']),
    ActionSpec('A07', 'Ajustar enfoque', 3., False,
               lambda p: f"Ajusta el enfoque al {p['percent']} %.", (('slider','focus'),),
               percent_params, percent_required('focus'), lambda a,b,p: b.page=='eye' and b.dragging!='focus' and a.focus!=b.focus==p['percent']),
    ActionSpec('A08', 'Mostrar u ocultar retícula', 3., False,
               lambda p: 'Pulsa Retícula para '+('mostrarla.' if p['visible'] else 'ocultarla.'), ('tutorial_reticle',),
               reticle_params, reticle_required, lambda a,b,p: b.page=='eye' and a.reticle!=b.reticle==p['visible']),
    ActionSpec('A09', 'Seleccionar una gota', 3., False,
               lambda p: 'Haz clic sobre una gota luminosa y distinguible.', ('pick',),
               no_params, select_required, lambda a,b,p: b.page=='eye' and not b.chosen_only and b.selected!=a.selected and b.selected in b.visible),
    ActionSpec('A12', 'Desactivar campo eléctrico', 5., True,
               lambda p: 'Desactiva el campo eléctrico con F o su botón.', ('field',),
               no_params, off_required, lambda a,b,p: instrument(b) and a.field and not b.field),
    ActionSpec('A14','Iniciar cronómetro',5.,True,
               lambda p:'Pulsa M o Por extremos para iniciar la lectura.',('manual',),
               no_params,eye_manual_start,lambda a,b,p:b.page=='eye' and not a.manual and b.manual),
    ActionSpec('A15','Cerrar cronómetro',2.,False,
               lambda p:'Pulsa M o Cerrar extremos para guardar la lectura.',('manual',),
               no_params,eye_manual_stop,lambda a,b,p:b.page=='eye' and a.manual and not b.recording_method and clicked(a,b,'manual')),
    ActionSpec('A17','Activar rastreo múltiple',5.,True,
               lambda p:'Activa Rastreo múltiple para observar las gotas a 10 Hz.',('track_enable',),
               no_params,lambda s,p:eye_required(s,p) or ('El rastreo ya está activo.' if s.tracking else None),
               lambda a,b,p:b.page=='eye' and not a.tracking and b.tracking),
    ActionSpec('A18','Registrar trayectorias',6.,True,
               lambda p:'Pulsa Registrar tramo para observar las trayectorias a la tensión actual.',('tutorial_register',),
               no_params,registration_required,lambda a,b,p:b.page=='eye' and b.tracking and clicked(a,b,'tutorial_register')),
    ActionSpec('A19','Detener rastreo',2.,False,
               lambda p:'Pulsa Rastreo múltiple para detener la adquisición.',('track_enable',),
               no_params,track_required,lambda a,b,p:b.page=='eye' and a.tracking and not b.tracking),
    ActionSpec('A37','Corona en cámara (idealizada)',4.,True,
               lambda p:'Descarga idealizada sobre gotas suspendidas. Selecciona Corona y pulsa R.', (('srckind','corona'),'source'),
               no_params,corona_required,lambda a,b,p:b.page=='eye' and b.corona_count>a.corona_count),
    ActionSpec('A38','Ionización por Corona',0.,False,
               lambda p:'Observa cómo cambia el movimiento al aumentar la carga. Selecciona Corona con 3 o su botón.', (('srckind','corona'),),
               no_params,aerosol_required,lambda a,b,p:b.page=='eye' and b.source_kind=='corona'),
    ActionSpec('A39','Preparar Corona',0.,False,
               lambda p:'Pulsa R o Preparar corona.', ('source',),
               no_params,prepare_corona_required,lambda a,b,p:b.page=='eye' and b.source_kind=='corona' and b.corona_armed),
    ActionSpec('A40','Pulverizar con Corona',6.,True,
               lambda p:'Mantén presionada A. Suelta para pulverizar.', ('tutorial_spray_key',),
               no_params,spray_corona_required,lambda a,b,p:b.page=='eye' and b.shots>a.shots and b.corona_count>a.corona_count and not b.corona_armed),
    ActionSpec('A22','Abrir cuaderno experimental',3.,False,
               lambda p:'Abre el cuaderno para revisar los datos adquiridos.',('book',),
               no_params,lambda s,p:None if instrument(s) and not s.recording_method else 'Cierra la lectura activa y abre el laboratorio.',
               lambda a,b,p:instrument(a) and b.page=='book'),
    ActionSpec('A23','Consultar mediciones',4.,False,
               lambda p:'Abre Rastreo para consultar los tramos registrados.',('book_tracks',),
               no_params,samples_required,book_clicked('tracking','book_tracks')),
    ActionSpec('A20','Seleccionar un tramo',4.,False,
               lambda p:'Selecciona un segmento de la tabla con al menos cuatro muestras.',(('segment','*'),),
               no_params,segment_required,lambda a,b,p:b.page=='book' and b.book_tab=='tracking' and b.segment is not None and b.segment_valid and clicked(a,b,'segment')),
    ActionSpec('A21','Consultar ajuste de trayectoria',4.,False,
               lambda p:'Pulsa Posición para consultar la recta ajustada a las muestras del tramo.',('track_position',),
               no_params,fit_required,lambda a,b,p:b.page=='book' and b.book_tab=='tracking' and b.track_mode=='position' and b.segment_valid and clicked(a,b,'track_position')),
    ActionSpec('A24','Consultar radios reconstruidos',4.,False,
               lambda p:'Abre Resultados para consultar los radios y las cargas reconstruidas.',('book_results',),
               no_params,readings_required,book_clicked('results','book_results')),
    ActionSpec('A25','Consultar cargas reconstruidas',4.,False,
               lambda p:'Pulsa Resumen por gota para consultar las cargas obtenidas por rastreo.',('book_track_charges',),
               no_params,lambda s,p:samples_required(s,p) or ('Abre Rastreo o Resultados.' if s.book_tab not in ('tracking','results','tracking_charges') else None),
               book_clicked('tracking_charges','book_track_charges')),
    ActionSpec('A41','Consultar la regresión',4.,False,
               lambda p:'Pulsa Velocidad–voltaje para observar el ajuste y la reconstrucción del radio y la carga.',('result_force',),
               no_params,lambda s,p:readings_required(s,p) or ('Abre Resultados.' if s.book_tab!='results' else None),
               book_clicked('results','result_force')),
    ActionSpec('A26','Consultar cuantización',6.,False,
               lambda p:'Abre Cuantización para examinar la distribución de cargas.',('book_quantization',),
               no_params,readings_required,book_clicked('quantization','book_quantization')),
    ActionSpec('A27','Consultar incertidumbres',5.,False,
               lambda p:'Pulsa Incertidumbres para revisar las u(q) utilizadas por el ajuste.',('quant_uncertainties',),
               no_params,lambda s,p:readings_required(s,p) or ('Abre Cuantización.' if s.book_tab!='quantization' else None),
               lambda a,b,p:b.page=='book' and b.book_tab=='quantization' and b.quant_mode=='uncertainties' and clicked(a,b,'quant_uncertainties')),
    ActionSpec('A28','Regresar al laboratorio',3.,False,
               lambda p:'Pulsa Ocular para volver al experimento.',('eye',),
               no_params,book_required,lambda a,b,p:a.page=='book' and b.page=='eye'),
    ActionSpec('A47','Ajustar separación elemental',5.,False,
               lambda p:'Pulsa Ajustar separación para estimar la unidad de carga con los datos disponibles.',('fit',),
               no_params,lambda s,p:readings_required(s,p) or ('Abre Cuantización.' if s.book_tab!='quantization' else None),
               lambda a,b,p:b.page=='book' and b.book_tab=='quantization' and clicked(a,b,'fit')),
)})


def prepare(step, hz, catalog=CATALOG):
    if not isinstance(step, ActionStep) or step.action not in catalog:
        raise ValueError('Acción desconocida.')
    spec = catalog[step.action]
    seconds = spec.seconds if step.seconds is None else step.seconds
    if isinstance(seconds, bool) or not isinstance(seconds, (int,float)) or not isfinite(seconds) or seconds < 0 or (spec.physical and seconds == 0):
        raise ValueError('Duración no negativa y finita requerida (positiva si es física).')
    if spec.physical and (not isfinite(seconds*hz) or round(seconds*hz) < 1):
        raise ValueError('Duración física fuera del intervalo representable.')
    if not isinstance(step.params, Mapping):
        raise ValueError('Los parámetros deben ser un mapa.')
    if step.guide not in GUIDES:
        raise ValueError("Modalidad de guía desconocida.")
    return PreparedAction(spec, float(seconds), MappingProxyType(dict(spec.validate(step.params))), step.guide)


class ActionRunner:
    """A sequence of any finite length, including a single action or repeated IDs.

    Waiting never counts toward observation duration. A completed action leaves
    the clock frozen; its successor reads the same state, never resets the Lab.
    Call update once per frame *after* input and fixed-step integration.
    """
    def __init__(self, clock, steps, catalog=CATALOG):
        self.clock = clock
        self.steps = tuple(prepare(s, clock.hz, catalog) for s in steps)
        if not self.steps:
            raise ValueError('La secuencia debe contener alguna acción.')
        self.index = 0
        self.phase = 'idle'
        self.initial = None
        self.elapsed = 0.
        self.problem = None
        self.end_tick = None
        self.bulb_fraction = 0.
        self.bulb_progress = 0.

    @property
    def current(self):
        return self.steps[self.index] if self.index < len(self.steps) else None

    @property
    def nominal_seconds(self):
        return sum(s.seconds for s in self.steps)

    @property
    def instruction(self):
        if self.phase == 'blocked':
            return self.problem
        return self.current.instruction if self.phase == 'waiting' else None

    def _enter(self, state):
        self.clock.freeze()
        self.elapsed = 0.
        self.initial = state
        self.end_tick = None
        if self.current is None:
            self.phase = 'finished'
            return
        self.problem = self.current.spec.requirement(state, self.current.params)
        self.phase = 'blocked' if self.problem else 'waiting'

    def start(self, state):
        if self.phase != 'idle' or self.clock.mode == 'timed':
            raise RuntimeError('No se puede iniciar durante otra ventana física.')
        self._enter(state)

    def cancel(self):
        self.clock.freeze()
        self.phase = 'cancelled'

    @property
    def preparing_bulb(self):
        return self.phase == "waiting" and self.current.spec.id in ("A04", "A40")

    def advance_bulb(self, lab, ui_seconds):
        if not self.preparing_bulb or not lab.held:
            self.bulb_fraction = 0.
            self.bulb_progress = 0.
            return
        self.bulb_fraction += max(0., min(.25, ui_seconds)) * self.clock.hz
        ticks = int(self.bulb_fraction + 1e-9)
        self.bulb_fraction -= ticks
        for _ in range(ticks):
            lab.advance_bulb()
        self.bulb_progress = lab.compression

    def update(self, state, tick, ui_seconds, enabled=True, track_rows=None):
        if not enabled or self.phase not in ('waiting', 'observing'):
            return
        action = self.current
        # 56C: the academic acquisition uses the real tracking/field controls
        # instead of a separate A18 click. Retain A18's data-quality checks.
        academic_voltage = {'A17': 0, 'A11': 300, 'A13': -300}.get(action.spec.id) if getattr(self, 'academic', False) else None
        acquiring = action.spec.id == 'A18' or academic_voltage is not None
        if action.spec.id in CORONA_CHAIN and (state.page!='eye' or state.tracking or state.recording_method or state.track_rows!=self.initial.track_rows or (state.volts,state.field,state.sign)!=(self.initial.volts,self.initial.field,self.initial.sign)):
            self.clock.freeze();self.phase='blocked';self.problem='Conserva el campo y la adquisición detenida durante Corona.';return
        if self.phase == 'waiting':
            if action.spec.id=='A15' and not state.manual and not clicked(self.initial,state,'manual'):
                self.phase='blocked';self.problem='La lectura se cerró fuera del cronómetro. Repite el ensayo.';return
            # Public academic spray enters the ocular immediately, without a film.
            detected=action.spec.detected(self.initial, state, action.params)
            if getattr(self,'academic_without_film',False) and action.spec.id=='A04':
                detected=state.page in ('lab','eye') and state.shots>self.initial.shots
            if not detected:return
            if acquiring:
                self.initial = state  # actual voltage and sample count at trigger
                if academic_voltage is not None and (state.page != 'eye' or not state.tracking or (state.volts*state.sign if state.field else 0) != academic_voltage):
                    self.clock.freeze();self.phase='blocked';self.problem='El rastreo o la tensión no corresponden a la adquisición prevista.';return
            if action.spec.id=='A15' and state.readings<=self.initial.readings:
                self.phase='blocked';self.problem='No se guardó una lectura válida. Repite el ensayo con una gota visible.';return
            if action.spec.id=='A47' and not state.candidate:
                self.phase='blocked';self.problem='Los datos no permiten una separación válida. Adquiere más mediciones.';return
            self.phase = 'observing'
            self.elapsed = 0.
            if action.spec.physical:
                self.clock.start(tick, action.seconds)
                self.end_tick = self.clock.deadline
            elif action.seconds == 0:
                self.index += 1
                self._enter(state)
            return  # never charge time accrued before the interaction
        if action.spec.physical:
            if action.spec.id=='A37' and (state.page!='eye' or state.tracking or state.recording_method or state.track_rows!=self.initial.track_rows):
                self.clock.freeze();self.phase='blocked';self.problem='La observación Corona debe quedar separada de la medición.';return
            if action.spec.id in ('A14','A17','A18') and state.page!='eye':
                self.clock.freeze();self.phase='blocked';self.problem='La medición fue interrumpida al salir del ocular.';return
            if acquiring and (state.page!='eye' or not state.tracking or (state.volts,state.field,state.sign)!=(self.initial.volts,self.initial.field,self.initial.sign)):
                self.clock.freeze();self.phase='blocked';self.problem='El rastreo o la tensión cambiaron durante el tramo. Repite el registro.';return
            if self.clock.running:
                return
            if tick < self.end_tick:
                self.phase = 'blocked'
                self.problem = 'La ventana física fue interrumpida.'
                return
        else:
            if not isfinite(ui_seconds) or ui_seconds < 0:
                raise ValueError('Intervalo de interfaz inválido.')
            self.elapsed += ui_seconds
            if self.elapsed + 1e-9 < action.seconds:
                return
        if getattr(self,'academic',False) and action.spec.id=='A04' and state.page!='eye':
            self.phase='blocked';self.problem='La pulverización no llegó al ocular. Reinicia la demostración.';return
        if action.spec.id=='A14' and not state.manual:
            self.phase='blocked';self.problem='La lectura se cerró antes de terminar. Repite con una gota visible.';return
        if acquiring and (not state.tracking or track_rows is None or not new_valid_samples(track_rows[self.initial.track_rows:], self.initial.volts*self.initial.sign if self.initial.field else 0)):
            self.phase='blocked';self.problem='No se adquirieron cuatro muestras continuas de un segmento. Repite con gotas visibles.';return
        self.index += 1
        self._enter(state)



def canonical(step, hz):
    a = prepare(step, hz)
    if not (.5 if a.spec.physical else 0.) <= a.seconds <= 120:
        raise ValueError('Duración hasta 120 s (mínimo 0.5 s si es física).')
    return ActionStep(a.spec.id, a.seconds, dict(a.params), a.guide)


def name_checked(name):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 48 or not name.isprintable():
        raise ValueError('Nombre de 1 a 48 caracteres imprimibles requerido.')
    return name.strip()


@dataclass(frozen=True)
class Recipe:
    name: str
    steps: tuple

    def checked(self, hz):
        if not self.steps:
            raise ValueError('Añade al menos una acción.')
        return Recipe(name_checked(self.name), tuple(canonical(s, hz) for s in self.steps))

    @property
    def duration(self):
        return sum(s.seconds for s in self.steps)

    @property
    def physical(self):
        return sum(s.seconds for s in self.steps if CATALOG[s.action].physical)


# Built-in academic recipe is independent of the user's saved/selected recipes.
ACADEMIC_STEPS = (
    ('A04',8),
    ('A17',5.5), ('A11',5.5), ('A13',5.5), ('A19',2),
    ('A22',0), ('A23',3), ('A25',4), ('A24',0), ('A41',4), ('A26',3), ('A47',5),
)


def academic_recipe(hz):
    return Recipe('Demostración científica', tuple(ActionStep(k,t,guide="visual" if k in ("A39","A40","A23","A25","A24","A26") else "complete") for k,t in ACADEMIC_STEPS)).checked(hz)
