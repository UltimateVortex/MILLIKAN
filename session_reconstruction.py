"""Adapt recorded observations to the general estimators.
Residual OLS and opt-in native model-based WLS are distinct session modes.
Only resolved results enter the existing quantitative pipelines.
"""
import math
from errors import UserError
from general_uncertainty import general_charge_uncertainty

STATUS={"resolved":"Resuelta", "review":"Revisar ajuste", "unknown_uncertainty":"Precisión desconocida",
        "unresolved_intercept":"Radio no resuelto", "insufficient":"Faltan voltajes distintos",
        "incompatible":"Condiciones incompatibles", "overlap":"Tramos superpuestos", "invalid":"Ajuste no válido"}
ORIGIN={"measured":"Incluye 0 V", "interpolated":"Interpolación a 0 V", "extrapolated":"Extrapolación a 0 V"}


def reconstruct(oil,gap,fields,*,oils=(),gaps=(),intervals=(),weighted=False,profiles=()):
    fields=list(fields)
    def output(status,detail='',fit=None):
        fit=fit or {}
        valid=status=='resolved'
        return dict(estimator='general',reconstruction_status=status,status=STATUS[status],diagnostic=detail,
                    r_m=fit.get('r_m') if valid else None,q_C=fit.get('q_C') if valid else None,
                    point_r_m=fit.get('r_m'),point_q_C=fit.get('q_C'),u_r_m=fit.get('u_r_m'),u_q_C=fit.get('u_q_C'),
                    fit=fit,voltage_count=len({v for v,_,_ in fields}),reading_count=len(fields),
                    velocity_points=[(v,y) for v,_,y in fields])
    if len(set(oils))>1 or any(g!=gap for g in gaps) or len({a for _,a,_ in fields})>1:
        return output('incompatible','Usa tramos con el mismo aceite, placas y atmósfera.')
    if len({v for v,_,_ in fields})<2:return output('insufficient','Registra dos voltajes efectivos distintos como mínimo.')
    try:fit=general_charge_uncertainty(oil,gap,fields)
    except (UserError,ValueError,OverflowError,ArithmeticError):return output('invalid','No se pudo ajustar el modelo a estos datos.')
    bounds=sorted(intervals)
    end=-math.inf
    for t0,t1 in bounds:
        if t0<end-1e-9:return output('overlap','Excluye lecturas que reutilizan el mismo intervalo.',fit)
        end=max(end,t1)
    if weighted and fit.get('r_m') is not None:
        from weighted_audit import fit_native
        # Missing provenance must not become an apparently precise result.
        try:
            fit=fit_native(oil,gap,fields,profiles)
        except (UserError,ValueError,TypeError,ArithmeticError) as exc:
            # Preserve point estimates, never promote residual iid precision in WLS mode.
            fit=dict(fit, status='unknown_uncertainty', resolved=False,
                     uncertainty_basis='unknown',u_r_m=None,u_q_C=None,cov_rq=None,corr_rq=None,
                     u_a_m_s_V=None,u_b_m_s=None,cov_ab=None,corr_ab=None,uncertainty_complete=False,
                     residual_sigma_m_s=None,partial_cov_ab=None,partial_cov_rq=None,fall_snr=None,
                     charge_consistent_with_zero_1sigma=None)
            fit['flags']=list(dict.fromkeys([*fit.get('flags',[]),'native_uncertainty_unavailable']))
            return output('unknown_uncertainty',str(exc),fit)
    return output(fit['status'],fit=fit)


def pool_epochs(entries, gap):
    """entries: [(result row, fields, oils, gaps, intervals)] for one identity/method.
    Never merge incompatible conditions, reused intervals or unknown identities.
    Preserve independent results if joint inference is unavailable.
    """
    from shared_reconstruction import shared_charge_fit
    usable=[e for e in entries if e[0].get('epoch') is not None and e[1]]
    if len(usable)<2:return
    def note(text):
        for row,*_ in usable:row['diagnostic']=text+((' '+row['diagnostic']) if row['diagnostic'] else '')
    fields=[f for _,rr,_,_,_ in usable for f in rr]
    oils={o for _,_,oo,_,_ in usable for o in oo}
    if len(oils)!=1 or len({a for _,a,_ in fields})!=1 or any(g!=gap for _,_,_,gg,_ in usable for g in gg):
        note('Radio independiente: condiciones distintas entre épocas.');return
    bounds=sorted(t for _,_,_,_,tt in usable for t in tt)
    if any(b[0]<a[1]-1e-9 for a,b in zip(bounds,bounds[1:])):
        note('Radio independiente: intervalos superpuestos.');return
    try:fits=shared_charge_fit(next(iter(oils)),gap,{r['epoch']:f for r,f,*_ in usable})
    except (UserError,ValueError,OverflowError,ArithmeticError):
        note('Radio independiente: ajuste conjunto no identificable.');return
    refs={str(r['epoch']):list(r.get('reading_ids',r.get('used',[]))) for r,*_ in usable}
    # Public provenance uses only recorded labels and segment IDs, not hidden identity.
    for row,*_ in usable:
        fit=fits[row['epoch']];status=fit['status']; valid=status=='resolved'
        detail='Radio común · %d épocas'%len(usable)
        if 'incompatible_intercepts_screen' in fit['flags']:detail+=' · interceptos discordantes'
        if not fit['charge_identified']:detail+=' · solo 0 V; carga indeterminada'
        row.update(reconstruction_status=status,status=STATUS[status],diagnostic=detail,
            r_m=fit['r_m'] if valid else None,q_C=fit['q_C'] if valid else None,
            point_r_m=fit['r_m'],point_q_C=fit['q_C'],u_r_m=fit['u_r_m'],u_q_C=fit['u_q_C'],fit=fit,
            shared_epoch_tramos=refs)


def independent_quantization_rows(rows):
    """Conservative interim policy: one earliest usable epoch per physical drop.
    Full joint covariance is exported; current spacing fit assumes independence.
    """
    chosen={}
    for r in rows:
        if r.get('q_C') is None:continue
        i=r.get('drop_id') if r['method']=='Rastreo múltiple' else r['id']
        if i is None:continue
        # Prefer earliest resolved nonzero epoch; deterministic, not precision-ranked.
        if r['q_C']==0:continue
        key=(r['epoch'] is None,r['epoch'] if r['epoch'] is not None else 0,r['method']=='Rastreo múltiple',r['method'])
        if i not in chosen or key<chosen[i][0]:chosen[i]=(key,r)
    return [r for _,r in chosen.values()]


def measurement_pool(lab, readings, *, all_epochs=False):
    """Primary reconstruction rows used by combined analysis; no secondary results.

    Preserve the existing 55E priority: individual measurements before tracking;
    for general mode choose the smallest conditional uncertainty per ID/epoch.
    """
    measured=[r for r in readings if r['q_C'] is not None]
    if lab.reconstruction_mode!='legacy':
        unique={}
        for r in measured:
            k=(r['id'],r['epoch'])
            if k not in unique or r['u_q_C']<unique[k]['u_q_C']:unique[k]=r
        measured=list(unique.values())
    covered={(r['id'],r['epoch']) for r in measured}
    for r in lab.track_results():
        key=(r['drop_id'],r['epoch'])
        if r['q_C'] is not None and key not in covered:
            measured.append(r)
            covered.add(key)
    if lab.reconstruction_mode=='general_shared' and not all_epochs:
        return independent_quantization_rows(measured)
    return measured
