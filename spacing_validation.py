"""53Z: opt-in sensitivity analysis of the measured charge spacing.

No reference charge is used. Resampling reruns the automatic proposal, including
its resolution and single-level checks. Percentiles describe successful fits
only; failures are reported separately, never imputed as zero.
"""
import math
import random
from statistics import mean, stdev
from spacing import spacing_proposal
from errors import UserError


def _data(observed):
    rows=list(observed)
    if len(rows)<2 or any(not math.isfinite(q) or not math.isfinite(s) or s<=0 for q,s in rows):
        raise UserError('Se requieren al menos dos cargas finitas con incertidumbre positiva.')
    return rows


def _fit(rows):
    fit,_=spacing_proposal(rows)
    return None if fit is None else fit['spacing_C']


def _percentile(values,p):
    x=sorted(values);k=(len(x)-1)*p;i=int(k)
    return x[i]+(x[min(i+1,len(x)-1)]-x[i])*(k-i)


def _summary(values, baseline, relative_tolerance):
    valid=[v for v in values if v is not None]
    count=len(values)
    return dict(attempts=count,successes=len(valid),failures=count-len(valid),
        baseline_C=baseline,median_C=_percentile(valid,.5) if valid else None,
        p025_C=_percentile(valid,.025) if valid else None,
        p975_C=_percentile(valid,.975) if valid else None,
        sample_sd_C=stdev(valid) if len(valid)>1 else None,
        near_baseline=sum(abs(v/baseline-1)<=relative_tolerance for v in valid) if baseline is not None else None,
        relative_tolerance=relative_tolerance, estimates_C=tuple(values))


def _options(replicates, tolerance):
    if type(replicates) is not int or not 2<=replicates<=2000 or not math.isfinite(tolerance) or not 0<tolerance<1:
        raise UserError('Número de réplicas o tolerancia inválidos.')


def _groups(rows, groups):
    labels=list(groups)
    if len(labels)!=len(rows):raise UserError('Se requiere un grupo por observación.')
    blocks={}
    for label,row in zip(labels,rows):blocks.setdefault(label,[]).append(row)
    return list(blocks.values())


def bootstrap_spacing(observed, *, groups, replicates=200, seed=53, relative_tolerance=.1):
    """Resample whole independent groups with replacement; caller defines groups.

    This is a stability diagnostic, not a coverage guarantee or a confidence
    interval for the physical elementary charge. Groups may contain correlated rows.
    """
    rows=_data(observed);_options(replicates,relative_tolerance)
    blocks=_groups(rows,groups)
    if len(blocks)<2:raise UserError('Se requieren al menos dos grupos independientes.')
    rng=random.Random(seed);baseline=_fit(rows);out=[]
    for _ in range(replicates):
        draw=[row for block in rng.choices(blocks,k=len(blocks)) for row in block]
        out.append(_fit(draw))
    return _summary(out,baseline,relative_tolerance)|{'groups':len(blocks),'method':'group_bootstrap'}


def monte_carlo_spacing(observed, *, components, replicates=200, seed=53, relative_tolerance=.1):
    """Gaussian perturbations of signed measured q, with caller-specified sources.

    Each component is a vector of signed one-standard-deviation perturbations
    driven by ONE independent standard normal. Retain original fit weights;
    this studies sensitivity to a chosen error model, not new experimental data.
    """
    rows=_data(observed);_options(replicates,relative_tolerance)
    vectors=[tuple(c) for c in components]
    if not vectors or any(len(c)!=len(rows) or not all(math.isfinite(x) for x in c) for c in vectors):
        raise UserError('Componentes de incertidumbre inválidas.')
    rng=random.Random(seed);baseline=_fit(rows);out=[]
    for _ in range(replicates):
        z=[rng.gauss(0,1) for c in vectors]
        draw=[(q+math.fsum(a*c[i] for a,c in zip(z,vectors)),s) for i,(q,s) in enumerate(rows)]
        out.append(_fit(draw))
    return _summary(out,baseline,relative_tolerance)|{'method':'gaussian_sensitivity'}


def leave_group_out(observed, *, groups, relative_tolerance=.1):
    """Re-fit after omitting each group; diagnostic only, never deletes data."""
    rows=_data(observed);_options(2,relative_tolerance);blocks=_groups(rows,groups)
    if len(blocks)<2:raise UserError('Se requieren al menos dos grupos.')
    baseline=_fit(rows);out=[]
    for i in range(len(blocks)):
        out.append(_fit([row for j,block in enumerate(blocks) if j!=i for row in block]))
    return _summary(out,baseline,relative_tolerance)|{'groups':len(blocks),'method':'leave_group_out'}


def conditional_budget(observed, *, components):
    """Propagate correlated errors with fixed selected integer labels and weights.

    Components pertain to the signed input charges, including unresolved rows.
    Filtering and signs are held fixed in this local derivative; no e is used.
    """
    rows=_data(observed);fit,_=spacing_proposal(rows)
    if fit is None:raise UserError('No hay separación resuelta para propagar.')
    ix=[i for i,(q,s) in enumerate(rows) if abs(q)>2*s]
    ns=fit['multiples'];scale=min(rows[i][1] for i in ix)
    w=[(scale/rows[i][1])**2 for i in ix]
    den=math.fsum(n*n*a for n,a in zip(ns,w))
    g=[0.]*len(rows)
    for i,n,a in zip(ix,ns,w):g[i]=math.copysign(n*a/den,rows[i][0])
    vectors=[tuple(c) for c in components]
    if not vectors or any(len(c)!=len(rows) or not all(math.isfinite(x) for x in c) for c in vectors):
        raise UserError('Componentes de incertidumbre inválidas.')
    u=[math.fsum(a*b for a,b in zip(g,c)) for c in vectors]
    return dict(spacing_C=fit['spacing_C'],u_C=math.hypot(*u),gradient=tuple(g),
                component_u_C=tuple(u),conditional_independent_C=fit['conditional_sigma_C'])
