"""57H: presentation-only layout; never modifies charges, diagnostics or fit."""
import math


def format_charge_number(v):
    return format(v,'.4f' if .0001 <= abs(v) < 10000 else '.4g')


def panel_values(resolved,diag):
    n=len(resolved)
    return (n,str(len(diag['levels'])) if diag['levels'] else '—',
            f"{diag['chi2']/n:.3g}" if n and diag['chi2'] is not None else '—',
            str(diag['gcd']) if diag['gcd'] is not None else '—',
            format_charge_number(diag['floor']) if diag['floor'] is not None else '—')


def stacked_points(xs,top,bottom):
    """Keep every measured x; pack close points into symmetric vertical lanes.

    Adjacent pixel groups are not independent bins: even points straddling a
    hypothetical bin boundary share a cluster. Reuse a lane once horizontal
    separation is sufficient. Extremely dense clusters reduce spacing/radius
    rather than clamping a pile of dots to the edges of the plot.
    """
    groups=[]
    for x in sorted(xs):
        if not groups or x-groups[-1][-1]>=12:groups.append([])
        groups[-1].append(x)
    out=[];center=(top+bottom)/2
    for group in groups:
        last=[];assign=[]
        for x in group:
            lane=next((i for i,p in enumerate(last) if x-p>=12),len(last))
            if lane==len(last):last.append(x)
            else:last[lane]=x
            assign.append(lane)
        n=len(last);step=min(12.,max(0.,bottom-top-8)/max(1,n-1))
        radius=max(1,min(4,int(step/2)))
        for x,lane in zip(group,assign):
            out.append((x,round(center+(lane-(n-1)/2)*step),radius))
    return tuple(out)
