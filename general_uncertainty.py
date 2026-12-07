"""55B: conditional uncertainty of the general terminal velocity estimator.
SI units; no hidden drop parameters or elementary-charge prior. Stdlib only.
"""
import math
from physics import (velocity_voltage_fit, general_charge_fit, cunningham, OILS,
                     G, SLIP_MODELS, SLIP_A1, SLIP_A2, SLIP_A3)
from errors import UserError

PARAMETERS = ('gap_m', 'temperature_K', 'pressure_Pa', 'oil_density_kg_m3', 'voltage_scale_relative')


def _finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def _covariance(sources):
    """Two-dimensional covariance as sum of independent outer products."""
    try:
        u0 = math.hypot(*(x for x, y in sources))
        u1 = math.hypot(*(y for x, y in sources))
        cross = math.fsum(x*y for x, y in sources)
        matrix = [[u0*u0, cross], [cross, u1*u1]]
    except (OverflowError, ValueError) as exc:
        raise UserError('Covarianza fuera del intervalo numérico.') from exc
    if not all(math.isfinite(x) for row in matrix for x in row):
        raise UserError('Covarianza fuera del intervalo numérico.')
    corr = max(-1., min(1., (cross/u0)/u1)) if u0 and u1 else None
    return u0, u1, matrix, corr


def velocity_voltage_uncertainty(readings, *, sigma_v=None, velocity_components=()):
    """OLS (estimated residual variance) or WLS (absolute supplied std devs).

    velocity_components: additional independent unit-variance sources, each
    a vector of signed 1-sigma shifts of all velocities, e.g. shared offsets.
    These propagate through the fixed fit; not GLS and not included in weights.
    Do not double-count errors already in sigma_v. Residual variance assumes iid
    errors; correlated sources alone do not establish unknown random precision.
    """
    rows = list(readings)
    sigmas = None if sigma_v is None else list(sigma_v)
    fit = velocity_voltage_fit(rows, sigma_v=sigmas)
    n = len(rows)
    components = [list(c) for c in velocity_components]
    if any(len(c) != n or not all(_finite(x) for x in c) for c in components):
        raise UserError('Cada componente compartida requiere un desplazamiento finito por lectura.')
    v = [float(row[0]) for row in rows]
    y = [float(row[2]) for row in rows]
    lo, hi = min(v), max(v)
    span = hi-lo
    smin = min(sigmas) if sigmas is not None else None
    w = [1.]*n if sigmas is None else [(smin/s)**2 for s in sigmas]
    x = [(z-lo)/span for z in v]
    try:
        sw = math.fsum(w)
        mx = math.fsum(wi*xi for wi, xi in zip(w,x))/sw
        z = [xi-mx for xi in x]
        sxx = math.fsum(wi*zi*zi for wi,zi in zip(w,z))
        center = math.fsum((lo,span*mx))
        # Fixed-estimator sensitivity to each observed velocity.
        h_a = [(wi*zi/sxx)/span for wi,zi in zip(w,z)]
        h_b = [math.fsum((wi/sw,-center*ha)) for wi,ha in zip(w,h_a)]
        amp = math.hypot(1., (center/span)*math.sqrt(sw/sxx))
        my = math.fsum(wi*yi for wi,yi in zip(w,y))/sw
        k = fit['slope_m_s_V']*span
        residuals = [math.fsum((yi,-my,-k*zi)) for yi,zi in zip(y,z)]
        dof = n-2
        chi2 = None if sigmas is None else math.fsum((ri/si)**2 for ri,si in zip(residuals,sigmas))
        residual_sigma = None
        if sigmas is None and dof > 0:
            s = fit['rms_m_s']*math.sqrt(n/dof)
            # Perfect fits (including float rounding) do not establish precision.
            floor = 16*max(math.ulp(abs(yi)) for yi in y)
            if s > floor:
                residual_sigma = s
        random_sigma = sigmas if sigmas is not None else ([residual_sigma]*n if residual_sigma is not None else None)
        sources = [] if random_sigma is None else [(ha*s,hb*s) for ha,hb,s in zip(h_a,h_b,random_sigma)]
        sources.extend((math.fsum(ha*c for ha,c in zip(h_a,vec)),
                        math.fsum(hb*c for hb,c in zip(h_b,vec))) for vec in components)
        if not all(math.isfinite(t) for t in [amp, *h_a, *h_b, *(x for pair in sources for x in pair)]):
            raise ValueError('nonfinite')
        if chi2 is not None and not math.isfinite(chi2):
            raise ValueError('chi2')
    except (ValueError, OverflowError, ZeroDivisionError) as exc:
        raise UserError('La incertidumbre del ajuste no es numéricamente resoluble.') from exc
    ua, ub, cov, corr = _covariance(sources)
    complete = random_sigma is not None
    return dict(fit, uncertainty_basis=('known_sigma' if sigmas is not None else
                'residual_iid' if complete else 'unknown'),
                uncertainty_complete=complete, residual_sigma_m_s=residual_sigma,
                chi2=chi2, reduced_chi2=chi2/dof if chi2 is not None and dof>0 else None,
                intercept_amplification=amp, weighted_voltage_center_V=center,
                u_a_m_s_V=ua if complete else None, u_b_m_s=ub if complete else None,
                cov_ab=cov if complete else None, corr_ab=corr if complete else None,
                partial_cov_ab=cov if not complete and sources else None,
                _ab_sources=sources)


def _jacobian(radius, q, a, b, oil, gap, air, beta):
    """Analytic derivative of (r,q) w.r.t. (a,b,d,T,p,rho_o,relative V scale)."""
    r = radius
    cc = cunningham(r, air)
    if air.slip_model == SLIP_MODELS[0]:
        f = air.slip/r
        c_r = -f/r
        c_T = 0.
        c_p = -f/air.pressure_Pa
    else:
        lam = air.mean_free_path
        t = air.temperature_K
        z = SLIP_A3*r/lam
        ex = math.exp(-z)
        term = (SLIP_A1 + SLIP_A2*(1+z)*ex) if math.isfinite(z) else SLIP_A1
        c_lam = term/r
        c_r = -lam*term/(r*r)
        c_T = c_lam*lam*(2/t-1/(t+110.4))
        c_p = -c_lam*lam/air.pressure_Pa
    t,p = air.temperature_K,air.pressure_Pa
    eta_T = 1.5/t-1/(t+110.4) # derivative ln eta
    contrast = OILS[oil]-air.density
    # F = r^2 Cc, K = -9 eta b/(2 contrast g); F'=2r Cc+r² Cc_r
    F = r*r*cc
    F_r = 2*r*cc+r*r*c_r
    dr_db = F/(b*F_r)
    beta_r_rel = 1/r-c_r/cc
    J = {'a': (0.,beta*gap), 'b': (dr_db,q*beta_r_rel*dr_db),
         'gap_m': (0.,q/gap), 'voltage_scale_relative': (0.,-q)}
    # Relative voltage scale means true V=(1+epsilon)*recorded V.
    # Legacy density is fixed; environment calibration is disallowed below.
    for key, rel_eta, dcontrast, dc in (
        ('temperature_K',eta_T,air.density/t,c_T),
        ('pressure_Pa',0.,-air.density/p,c_p),
        ('oil_density_kg_m3',0.,1.,0.)):
        dr = (F*(rel_eta-dcontrast/contrast)-r*r*dc)/F_r
        dq = q*(beta_r_rel*dr+rel_eta-dc/cc)
        J[key] = (dr,dq)
    if not all(math.isfinite(x) for pair in J.values() for x in pair):
        raise UserError('Jacobiano fuera del intervalo numérico.')
    return J


def general_charge_uncertainty(oil, gap, readings, *, sigma_v=None,
                               velocity_components=(), parameter_sigma=None,
                               min_fall_snr=3., max_amplification=10.):
    """55B: point estimates, correlated standard uncertainty and diagnostics.

    parameter_sigma: independent nonnegative standard uncertainties in SI for
    PARAMETERS. Unspecified parameters fixed (conditional result, not total
    metrological uncertainty). V is exact apart from common scale. Same drop,
    epoch, terminal regime, gap, oil and atmosphere required as in 55A.
    Screening cutoffs are configurable heuristics, not confidence intervals.
    """
    if (oil not in OILS or not _finite(gap) or gap<=0 or not _finite(min_fall_snr)
            or min_fall_snr<=0 or not _finite(max_amplification) or max_amplification<1):
        raise UserError('Parámetros de reconstrucción o umbrales inválidos.')
    params = {} if parameter_sigma is None else dict(parameter_sigma)
    if any(k not in PARAMETERS or not _finite(s) or s<0 for k,s in params.items()):
        raise UserError('Incertidumbre de parámetro inválida.')
    rows = list(readings)
    sigmas = None if sigma_v is None else list(sigma_v)
    fit = velocity_voltage_uncertainty(rows, sigma_v=sigmas, velocity_components=velocity_components)
    sources = fit.pop('_ab_sources')
    air = rows[0][1]
    if air.legacy and any(params.get(k,0)>0 for k in ('temperature_K','pressure_Pa')):
        raise UserError('No se varían T y p en el modelo atmosférico histórico fijo.')
    a,b = fit['slope_m_s_V'],fit['intercept_m_s']
    ub = fit['u_b_m_s']
    snr = -b/ub if ub is not None and ub>0 else None
    flags = []
    if fit['origin']=='extrapolated': flags.append('zero_extrapolated')
    if fit['intercept_amplification']>max_amplification: flags.append('large_intercept_amplification')
    if fit['reduced_chi2'] is not None and fit['reduced_chi2']>4: flags.append('large_reduced_chi2')
    if fit['residual_dof']<=0: flags.append('no_residual_dof')
    result = dict(fit, estimator='velocity_voltage_uncertainty_v1', r_m=None,q_C=None,
                  u_r_m=None,u_q_C=None,cov_rq=None,corr_rq=None,partial_cov_rq=None,
                  fall_snr=snr, min_fall_snr=min_fall_snr, max_amplification=max_amplification,
                  parameter_sigma=params, fixed_parameters=[k for k in PARAMETERS if not params.get(k,0)],
                  flags=flags, status='unresolved_intercept', resolved=False)
    if b>=0:
        flags.append('nonnegative_intercept')
        return result
    point = general_charge_fit(oil,gap,rows,sigma_v=sigmas)
    r,q,beta = point['r_m'],point['q_C'],point['beta_kg_s']
    result.update(r_m=r,q_C=q,beta_kg_s=beta)
    J = _jacobian(r,q,a,b,oil,gap,air,beta)
    transformed = [(J['a'][0]*sa+J['b'][0]*sb,J['a'][1]*sa+J['b'][1]*sb) for sa,sb in sources]
    transformed.extend((J[k][0]*s,J[k][1]*s) for k,s in params.items() if s>0)
    ur,uq,cov,corr = _covariance(transformed)
    result['jacobian_rq']=J
    if not fit['uncertainty_complete']:
        flags.append('unknown_velocity_uncertainty')
        result.update(status='unknown_uncertainty', partial_cov_rq=cov if transformed else None)
        return result
    result.update(u_r_m=ur,u_q_C=uq,cov_rq=cov,corr_rq=corr)
    if ub is None or ub<=0 or snr is None or snr<min_fall_snr:
        flags.append('weak_fall_intercept')
        result['status']='unresolved_intercept'
    elif 'large_intercept_amplification' in flags or 'large_reduced_chi2' in flags:
        result['status']='review'
    else:
        result.update(status='resolved',resolved=True)
    # q consistent with zero is a valid measurement, not a failure of radius.
    result['charge_consistent_with_zero_1sigma'] = abs(q)<=uq
    return result
