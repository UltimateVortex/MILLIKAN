"""Geometría paramétrica en mm. No depende del motor de ventanas ni de OpenGL."""
from dataclasses import dataclass, field
from pathlib import Path
import json
import math
from zipfile import BadZipFile
import numpy as np
from .shading import smooth_normals
ROOT=Path(__file__).resolve().parent
META=json.loads((ROOT/'materials.json').read_text())
TAU=2*math.pi
NAMES=['Microscopio','Ionizante','LED','Pulverizador','Alto voltaje']

def world(a,r,z=0):
    a=math.radians(a);return np.array([r*math.cos(a),r*math.sin(a),z])
def rot(a):
    a=math.radians(a);c,s=math.cos(a),math.sin(a);return np.array([[c,-s,0],[s,c,0],[0,0,1]],dtype='f4')
def unit(v):
    v=np.asarray(v);return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def adist(a,b):return abs((a-b+180)%360-180)
@dataclass
class Params:
    a:list=field(default_factory=lambda:[0,120,240])
    aux:list=field(default_factory=lambda:[180,300])
    d:float=8.
    cut:bool=False
    axes:bool=False
    labels:bool=False
    lamp:bool=False
    gray:bool=False
    def clearance(self):return (-self.d/2,self.d/2)
    def warnings(self):
        w=[]
        for i in range(3):
            for j in range(i+1,3):
                if adist(self.a[i],self.a[j])<46:w.append(f'{NAMES[i]} / {NAMES[j]}: puertos próximos')
        for i in range(2):
            if adist(self.a[i],self.a[2]+180)<27:w.append(f'Absorbente próximo a {NAMES[i]}')
        e=[(world(a,r),s) for a,r,s in zip(self.a+self.aux,[106,81,84,157,151],[37,27,30,43,51])]
        for i,(p,r) in enumerate(e):
            for j in range(max(i+1,3),5):
                q,s=e[j]
                if np.linalg.norm(p-q)<r+s-3:w.append(f'{NAMES[i]} / {NAMES[j]}: envolventes próximas')
        return w
@dataclass
class Mesh:
    data:np.ndarray
    key:str
    alpha:float=1.
    unlit:float=0.
    angle:float=0.
    origin:tuple=(0,0,0)
    asset:str|None=None
    @property
    def center(self):return self.data[:,:3].mean(axis=0)@rot(self.angle).T+np.asarray(self.origin)
class Assets:
    def __init__(self):
        # Generated from the original triangle soup with the same 35° algorithm.
        # Fall back to the source if the optional precomputed file is unavailable.
        try:
            with np.load(ROOT/'meshes_smooth.npz',allow_pickle=False) as f:
                arrays={k:f[k] for k in f.files}
            expected={item[0] for items in META['assets'].values() for item in items}
            if not expected.issubset(arrays) or any(a.ndim!=2 or a.shape[1]!=6 or a.dtype!=np.float32 or not np.isfinite(a).all() for a in arrays.values()):
                raise ValueError('Mallas precalculadas invalidas')
            self.arrays=arrays
        except (OSError,ValueError,KeyError,BadZipFile):
            with np.load(ROOT/'meshes.npz',allow_pickle=False) as f:self.arrays={k:smooth_normals(f[k]) for k in f.files}
    def get(self,name,a=0,o=(0,0,0)):
        return [Mesh(self.arrays[id],key,alpha,unlit,a,tuple(o),id) for id,key,alpha,unlit in META['assets'][name]]

def quads(a,b,c,d,n=None):
    a,b,c,d=map(lambda x:np.asarray(x).reshape(-1,3),(a,b,c,d))
    if n is None:n=unit(np.cross(b-a,c-a))
    n=np.broadcast_to(n,a.shape)
    pos=np.stack([a,b,c,a,c,d],axis=1);norm=np.broadcast_to(n[:,None,:],pos.shape)
    return np.concatenate([pos,norm],axis=-1).reshape(-1,6).astype('f4')
def smooth_quads(a,b,c,d,na,nb,nc,nd):
    pos=np.stack([a,b,c,a,c,d],axis=-2)
    normals=np.stack([na,nb,nc,na,nc,nd],axis=-2)
    return np.concatenate([pos,normals],axis=-1).reshape(-1,6).astype('f4')
def revolve(profile,key,axis='z',origin=(0,0,0),start=0,end=TAU,alpha=1.,angle=0,unlit=0):
    if end-start<.002:return None
    t=np.linspace(start,end,max(3,math.ceil(64*(end-start)/TAU))+1);a,b=t[:-1],t[1:];mid=(a+b)/2
    def p(r,z,t):
        v=np.column_stack([r*np.cos(t),r*np.sin(t),np.full_like(t,z)])
        if axis=='x':v=v[:,[2,0,1]]
        return v+origin
    parts=[]
    for (r0,z0),(r1,z1) in zip(profile,profile[1:]):
        dr,dz=r1-r0,z1-z0
        def normal(t):
            n=unit(np.column_stack([dz*np.cos(t),dz*np.sin(t),np.full_like(t,-dr)]))
            return n[:,[2,0,1]] if axis=='x' else n
        na,nb=normal(a),normal(b)
        parts.append(smooth_quads(p(r0,z0,a),p(r0,z0,b),p(r1,z1,b),p(r1,z1,a),na,nb,nb,na))
    if end-start<TAU-.0001:
        for t0,sgn in [(start,-1),(end,1)]:
            face=np.array([p(r,z,np.array([t0]))[0] for r,z in profile[:-1]])
            n=np.array([-math.sin(t0)*sgn,math.cos(t0)*sgn,0.])
            if axis=='x':n=n[[2,0,1]]
            for j in range(1,len(face)-1):parts.append(np.column_stack([face[[0,j,j+1]],np.tile(n,(3,1))]).astype('f4'))
    return Mesh(np.concatenate(parts),key,alpha,unlit,angle)
def ring(ri,ro,z0,z1,key,**kw):return revolve([(ri,z0),(ro,z0),(ro,z1),(ri,z1),(ri,z0)],key,**kw)
def disk(r,z0,z1,key,**kw):return ring(0,r,z0,z1,key,**kw)
def cable(points,r,key,alpha=1,angle=0):
    p=np.asarray(points,dtype=float);path=[];t=np.arange(8)[:,None]/8
    for i in range(len(p)-1):
        p0,p1,p2,p3=p[max(0,i-1)],p[i],p[i+1],p[min(len(p)-1,i+2)]
        path.extend(.5*(2*p1+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t*t+(-p0+3*p1-3*p2+p3)*t*t*t))
    path=np.vstack([path,p[-1]]);directions=unit(path[np.minimum(np.arange(len(path))+1,len(path)-1)]-path[np.maximum(np.arange(len(path))-1,0)])
    t=np.arange(12)*TAU/12;u=None;rings=[]
    for point,d in zip(path,directions):
        u=unit(np.cross(d,[0,1,0] if abs(d[2])>.9 else [0,0,1])) if u is None else unit(u-d*np.dot(u,d))
        if np.linalg.norm(u)<.1:u=unit(np.cross(d,[1,0,0]))
        v=np.cross(d,u);rings.append(point+r*(np.cos(t)[:,None]*u+np.sin(t)[:,None]*v))
    rings=np.asarray(rings);a=rings[:-1];b=np.roll(a,-1,axis=1);d=rings[1:];c=np.roll(d,-1,axis=1)
    normals=unit(rings-path[:,None,:]);na=normals[:-1];nb=np.roll(na,-1,axis=1);nd=normals[1:];nc=np.roll(nd,-1,axis=1)
    return Mesh(smooth_quads(a,b,c,d,na,nb,nc,nd),key,alpha,0,angle)
def display_segments(angle,origin):
    # Seven segments on the original front panel; one cached mesh per segment.
    segs={'a':(-2,3,4,.8),'b':(.1,1.6,.8,3),'c':(.1,-1.6,.8,3),
          'd':(-2,-3,4,.8),'e':(-4.1,-1.6,.8,3),'f':(-4.1,1.6,.8,3),'g':(-2,0,4,.8)}
    for i in range(4):
        for seg,(x,z,w,h) in segs.items():
            x+=-28+i*8;z-=36;y=-31.6
            data=quads([x-w/2,y,z-h/2],[x+w/2,y,z-h/2],[x+w/2,y,z+h/2],[x-w/2,y,z+h/2],[[0,-1,0]])
            yield Mesh(data,'cyan',1,1,angle,tuple(origin),f'live_digit_{i}_{seg}')

def build(p,assets,live_instruments=False):
    m=assets.get('base');z=(p.d+2)/2;labels=[('01 · Cámara',np.array([0,0,38]))]
    def add(x):
        if x is not None:m.append(x)
    add(disk(43,-38.8,-31,'graphite'));add(revolve([(0,-31),(42,-31),(40,-28),(37,-26),(0,-26)],'silver'))
    for r,R,lo,hi,k in [(26,39,-27,-22,'white'),(30,38,-22,-11,'white'),(30,39,-11,-9,'graphite')]:add(ring(r,R,lo,hi,k))
    add(disk(29,-26,-25,'black'));add(disk(25,-z-1,-z+1,'silver'));add(ring(.5,25,z-1,z+1,'silver'))
    for a in [30,150,270]:
        add(disk(2.5,-25,-z-1,'white',origin=(22,0,0),angle=a));add(disk(2.5,z+1,22,'white',origin=(22,0,0),angle=a))
    aa=sorted(math.radians(a%360) for a in p.a);hw=math.radians(22)
    for i,a in enumerate(aa):
        lo,hi=a+hw,(aa[i+1] if i<2 else aa[0]+TAU)-hw
        for start,end in ([(lo,hi)] if not p.cut else [(max(lo,k*TAU),min(hi,k*TAU+math.pi)) for k in range(-1,3)]):add(ring(30,38,-10,10,'graphite',start=start,end=end))
    for i,a in enumerate(p.a):
        if not p.cut or math.sin(math.radians(a))>=-1e-8:m.extend(assets.get('cassette'+str(i),a))
    for r,R,lo,hi,k in [(30,39,9,12,'graphite'),(30,38,12,25,'white'),(.7,39,25,29,'silver'),(.7,36,29,32,'white')]:add(ring(r,R,lo,hi,k,end=math.pi if p.cut else TAU))
    add(ring(.7,6,30,38,'graphite'));add(ring(.7,4,37,42,'silver'))
    for a in [45,135,225,315]:
        if not p.cut or math.sin(math.radians(a))>=0:add(disk(2.4,32,33,'silver',origin=(30,0,0),angle=a))
    aa=sorted([a%360 for a in p.a]+[(p.a[2]+180)%360]);start,delta=max(((a,(aa[i+1] if i<3 else aa[0]+360)-a) for i,a in enumerate(aa)),key=lambda x:x[1])
    for i,a in enumerate([start+delta*.4,start+delta*.6]):
        h=z if i==0 else -z;key='red' if i==0 else 'terminalBlue'
        add(disk(2.6,-36,-30,'gasket',origin=(27.6,0,0),angle=a));add(disk(1.3,-34,-28,'silver',origin=(27.6,0,0),angle=a));add(disk(1.35,24.6,26,'silver',axis='x',origin=(0,0,h),angle=a))
        if not p.cut or math.sin(math.radians(a))>=0:add(cable([[25.9,0,h],[27.6,0,h],[27.6,0,h-2],[27.6,0,-27],[27.6,0,-31]],.86,key,angle=a))
    a=(p.a[2]+180)%360
    if not p.cut or math.sin(math.radians(a))>=0:add(ring(28.9,30,-4,4,'black',start=-math.radians(9),end=math.radians(9),angle=a))
    for i,(name,a,r,h) in enumerate(zip(['microscope','ionizer','led_on' if p.lamp else 'led'],p.a,[103,79,84],[22,24,22])):
        m.extend(assets.get(name,a));labels.append((f'0{i+2} · {NAMES[i]}',world(a,r,h)))
    a,b=p.aux;o=world(a,157);q=world(b,151)
    m.extend(assets.get('sprayer',a,o));m.extend(o for o in assets.get('voltage',b+90,q) if not live_instruments or o.asset!='voltage_3');
    if live_instruments:m.extend(display_segments(b+90,q))
    labels.extend([('05 · Pulverizador',o+[0,0,16]),('06 · Alto voltaje',q+[0,0,-18])])
    e=world(a,141,5);x,y,_=e
    add(cable([e,[x,y,24],[x*.96,y*.96,45],[x*.72,y*.72,56],[x*.35,y*.35,59],[x*.06,y*.06,54],[0,0,48],[0,0,42]],2.1,'aerosol',.9))
    R=rot(b+90)
    def tr(x,y,z):return q+R@np.array([x,y,z])
    for i in [-1,1]:
        k='red' if i<0 else 'terminalBlue';a=b-i*10.5
        add(disk(3,111,114,'gasket',axis='x',origin=(0,0,-46),angle=a));add(disk(2.1,114,115,k,axis='x',origin=(0,0,-46),angle=a))
        add(cable([tr(i*24,32,-37),tr(i*24,35,-38.5),tr(i*24,36,-45),world(a,118,-48),world(a,115,-46)],1.25,k))
    if p.axes:
        for a,k in zip(p.a,['cyan','violet','amber']):add(cable([[43,0,0],[0,0,0]],.32,k,angle=a))
        for h in [-1.25,1.25]:add(Mesh(quads([30,-5,h],[-29,-5,h],[-29,5,h],[30,5,h],[[0,0,1]]),'amber',.16,1,p.a[2]))
    return m,labels
