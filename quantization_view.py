"""54G: display-only diagnostics for measured absolute charges (no reference e)."""
import math
from collections import Counter
from statistics import median


def charge_pool(results):
    return tuple(abs(r['q_C'])*1e19 for r in results
                 if r['q_C'] is not None and math.isfinite(r['q_C']))


def resolved_charges(observed):
    return tuple((abs(r['q_C'])*1e19,s*1e19) for r,s in observed
                 if math.isfinite(r['q_C']) and math.isfinite(s) and s>0 and abs(r['q_C'])>2*s)


def histogram(charges,bins=None):
    if not charges:return (),0.
    top=max(max(charges)*1.05,1e-12)
    bins=max(8,min(40,math.ceil(math.sqrt(len(charges))*2))) if bins is None else max(1,min(100,int(bins)))
    counts=[0]*bins
    for q in charges:counts[min(bins-1,int(q/top*bins))]+=1
    return tuple(counts),top


def diagnostics(resolved, candidate):
    """Candidate diagnostics, not a fresh fit or a confidence interval."""
    floor=4*median(s for _,s in resolved) if resolved else None
    if not candidate or not math.isfinite(candidate) or candidate<=0 or not resolved:
        return dict(floor=floor,points=(),levels=(),gcd=None,chi2=None,half=None)
    delta=candidate*1e19
    if not delta or max(q for q,_ in resolved)/delta>1e12:
        return dict(floor=floor,points=(),levels=(),gcd=None,chi2=None,half=None)
    ns=[max(1,math.floor(q/delta+.5)) for q,s in resolved]
    points=tuple((q,q/delta-n) for (q,s),n in zip(resolved,ns))
    chi2=sum(((q-n*delta)/s)**2 for (q,s),n in zip(resolved,ns))
    return dict(floor=floor,points=points,levels=tuple(sorted(Counter(ns).items())),gcd=math.gcd(*ns),chi2=chi2,half=delta/2>=floor)


def grid_levels(top, candidate, limit=40):
    """Never silently draw a sparse set of lines as though it were all levels."""
    if not candidate or not math.isfinite(candidate) or candidate<=0:return (),False
    delta=candidate*1e19
    if not delta or top/delta>limit:return (),True
    return tuple((n,n*delta) for n in range(1,int(top/delta)+1)),False
