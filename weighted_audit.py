"""56F: read-only audit of tracked v(V), conditional Brownian error budget.
No true charge, radius or elementary-charge scale is used in reconstruction.
The normal notebook is deliberately unchanged until validation on current sessions.
"""
from collections import Counter, defaultdict
import math
from errors import UserError
from physics import Air, HZ, PX, general_charge_fit, regress
from general_uncertainty import general_charge_uncertainty
from uncertainty import velocity_budget, inferred_diffusion
from spacing import slope_error, spacing_proposal, observations
from session_reconstruction import independent_quantization_rows, STATUS

METHODS = ('residual_iid', 'empirical_blocks', 'brownian_pixel')


def fit_weighted(oil, gap, fields, points, *, method='brownian_pixel'):
    """Two-stage plug-in WLS, keeping the measured OLS slopes per segment.

    points: one disjoint, chronological (seconds, metres) series per field.
    Model assumes constant drift, Brownian motion on, fixed atmosphere and gap;
    independent uniform pixel error is an approximation, not calibration.
    The provisional unweighted radius estimates D, never generator truth.
    """
    fields, points = list(fields), list(points)
    if method not in METHODS[1:] or len(fields)!=len(points):
        raise UserError('Método o número de tramos inválido.')
    if any(len(p)<4 or any(not math.isfinite(t) or not math.isfinite(y) for t,y in p)
           or any(b[0]<=a[0] for a,b in zip(p,p[1:])) for p in points):
        raise UserError('Se requieren tramos válidos con al menos cuatro muestras.')
    bounds=sorted((p[0][0],p[-1][0]) for p in points)
    if any(b[0]<=a[1]+1e-9 for a,b in zip(bounds,bounds[1:])):
        raise UserError('Tramos superpuestos o con muestra compartida.')
    if len({air for _,air,_ in fields}) != 1:
        raise UserError('Atmósferas incompatibles.')
    initial=general_charge_fit(oil,gap,fields)['r_m']
    budgets=[]
    for (_,air,v),p in zip(fields,points):
        D=inferred_diffusion(initial,air)
        if method=='empirical_blocks':
            budget={'u_v_m_s':slope_error(p,p[-1][0]-p[0][0],v,initial,air)}
        else:
            budget=velocity_budget([t for t,y in p],manual=False,diffusion=D,
                                   position_sigma=1/(math.sqrt(12)*PX),pixel=1/PX)
        budgets.append(dict(budget,diffusion_plugin_m2_s=D,samples=len(p),duration_s=p[-1][0]-p[0][0]))
    fit=general_charge_uncertainty(oil,gap,fields,sigma_v=[b['u_v_m_s'] for b in budgets])
    return dict(fit, audit_method=method, preliminary_r_m=initial, velocity_budgets=budgets)


def fit_native(oil, gap, fields, profiles):
    """Native Brownian + pixel budget, without an instrumental prior or truth.

    Each profile carries acquisition provenance (not the current Lab settings).
    Shared endpoints are conservatively refused; external and unknown histories
    are not assigned a native model. The preliminary radius is a plug-in.
    """
    fields, profiles = list(fields), list(profiles)
    if len(fields)!=len(profiles):raise UserError('Falta procedencia de los tramos.')
    points=[]
    for (_,_,v),profile in zip(fields,profiles):
        p=profile.get('points',[]); noise=profile.get('noise')
        if not isinstance(noise,dict) or noise.get('brown') is not True:
            raise UserError('Ponderación: requiere difusión activa registrada y observaciones nativas.')
        pixel=noise.get('pixel_m')
        if type(pixel) not in (float,int) or not math.isfinite(pixel) or pixel<=0:
            raise UserError('Ponderación: calibración de píxel no registrada.')
        manual=profile.get('manual') is True
        if len(p)<2 or any(not math.isfinite(t) or not math.isfinite(y) for t,y in p) or any(b[0]<=a[0] for a,b in zip(p,p[1:])):
            raise UserError('Ponderación: tiempos no válidos.')
        if not math.isclose(regress(p,manual=manual)[0],v,rel_tol=1e-9,abs_tol=1e-13):
            raise UserError('Ponderación: velocidad no coincide con el tramo.')
        points.append(p)
    bounds=sorted((p[0][0],p[-1][0]) for p in points)
    if any(b[0]<=a[1]+1e-9 for a,b in zip(bounds,bounds[1:])):
        raise UserError('Ponderación: tramos con muestra compartida o superpuestos.')
    initial=general_charge_fit(oil,gap,fields)['r_m']
    budgets=[]
    for (_,air,_),p,profile in zip(fields,points,profiles):
        D=inferred_diffusion(initial,air); pixel=profile['noise']['pixel_m']
        b=velocity_budget([t for t,y in p],manual=profile.get('manual') is True,
                          diffusion=D,position_sigma=pixel/math.sqrt(12),pixel=pixel)
        budgets.append(dict(b,diffusion_plugin_m2_s=D,samples=len(p),duration_s=p[-1][0]-p[0][0],
                            manual=profile.get('manual') is True,pixel_m=pixel))
    f=general_charge_uncertainty(oil,gap,fields,sigma_v=[b['u_v_m_s'] for b in budgets])
    return dict(f,uncertainty_basis='brownian_pixel_plugin',audit_method='brownian_pixel',
                preliminary_r_m=initial,velocity_budgets=budgets)


def _summary(rows):
    eligible=independent_quantization_rows(rows)
    data=[(r['q_C'],r['u_q_C']) for r in eligible if r.get('u_q_C') and math.isfinite(r['u_q_C'])]
    fit,note=spacing_proposal(data)
    return dict(status_counts=dict(Counter(r['reconstruction_status'] for r in rows)),
                analyzed_rows=len(rows),resolved_rows=sum(r['reconstruction_status']=='resolved' for r in rows),
                independent_nonzero=len(data),spacing=fit,spacing_note=note)


def audit_tracks(lab):
    """Audit recorded native tracks only; no changes to mode, data or session.
    Refuse unsupported Brownian toggles/gap changes rather than assume history.
    Uses validated segment selection already implemented in track_results.
    """
    if not lab.brown or any(e['event']=='brown' for e in lab.events):
        raise UserError('56F requiere difusión activa y constante durante toda la sesión.')
    if lab.tracks.rows:
        first_tick=min(r[0] for r in lab.tracks.rows)
        if any(e['event']=='montaje' and e['tick']>=first_tick for e in lab.events):
            raise UserError('56F requiere separación fija entre placas durante el rastreo.')
    base=lab.track_results(estimator='general')
    points=defaultdict(list)
    for tick,_,_,y,V,_,seg,*_ in lab.tracks.rows:
        points[seg].append((tick/HZ,y))
    comparisons={'residual_iid':base}
    for method in METHODS[1:]:
        result=[]
        for r in base:
            row=dict(r)
            if r['reconstruction_status'] not in ('resolved','review','unknown_uncertainty','unresolved_intercept') or not r.get('point_r_m'):
                result.append(row);continue
            try:
                fields=[(V,Air.from_data(lab.tracks.context[s][3]),v) for s,(V,v) in zip(r['used'],r['velocity_points'])]
                if len(fields)!=len(r['used']):raise UserError('Correspondencia de tramos inválida.')
                f=fit_weighted(r['oil'],lab.gap,fields,[points[s] for s in r['used']],method=method)
                row.update(fit=f,reconstruction_status=f['status'],status=STATUS[f['status']],point_r_m=f['r_m'],point_q_C=f['q_C'],
                    r_m=f['r_m'] if f['resolved'] else None,q_C=f['q_C'] if f['resolved'] else None,
                    u_r_m=f['u_r_m'],u_q_C=f['u_q_C'])
            except (UserError,ValueError,ArithmeticError,KeyError) as exc:
                row.update(reconstruction_status='invalid',status=STATUS['invalid'],q_C=None,r_m=None,u_q_C=None,u_r_m=None,
                           diagnostic=str(exc),fit={})
            result.append(row)
        comparisons[method]=result
    # Reproduce legacy independently using exactly the existing legacy uncertainty.
    legacy=lab.track_results(estimator='legacy')
    historical=observations(lab,legacy)
    fit,note=spacing_proposal([(r['q_C'],s) for r,s in historical if r['q_C'] is not None])
    return dict(samples=len(lab.tracks.rows), observed_drops=len({r[1] for r in lab.tracks.rows}),
                segments=len(points),voltages=dict(Counter(r[4] for r in lab.tracks.rows)),
                slip_models=sorted({Air.from_data(c[3]).slip_model for c in lab.tracks.context.values()}),
                historical=dict(eligible=len(historical),spacing=fit,spacing_note=note),
                methods={k:_summary(v) for k,v in comparisons.items()},rows=comparisons)
