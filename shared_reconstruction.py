"""55D: common terminal fall speed, separate slope per charge epoch.
Conditional OLS (iid residuals) or WLS (known independent velocity sigmas).
No reference radius, charge or quantization. Constant atmosphere/oil/gap.
"""
import math
from physics import Air, OILS, infer_radius, drag
from general_uncertainty import _jacobian
from errors import UserError


def shared_charge_fit(oil, gap, epochs, *, sigma_v=None, min_fall_snr=3., max_amplification=10.):
    """epochs: ordered mapping epoch -> [(V, Air, v)]. sigma_v: same keys and lengths.
    Each epoch with nonzero voltage gets a slope. Zero-only epochs constrain b
    but do not determine a charge. Joint covariance order: r, then charge_epochs.
    """
    groups={k:list(v) for k,v in epochs.items()}
    if len(groups)>64 or sum(map(len,groups.values()))>4000:
        raise UserError('Ajuste conjunto demasiado grande; usa una selección menor.')
    if not math.isfinite(min_fall_snr) or min_fall_snr<=0 or not math.isfinite(max_amplification) or max_amplification<1:
        raise UserError('Umbrales inválidos.')
    if oil not in OILS or not math.isfinite(gap) or gap<=0 or not groups or any(not v for v in groups.values()):
        raise UserError('Datos o montaje inválidos para el radio compartido.')
    rows=[r for v in groups.values() for r in v]; air=rows[0][1]
    if not isinstance(air,Air) or any(a!=air or not math.isfinite(V) or not math.isfinite(y) for V,a,y in rows):
        raise UserError('El ajuste compartido requiere la misma atmósfera y datos finitos.')
    if sigma_v is not None:
        if set(sigma_v)!=set(groups) or any(len(sigma_v[k])!=len(v) for k,v in groups.items()):raise UserError('Incertidumbres incompletas.')
        sig=[s for k in groups for s in sigma_v[k]]
        if any(not math.isfinite(s) or s<=0 for s in sig):raise UserError('Incertidumbres inválidas.')
        smin=min(sig); weights=[(smin/s)**2 for s in sig]
        if not all(weights):raise UserError('Ponderación fuera de rango.')
    else:weights=[1.]*len(rows)
    # Residualize the common intercept against each disjoint slope column.
    # Work in local dimensionless voltages. h_b is the linear estimator for b.
    parts={}; start=0; residualized=[]
    for k,rr in groups.items():
        n=len(rr); w=weights[start:start+n]; start+=n
        scale=max(abs(V) for V,_,_ in rr); x=[V/scale if scale else 0. for V,_,_ in rr]
        xx=math.fsum(wi*xi*xi for wi,xi in zip(w,x)); sx=math.fsum(wi*xi for wi,xi in zip(w,x))
        z=[1.-(sx/xx)*xi if xx else 1. for xi in x]
        residualized.extend(wi*zi*zi for wi,zi in zip(w,z));parts[k]=(w,x,xx,sx,z,scale)
    S=math.fsum(residualized); sw=math.fsum(weights)
    if S<=sw*1e-24:raise UserError('El intercepto común no es identificable.')
    hb=[wi*zi/S for w,x,xx,sx,z,scale in parts.values() for wi,zi in zip(w,z)]
    b=math.fsum(h*y for h,(_,_,y) in zip(hb,rows)); amp=math.sqrt(sw/S)
    slopes={}; hs={}; residuals=[]; offset=0; origin='extrapolated'
    for k,rr in groups.items():
        w,x,xx,sx,z,scale=parts[k]; n=len(rr)
        vv=[V for V,_,_ in rr]
        if 0 in vv:origin='measured'
        elif origin!='measured' and min(vv)<0<max(vv):origin='interpolated'
        if xx:
            a=math.fsum(wi*xi*(y-b) for wi,xi,(_,_,y) in zip(w,x,rr))/xx/scale
            h=[-sx/xx/scale*t for t in hb]
            for j,(wi,xi) in enumerate(zip(w,x)):h[offset+j]+=wi*xi/xx/scale
            slopes[k]=a;hs[k]=h
        else:a=0.
        residuals.extend(y-b-a*V for V,_,y in rr);offset+=n
    if not all(math.isfinite(v) for v in [b,amp,*slopes.values(),*residuals,*hb]):raise UserError('Ajuste compartido fuera de rango.')
    dof=len(rows)-len(slopes)-1; rms=math.hypot(*residuals)/math.sqrt(len(rows))
    if sigma_v is None:
        s=rms*math.sqrt(len(rows)/dof) if dof>0 else 0.
        known=s>16*max(math.ulp(abs(y)) for _,_,y in rows)
        sig=[s]*len(rows) if known else None; basis='residual_iid' if known else 'unknown'
    else:basis='known_sigma'
    chi2=math.fsum((r/s)**2 for r,s in zip(residuals,sig)) if sigma_v is not None else None
    # Compare with separate intercepts wherever identifiable. Constant-voltage
    # epochs have rank 1, not 2; they must not disable tests on other epochs.
    # A 0-V-only epoch can also constrain the common intercept.
    independent_sse=0.; independent_rank=0; lack_of_fit=None
    for k,rr in groups.items():
        w=parts[k][0]
        if len({V for V,_,_ in rr})>=2:
            from physics import velocity_voltage_fit
            ss=None if sigma_v is None else sigma_v[k]
            f=velocity_voltage_fit(rr,sigma_v=ss)
            independent_sse+=math.fsum((y-f['intercept_m_s']-f['slope_m_s_V']*V)**2*wi for (V,_,y),wi in zip(rr,w))
            independent_rank+=2
        else:
            mean_y=math.fsum(wi*y for (_,_,y),wi in zip(rr,w))/math.fsum(w)
            independent_sse+=math.fsum(wi*(y-mean_y)**2 for (_,_,y),wi in zip(rr,w))
            independent_rank+=1
    independent_dof=len(rows)-independent_rank
    restriction_dof=independent_rank-len(slopes)-1
    screen_basis=None
    if restriction_dof>0:
        joint_sse=math.fsum(wi*r*r for wi,r in zip(weights,residuals))
        delta=max(0.,joint_sse-independent_sse)
        floor=(16*max(math.ulp(abs(y)) for _,_,y in rows))**2*sw
        if sigma_v is not None:
            # Weights are scaled by smin²: recover excess chi-square per restriction.
            lack_of_fit=(math.sqrt(delta)/smin)**2/restriction_dof
            screen_basis='known_sigma'
        elif independent_dof>0:
            lack_of_fit=delta/restriction_dof/max(independent_sse/independent_dof,floor,1e-300)
            screen_basis='residual_iid'
    flags=[]
    if amp>max_amplification:flags.append('large_intercept_amplification')
    if chi2 is not None and dof>0 and chi2/dof>4:flags.append('large_reduced_chi2')
    if lack_of_fit is not None and lack_of_fit>9:flags.append('incompatible_intercepts_screen')
    ub=math.hypot(*(h*s for h,s in zip(hb,sig))) if sig is not None else None
    snr=-b/ub if ub else None
    status='unresolved_intercept' if b>=0 or (sig is not None and (snr is None or snr<min_fall_snr)) else ('review' if flags else ('unknown_uncertainty' if sig is None else 'resolved'))
    r=infer_radius(b,OILS[oil],air) if b<0 else None
    beta=drag(r,air) if r is not None else None
    keys=list(slopes); q={k:beta*gap*slopes[k] if beta is not None else None for k in keys}
    cov=None; sensitivities=[]
    if r is not None and sig is not None:
        j0=_jacobian(r,0.,0.,b,oil,gap,air,beta)
        sensitivities.append([j0['b'][0]*h*s for h,s in zip(hb,sig)])
        for k in keys:
            j=_jacobian(r,q[k],slopes[k],b,oil,gap,air,beta)
            sensitivities.append([(j['a'][1]*ha+j['b'][1]*h)*s for ha,h,s in zip(hs[k],hb,sig)])
        cov=[[math.fsum(x*y for x,y in zip(a,c)) for c in sensitivities] for a in sensitivities]
        if not all(math.isfinite(x) for row in cov for x in row):raise UserError('Covarianza conjunta fuera de rango.')
    result={}
    for k,rr in groups.items():
        i=keys.index(k)+1 if k in keys else None
        subcov=[[cov[0][0],cov[0][i]],[cov[i][0],cov[i][i]]] if cov is not None and i is not None else None
        ur=math.sqrt(cov[0][0]) if cov is not None else None; uq=math.sqrt(subcov[1][1]) if subcov else None
        st=status if i is not None else 'insufficient'
        result[k]=dict(estimator='shared_intercept_v1',status=st,resolved=st=='resolved',r_m=r,q_C=q.get(k),
            slope_m_s_V=slopes.get(k,0.),intercept_m_s=b,origin=origin,u_r_m=ur,u_q_C=uq,cov_rq=subcov,
            corr_rq=subcov[0][1]/ur/uq if ur and uq else None,uncertainty_basis=basis,flags=list(flags),
            u_b_m_s=ub,fall_snr=snr,intercept_amplification=amp,residual_dof=dof,rms_m_s=rms,
            joint_reading_count=len(rows),joint_epochs=list(groups),charge_epochs=keys,joint_covariance=cov,
            lack_of_fit_screen=lack_of_fit,lack_of_fit_basis=screen_basis,
            lack_of_fit_restrictions=restriction_dof,lack_of_fit_residual_dof=independent_dof,charge_identified=i is not None)
    return result
