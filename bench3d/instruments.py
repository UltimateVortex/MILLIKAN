"""Read-only instrument snapshot and display logic; no simulation mutations."""
from dataclasses import dataclass
import math

DIGITS=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
DEFAULT_ANGLES=(0.,120.,240.,180.,300.)

# Illustrative liquid colors; not calibrated optical constants.
OIL_TINTS={
    'Mineral':(.92,.82,.48),
    'Silicona':(.88,.92,.94),
    'Ricino':(.84,.52,.18),
}
OIL_GLASS=(.76,.83,.86)

def sprayer_opacity(asset,alpha):
    # Both translucent glass shells previously masked the liquid with cyan.
    return {'sprayer_2':.13,'sprayer_4':.13,'sprayer_3':.90}.get(asset,alpha)

@dataclass(frozen=True)
class Instruments:
    volts:int=0
    voltage:float=0.
    field:bool=False
    sign:int=1
    light:float=0.
    source_kind:str='xray'
    source_on:bool=False
    pulse_state:str=''
    oil:str='Mineral'
    @classmethod
    def read(cls,lab):
        kind=lab.source_kind
        return cls(int(lab.volts),float(lab.voltage),bool(lab.field),int(lab.sign),
                   max(0.,min(1.,float(lab.light))),kind,bool(lab.source) if kind!='ultima' else False,
                   lab.ultima_state() if kind=='ultima' else ('corona_ready' if kind=='corona' and getattr(lab,'corona_armed',False) else 'corona_flash' if kind=='corona' and getattr(lab,'corona_last_tick',None) is not None and 0<=lab.tick-lab.corona_last_tick<24 else ''),getattr(lab,'oil','Mineral'))
    @property
    def digits(self):return f'{max(0,min(9999,self.volts)):04d}'
    @property
    def source_label(self):
        if self.source_kind=='corona':return 'Corona preparada' if self.pulse_state=='corona_ready' else 'Corona aplicada' if self.pulse_state=='corona_flash' else 'Corona en espera'
        if self.source_kind=='ultima':return {'listo':'Pulso listo','cargando':'Pulso cargando','onda':'Pulso en curso','sin_spray':'Pulveriza primero','sin_gotas':'Sin gotas'}.get(self.pulse_state,'Pulso')
        return ('Rayos X' if self.source_kind=='xray' else 'UV' if self.source_kind=='uv' else self.source_kind)+' '+('ON' if self.source_on else 'OFF')
    def appearance(self,asset,palette,color,unlit):
        """Override only display/indicator materials, not their geometry."""
        if asset and asset.startswith('live_digit_'):
            _,_,index,seg=asset.split('_')
            on=seg in DIGITS[int(self.digits[int(index)])]
            return (palette['cyan'],1.) if on else ((.075,.14,.17),1.)
        if asset=='voltage_5':return (palette['amber'],1.) if self.field else (palette['gray'],0.)
        if asset=='voltage_6':
            return (palette['red' if self.sign>0 else 'terminalBlue'],1.) if self.field and self.voltage else (palette['gray'],0.)
        if asset in ('led_4','led_6'):
            target=palette['whiteLED' if asset=='led_4' else 'cyan']; t=self.light
            return tuple((1-t)*v+t*w for v,w in zip(color,target)),t
        if asset=='sprayer_3':
            return OIL_TINTS.get(self.oil,color),unlit
        if asset in ('sprayer_2','sprayer_4'):
            return OIL_GLASS,unlit
        if asset=='ionizer_5':
            active=self.source_on or self.pulse_state in ('onda','corona_flash')
            key={'xray':'amber','uv':'violet','ultima':'cyan','corona':'violet'}.get(self.source_kind,'cyan')
            return (palette[key],1.) if active else (palette['gray'],0.)
        if asset=='ionizer_6':
            return (palette['cyan'],1.) if self.pulse_state in ('listo','corona_ready') else (palette['amber'],1.) if self.pulse_state=='cargando' else (palette['gray'],0.)
        return color,unlit

def read_angles(value):
    """A malformed or older UI payload falls back to the default layout."""
    if not isinstance(value,dict):return DEFAULT_ANGLES
    a=value.get('angles')
    if not isinstance(a,(list,tuple)) or len(a)!=5:return DEFAULT_ANGLES
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) for v in a):return DEFAULT_ANGLES
    try:
        if not all(math.isfinite(v) for v in a):return DEFAULT_ANGLES
        return tuple(float(v%360) for v in a)
    except (OverflowError,ValueError):return DEFAULT_ANGLES
