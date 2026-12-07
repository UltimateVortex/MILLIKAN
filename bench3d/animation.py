"""Read-only visual effects in millimetres, driven by the Lab clock.
No physics RNG, drop positions, events or measurement state are modified.
The aerosol particles are schematic tracers, not measurable oil drops.
"""
from dataclasses import dataclass
import math
import numpy as np
from . import geometry as g

SPRAY_SECONDS=.95
BINS=24

def clamp(x):return max(0.,min(1.,float(x)))

@dataclass(frozen=True)
class Animation:
    bulb:float=0.
    spray:int=-1
    dose:float=0.
    light:float=0.
    field:int=0
    gain:float=0.
    flow:int=0
    inspection:bool=False
    @classmethod
    def read(cls,lab,hz,enabled=lambda key:True):
        tick=getattr(lab,'tick',0);start=getattr(lab,'discharge_start',None)
        dose=clamp(getattr(lab,'discharge_volume',0.))
        phase=(tick-start)/(hz*SPRAY_SECONDS) if start is not None and hz>0 else -1
        spray=min(BINS-1,int(phase*BINS)) if 0<=phase<1 and dose>0 and enabled('mist') else -1
        # Signed voltage is positive upwards (same convention as effects.py).
        voltage=float(lab.voltage) if lab.field and enabled('field') else 0.
        field=(1 if voltage>0 else -1) if voltage else 0
        gain=round(clamp(math.sqrt(abs(voltage)/max(float(lab.gap),1e-9)/500000.)),2) if field else 0.
        flow=int((tick/max(hz,1)*(.33+.8*gain)%1)*BINS) if field else 0
        return cls(round(clamp(getattr(lab,'bulb_shape',0.))*BINS)/BINS,spray,round(dose,2) if spray>=0 else 0.,
                   round(clamp(lab.light),2) if enabled('bench_refined') else 0.,field,gain,flow)

# Same compression ratios as the existing 2D apparatus. The local top neck
# remains fixed; only the rubber part deforms, not its fittings or base.
BULB_PIVOT=(16.,0.,-6.)
def bulb_transform(state,asset):
    if asset=='sprayer_8':return (1-.28*state.bulb,1-.28*state.bulb,1-.12*state.bulb),BULB_PIVOT
    return (1.,1.,1.),(0.,0.,0.)

# Interpolate along the exact Catmull-Rom hose geometry (arc-length parameter).
def hose_points(angle):
    x,y,_=g.world(angle,141,5)
    return np.array([[x,y,5],[x,y,24],[x*.96,y*.96,45],[x*.72,y*.72,56],[x*.35,y*.35,59],[x*.06,y*.06,54],[0,0,48],[0,0,42]],dtype=float)

def hose_path(angle):
    p=hose_points(angle);t=np.arange(8)[:,None]/8;path=[]
    for i in range(len(p)-1):
        p0,p1,p2,p3=p[max(0,i-1)],p[i],p[i+1],p[min(len(p)-1,i+2)]
        path.extend(.5*(2*p1+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t*t*t))
    return np.vstack([path,p[-1]])

def hose_sample(angle,fractions):
    path=hose_path(angle);length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))];length/=length[-1]
    return np.column_stack([np.interp(fractions,length,path[:,j]) for j in range(3)])

# Small octahedral tracers, batched as one mesh per material. Sizes are visual
# exaggerations; never derive a physical radius from them.
OCT=np.array([[1,0,0],[0,1,0],[-1,0,0],[0,-1,0],[0,0,1],[0,0,-1]],dtype=float)
FACES=np.array([[4,i,(i+1)%4] for i in range(4)]+[[5,(i+1)%4,i] for i in range(4)])
TRI=OCT[FACES];NORMAL=g.unit(np.cross(TRI[:,1]-TRI[:,0],TRI[:,2]-TRI[:,0]))
def dots(centers,radii,key,alpha):
    centers=np.asarray(centers);radii=np.broadcast_to(radii,(len(centers),))
    pos=centers[:,None,None,:]+radii[:,None,None,None]*TRI[None,:,:,:]
    normals=np.broadcast_to(NORMAL[None,:,None,:],pos.shape)
    return g.Mesh(np.concatenate([pos,normals],axis=-1).reshape(-1,6).astype('f4'),key,alpha,1.)

def beam(p,state):
    # Horizontal light sheet, inside the electrode footprint only. No implied
    # light propagation through metal. Width is schematic, not optical calibration.
    if state.light<=0:return []
    a=p.a[2];r=24.;w=6.;x=math.sqrt(r*r-w*w)
    parts=[]
    for z,opacity in [(-.8,.035),(0.,.075),(.8,.035)]:
        data=g.quads([x,-w,z],[-x,-w,z],[-x,w,z],[x,w,z],[[0,0,1]])
        parts.append(g.Mesh(data,'whiteLED',opacity*state.light,1.,a))
    return parts

def inspection_pulses(positions,start,end,state):
    # A luminous streak travels along each stationary field line, like the
    # ocular overlay. The tail is made of tapered brightness bands, not dots.
    # Batch the seven lines into at most four meshes; no extra simulation state.
    t=np.arange(8)*math.tau/8;c=np.cos(t);s=np.sin(t)
    phase=(state.flow+.5)/BINS
    tail=.24
    bands=(.12,.23,.38,.62)
    out=[]
    for i,level in enumerate(bands):
        parts=[]
        for x,y in positions:
            # Stagger opposite sides symmetrically. A single light streak per
            # line keeps the small plate gap readable at normal bench zoom.
            head=(phase+(.27 if abs(x)<10 else 0.))%1.
            u0=max(0.,head-tail*(1-i/len(bands)))
            u1=min(1.,head-tail*(1-(i+1)/len(bands)))
            if u1-u0<1e-6:continue
            r=.19+.025*i/3
            def ring(u):return np.column_stack([x+r*c,y+r*s,np.full(8,start+(end-start)*u)])
            a,b=ring(u0),ring(u1)
            parts.append(g.quads(a,np.roll(a,-1,axis=0),np.roll(b,-1,axis=0),b))
        if parts:
            out.append(g.Mesh(np.concatenate(parts),'whiteLED' if i>=2 else 'cyan',level*(.65+.35*state.gain),1.))
    return out

def field_mesh(p,state):
    if not state.field:return []
    d=p.d;sgn=state.field;inspect=p.cut and state.inspection
    # Keep a small visual clearance from both electrodes. These are schematic
    # field lines, not trajectories of charges or moving particles.
    margin=min(.20,.05*d) if inspect else .15
    lo=-d/2+margin;hi=d/2-margin
    start,end=(lo,hi) if sgn>0 else (hi,lo)
    length=hi-lo
    # Inspection uses a delicate line spanning the gap, with a small
    # directional arrowhead at its midpoint (not a full-length arrow).
    tip_z=start+sgn*.58*length if inspect else end
    head=tip_z-sgn*(min(.82,.17*length) if inspect else min(1.15,.29*d))
    shaft=.16; cone=.43 if inspect else .65
    t=np.arange(8)*math.tau/8;c=np.cos(t);s=np.sin(t)
    shapes=[];centers=[]
    # A central line and a rotated regular hexagon avoid coincident lines
    # in the frontal inspection view while retaining true 3D positions.
    if inspect:
        positions=[(0.,0.)]+[(17*math.cos(math.pi/12+i*math.tau/6),17*math.sin(math.pi/12+i*math.tau/6)) for i in range(6)]
    else:
        positions=[(x,y) for x in (-15,0,15) for y in (-15,0,15) if x*x+y*y<23**2]
    for x,y in positions:
        def ring(z,r):return np.column_stack([x+r*c,y+r*s,np.full(8,z)])
        base=ring(start,shaft);neck=ring(head,shaft);wide=ring(head,cone);tip=ring(tip_z,shaft if inspect else 0.)
        shapes.extend([g.quads(base,np.roll(base,-1,axis=0),np.roll(neck,-1,axis=0),neck),g.quads(wide,np.roll(wide,-1,axis=0),np.roll(tip,-1,axis=0),tip)])
        if inspect:
            # Continue the shaft above the arrowhead. The truncated cone
            # meets the shaft without overlapping translucent surfaces.
            tail=ring(end,shaft)
            shapes.append(g.quads(tip,np.roll(tip,-1,axis=0),np.roll(tail,-1,axis=0),tail))
        z=start+(end-start)*(.08+.84*(state.flow+.5)/BINS);centers.append((x,y,z))
    opacity=.30+.32*state.gain if inspect else .18+.30*state.gain
    lines=g.Mesh(np.concatenate(shapes),'cyan',opacity,1.)
    if inspect:return [lines]+inspection_pulses(positions,start,end,state)
    return [lines,dots(centers,min(.33,length*.04),'whiteLED',.3+.4*state.gain)]

def aerosol(p,state):
    if state.spray<0:return []
    t=(state.spray+.5)/BINS;out=[]
    # The early packet follows the outside hose into the inlet. The late
    # cloud is a schematic view of atomization within the free plate gap.
    f=t/.58-np.linspace(0,.34,16)
    f=f[(f>=0)&(f<=1)]
    if len(f):out.append(dots(hose_sample(p.aux[0],f),.8,'whiteLED',.65*state.dose))
    if t>.40:
        q=(t-.40)/.60;fade=min(1.,q*6)*(1-q)**.75
        i=np.arange(36);theta=i*2.39996323+q*.6
        rho=(2+13*q)*np.sqrt((i+.5)/len(i));z=p.d*(.40-.8*q+.07*np.sin(i*1.7))
        z=np.clip(z,-p.d*.38,p.d*.38)
        pos=np.column_stack([rho*np.cos(theta),rho*np.sin(theta),z])
        out.append(dots(pos,.22+.16*q,'whiteLED',.45*fade*state.dose*(.20+.8*state.light)))
    return out

def meshes(p,state):return beam(p,state)+field_mesh(p,state)+aerosol(p,state)
