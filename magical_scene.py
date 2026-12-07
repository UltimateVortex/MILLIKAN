"""Deterministic procedural Magical scene, in units of the ocular radius.
No SDL, image assets, or laboratory random state. Commands are evaluated at t.
"""
import math
import random
from physics import PULSE_TIMING

BANG, WAVE, DURATION = PULSE_TIMING['magical']
TAU = math.tau


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3.-2.*x)


def ramp(t, a, b):
    return ease((t-a)/(b-a))


def envelope(t, a, b, c, d):
    return ramp(t,a,b)*(1-ramp(t,c,d))


def _seeds():
    rng = random.Random(40932)
    clouds = tuple((rng.uniform(0,TAU),rng.uniform(.08,1),rng.uniform(.65,1.3),rng.random(),rng.randrange(6)) for _ in range(34))
    sparks = tuple((rng.uniform(0,TAU),rng.random(),rng.uniform(.6,1.4),rng.random()) for _ in range(125))
    return clouds,sparks

CLOUDS, SPARKS = _seeds()


def col(rgb, intensity):
    return tuple(max(0,min(255,round(v*intensity))) for v in rgb)


def scene(t):
    """Commands: ('sprite', type,x,y,radius,opacity), ('line',points,color,width),
    ('spark',x,y,radius,color). The origin is always the exact optical centre.
    """
    if not 0 < t < DURATION:
        return []
    out=[]
    def sprite(name,x,y,r,a):
        if a>.005 and r>.005:out.append(('sprite',name,x,y,r,max(0.,min(1.,a))))
    def line(points,rgb,width):
        if max(rgb)>0:out.append(('line',tuple(points),rgb,width))
    def spark(x,y,r,rgb):
        if max(rgb)>0:out.append(('spark',x,y,r,rgb))
    charge=ramp(t,0,4.54)
    alive=envelope(t,0,.32,6.65,DURATION)
    pre=1-ramp(t,BANG,BANG+.18)
    age=max(0.,t-BANG)
    burst=ramp(t,BANG,BANG+.20)
    after=envelope(t,BANG-.36,BANG+.20,6.0,DURATION)
    # A subtle, irregular nebula during buildup. After the bang, packets of
    # plasma travel radially with continuous drift; no frame-index changes.
    haze=ramp(t,1.4,4.35)*pre
    for j,(a,r,s,p,typ) in enumerate(CLOUDS):
        if j<16 and haze>.005:
            theta=a+.22*t*(1 if j%2 else -1)
            distance=(.12+.68*r)*(.54+.46*charge)
            sprite('cloud'+str(typ),distance*math.cos(theta),distance*math.sin(theta),
                   (.20+.22*s)*(.7+.3*charge),haze*alive*(.22+.23*p))
        if after>.005:
            theta=a+.16*age*math.sin(a*3+p*TAU)
            distance=(.08+.78*r)*(.48+1.10*ramp(t,BANG-.12,BANG+1.16))
            extent=(.22+.24*s)*(.55+.85*ramp(t,BANG-.15,BANG+1.3))
            sprite('cloud'+str(typ),distance*math.cos(theta),distance*math.sin(theta),extent,
                   after*alive*(.50+.40*p))
    # Smooth concentric elliptical rings, ordered back-to-front. Every ring
    # grows, wavers slightly and supports a circulating specular highlight.
    ring_specs=((0,.96,.68),(-.35,.80,.93),(.35,.80,1.12),(-.62,.59,1.42),(.62,.59,1.62),(-.80,.36,1.90),(.80,.36,2.10))
    for j,(height,rmax,start) in enumerate(ring_specs):
        appear=ramp(t,start,start+1.25)
        power=appear*pre*alive*(.66+.34*charge)
        if power<.008:continue
        rad=rmax*(.16+.84*ramp(t,start,3.9))
        cy=height*(.43+.57*charge)
        ry=rad*(.18+.032*math.sin(t*1.4+j*.8))
        tilt=.023*math.sin(t*.72+j*1.9)
        def point(a):
            ripple=1+.008*math.sin(7*a+t*3+j)+.005*math.sin(13*a-t*4+j)
            x=rad*math.cos(a)*ripple
            y=cy+ry*math.sin(a)*ripple+tilt*x
            return x,y
        points=[point(TAU*i/120) for i in range(121)]
        # Thin high-contrast filament and broader violet optical bloom.
        for width,rgb in ((.055,(60,3,100)),(.028,(115,13,180)),(.013,(157,25,213)),(.0045,(246,181,255))):
            line(points,col(rgb,power),width)
        for phase in (0.,math.pi):
            a=phase+t*(1.9+j*.11)+j*.71
            arc=[point(a-.32+.64*i/16) for i in range(17)]
            line(arc,col((255,225,255),power),.006)
            x,y=point(a);sprite('glow',x,y,.055,power*.58)
    # Orbital particles converge during charging, then fragments escape.
    for j,(a,r,s,p) in enumerate(SPARKS):
        appear=ramp(t,.28+2.6*p,.65+2.6*p)
        if t<BANG:
            theta=a+(1.1+.7*r)*t
            distance=(.20+.75*r)*(.65+.35*charge)
            energy=appear*alive*pre*(.48+.52*math.sin(t*2.1+p*TAU)**2)
            x,y=distance*math.cos(theta),distance*math.sin(theta)*(.78+.22*r)
        else:
            theta=a+(1.1+.7*r)*BANG+.13*age
            distance=(.20+.75*r)*(1+(.19 if j%4==0 else .92)*age*s)
            x,y=distance*math.cos(theta),distance*math.sin(theta)*(.78+.22*r)
            energy=appear*alive*(1-ramp(t,6.45+p*.30,DURATION))
        if x*x+y*y>.986:continue
        size=(.003+.005*p)*s
        if j%7==0:sprite('glow',x,y,.035+size,energy*.48)
        spark(x,y,size,col((236,105+round(90*r),255),energy))
    # La explosión y su disipación conservan plasma difuso y partículas,
    # sin descargas eléctricas radiales ni ramas tipo bobina de Tesla.
    # Axial beam and central lens flare remain centred even as the plasma expands.
    core=alive*pre*(.38+.62*charge)
    if core>.003:
        for width,rgb in ((.13,(38,1,72)),(.069,(72,3,121)),(.035,(137,12,205)),(.015,(181,44,223)),(.005,(255,210,255))):
            line(((0,-.98),(0,.98)),col(rgb,core),width)
        sprite('glow',0,0,.19+.25*charge,core)
        sprite('core',0,0,.048+.10*charge,core)
        line(((-.17-.10*charge,0),(.17+.10*charge,0)),col((255,120,255),core),.004)
    # Additive hot core before overexposure; afterwards only drifting plasma.
    hot=envelope(t,BANG-.12,BANG+.18,5.65,6.5)*alive
    if hot>.005:
        sprite('glow',0,0,.28+.83*burst,hot)
        sprite('core',0,0,.10+.52*burst,hot)
    return out


def sprite_pixels(kind, size):
    """Procedural RGBA source. Soft optical sprites, not animation frames.
    Each texel is generated analytically. No dependency beyond stdlib.
    """
    cloud=kind.startswith('cloud')
    rng=random.Random(986+int(kind[-1]) if cloud else 886)
    grids=[]
    if cloud:
        for n in (4,8,16,32,64):
            grids.append((n,[rng.random() for _ in range((n+1)**2)]))
    def noise(x,y,n,g):
        x=x*n;y=y*n;i=min(n-1,int(x));j=min(n-1,int(y));u=x-i;v=y-j
        u=u*u*(3-2*u);v=v*v*(3-2*v);a=j*(n+1)+i
        return (g[a]*(1-u)+g[a+1]*u)*(1-v)+(g[a+n+1]*(1-u)+g[a+n+2]*u)*v
    data=bytearray(size*size*4);mid=(size-1)/2
    for iy in range(size):
        y=(iy-mid)/mid
        for ix in range(size):
            x=(ix-mid)/mid;r=math.hypot(x,y)
            if r>=1:continue
            if cloud:
                n=sum(w*noise(ix/(size-1),iy/(size-1),g,z) for w,(g,z) in zip((.33,.28,.20,.12,.07),grids))
                density=ease((n-.27)/.53)*ease((1-r)/.48)
                light=ease((n-.34)/.44)
                rgb=(round(95+160*light),round(8+135*light**2),round(155+100*light))
                alpha=density*.91
            elif kind=='whiteout':
                a=math.atan2(y,x)
                edge=.81+.066*math.sin(7*a)+.039*math.sin(13*a+1.1)+.027*math.sin(23*a+2.3)
                alpha=ease((edge-r)/.19);rgb=(255,255,255)
            elif kind=='core':
                alpha=math.exp(-5.4*r*r)*ease((1-r)/.29)
                rgb=(255,round(110+145*math.exp(-5*r*r)),255)
            else:
                alpha=math.exp(-5.0*r*r)*ease((1-r)/.28)
                rgb=(255,round(18+125*math.exp(-6*r*r)),255)
            i=4*(iy*size+ix);data[i:i+4]=bytes((*rgb,round(255*alpha)))
    return bytes(data)
