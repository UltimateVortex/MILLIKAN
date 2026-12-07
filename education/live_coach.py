"""Non-invasive hints for the real temporary lab. Never invokes an instrument.

F7 advances the suggested step only; the clock, measurements and source are
controlled by the ordinary lab UI. Automatic hints use observed rows/events.
"""
from collections import Counter
from dataclasses import dataclass
from physics import HZ

@dataclass(frozen=True)
class Cue:
    text: str
    key: object = None

TITLES=('Pulverización','Caída sin campo','Campo positivo','Polaridad inversa',
        'Ionización con rayos X','Neutralización','Prueba de neutralidad','Cuaderno')
MIN_SAMPLES=20  # 10 Hz: roughly two seconds of consecutive observations

class LiveCoach:
    titles=TITLES

    def __init__(self):
        self.index=0
        self.visible=True
        self._sample_cache=None
        self._levels={}
        self._events_seen=0
        self._ion_seen=False
        self._neutral_sign=None
        self._inversion_tick=None
        self._complete_tracks=False

    def skip(self):
        self.index=min(len(self.titles)-1,self.index+1)

    def measured(self,lab,volts):
        tr=lab.tracks
        stamp=(len(tr.rows),len(tr.context))
        if stamp!=self._sample_cache:
            counts=Counter((row[6],row[4]) for row in tr.rows)
            levels={}
            for (segment,v),count in counts.items():
                if count>=MIN_SAMPLES and segment in tr.context:
                    i,epoch,*_=tr.context[segment]
                    levels.setdefault(v,set()).add((i,epoch))
            self._levels=levels
            self._sample_cache=stamp
        return self._levels.get(volts,set())

    def update(self,lab,page,film=False):
        """Advance cues only, not laboratory state. No hidden charge used."""
        if film or lab.pulse is not None:return
        events=lab.events[self._events_seen:]
        self._events_seen=len(lab.events)
        if self.index==0 and lab.shots and page=='eye' and lab.visible:
            self.skip()
        elif self.index==1 and self.measured(lab,0):
            self.skip()
        elif self.index==2 and self.measured(lab,0)&self.measured(lab,300):
            self.skip()
        elif self.index==3 and self.measured(lab,0)&self.measured(lab,300)&self.measured(lab,-300):
            self._complete_tracks=True
            self.skip()
        elif self.index==4:
            if lab.field and lab.source_kind=='xray' and any(
                e.get('event')=='ionizacion' and e.get('fuente')=='xray'
                and e.get('id') in lab.visible for e in events):
                self._ion_seen=True
            if self._ion_seen and not lab.source:
                self.skip()
        elif self.index==5:
            if lab.field and not lab.source and any(
                e.get('event')=='cinematica_aplicada' and e.get('estilo')=='ultima'
                and e.get('modo')=='neutral' for e in events):
                self._neutral_sign=lab.sign
                self.skip()
        elif self.index==6:
            if any(e.get('event')=='ionizacion' for e in events):
                self._neutral_sign=None
            if (self._neutral_sign is not None and lab.field and not lab.source
                    and lab.sign==-self._neutral_sign and lab.visible):
                if self._inversion_tick is None:self._inversion_tick=lab.tick
                if lab.tick-self._inversion_tick>=HZ:self.skip()
            else:self._inversion_tick=None

    def cue(self,lab,page,film=False,book_tab=None):
        if film:return Cue('Observa la película de pulverización; el experimento sigue en marcha.')
        if lab.pulse is not None:return Cue('Observa la operación. El reloj experimental está detenido durante la cinemática.')
        if self.index==0:
            if lab.held:return Cue('Mantén A o el bulbo hasta el tope y después suelta.','press')
            if lab.shots and lab.live:
                if page=='eye':return Cue('Busca las gotas bajando el campo de visión.','centerdown')
                return Cue('Entra al ocular para observar las gotas.','eye')
            if page!='lab':return Cue('Vuelve al banco para pulverizar.','lab')
            return Cue('Mantén A o el botón del bulbo hasta el tope; suelta para pulverizar.','press')
        if self.index==len(TITLES)-1:
            if page!='book':return Cue('Abre el cuaderno y consulta las cargas inferidas.','book')
            return Cue('Consulta las cargas de las épocas anteriores. F8 regresa.',None if book_tab in ('charges','results') else 'book_charges')
        if page!='eye':return Cue('Entra al ocular.','eye')
        if not lab.live:return Cue('No quedan gotas: vuelve al banco y pulveriza o reinicia con F6.','lab')
        if not lab.visible:return Cue('Sin gotas visibles: baja el campo de visión o vuelve al banco para pulverizar.','centerdown')
        if self.index<=3:
            if lab.source:return Cue('Apaga la fuente antes de medir a carga constante.','source')
            if not lab.tracks.enabled:return Cue('Activa Rastreo múltiple para registrar posiciones.','track_enable')
            if self.index==1:
                if lab.field:return Cue('Apaga el campo para registrar caída a 0 V.','field')
                return Cue('Observa la caída sin campo unos segundos. El rastreo sigue activo.')
            sign=1 if self.index==2 else -1
            if lab.volts!=300:return Cue('Ajusta la tensión a 300 V.',('slider','volt'))
            if lab.sign!=sign:return Cue('Invierte la polaridad y observa el cambio de movimiento.','sign')
            if not lab.field:return Cue('Activa el campo y observa el movimiento.','field')
            return Cue(f'Observa y registra a {sign*300:+d} V. Si pierdes las gotas, sigue su altura.')
        if self.index==4:
            if self._ion_seen and lab.source:
                return Cue('Ionización visible registrada. Apaga la fuente con R.','source')
            if not lab.field:return Cue('Activa el campo para observar el cambio de velocidad.','field')
            if lab.source_kind!='xray':
                return Cue('Selecciona Rayos X (1).',('srckind','xray'))
            if not lab.source:
                prefix='Tres voltajes registrados. ' if self._complete_tracks else ''
                return Cue(prefix+'Enciende Rayos X (R).','source')
            return Cue('Observa un salto de carga; si tarda, apaga la fuente y pulsa F7.')
        if lab.source:return Cue('Apaga la fuente ionizante (R).','source')
        if not lab.field:return Cue('Mantén el campo encendido para probar la neutralidad.','field')
        if self.index==5:
            return Cue('Neutraliza con Ultima (U); mantén el campo activo.','cinematic_ultima')
        if self._neutral_sign is None:
            return Cue('Neutralización no confirmada. F7 permite continuar al cuaderno.')
        if lab.sign==self._neutral_sign:
            return Cue('Las gotas neutras sedimentan. Invierte la polaridad (P).','sign')
        return Cue('El campo sigue activo: observa que las gotas neutras sedimentan.')


def matches(key,target):
    if target is None:return False
    return key==target or (target==('slider','volt') and isinstance(key,tuple) and key[:2]==target)


class ShortLiveCoach(LiveCoach):
    """Two-minute academic route. Prompts never modify physical state or data."""
    titles=TITLES[:4]+('Cuaderno',)

    def update(self,lab,page,film=False):
        if self.index<4:
            super().update(lab,page,film)

    def cue(self,lab,page,film=False,book_tab=None):
        if self.index<4:
            return super().cue(lab,page,film,book_tab)
        if film or lab.pulse is not None:
            return super().cue(lab,page,film,book_tab)
        if page!='book':
            return Cue('Abre el cuaderno para consultar los registros de esta demostración.','book')
        if book_tab not in ('charges','results'):
            return Cue('Consulta las cargas reconstruidas a partir del rastreo.','book_charges')
        if self._complete_tracks:
            return Cue('Consulta los radios y cargas; F8 regresa a la presentación.')
        return Cue('Revisa los registros disponibles; F8 regresa a la presentación.')
