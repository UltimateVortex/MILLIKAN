"""Original five-beat cinematic timing with a parametric 3D exterior.
The original Director remains sole owner of events and measured drops.
"""
from dataclasses import dataclass
import math
from .animation import hose_sample

DURATIONS=(.80,1.10,1.20,1.30,.75)
TOTAL=sum(DURATIONS)
STARTS=(0.,.80,1.90,3.10,4.40)
MOUTH_AT=(.34,.36)

@dataclass(frozen=True)
class Pose:
    az:float; el:float; zoom:float; center:tuple

@dataclass(frozen=True)
class FilmFrame:
    pose:Pose; cut:bool; title:str; progress:float; fade:float=0.
    index:int=0; local:float=0.; seconds:float=0.

def clamp(x):return max(0.,min(1.,float(x)))
def ease(x):
    x=clamp(x);return x*x*(3-2*x)
def radial(a,r,z):
    t=math.radians(a);return (r*math.cos(t),r*math.sin(t),z)
def mix(a,b,t):
    t=ease(t);delta=(b.az-a.az+180)%360-180
    return Pose((a.az+delta*t)%360,a.el+(b.el-a.el)*t,math.exp(math.log(a.zoom)*(1-t)+math.log(b.zoom)*t),tuple(x+(y-x)*t for x,y in zip(a.center,b.center)))
def basis(az,el):
    a,e=map(math.radians,(az,el))
    return (-math.sin(a),math.cos(a),0.),(-math.sin(e)*math.cos(a),-math.sin(e)*math.sin(a),math.cos(e))
def mouth_pose(angle,aspect=824/463):
    # Pipe approaches from screen left: right vector opposes outward radial.
    # Project the real inlet at the legacy macro's mouth location. 8 mm
    # diameter collar is not the exposed nozzle, so the cut is a crossfade.
    az=angle+90;el=23.;zoom=11.5
    r,u=basis(az,el);p=(0.,0.,42.);width=650*max(1.,aspect)/zoom;height=650*max(1.,1/aspect)/zoom
    center=tuple(v-(MOUTH_AT[0]-.5)*width*x-(.5-MOUTH_AT[1])*height*y for v,x,y in zip(p,r,u))
    return Pose(az,el,zoom,center)
def exterior(angle,t,aspect=824/463):
    # Wide establishing shot, then move along the actual hose and approach inlet.
    t=clamp(t);start=Pose(angle+43,27,2.25,(0.,0.,-9.));mid=Pose(angle+75,32,4.7,tuple(hose_sample(angle,[.53])[0]));end=mouth_pose(angle,aspect)
    return mix(start,mid,t/.53) if t<.53 else mix(mid,end,(t-.53)/.47)
def frame(age,length,hz,angles,home,home_cut=False,auto_eye=True,aspect=824/463):
    # Director duration is authoritative; normalized mapping also supports tests/short clips.
    progress=clamp(float(age)/max(1.,float(length)));seconds=progress*TOTAL
    i=max(j for j,s in enumerate(STARTS) if seconds+1e-9>=s);local=max(0.,seconds-STARTS[i]);q=clamp(local/DURATIONS[i]);sprayer=angles[3];mic=angles[0]
    titles=('01 / Banco y recorrido del aceite','02 / Atomización','03 / Orificio de la placa','04 / Haz y gotas','05 / Ocular' if auto_eye else '05 / Regreso al banco')
    if i==0:p=exterior(sprayer,q,aspect)
    elif i==1:p=mouth_pose(sprayer,aspect)
    elif i in (2,3):p=Pose(mic,18,7,(0.,0.,0.))
    else:p=home if not auto_eye else Pose(mic,7,8,radial(mic,138.3,0))
    return FilmFrame(p,bool(home_cut) if i==4 and not auto_eye else False,titles[i],progress,0.,i,local,seconds)

def lamp_side(angles):
    """Side of light entrance when viewed along the microscope optical axis."""
    s=math.sin(math.radians(angles[2]-angles[0]));return 1 if s>1e-8 else -1

def beam_level(x,y,gap_mm,light,side):
    # Framing is schematic; the beam width is fixed in mm while gap changes.
    x=clamp(x);u=x if side<0 else 1-x;hw=.12*8/max(4.,min(8.,gap_mm))
    return clamp(light)*math.exp(-((y-(.53+.02*u))/hw)**2)*(1-.45*u)
