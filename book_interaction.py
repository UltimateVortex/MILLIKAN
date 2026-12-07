"""54J: display-only filter and plot viewport, no scientific data mutation."""
import math
from bisect import bisect_left, bisect_right

def matches(row, filters):
    return all(row.get(k)==v for k,v in filters.items())

def toggle_filter(filters, key, value):
    if key in filters:filters.pop(key)
    elif value is not None:filters[key]=value

def ticks(lo,hi,count=5):
    raw=(hi-lo)/count
    if not math.isfinite(raw) or raw<=0:return ()
    mag=10**math.floor(math.log10(raw))
    step=next(v*mag for v in (1,2,2.5,5,10) if v*mag>=raw)
    return tuple(i*step for i in range(math.ceil(lo/step-1e-10),math.floor(hi/step+1e-10)+1))

def inside(rect,p):
    x,y,w,h=rect;return x<=p[0]<=x+w and y<=p[1]<=y+h

class Viewport:
    def __init__(self):self.key=None;self.full=None;self.limits=None;self.rect=None
    def prepare(self,key,full,rect):
        if key!=self.key or full!=self.full:self.key=key;self.full=full;self.limits=full
        self.rect=rect;return self.limits
    def reset(self):self.limits=self.full
    def wheel(self,p,delta,pan=False):
        if not self.rect or not inside(self.rect,p) or not delta:return False
        a,b=self.full;lo,hi=self.limits;span=hi-lo
        if pan:newspan=span;left=lo-delta*.15*span
        else:
            f=(p[0]-self.rect[0])/self.rect[2]
            newspan=max((b-a)/100,min(b-a,span*1.25**(-max(-20,min(20,delta)))))
            left=lo+f*(span-newspan)
        left=max(a,min(b-newspan,left));self.limits=(left,left+newspan);return True

def visible_points(points,limits):
    a,b=limits
    return points[bisect_left(points,a,key=lambda p:p[0]):bisect_right(points,b,key=lambda p:p[0])]

def clip_line(points,limits):
    if len(points)<2:return []
    x,y=points[0];u,v=points[-1];a=max(x,limits[0]);b=min(u,limits[1])
    if u<=x or b<a:return []
    return [(t,y+(v-y)*(t-x)/(u-x)) for t in (a,b)]

def nearest(points,mouse,xy,limit=12):
    best=None;dist=limit**2
    for p in points:
        x,y=xy(*p);d=(x-mouse[0])**2+(y-mouse[1])**2
        if d<=dist:best=p;dist=d
    return best
