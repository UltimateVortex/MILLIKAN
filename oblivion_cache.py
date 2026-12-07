"""Bounded raster resources for Oblivion; no dependency on SDL."""
from collections import OrderedDict
from oblivion_scene import poses, FEATHERS, FADE_END

MIB = 1024**2
ROTATION_BUDGET = 48*MIB
OPTICAL_BUDGET = 16*MIB
SCALE_BUDGET = 8*MIB


class RasterCache:
    """LRU by actual pixel storage, rather than number of surfaces."""
    def __init__(self, budget):
        self.budget=budget
        self.items=OrderedDict()
        self.bytes=0
        self.hits=self.misses=0

    def get(self, key, factory):
        if key in self.items:
            self.hits+=1
            self.items.move_to_end(key)
            return self.items[key][0]
        self.misses+=1
        value=factory(*key)
        size=value.get_pitch()*value.get_height()
        if size<=self.budget:
            while self.bytes+size>self.budget:
                _,(_,old)=self.items.popitem(last=False)
                self.bytes-=old
            self.items[key]=(value,size)
            self.bytes+=size
        return value


def rotation_key(p, radius):
    return p.sprite,p.violet,max(1,round(p.size*radius)),round(p.angle/2)*2


def rotation_plan(radius, hz=120):
    """Unique keys in chronological order on the physical pulse tick grid."""
    return tuple(dict.fromkeys(rotation_key(p,radius)
                               for i in range(round(FADE_END*hz)) for p in poses(i/hz)))


def warm_rotation_plan(radius):
    keys=rotation_plan(radius)
    # Conservative square bound for the rotated square (sqrt(2)*side + margin).
    cost=sum(4*(int(2**.5*k[2])+4)**2 for k in keys)
    if cost<=ROTATION_BUDGET:
        return keys
    # At high DPI, warm just the first second; the rest uses the bounded LRU.
    return tuple(dict.fromkeys(rotation_key(p,radius) for i in range(120) for p in poses(i/120)))
