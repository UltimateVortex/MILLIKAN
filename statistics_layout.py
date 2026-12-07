"""Presentation-only statistical helpers; no changes to estimator inputs."""
import math

def number(v):
    if v is None:return '—'
    v=v*1e19
    return f'{v:.5f}' if .00001<=abs(v)<10000 or not v else f'{v:.5g}'

def axis_number(v,step):
    if abs(v)>=10000 or (0<abs(v)<.0001):return f'{v:.5g}'
    digits=max(0,min(8,math.ceil(-math.log10(max(step,1e-12)))+1))
    return f'{v:.{digits}f}'

def omission_rows(summary,baseline):
    rows=[(g,None if v is None else 100*(v/baseline-1)) for g,v in zip(summary['labels'],summary['estimates_C'])]
    return sorted(rows,key=lambda r:(r[1] is None,-abs(r[1]) if r[1] is not None else 0))
