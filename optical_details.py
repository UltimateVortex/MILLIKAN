"""Visual-only ocular preferences and calibrated reticle geometry."""
import math

RETICLE_TOGGLES={'numbers':'Numeración de divisiones','horizontal':'Línea horizontal central','grid':'Cuadrícula auxiliar','minor':'Subdivisiones menores'}
RETICLE_DEFAULTS={'numbers':True,'horizontal':True,'grid':True,'minor':True,'color':'original','intensity':100}
RETICLE_COLORS={'original':('Original',(101,120,115)),'warm':('Cálido',(155,133,91)),'cyan':('Cian',(92,157,159)),'white':('Neutro',(150,157,153))}

def int_value(value,lo,hi,default):
    if type(value) not in (int,float) or not math.isfinite(value):return default
    return max(lo,min(hi,round(value)))

def reticle_preferences(saved=None):
    s=saved if isinstance(saved,dict) else {}
    out={k:s[k] if type(s.get(k)) is bool else RETICLE_DEFAULTS[k] for k in RETICLE_TOGGLES}
    color=s.get('color')
    out['color']=color if isinstance(color,str) and color in RETICLE_COLORS else 'original'
    out['intensity']=int_value(s.get('intensity'),0,100,100)
    return out

def reticle_geometry(px,rim,options):
    """Offsets in logical px; major spacing 0.20 mm, minor 0.04 mm.
    The scale is relative to the axis, not the physical height of the chamber.
    0 and 10 fall beyond the useful aperture at its nominal 2 mm diameter.
    """
    step=px*.00004;major=5*step
    lines=[];ticks=[];numbers=[]
    for k in range(-math.floor(rim/major),math.floor(rim/major)+1):
        if (k==0 and options['horizontal']) or (k!=0 and options['grid']):
            y=round(k*major);half=math.floor(math.sqrt(rim*rim-y*y));lines.append((y,half,k==0))
        if options['numbers']:
            y=round(k*major)
            if abs(y)+8<rim:numbers.append((y,5-k))
    for k in range(-math.floor(rim/step),math.floor(rim/step)+1):
        if k%5==0 or options['minor']:
            y=round(k*step);half=min(14 if k%5==0 else 6,math.floor(math.sqrt(rim*rim-y*y)))
            ticks.append((y,half))
    return lines,ticks,numbers

XRAY_DEFAULTS={'enabled':True,'intensity':35,'frequency':3,'duration':180,'extent':4}
XRAY_RANGES={'intensity':(0,100),'frequency':(1,5),'duration':(60,300),'extent':(2,6)}

def xray_preferences(saved=None):
    s=saved if isinstance(saved,dict) else {}
    out={'enabled':s['enabled'] if type(s.get('enabled')) is bool else True}
    for k,(lo,hi) in XRAY_RANGES.items():out[k]=int_value(s.get(k),lo,hi,XRAY_DEFAULTS[k])
    return out

def _unit(n):
    # Stateless, deterministic visual noise; never consumes the physical RNG.
    n=(n*747796405+2891336453)&0xffffffff
    n=(((n>>((n>>28)+4))^n)*277803737)&0xffffffff
    return ((n>>22)^n)/4294967296

def xray_flashes(tick,hz,options,active):
    """Return angular position and intensity of brief peripheral indicators.
    Time is the simulation clock; no actual radiation/photon measurement.
    """
    if not active or not options['enabled'] or not options['intensity']:return ()
    t=tick/hz;freq=options['frequency'];duration=options['duration']/1000
    slot=math.floor(t*freq);out=[]
    for i in range(max(0,slot-math.ceil(duration*freq)-1),slot+1):
        start=(i+.12+.65*_unit(i*3+1))/freq
        phase=(t-start)/duration
        if 0<=phase<1:
            envelope=math.sin(math.pi*phase)**2
            out.append((math.tau*_unit(i*3+2),envelope*options['intensity']/100))
    return tuple(out)


# Relative visual intensities preserve the exact 54K appearance at 100%.
ION_VISUAL_DEFAULTS={'uv_intensity':100,'corona_intensity':100,'corona_duration':650}
ION_VISUAL_RANGES={'uv_intensity':(0,100),'corona_intensity':(0,100),'corona_duration':(100,2000)}

def ion_visual_preferences(saved=None):
    s=saved if isinstance(saved,dict) else {}
    return {k:int_value(s.get(k),lo,hi,ION_VISUAL_DEFAULTS[k]) for k,(lo,hi) in ION_VISUAL_RANGES.items()}

def corona_visual_ticks(options,hz):
    return max(1,round(options['corona_duration']*hz/1000))

def corona_visual_fade(age,options,hz):
    return options['corona_intensity']/100*max(0.,1-age/corona_visual_ticks(options,hz))**2 if age>=0 else 0.
