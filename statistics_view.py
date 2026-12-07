"""54H: immutable statistical inputs, grouped resampling and cancellable worker.
No reference charge, SDL, or Lab mutation in the worker.
"""
import math
import random
import threading
from spacing import spacing_proposal
from spacing_validation import _summary
from errors import UserError

MAX_ROWS=2000
REPLICATES=(50,100,200,300,500)


def dataset(observed, by_observation=False):
    """Same resolved rows as quantization; no hidden identity association.

    All observations form one conservative block if optical-only identities are
    present: their association to other methods/epochs cannot be verified.
    """
    rows=[];labels=[];unknown=False
    for r,s in observed:
        q=r['q_C']
        if q is None or not math.isfinite(q) or not math.isfinite(s) or s<=0 or abs(q)<=2*s:continue
        track=r['method']=='Rastreo múltiple'
        identity=r.get('drop_id') if track else r['id']
        if identity is None or (track and by_observation):unknown=True
        rows.append((q,s));labels.append(identity)
    return tuple(rows),tuple(None for _ in labels) if unknown else tuple(labels),unknown


def run_analysis(rows, labels, replicates=300, seed=53, *, unknown=False, cancelled=lambda:False, progress=lambda n,t:None):
    if not 2<=len(rows)<=MAX_ROWS or len(labels)!=len(rows):raise UserError('Se requieren 2–2000 cargas aptas.')
    if replicates not in REPLICATES:raise UserError('Número de réplicas inválido.')
    if any(not math.isfinite(q) or not math.isfinite(s) or s<=0 or abs(q)<=2*s for q,s in rows):raise UserError('Datos no aptos.')
    blocks={}
    for lab,row in zip(labels,rows):blocks.setdefault(lab,[]).append(row)
    groups=list(blocks);n=len(groups)
    sizes=sorted({min(n,k) for k in (5,10,20,30,50,n) if min(n,k)>=2}) if n>=2 and not unknown else []
    omissions=groups if n<=200 else random.Random(seed+4).sample(groups,200)
    if n<2 or unknown:omissions=[]
    trials=min(50,replicates)
    total=1+replicates+(replicates if sizes else 0)+trials*len(sizes)+len(omissions)
    step=0
    def fit(data):
        nonlocal step
        if cancelled():raise InterruptedError('Análisis cancelado')
        f,_=spacing_proposal(data);step+=1;progress(step,total)
        return f
    initial=fit(rows)
    if initial is None:raise UserError('No hay separación automática resuelta; revisa Cuantización.')
    delta=initial['spacing_C'];tol=.1
    def estimate(data):
        f=fit(data);return None if f is None else f['spacing_C']
    out=dict(fit=initial,groups=n,rows=len(rows),unknown=unknown,seed=seed,replicates=replicates,
             convergence=(),bootstrap=None,monte_carlo=None,omission=None,group_model=False)
    if sizes:
        rng=random.Random(seed);conv=[]
        for k in sizes:
            values=[estimate(rows if k==n else [r for g in rng.sample(groups,k) for r in blocks[g]]) for _ in range(trials)]
            conv.append(dict(_summary(values,delta,tol),size=k))
        out['convergence']=tuple(conv)
        rng=random.Random(seed+1)
        out['bootstrap']=_summary([estimate([r for g in rng.choices(groups,k=n) for r in blocks[g]]) for _ in range(replicates)],delta,tol)
    # Sensitivity scenario: perfectly shared magnitude-direction perturbations
    # within verified physical groups; independent otherwise (explicitly labelled).
    rng=random.Random(seed+2); shared=not unknown and n<len(rows)
    values=[]
    for _ in range(replicates):
        if shared:
            z={g:rng.gauss(0,1) for g in groups}
            draw=[(q+math.copysign(s,q)*z[g],s) for (q,s),g in zip(rows,labels)]
        else:draw=[(q+s*rng.gauss(0,1),s) for q,s in rows]
        values.append(estimate(draw))
    out['monte_carlo']=_summary(values,delta,tol);out['group_model']=shared
    # Conditional propagation for the same shared-magnitude scenario, with fixed
    # integers/weights; not an experimentally inferred covariance matrix.
    if shared:
        scale=min(s for _,s in rows);weights=[(scale/s)**2 for _,s in rows]
        den=math.fsum(n*n*w for n,w in zip(initial['multiples'],weights))
        terms={g:0. for g in groups}
        for n,w,(_,s),g in zip(initial['multiples'],weights,rows,labels):terms[g]+=n*w*s/den
        out['u_group_scenario_C']=math.hypot(*terms.values())
    else:out['u_group_scenario_C']=None
    if omissions:
        vals=[estimate([r for g in groups if g!=omitted for r in blocks[g]]) for omitted in omissions]
        out['omission']=dict(_summary(vals,delta,tol),labels=tuple(omissions))
    return out


class AnalysisJob:
    """One daemon worker, no callbacks into GUI, results published after completion."""
    def __init__(self,key,rows,labels,replicates,seed,unknown):
        self.key=key;self.done=threading.Event();self.stop=threading.Event()
        self.progress=(0,1);self.result=None;self.error=None
        def execute():
            try:
                self.result=run_analysis(rows,labels,replicates,seed,unknown=unknown,
                    cancelled=self.stop.is_set,progress=lambda n,t:setattr(self,'progress',(n,t)))
            except InterruptedError:self.error='Análisis cancelado.'
            except Exception as e:self.error=str(e)
            finally:self.done.set()
        self.thread=threading.Thread(target=execute,daemon=True);self.thread.start()
    def cancel(self):self.stop.set()
