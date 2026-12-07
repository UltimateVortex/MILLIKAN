"""Rehearsable, tick-driven live demo. No synthetic readings or session I/O.

Each stage waits for the presenter. Only the normal Lab integrator advances.
The seed and visible target were selected in a rehearsal, not by inference.
"""
from dataclasses import dataclass
from physics import HZ, pulse_ticks
from errors import UserError

TARGET = 2
SPRAY_PRESS = 144
SPRAY_SETTLE = 20

@dataclass(frozen=True)
class Stage:
    title: str
    cue: str
    seconds: int  # narration budget, not simulation time
    ticks: int

STAGES = (
    Stage('Montaje', 'Campo apagado; explicar placas, bulbo y ocular.', 10, 0),
    Stage('Pulverización', 'El bulbo genera gotas con la semilla preparada.', 20, SPRAY_PRESS+SPRAY_SETTLE),
    Stage('Caída a 0 V', 'Gota 02 seleccionada; rastreo durante la caída sin campo.', 25, 5*HZ),
    Stage('Campo +300 V', 'La gota asciende; el rastreo abre otro tramo.', 20, 4*HZ),
    Stage('Campo −300 V', 'Invertir polaridad; comparar con la caída libre.', 20, 3*HZ),
    Stage('Ionización Ultima', 'Neutralización ilustrativa; el reloj físico se detiene.', 25, pulse_ticks('ultima')[2]),
    Stage('Cuaderno', 'Carga inferida de la época inicial; no usar la carga de referencia.', 30, 0),
)

def route(style):
    if style not in ('ultima','magical','both'):
        raise ValueError('Estilo de demostración inválido.')
    if style=='ultima': return STAGES
    if style=='magical':
        return STAGES[:5]+(Stage('Ionización Magical','Pulso ilustrativo; el reloj experimental se detiene.',25,pulse_ticks('magical')[2]),)+STAGES[6:]
    return STAGES[:5]+(
        Stage('Ionización Ultima','Neutralización ilustrativa; el reloj físico se detiene.',12,pulse_ticks('ultima')[2]),
        Stage('Ionización Magical','Restauración ilustrativa de carga inicial; el reloj físico sigue detenido.',13,pulse_ticks('magical')[2]),
    )+STAGES[6:]

class GuidedDemo:
    def __init__(self, style='ultima'):
        self.style=style
        self.stages=route(style)
        self.index=0
        self.elapsed=0

    @property
    def stage(self):
        return self.stages[self.index]

    @property
    def running(self):
        return self.elapsed < self.stage.ticks

    @property
    def finished(self):
        return self.index == len(self.stages)-1

    def choose(self, style):
        if self.running or self.index>4:return False
        self.stages=route(style);self.style=style
        return True

    @property
    def next_pulse(self):
        if self.finished or self.running:return None
        title=self.stages[self.index+1].title
        return title.split()[-1].lower() if title.startswith("Ionización ") else None

    def next(self, lab, before_flip=None):
        """Enter a stage at a stable checkpoint; return its index or None."""
        if self.running or self.finished:
            return None
        index=self.index+1
        if index==1:
            lab.press()
        elif index==2:
            if TARGET not in lab.visible:
                raise UserError('La gota preparada no es visible. F6 reinicia la demostración.')
            lab.select(TARGET)
            lab.tracks.enabled=True
            lab.tracks.chosen_only=True
            lab.tracks.chosen.add(TARGET)
            lab.log('rastreo',value=True)
        elif index==3:
            lab.change('field',True)
        elif index==4:
            if before_flip is not None:before_flip(lab)
            lab.change('sign',-1)
        elif self.next_pulse:
            style=self.next_pulse
            lab.change('field',False)
            lab.change('center',lab.drops[TARGET].y)
            lab.change('source_kind','ultima')
            lab.change('pulse_style',style)
            lab.change('ultima_mode','restore' if self.style=='both' and style=='magical' else 'neutral')
            lab.fire_ultima()
        self.index=index
        self.elapsed=0
        return index

    def after_step(self, lab, release=None):
        """Called exactly once after a real Lab.step, including pulse ticks."""
        if not self.running:
            return False
        self.elapsed+=1
        if self.index==1 and self.elapsed==SPRAY_PRESS:
            (release or lab.release)()
        return not self.running
