"""Read-only geometry for 60W. Frequencies and |q| use the 60VC display unit.
No charge reference, no changed estimator. Positive exponent for H, negative for F.
"""
import math
from fourier_spacing import spectrum

MODES=('fourier','differences','absolute')

def accepted(rows,include_all=False):
    return tuple(q for q,u in sorted((abs(q),u) for q,u in rows if math.isfinite(q) and math.isfinite(u) and u>0 and (abs(q)>0 if include_all else abs(q)>2*u)))

def complex_at(rows,f,mode='fourier',include_all=False):
    """Exact cursor evaluation with same filters and scaling as spectrum()."""
    q=accepted(rows,include_all);n=len(q)
    if n<3 or not math.isfinite(f) or f<=0:return None
    unit=q[-1];t=f*unit;qs=tuple(x/unit for x in q)
    if not math.isfinite(t) or t>1e12:return None
    if mode=='absolute':
        cr=ci=0.;rs=[];ss=[]
        for x in qs:
            angle=math.tau*t*(x-qs[0]);a=math.cos(angle);b=math.sin(angle)
            rs.append(a*cr+b*ci);ss.append(b*cr-a*ci);cr+=a;ci+=b
        m=n*(n-1)/2
        return complex(math.fsum(rs)/m,math.fsum(ss)/m)
    angles=[math.tau*t*x for x in qs]
    a=math.fsum(math.cos(x) for x in angles)/n;b=-math.fsum(math.sin(x) for x in angles)/n
    if mode=='differences':return complex((n*min(1.,max(0.,a*a+b*b))-1)/(n-1),0.)
    return complex(a,b)

def axis_interval(bounds,delta_axis=False):
    lo,hi=bounds
    return (1/hi,1/lo) if delta_axis else (lo,hi)

def axis_value(f,delta_axis=False):return 1/f if delta_axis else f

def cursor_frequency(bounds,fraction,delta_axis=False):
    lo,hi=axis_interval(bounds,delta_axis);v=lo+(hi-lo)*max(0.,min(1.,fraction))
    return 1/v if delta_axis else v

def selected_frequency(data,frequency=None):
    bounds=data.get('bounds');peaks=data.get('peaks',())
    if not bounds or not data.get('rows'):return None
    lo,hi=bounds
    if frequency is not None and math.isfinite(frequency) and lo<=frequency<=hi:return frequency
    return peaks[0]['f'] if peaks else (lo+hi)/2

def comparison(data,rows,mode,include_all=False):
    """Use exactly the same search band and rows for both variants, never fit e."""
    if not data.get('bounds') or not data.get('rows'):return ()
    alt=spectrum(rows,fixed_bounds=data['bounds'],variant='direct' if mode=='absolute' else 'absolute',include_all=include_all)
    direct,absolute=(alt,data) if mode=='absolute' else (data,alt)
    return (('Directo |F|',tuple((r[0],r[1]) for r in direct['rows'])),('Simétrico D',tuple((r[0],r[2]) for r in direct['rows'])),('Absoluto |H|',tuple((r[0],r[1]) for r in absolute['rows'])))

def pixel_buckets(points):
    """Envelope at each screen x, preserving sharp maxima and minima."""
    buckets={}
    for x,y in points:
        a,b,_=buckets.get(x,(y,y,y));buckets[x]=(min(a,y),max(b,y),y)
    return tuple((x,*v) for x,v in sorted(buckets.items()))
