"""Largest resolved common spacing from measured charges and their estimated errors."""
from collections import defaultdict
import heapq
import math
from statistics import median

from physics import HZ, KB, PX, charge_from_velocities, drag, recorded_air, regress, Air


def slope_error(points, duration, speed, radius, air):
    """Estimate drift noise from displacements over non-overlapping intervals."""
    diffusion_rate = 2 * KB * air.temperature_K / drag(radius, air)
    if points:
        t0, y0 = points[0]
        squared = elapsed = 0.
        blocks = 0
        for t, y in points[1:]:
            dt = t-t0
            if dt < .2-1e-9:
                continue
            squared += (y-y0-speed*dt)**2
            elapsed += dt
            blocks += 1
            t0,y0 = t,y
        if blocks >= 4:
            diffusion_rate = squared / elapsed * blocks/(blocks-1)
    # 6/5 is the long-record OLS variance factor for Brownian drift.
    # Include the endpoint localization scale even on a perfectly straight track.
    return math.hypot(math.sqrt(1.2*diffusion_rate/duration), 1/(math.sqrt(6)*PX*duration))


def charge_error(oil, gap, segments, radius):
    """Propagate each independent slope through the same radius and force fits."""
    def inferred(index, increment):
        falls,readings=[],[]
        for j,(volts,air,v,_,use_fall,use_field) in enumerate(segments):
            v += increment if index==j else 0.
            if use_fall:falls.append((air,v))
            if use_field:readings.append((volts,air,v))
        return charge_from_velocities(oil,gap,falls,readings)[1]

    variance=0.
    for j,(_,air,v,profile,_,_) in enumerate(segments):
        duration,points=profile
        sigma=slope_error(points,duration,v,radius,air)
        h=max(abs(v),sigma)*1e-5
        a,b=inferred(j,-h),inferred(j,h)
        if a is None or b is None:return None
        variance+=((b-a)/(2*h)*sigma)**2
    return math.sqrt(variance)


def observations(lab, results, *, reading_ids=None):
    """Use only recorded positions and experimental conditions for the fit."""
    if getattr(lab,'reconstruction_mode',None)=='general_shared':
        from session_reconstruction import independent_quantization_rows
        results=independent_quantization_rows(results)
    tracks=lab.tracks
    points=defaultdict(list)
    needed={seg for r in results for seg in r.get('used',())}
    volts={}
    if needed:
        for tick,_,_,y,V,_,seg,*_ in tracks.rows:
            if seg in needed:
                points[seg].append((tick/HZ,y))
                volts[seg]=V
    by_method=defaultdict(list)
    selected=None if reading_ids is None else set(reading_ids)
    history=lab.charge_history()
    for row in lab.readings:
        if selected is not None and row['rid'] not in selected:continue
        if lab.crosses_charge(history.get(row['id'],()),row['t0_s'],row['t1_s'],epoch=row.get('epoch')):continue
        by_method[row['id'],row['method']].append(row)
    observed=[]
    for r in results:
        if r.get('estimator')=='general':
            sigma=r.get('u_q_C')
            if r.get('reconstruction_status')=='resolved' and r.get('q_C') is not None and sigma and math.isfinite(sigma):
                observed.append((r,sigma))
            continue
        # The historical estimator may have a diagnostic row without a radius
        # or charge (e.g. inversion-only acquisition). It cannot enter a budget.
        if r.get('r_m') is None or r.get('q_C') is None:continue
        segments=[]
        if r['method']=='Rastreo múltiple':
            for seg in r['used']:
                p=points[seg]
                _,_,oil,air=tracks.context[seg]
                duration=p[-1][0]-p[0][0]
                segments.append((volts[seg],Air(**air),regress(p)[0],(duration,p),volts[seg]==0,True))
        else:
            for row in by_method[r['id'],r['method']]:
                same=row['epoch']==r['epoch']
                if same or row['V']==0:
                    oil=row['oil']
                    p=row.get('observed',row.get('external',[]))
                    duration=row['t1_s']-row['t0_s']
                    segments.append((row['V'],recorded_air(row),row['v_m_s'],(duration,p),row['V']==0,same))
        if segments:
            sigma=charge_error(oil,lab.gap,segments,r['r_m'])
            if sigma and math.isfinite(sigma):
                observed.append((r,sigma))
    return observed


def spacing_fit(observed):
    """Return diagnostics of the largest compatible fitted spacing, in caller units.

    The uncertainty is conditional on fixed integer labels and independent errors.
    None means unresolved within the resolution/work limits, not absence of quantization.
    """
    data=[(abs(q),s) for q,s in observed if 0<s and math.isfinite(q) and math.isfinite(s) and abs(q)>2*s]
    if len(data)<2:return None
    unit=max(q for q,_ in data)
    qs=[q/unit for q,_ in data]
    sigmas=[s/unit for _,s in data]
    floor=4*median(sigmas)  # At typical precision the ±2σ bands of adjacent levels must separate.
    # Relative inverse-variance weights avoid overflow for tiny uncertainties.
    if any(s<=0 or not math.isfinite(s) for s in sigmas):return None
    scale=min(sigmas)
    weights=[(scale/s)**2 for s in sigmas]
    ns=[1]*len(qs)
    numerator=sum(w*q for w,q in zip(weights,qs))
    denominator=sum(weights)
    boundaries=[(-q/1.5,i) for i,q in enumerate(qs)]
    heapq.heapify(boundaries)
    dof=len(qs)-1
    # Approximate 99% chi-square cutoff. An operational compatibility criterion,
    # not an exact confidence level for fitted integers or correlated readings.
    cutoff=dof*(1-2/(9*dof)+2.32635*math.sqrt(2/(9*dof)))**3
    upper=1.
    # Bound interactive work on unusually large or ultra-precise external files.
    visits=0
    while upper>=floor and visits<100_000:
        visits+=1
        boundary,index=boundaries[0]
        lower=-boundary
        delta=numerator/denominator
        if max(lower,floor)<=delta<=upper+1e-14:
            # hypot avoids overflow when an incompatible residual is enormous.
            norm=math.hypot(*((q-n*delta)/s for q,n,s in zip(qs,ns,sigmas)))
            if norm<=math.sqrt(cutoff):
                return {"spacing_C":delta*unit, "levels":len(set(ns)),
                        "count":len(qs), "multiples":tuple(ns),
                        "chi2":norm*norm, "dof":dof, "cutoff":cutoff,
                        "conditional_sigma_C":(scale*unit)/math.sqrt(denominator),
                        "resolution_floor_C":floor*unit, "visits":visits,
                        # Scaling every assigned integer by k and dividing the
                        # spacing by k preserves the residuals exactly.
                        "integer_gcd":math.gcd(*ns),
                        "adjacent_levels":any(b-a==1 for a,b in zip(sorted(set(ns)),sorted(set(ns))[1:])),
                        "half_spacing_above_floor":delta/2>=floor}
        if lower<floor:break
        upper=lower
        n=ns[index]
        ns[index]+=1
        numerator+=weights[index]*qs[index]
        denominator+=weights[index]*(2*n+1)
        heapq.heapreplace(boundaries,(-qs[index]/(n+1.5),index))
    return None


def largest_spacing(observed):
    """Compatibility API: (spacing, number of levels, count), or None."""
    fit=spacing_fit(observed)
    if fit is None:return None
    return fit["spacing_C"],fit["levels"],fit["count"]


def spacing_proposal(observed):
    """Automatic UI proposal; a single occupied level is not a measured spacing.

    A multi-level result is only a compatible unit, not proof of a fundamental
    charge. The half-spacing flag describes algebraic aliases above the heuristic
    resolution floor, not a second independently measured solution.
    """
    data=list(observed)
    fit=spacing_fit(data)
    if fit is None:
        return None, 'Escala sin resolver. Repite o alarga los tramos.'
    if fit['levels']<2:
        return None, 'Un solo nivel observado. Mide otras cargas.'
    note=f"Unidad compatible · {fit['count']} cargas · {fit['levels']} niveles"
    if fit['half_spacing_above_floor']:
        note+=' · Δ/2 compatible'
    return fit,note
