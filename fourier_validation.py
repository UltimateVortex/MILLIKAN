"""Conditional spectral validation, using physical droplet blocks, not pairs.
No physics constants, GUI or session writes. Controls are illustrative models.
"""
import math
import random
import threading
from collections import Counter
from statistics import median, stdev
from fourier_spacing import spectrum

REPLICATES=100
SEED=53


def grouped_input(observed, by_observation=False, include_all=False):
    from statistics_view import dataset
    if include_all:
        rows=[];labels=[];unknown=False
        for row,u in observed:
            q=row['q_C']
            if q is None or not math.isfinite(q) or q==0 or not math.isfinite(u) or u<=0:continue
            track=row['method']=='Rastreo múltiple'
            label=row.get('drop_id') if track else row['id']
            if label is None or (track and by_observation):unknown=True
            rows.append((q,u));labels.append(label)
        labels=tuple(None for _ in labels) if unknown else tuple(labels)
    else:rows, labels, unknown=dataset(observed,by_observation)
    return tuple((abs(q)*1e19,u*1e19) for q,u in rows),labels,unknown


def percentile(xs,p):
    j=(len(xs)-1)*p;i=int(j);return xs[i]+(xs[min(i+1,len(xs)-1)]-xs[i])*(j-i)


def summarize(values,reference):
    xs=sorted(v for v in values if v is not None)
    counts=Counter()
    for v in values:
        if v is None:counts['unresolved']+=1
        elif abs(v/reference-1)<=.1:counts['near']+=1
        elif abs(v/reference-.5)<=.05:counts['half']+=1
        elif abs(v/reference-2)<=.2:counts['double']+=1
        else:counts['other']+=1
    near=sorted(v for v in xs if abs(v/reference-1)<=.1)
    return dict(attempts=len(values),successes=len(xs),counts={k:counts[k] for k in ('near','half','double','other','unresolved')},
                median=median(xs) if xs else None,p025=percentile(xs,.025) if xs else None,p975=percentile(xs,.975) if xs else None,
                near_sigma=stdev(near) if len(near)>1 else None,near_median=median(near) if near else None,
                near_p025=percentile(near,.025) if near else None,near_p975=percentile(near,.975) if near else None,estimates=values)


def validate(rows,labels,unknown=False,window=(0,10),replicates=REPLICATES,seed=SEED,*,variant="direct",include_all=False,fixed_bounds=None,cancelled=lambda:False,progress=lambda n,t:None):
    if len(rows)!=len(labels) or not 3<=len(rows)<=2000:raise ValueError('Se requieren 3–2000 cargas aptas y sus identidades.')
    if not 1<=replicates<=300:raise ValueError('Réplicas fuera del límite de cálculo.')
    opts={} if variant=="direct" and not include_all else dict(variant=variant,include_all=include_all)
    initial=spectrum(rows,window,**opts,**({"fixed_bounds":fixed_bounds} if fixed_bounds is not None else {}),cancelled=cancelled)
    ref=initial.get('estimate')
    if ref is None:raise ValueError('No hay pico interior resuelto en este rango.')
    bounds=initial['bounds'];blocks={}
    for label,row in zip(labels,rows):blocks.setdefault(label,[]).append(row)
    groups=tuple(blocks)
    can_boot=not unknown and None not in blocks and len(groups)>=2
    # Bound total scan effort, with visible rejection rather than silent subsampling.
    total=replicates*(3 if can_boot else 2)
    if total*len(initial['rows'])*len(rows)>200_000_000:raise ValueError('Intervalo o muestra demasiado grande para validar; acota el rango.')
    step=0
    def fit(sample):
        nonlocal step
        if cancelled():raise InterruptedError('Análisis cancelado')
        r=spectrum(sample,fixed_bounds=bounds,**opts,cancelled=cancelled);step+=1;progress(step,total);return r
    rng=random.Random(seed);boot=None
    if can_boot:
        values=[fit([r for g in rng.choices(groups,k=len(groups)) for r in blocks[g]]).get('estimate') for _ in range(replicates)]
        boot=summarize(values,ref)
    # Illustrative controls: uniform continuous |q| vs integer multiples of the
    # descriptive peak within the same range; independent Gaussian localization
    # errors sampled from observed uncertainties; identical filter/search.
    lo=min(abs(q) for q,u in rows);hi=max(abs(q) for q,u in rows)
    levels=tuple(range(max(1,math.ceil(lo/ref)),math.floor(hi/ref)+1))
    if not levels:raise ValueError('No hay niveles para construir el control discreto.')
    controls={};amplitude=initial['peaks'][0]['amplitude']
    for kind in ('continuous','discrete'):
        rng=random.Random(seed+(1 if kind=='continuous' else 2));estimates=[];amps=[];example=None
        for k in range(replicates):
            sample=[]
            for _,u in rows:
                q=rng.uniform(lo,hi) if kind=='continuous' else rng.choice(levels)*ref
                sample.append((abs(q+rng.gauss(0,u)),u))
            r=fit(sample);estimates.append(r.get('estimate'))
            amps.append(r['peaks'][0]['amplitude'] if r.get('estimate') is not None else None)
            if k==0:example={x:r[x] for x in ('rows','bounds','count','peaks','status')}
        good=[a for a in amps if a is not None]
        controls[kind]=dict(summary=summarize(estimates,ref),amplitudes=amps,median_amplitude=median(good) if good else None,
                            at_least_observed=sum(a>=amplitude for a in good),example=example)
    return dict(reference=ref,bounds=bounds,window=window,seed=seed,replicates=replicates,groups=len(groups),unknown=unknown,variant=variant,include_all=include_all,
                bootstrap=boot,controls=controls,observed_amplitude=amplitude,control_levels=levels,control_range=(lo,hi))


class ValidationJob:
    def __init__(self,key,rows,labels,unknown,window,**options):
        self.key=key;self.done=threading.Event();self.stop=threading.Event();self.progress=(0,1);self.result=None;self.error=None
        def work():
            try:self.result=validate(rows,labels,unknown,window,**options,cancelled=self.stop.is_set,progress=lambda n,t:setattr(self,'progress',(n,t)))
            except InterruptedError:self.error='Análisis cancelado.'
            except Exception as e:self.error=str(e)
            finally:self.done.set()
        self.thread=threading.Thread(target=work,daemon=True);self.thread.start()
    def cancel(self):self.stop.set()
