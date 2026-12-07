"""Fourier of observed absolute charges; no reference elementary charge.

Inputs in a single caller unit (UI: 10^-19 C). Direct amplitude and symmetric
pair differences are linked exactly. No binning, no FFT, no independent pairs.
"""
import math
from statistics import median


def spectrum(resolved, window=(0,10), *, fixed_bounds=None, variant="direct", include_all=False, cancelled=lambda:False):
    """window: tenths of admissible frequency interval. fixed_bounds specifies an explicit positive frequency interval, including for
    resampling/control experiments. include_all retains finite nonzero charges
    with positive finite uncertainties; it does not alter compatible spacing."""
    if variant not in ('direct','absolute'):raise ValueError('Variante espectral inválida.')
    data=tuple(sorted((abs(q),u) for q,u in resolved if math.isfinite(q) and math.isfinite(u) and u>0 and (abs(q)>0 if include_all else abs(q)>2*u)))
    absolute=variant=='absolute' 
    n=len(data)
    out=dict(count=n,pairs=n*(n-1)//2,rows=(),peaks=(),floor=None,bounds=None,status='')
    if absolute or include_all:out.update(variant=variant,include_all=include_all)
    if absolute:out['imaginary_rows']=()
    def fail(message):
        out['status']=message
        return out
    if n<3:return fail('Se necesitan al menos tres cargas aptas.')
    unit=max(q for q,_ in data)
    qs=tuple(q/unit for q,_ in data)
    span=qs[-1]-qs[0]
    floor=4*median(u for _,u in data)
    out['floor']=floor
    if not math.isfinite(floor) or floor<=0:return fail('Resolución no representable.')
    # Require at least a full observed spacing across the charge range, allowing
    # the search window to extend by the median 2u band at each endpoint.
    max_delta=min(unit,unit*span+floor)
    if span<=0:return fail('Rango de cargas insuficiente para resolver periodicidad.')
    if fixed_bounds is None:
        if max_delta<=floor:return fail('Rango de cargas insuficiente para resolver periodicidad.')
        lo=unit/max_delta;hi=unit/floor
        if not math.isfinite(hi) or not lo<hi or not all(math.isfinite(t/unit) and t/unit>0 for t in (lo,hi)) or lo/unit>=hi/unit:
            return fail('Intervalo espectral no representable.')
        out['auto_bounds']=(lo/unit,hi/unit)
        a,b=window
        if not (0<=a<b<=10):return fail('Intervalo de frecuencias inválido.')
        if (a,b)!=(0,10):lo,hi=lo+(hi-lo)*a/10,lo+(hi-lo)*b/10
    else:
        lo,hi=(v*unit for v in fixed_bounds)
        out['auto_bounds']=tuple(fixed_bounds)
    if not math.isfinite(hi) or not lo<hi or not all(math.isfinite(t/unit) and t/unit>0 for t in (lo,hi)) or lo/unit>=hi/unit:
        return fail('Intervalo espectral no representable.')
    # Uniform frequency grid: at least 32 samples per narrowest coherence lobe.
    # Do not silently coarsen the grid or discard observations.
    demand=(hi-lo)*span*32
    if hi>1e12 or not math.isfinite(demand) or demand>8192:return fail('Intervalo demasiado amplio para el límite de cálculo.')
    steps=max(256,math.ceil(demand))
    if (steps+1)*n>2_000_000:return fail('Demasiadas cargas para este intervalo espectral.')
    out['bounds']=(lo/unit,hi/unit)
    def evaluate(t):
        if absolute:
            # q sorted. z_j * conjugate(sum_{i<j} z_i) gives all positive
            # pair differences; no quadratic array, including equal charges.
            cr=ci=0.;re=[];im=[]
            for q in qs:
                angle=math.tau*t*(q-qs[0]);a=math.cos(angle);b=math.sin(angle)
                re.append(a*cr+b*ci);im.append(b*cr-a*ci);cr+=a;ci+=b
            count=n*(n-1)/2
            c=math.fsum(re)/count;s=math.fsum(im)/count
            return (min(1.,math.hypot(c,s)),c,math.atan2(s,c)/math.tau,s)
        phase=[math.tau*t*q for q in qs]
        c=math.fsum(math.cos(a) for a in phase)/n
        s=-math.fsum(math.sin(a) for a in phase)/n
        power=min(1.,max(0.,c*c+s*s))
        return (math.sqrt(power),(n*power-1)/(n-1),math.atan2(s,c)/math.tau)
    ts=[lo+(hi-lo)*i/steps for i in range(steps+1)]
    values=[]
    for i,t in enumerate(ts):
        if i%64==0 and cancelled():raise InterruptedError("Análisis cancelado")
        values.append(evaluate(t))
    out['rows']=tuple((t/unit,v[0],v[1]) for t,v in zip(ts,values))
    if absolute:out['imaginary_rows']=tuple((t/unit,v[3]) for t,v in zip(ts,values))
    # Retain local maxima, refine each in its bracket without using the known e.
    local=[i for i in range(1,steps) if values[i][0]>=values[i-1][0] and values[i][0]>values[i+1][0]]
    # A boundary maximum is not an identified interior peak.
    if not local:return fail('No hay un pico interior en el intervalo.')
    if len(local)*54*n>2_000_000:return fail('Demasiados picos para refinar en este intervalo.')
    candidates=[]
    for i in local:
        if cancelled():raise InterruptedError("Análisis cancelado")
        a,b=ts[i-1],ts[i+1]
        for _ in range(26):
            l=a+(b-a)/3;r=b-(b-a)/3
            if evaluate(l)[0]<evaluate(r)[0]:a=l
            else:b=r
        t=(a+b)/2
        value=evaluate(t);amp,diff,phase=value[:3]
        delta=unit/t
        levels=len({math.floor(q*t+.5) for q in qs})
        candidate=dict(f=t/unit,delta=delta,amplitude=amp,difference=diff,phase=phase,levels=levels)
        if absolute:candidate['imaginary']=value[3]
        candidates.append(candidate)
    # Exact aliases: prefer lowest frequency ONLY within numerical tie tolerance.
    ordered=sorted(candidates,key=lambda p:(-p['amplitude'],p['f']))
    best=ordered[0]['amplitude']
    ties=[p for p in ordered if best-p['amplitude']<=1e-10]
    selected=min(ties,key=lambda p:p['f'])
    rest=[p for p in ordered if p is not selected]
    out['peaks']=tuple([selected]+rest[:9])
    if max(values[0][0],values[-1][0])>best+1e-8:
        return fail('Máximo en el borde; amplía el rango útil con mejores datos.')
    if selected['levels']<2:return fail('El pico no distingue dos niveles de carga.')
    out['status']='Pico descriptivo; no prueba una unidad fundamental.'
    if selected['delta']<floor:out['status']='Pico bajo el piso de resolución; exploratorio, no prueba cuantización.'
    out['estimate']=selected['delta']
    return out


def view_options(mode='fourier',window=(0,10),free_bounds=None,include_all=False):
    """Common UI policy; fixed_bounds passed to workers is the cropped band."""
    opts={}
    if mode=='absolute':opts['variant']='absolute'
    if include_all:opts['include_all']=True
    if free_bounds is not None:
        lo,hi=free_bounds;a,b=window
        opts['fixed_bounds']=(lo+(hi-lo)*a/10,lo+(hi-lo)*b/10)
    return opts


def parse_bounds(text):
    """Frequencies in the displayed unit, separated by a space."""
    try:lo,hi=map(float,text.replace(',','.').split())
    except (ValueError,OverflowError):raise ValueError('Escribe dos frecuencias positivas separadas por un espacio.') from None
    if not (math.isfinite(lo) and math.isfinite(hi) and 0<lo<hi):raise ValueError('Se requiere 0 < f mín < f máx.')
    return lo,hi
