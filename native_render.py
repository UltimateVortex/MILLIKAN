"""Rasterización independiente de las coordenadas lógicas del laboratorio.

Las superficies de trabajo usan píxeles reales; las operaciones del juego
siguen expresadas en el sistema de 1280x720 (o en coordenadas locales).
No altera pygame globalmente ni importa/reescribe el modelo físico.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache, wraps
from education.hidpi import NativeGuide

_scale = ContextVar('raster_scale', default=1.0)


def raster_scale():
    return _scale.get()


@contextmanager
def rendering(scale):
    token = _scale.set(scale)
    try:
        yield
    finally:
        _scale.reset(token)


def raster_cache(maxsize):
    def decorate(fn):
        @lru_cache(maxsize=maxsize)
        def cached(k,*args,**kwargs):
            with rendering(k):return fn(*args,**kwargs)
        @wraps(fn)
        def call(*args,**kwargs):return cached(raster_scale(),*args,**kwargs)
        call.cache_clear=cached.cache_clear
        call.cache_info=cached.cache_info
        return call
    return decorate


def pixels(size, k):
    return tuple(max(1, round(v*k)) for v in size)


def raw(surface):
    return surface.target if isinstance(surface, NativeSurface) else surface


class NativeSurface(NativeGuide):
    """Vista lógica de una superficie real de SDL. No es un búfer de 720p."""
    def __init__(self, target, pg, logical_size, k=None):
        self.target, self.pg = target, pg
        self.logical_size = tuple(logical_size)
        self.k = target.get_width()/logical_size[0] if k is None else k
        self.ky = target.get_height()/logical_size[1] if k is None else k
        self.clip = pg.Rect((0, 0), logical_size)

    def get_size(self): return self.logical_size
    def get_width(self): return self.logical_size[0]
    def get_height(self): return self.logical_size[1]
    def get_rect(self, **kwargs):
        r = self.pg.Rect((0,0), self.logical_size)
        for key, value in kwargs.items(): setattr(r, key, value)
        return r
    def get_pitch(self): return self.target.get_pitch()
    def copy(self): return NativeSurface(self.target.copy(), self.pg, self.logical_size, self.k)
    def convert(self): return NativeSurface(self.target.convert(), self.pg, self.logical_size, self.k)
    def convert_alpha(self): return NativeSurface(self.target.convert_alpha(), self.pg, self.logical_size, self.k)
    def set_alpha(self, *args): return self.target.set_alpha(*args)
    def get_alpha(self): return self.target.get_alpha()
    def get_at(self, p): return self.target.get_at(self.point(p))
    def set_at(self, p, color): return self.target.set_at(self.point(p),color)
    def fill(self, color, rect=None, special_flags=0):
        return self.target.fill(color, None if rect is None else self.region(rect), special_flags)
    def set_clip(self, r=None):
        super().set_clip(self.get_rect() if r is None else r)
    def subsurface(self, r):
        r = self.pg.Rect(r)
        return NativeSurface(self.target.subsurface(self.region(r)), self.pg, r.size, self.k)

    def _image(self, image):
        if isinstance(image, NativeSurface):
            if abs(image.k-self.k)<1e-8 and abs(image.ky-self.ky)<1e-8:
                return image.target
            logical = image.logical_size
        else:
            logical = image.get_size()
        size = pixels(logical,self.k)
        src = raw(image)
        return src if src.get_size()==size else self.pg.transform.smoothscale(src,size)

    def blit(self, image, dest, area=None, special_flags=0):
        # No usar la caché de imágenes estáticas para capas que cambian cada cuadro.
        pos = dest.topleft if hasattr(dest,'topleft') else dest[:2]
        src = self._image(image)
        region = None if area is None else self.region(area)
        return self.target.blit(src, self.point(pos), region, special_flags)

    def blit_anchor(self, image, logical_anchor, local_anchor, special_flags=0):
        """Hace coincidir los centros incluso con redondeos a medio píxel."""
        src = self._image(image)
        x,y = self.point(logical_anchor)
        u,v = self.point(local_anchor)
        return self.target.blit(src,(x-u,y-v),special_flags=special_flags)

    def native_circle(self, c, p, r, width=0):
        args = (self.target,c,self.point(p),max(1,round(r*self.k)))
        return self.pg.draw.circle(*args, max(1,round(width*self.k))) if width else self.pg.draw.circle(*args)

    def native_polygon(self, c, points, width=0):
        args=(self.target,c,[self.point(p) for p in points])
        return self.pg.draw.polygon(*args,max(1,round(width*self.k))) if width else self.pg.draw.polygon(*args)


def surface(pg, size, flags=0):
    k = raster_scale()
    return pg.Surface(size, flags) if k == 1 else NativeSurface(pg.Surface(pixels(size,k),flags),pg,size,k)


def smoothscale(pg, image, size, dest=None):
    """Redimensiona directamente a la cuadrícula final, no a un intermedio 720p."""
    k = raster_scale()
    if dest is not None:
        return pg.transform.smoothscale(raw(image),raw(dest).get_size(),raw(dest))
    if k == 1:
        return pg.transform.smoothscale(raw(image),size)
    return NativeSurface(pg.transform.smoothscale(raw(image),pixels(size,k)),pg,size,k)


def blit_anchor(target, image, anchor, local, special_flags=0):
    if isinstance(target, NativeSurface):
        return target.blit_anchor(image,anchor,local,special_flags)
    return target.blit(raw(image),(anchor[0]-local[0],anchor[1]-local[1]),special_flags=special_flags)


class Draw:
    """Despacho explícito de primitivas; los destinos normales siguen siendo pygame."""
    def __init__(self, pg): self.pg=pg
    def __getattr__(self, name):
        native = getattr(self.pg.draw,name)
        def paint(s, color, *args, **kwargs):
            if not isinstance(s,NativeSurface): return native(s,color,*args,**kwargs)
            a=list(args)
            def width(i):
                if len(a)>i and a[i]: a[i]=max(1,round(a[i]*s.k))
                if kwargs.get('width'): kwargs['width']=max(1,round(kwargs['width']*s.k))
            if name in ('rect','ellipse','arc'):
                a[0]=s.region(a[0]); width(3 if name=='arc' else 1)
                for key in tuple(kwargs):
                    if key.startswith('border_') and kwargs[key]>0: kwargs[key]=round(kwargs[key]*s.k)
            elif name in ('circle','aacircle'):
                a[0]=s.point(a[0]); a[1]=max(1,round(a[1]*s.k)); width(2)
            elif name in ('line','aaline'):
                a[0]=s.point(a[0]);a[1]=s.point(a[1]);
                if name=='line':width(2)
            elif name in ('lines','aalines'):
                a[1]=[s.point(p) for p in a[1]]
                if name=='lines':width(2)
            elif name=='polygon':
                a[0]=[s.point(p) for p in a[0]];width(1)
            else: raise NotImplementedError('Primitiva nativa: '+name)
            return native(s.target,color,*a,**kwargs)
        return paint
