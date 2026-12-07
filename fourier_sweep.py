"""60Y: view-only frequency sweep and synchronized partial-sum comparison.
No estimator changes. Sweep always increases f, independent of displayed axis.
"""
import math
from bisect import bisect_right
from fourier_construction import Construction
from fourier_explorer import complex_at

class Playback:
    def __init__(self):
        self.progress=0.; self.playing=False; self.speed=1.
    def seek(self,t):
        self.progress=max(0.,min(1.,float(t)));self.playing=False
    def action(self,key):
        if key=='play':
            if self.playing:self.playing=False
            else:
                if self.progress>=1:self.seek(0)
                self.playing=True
        elif key=='reset':self.seek(0)
        elif key=='end':self.seek(1)
        elif key=='speed':self.speed={.25:1.,1.:4.,4.:.25}[self.speed]
    def advance(self,elapsed):
        if not self.playing:return
        self.progress=min(1.,self.progress+max(0.,min(.25,elapsed))*self.speed/12.)
        if self.progress>=1.-1e-12:self.progress=1.;self.playing=False

class Sweep(Playback):
    def __init__(self,rows,data,mode,include_all=False,labels=None):
        super().__init__();self.labels=labels;self._geometry=None;self.rows=tuple(rows);self.bounds=data['bounds'];self.mode=mode;self.include_all=include_all
        self.series=tuple((r[0],r[2 if mode=='differences' else 1]) for r in data['rows']);self.frequencies=tuple(f for f,_ in self.series)
    @property
    def frequency(self):
        lo,hi=self.bounds
        return lo+(hi-lo)*self.progress
    def seek_frequency(self,f):
        lo,hi=self.bounds;self.seek((f-lo)/(hi-lo))
    def revealed(self):
        return self.series[:bisect_right(self.frequencies,self.frequency)]
    def _at_cursor(self):
        f=self.frequency
        if self._geometry is None or self._geometry[0]!=f:
            self._geometry=(f,complex_at(self.rows,f,self.mode,self.include_all),Construction(self.rows,f,self.mode,self.include_all,self.labels))
        return self._geometry
    def vector(self):return self._at_cursor()[1]
    def construction(self):return self._at_cursor()[2]

class PeakPair(Playback):
    def __init__(self,rows,data,mode,include_all=False,labels=None):
        super().__init__();self.labels=labels;self.rows=tuple(rows);self.data=data;self.mode=mode;self.include_all=include_all;self.target=0
        peaks=data['peaks'];lo,hi=data['bounds']
        self.frequencies=[peaks[0]['f'] if peaks else lo,peaks[1]['f'] if len(peaks)>1 else hi]
        self.states=[self.build(f) for f in self.frequencies]
    def build(self,f):return Construction(self.rows,f,self.mode,self.include_all,self.labels)
    def select(self,target,f):
        if target not in (0,1) or not math.isfinite(f) or not self.data['bounds'][0]<=f<=self.data['bounds'][1]:return
        self.frequencies[target]=f;self.states[target]=self.build(f);self.seek(0)
    def index(self):return min(self.states[0].total,round(self.progress*self.states[0].total))
    def traces(self,max_segments=100):return tuple(a.trace(self.index(),max_segments) for a in self.states)
    def vectors(self):return tuple(a.partial(self.index()) for a in self.states)
    def action(self,key):
        if key=='prev':self.seek((self.index()-1)/self.states[0].total)
        elif key=='next':self.seek((self.index()+1)/self.states[0].total)
        elif key=='target':self.target=1-self.target
        else:super().action(key)

def visible(app):
    return (getattr(app,'page',None)=='book' and getattr(app,'book_tab',None)=='quantization'
            and not getattr(app,'modal',None) and not getattr(getattr(app,'live',None),'active',False)
            and getattr(app,'guided_demo',None) is None and getattr(app,'action_clock',None) is None
            and getattr(app,'fourier_view',None) in ('sweep','pair') and getattr(app,'quant_mode',None) in ('fourier','differences','absolute'))

def current(app):
    if not visible(app):return None
    owner=getattr(app,'fourier_anim_owner',None);state=getattr(app,'fourier_anim',None)
    if owner is None or state is None:return None
    lab,data,mode,include,view=owner
    cache=getattr(app,'fourier_cache',None)
    if (lab is not app.lab or mode!=app.quant_mode or include!=getattr(app,'fourier_all',False) or view!=app.fourier_view or (cache is not None and cache[1] is not data)):return None
    return state

def tick(app,elapsed):
    state=getattr(app,'fourier_anim',None)
    if state is None:return
    if current(app) is not state:state.playing=False;return
    state.advance(elapsed)
    if isinstance(state,Sweep):app.fourier_cursor=state.frequency
