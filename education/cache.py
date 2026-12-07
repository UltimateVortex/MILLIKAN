"""Byte-budgeted LRU for educational raster resources."""
from collections import OrderedDict

class SurfaceCache:
    def __init__(self, budget):
        self.budget=budget
        self.bytes=0
        self.items=OrderedDict()
    def get(self,key,default=None):
        if key not in self.items: return default
        self.items.move_to_end(key)
        return self.items[key][0]
    def __len__(self): return len(self.items)
    def __setitem__(self,key,value):
        self.put(key,value)
    def put(self,key,value,extra=0):
        if key in self.items:
            self.bytes-=self.items.pop(key)[1]
        cost=value.get_pitch()*value.get_height()+extra
        if cost>self.budget: return
        while self.items and self.bytes+cost>self.budget:
            _,(_,n)=self.items.popitem(last=False); self.bytes-=n
        self.items[key]=(value,cost); self.bytes+=cost
    def __getitem__(self,key):
        value=self.get(key)
        if value is None: raise KeyError(key)
        return value
    def __contains__(self,key): return key in self.items
    def clear(self): self.items.clear(); self.bytes=0
