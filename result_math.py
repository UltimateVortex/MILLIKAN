"""57D: static MathText glyphs + native-resolution numbers, no runtime TeX.
Each token is a cropped 3x transparent image built with MathText (18 pt).
Only presentation; inputs are formatted numbers from the existing result.
"""
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parent/'assets'/'result_math'

@lru_cache(maxsize=96)
def _source(key):
    import pygame as pg
    return pg.image.load(str(ROOT/(key+'.png')))

@lru_cache(maxsize=256)
def _token(key,size,scale,color):
    import pygame as pg
    im=_source(key)
    ratio=size*scale/54
    w,h=(max(1,round(v*ratio)) for v in im.get_size())
    im=pg.transform.smoothscale(im,(w,h))
    im.fill((*color,255),special_flags=pg.BLEND_RGBA_MULT)
    return im

def math_line(surface,parts,x,y,size,color,align='left'):
    """Tokens are ('m',asset-key) or ('n',dynamic text); y is top of line.
    Compose directly on the native target, centering each token vertically.
    """
    if surface is None:return # headless view tests
    import pygame as pg
    from visual import glyph
    scale=getattr(surface,'k',1.0);sy=getattr(surface,'ky',scale)
    target=getattr(surface,'target',surface)
    color=tuple(color)
    images=[_token(value,size,scale,color) if kind=='m' else glyph(str(value),max(1,round(size*scale)),color,'serif') for kind,value in parts]
    gap=max(1,round(3*scale));w=sum(i.get_width() for i in images)+gap*max(0,len(images)-1)
    px=round(x*scale)-(w if align=='right' else w//2 if align=='center' else 0)
    height=max(round(size*1.25*sy),max((i.get_height() for i in images),default=0))
    py=round(y*sy)
    for im in images:
        target.blit(im,(px,py+(height-im.get_height())//2));px+=im.get_width()+gap

def formula(surface,key,x,y,size,color,align='left'):
    math_line(surface,[('m',key)],x,y,size,color,align)

def quantity(surface,key,value,unit,x,y,size,color,align='left'):
    parts=[('m',key),('n',value)]
    if unit and value!='—':parts.append(('m',unit))
    math_line(surface,parts,x,y,size,color,align)


def comparison_number(value,scale,*,signed=False,uncertainty=False):
    """Display only: compact decimals without concealing small nonzero values."""
    import math
    if value is None:return '—'
    v=value*scale
    if not math.isfinite(v):return '—'
    sign='+' if signed else ''
    if v and (abs(v)<(.001 if uncertainty else .0001) or abs(v)>=10000):
        return format(v,sign+('.3g' if uncertainty else '.5g'))
    return format(v if v else 0.,sign+'.4f')
