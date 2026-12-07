"""Inspection of one recorded segment, independent of rendering and selection."""
from statistics import fmean
from physics import HZ, regress
from errors import UserError
from tracking import segment_slopes
from reading_analysis import display_points, plot_bounds


def segment_trajectory(rows, fit=None):
    if not rows:return None
    start=rows[0]
    points=[((r[0]-start[0])/HZ,(r[3]-start[3])*1e6) for r in rows]
    # The strict tracking validator, not an arbitrary curve, authorizes a fit.
    if fit is None:
        fit=next(segment_slopes(rows),None)
    result=dict(points=points,fit=[],residuals=None,rms_um=None,vy=None,count=len(rows))
    if fit is None or fit[2]<4:return result
    try:v,rms=regress([(t,y*1e-6) for t,y in points])
    except UserError:return result
    v*=1e6
    b=fmean(y for t,y in points)-v*fmean(t for t,y in points)
    result.update(fit=[(0.,b),(points[-1][0],b+v*points[-1][0])],
                  residuals=[(t,y-b-v*t) for t,y in points],rms_um=rms*1e6,vy=v)
    return result
