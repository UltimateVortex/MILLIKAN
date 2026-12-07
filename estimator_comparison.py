"""55E: read-only comparison of reconstruction models, not acquisition methods."""
from result_inspector import result_key

MODES=('legacy','general','general_shared')
LABELS={'legacy':'Anterior · 0 V','general':'General · por época','general_shared':'General · radio común','general_weighted':'General · ponderado'}


def compare_estimators(lab, *, reading_ids=None, source='combined'):
    """Same selected data universe, separate admissibility and radius provenance.

    Never changes the session's method, cached primary results or quantization.
    Observed tracking identities are used only for internal matching.
    """
    if source not in ('individual','tracking','combined'):raise ValueError('Fuente inválida')
    ids=None if reading_ids is None else tuple(reading_ids)
    indexes={}
    modes=(*MODES,'general_weighted') if lab.reconstruction_mode=='general_weighted' else MODES
    for mode in modes:
        rows=[]
        if source!='tracking':rows.extend(lab.results(reading_ids=ids,estimator=mode))
        if source!='individual':rows.extend(lab.track_results(estimator=mode))
        indexes[mode]={result_key(r):r for r in rows}
    # General emits diagnostic rows even where the historical estimator emits none.
    base=indexes['general']; selected=None if ids is None else set(ids)
    zero_by_id={}
    if source!='tracking':
        history=lab.charge_history()
        for r in lab.readings:
            if r['V']==0 and (selected is None or r['rid'] in selected) and not lab.crosses_charge(history.get(r['id'],()),r['t0_s'],r['t1_s'],epoch=r.get('epoch')):
                zero_by_id.setdefault((r['method'],r['id']),[]).append(r['rid'])
    first_volts={}
    if source!='individual':
        for row in lab.tracks.rows:first_volts.setdefault(row[6],row[4])
    out=[]
    for key,anchor in base.items():
        tracked=anchor['method']=='Rastreo múltiple'
        tramos=list(anchor.get('used',[]) if tracked else anchor.get('reading_ids',[]))
        zero=[i for i in tramos if first_volts.get(i)==0] if tracked else zero_by_id.get((anchor['method'],anchor['id']),[])
        models=[]
        for mode in modes:
            r=indexes[mode].get(key); fit=r.get('fit',{}) if r else {}
            shared=r.get('shared_epoch_tramos') if r else None
            if mode=='legacy':
                radius=r.get('r_m') if r else None;charge=r.get('q_C') if r else None
                status='Completa (histórica)' if charge is not None else 'Falta ajuste de carga' if radius is not None else 'Sin radio a 0 V'
                if tracked and r and charge is None:status=r.get('status',status)
                diagnostic='Radio de caídas a 0 V; incertidumbre no homogénea con v(V).'
                if anchor.get('reconstruction_status') in ('incompatible','overlap'):diagnostic+=' Revisar condiciones o solapamiento.'
                radius_ids=list(zero); basis='No calculada en esta comparación (modelo histórico distinto)'
            else:
                radius=r.get('point_r_m') if r else None;charge=r.get('point_q_C') if r else None
                status=r.get('status','Sin reconstrucción') if r else 'Sin reconstrucción'
                diagnostic=r.get('diagnostic','') if r else ''
                if mode=='general_shared' and not shared:diagnostic=diagnostic or 'Radio independiente (sin ajuste conjunto).'
                radius_ids=sorted({i for rr in shared.values() for i in rr}) if shared else tramos[:]
                basis=fit.get('uncertainty_basis') or 'No estimable'
            models.append(dict(estimator=mode,principal=mode==lab.reconstruction_mode,status=status,
                resolved=bool(r and r.get('q_C') is not None),r_m=radius,q_C=charge,
                u_r_m=r.get('u_r_m') if r else None,u_q_C=r.get('u_q_C') if r else None,
                uncertainty_basis=basis,diagnostic=diagnostic,origin=fit.get('origin'),
                epoch_segments=tramos[:],radius_segments=radius_ids,shared_epoch_segments=shared))
        out.append(dict(key=key,anchor=anchor,models=models))
    return out


def csv_rows(comparisons):
    """Public labels only; never export the hidden physical identity of an observed track."""
    import json
    for group,c in enumerate(comparisons,1):
        a=c['anchor']
        for m in c['models']:
            yield [group,a['id'],a['epoch'],a['method'],m['estimator'],int(m['principal']),m['status'],int(m['resolved']),m['r_m'],m['q_C'],m['u_r_m'],m['u_q_C'],m['uncertainty_basis'],m['origin'],m['diagnostic'],
                   ' '.join(map(str,m['epoch_segments'])),' '.join(map(str,m['radius_segments'])),json.dumps(m['shared_epoch_segments']) if m['shared_epoch_segments'] else None]

CSV_COLUMNS=['grupo_comparacion','id','epoch','method','estimador','principal','estado','carga_resuelta','r_m','q_C','u_r_m','u_q_C','base_incertidumbre','origen','diagnostico','tramos_epoca','tramos_radio','radio_comun_tramos_json']
