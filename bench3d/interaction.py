"""Orthographic picking and angular manipulation in the bench's logical coordinates."""
import math

# Separate clickable parts of the atomizer, but move the entire module.
MODULE={'microscope':0,'ionizer':1,'led':2,'sprayer':3,'bulb':3,'oil':3,'voltage':4}
LABELS={'microscope':'Microscopio','ionizer':'Fuente ionizante','led':'Lámpara LED',
        'sprayer':'Pulverizador','bulb':'Bulbo','oil':'Recipiente de aceite','voltage':'Fuente de voltaje','camera':'Cámara'}

def target(mesh):
    import numpy as np
    from .geometry import rot
    a=mesh.asset or ''
    if a=='sprayer_8':return 'bulb'
    if a in ('sprayer_2','sprayer_3','sprayer_4'):return 'oil'
    for prefix in ('microscope','ionizer','led','sprayer','voltage'):
        if a.startswith(prefix+'_'):return prefix
    if a.startswith('live_digit_'):return 'voltage'
    if a.startswith('cassette'):return 'camera'
    if not a and mesh.key!='floor' and np.max(np.linalg.norm(mesh.data[:,:2]@rot(mesh.angle)[:2,:2].T+np.asarray(mesh.origin[:2]),axis=1))<=45:
        return 'camera'
    return None

def basis(az,el):
    import numpy as np
    a,e=map(math.radians,(az,el))
    return np.array([[-math.sin(a),math.cos(a),0],[-math.sin(e)*math.cos(a),-math.sin(e)*math.sin(a),math.cos(e)],[-math.cos(e)*math.cos(a),-math.cos(e)*math.sin(a),-math.sin(e)]])

class Picker:
    def __init__(self):self.key=None
    def prepare(self,meshes,animation,scene_key,az,el,zoom,center,area):
        import numpy as np
        from .geometry import rot
        from .animation import bulb_transform
        # Invalidate for geometry, camera or deforming rubber changes, not voltage or LEDs.
        key=(scene_key,az,el,zoom,center,area,animation.bulb)
        if key==self.key:return
        b=basis(az,el);x,y,w,h=area;s=zoom*min(w,h)/650
        triangles=[];groups=[]
        for m in meshes:
            # Rendered transparent instrument surfaces remain selectable; opaque non-instruments occlude.
            stretch,pivot=map(np.asarray,bulb_transform(animation,m.asset))
            v=((m.data[:,:3]-pivot)*stretch+pivot)@rot(m.angle).T+np.asarray(m.origin)-center
            p=v@b.T;p[:,0]=x+w/2+p[:,0]*s;p[:,1]=y+h/2-p[:,1]*s
            triangles.append(p.reshape(-1,3,3));groups.extend([target(m)]*(len(p)//3))
        self.tri=np.concatenate(triangles) if triangles else np.empty((0,3,3))
        self.groups=groups;self.lo=self.tri[:,:,:2].min(axis=1);self.hi=self.tri[:,:,:2].max(axis=1)
        self.key=key
    def hit(self,pos):
        import numpy as np
        if self.key is None:return None
        q=np.asarray(pos);idx=np.flatnonzero(np.all((self.lo<=q)&(q<=self.hi),axis=1))
        if not len(idx):return None
        t=self.tri[idx];a=t[:,0,:2];v=t[:,1,:2]-a;w=t[:,2,:2]-a;d=q-a
        det=v[:,0]*w[:,1]-v[:,1]*w[:,0];valid=np.abs(det)>1e-10
        safe=np.where(valid,det,1.);u=(d[:,0]*w[:,1]-d[:,1]*w[:,0])/safe;k=(v[:,0]*d[:,1]-v[:,1]*d[:,0])/safe
        valid&=(u>=-1e-7)&(k>=-1e-7)&(u+k<=1+1e-7)
        depth=t[:,0,2]+u*(t[:,1,2]-t[:,0,2])+k*(t[:,2,2]-t[:,0,2]);valid&=(abs(depth)<=800)
        if not valid.any():return None
        i=int(np.argmin(np.where(valid,depth,np.inf)))
        return self.groups[idx[i]]

def cursor_angle(pos,az,el,zoom,center,area,z):
    import numpy as np
    # Invert the orthographic camera on a horizontal plane. At grazing angles
    # use a stable incremental fallback rather than magnify vertical jitter.
    if el<12:return None
    b=basis(az,el);x,y,w,h=area;s=zoom*min(w,h)/650
    p=np.asarray(center)+b[0]*((pos[0]-x-w/2)/s)+b[1]*(-(pos[1]-y-h/2)/s)
    p=p+b[2]*((z-p[2])/b[2,2])
    if np.linalg.norm(p[:2])<20:return None
    return math.degrees(math.atan2(p[1],p[0]))
