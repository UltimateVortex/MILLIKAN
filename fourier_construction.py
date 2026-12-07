"""Read-only, exact partial sums for the spectral cursor. O(N) storage.
Sorted magnitudes match 60VC. Symmetric pairs are consecutive conjugates.
No pair array, no reference charge, no physical or estimator mutation.
"""
from bisect import bisect_right
import math

class Construction:
    def __init__(self, rows, frequency, mode, include_all=False, labels=None):
        if mode not in ('fourier','differences','absolute') or not math.isfinite(frequency) or frequency<=0:
            raise ValueError('Cursor inválido')
        self.items=tuple(sorted((abs(q),u,i,labels[i] if labels is not None else None)
                         for i,(q,u) in enumerate(rows) if math.isfinite(q) and math.isfinite(u) and u>0 and (abs(q)>0 if include_all else abs(q)>2*u)))
        n=len(self.items)
        if n<3:raise ValueError('Se necesitan tres cargas aptas')
        self.mode=mode;self.frequency=frequency
        unit=self.items[-1][0];t=frequency*unit
        if not math.isfinite(t) or t>1e12:raise ValueError('Frecuencia fuera del límite')
        xs=[q/unit for q,_,_,_ in self.items];offset=0. if mode=='fourier' else xs[0]
        sign=-1 if mode=='fourier' else 1
        self.z=tuple(complex(math.cos(math.tau*t*(q-offset)),sign*math.sin(math.tau*t*(q-offset))) for q in xs)
        self.prefix=[0j];self.blocks=[0j];self.ends=[0]
        for j,z in enumerate(self.z):
            if j:self.blocks.append(self.blocks[-1]+z*self.prefix[-1].conjugate());self.ends.append(j*(j+1)//2)
            self.prefix.append(self.prefix[-1]+z)
        self.total=n if mode=='fourier' else self.ends[-1]*(2 if mode=='differences' else 1)
        self.k=0;self.playing=False;self.speed=1.;self.carry=0.
        self._trace_cache={}

    def pair(self,p):
        j=bisect_right(self.ends,p);i=p-self.ends[j-1]
        return i,j

    def pair_prefix(self,p):
        if p==self.ends[-1]:return self.blocks[-1]
        i,j=self.pair(p)
        return self.blocks[j-1]+self.z[j]*self.prefix[i].conjugate()

    def partial(self,k):
        k=max(0,min(self.total,int(k)))
        if self.mode=='fourier':return self.prefix[k]/self.total
        if self.mode=='absolute':return self.pair_prefix(k)/self.total
        p,odd=divmod(k,2);z=complex(2*self.pair_prefix(p).real,0.)
        if odd:
            i,j=self.pair(p);z+=self.z[j]*self.z[i].conjugate()
        return z/self.total

    def term(self,k):
        """One-based active term. Source rows and exact signed argument."""
        if not 1<=k<=self.total:return None
        if self.mode=='fourier':
            q=self.items[k-1];return (q,),q[0],self.z[k-1]/self.total
        p,odd=divmod(k-1,2) if self.mode=='differences' else (k-1,0)
        i,j=self.pair(p);a,b=self.items[i],self.items[j];z=self.z[j]*self.z[i].conjugate();d=b[0]-a[0]
        return (a,b),-d if odd else d,(z.conjugate() if odd else z)/self.total

    def trace(self,k,max_segments=180):
        k=max(0,min(self.total,int(k)))
        if k==0:return ((0,0j),)
        # No omitted terms in the sum; long traces show block endpoints.
        count=min(k,max(1,int(max_segments)))
        key=(k==self.total,max_segments);cached=self._trace_cache.get(key)
        if cached is not None and cached[0]==k:return cached[1]
        result=tuple((i*k//count,self.partial(i*k//count)) for i in range(count+1))
        if len(self._trace_cache)>=8 and key not in self._trace_cache:self._trace_cache.clear()
        self._trace_cache[key]=(k,result)
        return result

    def seek(self,k):
        self.k=max(0,min(self.total,int(k)));self.playing=False;self.carry=0.

    def action(self,key):
        if key=='play':
            if self.playing:self.playing=False
            else:
                if self.k==self.total:self.seek(0)
                self.playing=True
        elif key=='reset':self.seek(0)
        elif key=='prev':self.seek(self.k-1)
        elif key=='next':self.seek(self.k+1)
        elif key=='end':self.seek(self.total)
        elif key=='speed':self.speed={.25:1.,1.:4.,4.:.25}[self.speed]

    def advance(self,elapsed):
        if not self.playing:return
        # Full sweep in 12 seconds at 1x, regardless of pair count.
        self.carry+=max(0.,min(.25,elapsed))*self.total*self.speed/12
        steps=int(self.carry);self.carry-=steps;self.k=min(self.total,self.k+steps)
        if self.k==self.total:self.playing=False;self.carry=0.


def visible(app):
    return (getattr(app,'page',None)=='book' and getattr(app,'book_tab',None)=='quantization'
            and not getattr(app,'modal',None) and not getattr(getattr(app,'live',None),'active',False)
            and getattr(app,'guided_demo',None) is None and getattr(app,'action_clock',None) is None
            and getattr(app,'fourier_view',None)=='construction' and getattr(app,'quant_mode',None) in ('fourier','differences','absolute'))


def tick(app,elapsed):
    state=getattr(app,'fourier_build',None)
    if state is not None:
        owner=getattr(app,'fourier_build_owner',None)
        if not visible(app) or owner is None or owner[0] is not app.lab or owner[2]!=app.quant_mode or owner[3]!=getattr(app,'fourier_cursor',None):state.playing=False
        else:state.advance(elapsed)
