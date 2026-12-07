"""53U: opt-in, conditional uncertainty analysis in SI, no true drop parameters.
No automatic uncertainty is assigned to historical or externally imported data.
"""
import math
from statistics import stdev, mean
from physics import KB, drag, charge_from_velocities
from errors import UserError


def velocity_budget(times, *, manual, diffusion, position_sigma=0., pixel=None):
    """Free Brownian drift plus independent localization errors, on exact times.

    diffusion (m²/s) must be specified (zero for a deterministic trajectory).
    position_sigma (m) is a separately justified iid standard uncertainty.
    pixel (m), if given, supplies a deterministic rounding bound only.
    """
    t=list(times)
    if len(t)<2 or not all(math.isfinite(x) for x in t) or any(b<=a for a,b in zip(t,t[1:])):
        raise UserError('Se requieren tiempos finitos estrictamente crecientes.')
    if not all(math.isfinite(x) and x>=0 for x in (diffusion,position_sigma)) or (pixel is not None and (not math.isfinite(pixel) or pixel<=0)):
        raise UserError('Parámetros de incertidumbre inválidos.')
    t=[x-t[0] for x in t]; T=t[-1]
    if manual:
        w=[-1/T]+[0.]*(len(t)-2)+[1/T]
    else:
        mt=math.fsum(t)/len(t); z=[x-mt for x in t]; s=math.fsum(x*x for x in z)
        w=[x/s for x in z]
    # Each independent Brownian increment contributes to all later positions.
    tail=0.; terms=[]
    for j in range(len(t)-1,0,-1):
        tail+=w[j];terms.append((t[j]-t[j-1])*tail*tail)
    vb=2*diffusion*math.fsum(terms)
    vo=position_sigma**2*math.fsum(x*x for x in w)
    return dict(brownian_u_m_s=math.sqrt(vb),position_u_m_s=math.sqrt(vo),
                u_v_m_s=math.sqrt(vb+vo),rounding_bound_m_s=None if pixel is None else pixel/2*math.fsum(abs(x) for x in w))


def inferred_diffusion(radius, air):
    """Use an experimentally inferred radius, never a hidden reference radius."""
    if not math.isfinite(radius) or radius<=0:raise UserError('Radio estimado inválido.')
    return KB*air.temperature_K/drag(radius,air)


def propagate_charge(oil, gap, readings, *, falls, fit, components):
    """Linear propagation through the existing estimator, conditional on fixed air/gap.

    readings: unique (voltage, Air, velocity) tuples, indexed by falls and fit.
    components: independent unit-variance sources, each represented by a vector
    of signed 1-sigma velocity perturbations (m/s). Shared errors are represented
    by a common vector, NOT by duplicating a reading. No independence is assumed
    between readings unless the caller supplies independent one-entry vectors.
    """
    rows=list(readings); n=len(rows); falls=list(falls);fit=list(fit)
    if not n or not math.isfinite(gap) or gap<=0 or not all(math.isfinite(v) and math.isfinite(u) for u,_,v in rows):
        raise UserError('Lecturas o separación inválidas.')
    if any(len(set(ix))!=len(ix) or any(type(i) is not int or not 0<=i<n for i in ix) for ix in (falls,fit)) or any(rows[i][0]!=0 for i in falls):
        raise UserError('Índices de lectura inválidos.')
    # Avoid differentiating across the estimator's branch that drops nonnegative
    # mean falls for a given atmosphere.
    groups={}
    for i in falls:groups.setdefault(rows[i][1],[]).append(i)
    def solve(v):
        if any(mean(v[i] for i in ix)>=0 for ix in groups.values()):
            raise UserError('Propagación no válida: caída media no descendente.')
        r,q=charge_from_velocities(oil,gap,[(rows[i][1],v[i]) for i in falls],[(rows[i][0],rows[i][1],v[i]) for i in fit])
        if r is None or q is None or not math.isfinite(r) or not math.isfinite(q):
            raise UserError('Se requiere una reconstrucción completa y finita.')
        return r,q
    v=[x[2] for x in rows];r,q=solve(v); dr=[];dq=[]
    for i in range(n):
        h=max(abs(v[i])*1e-5,1e-12); a=v.copy();b=v.copy();a[i]+=h;b[i]-=h
        rp,qp=solve(a);rm,qm=solve(b)
        dr.append((rp-rm)/(2*h));dq.append((qp-qm)/(2*h))
    rs=[];qs=[]
    for c in components:
        c=list(c)
        if len(c)!=n or not all(math.isfinite(x) for x in c):raise UserError('Componente de incertidumbre inválida.')
        rs.append(math.fsum(x*y for x,y in zip(dr,c)));qs.append(math.fsum(x*y for x,y in zip(dq,c)))
    if not rs:raise UserError('Especifica al menos una fuente de incertidumbre.')
    return dict(r_m=r,q_C=q,u_r_m=math.hypot(*rs),u_q_C=math.hypot(*qs),cov_r_q_m_C=math.fsum(a*b for a,b in zip(rs,qs)))


def repeatability(values, *, independent=False):
    """Sample scatter; SEM only when independence is explicitly justified."""
    x=list(values)
    if len(x)<2 or not all(math.isfinite(v) for v in x):raise UserError('Se requieren al menos dos valores finitos.')
    s=stdev(x)
    return dict(count=len(x),mean=mean(x),sample_sd=s,sem=s/math.sqrt(len(x)) if independent else None)
