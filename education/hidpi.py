"""Logical coordinates, native raster target. Used by educational views."""
from .cache import SurfaceCache


def viewport(ww, hh, width=1280, height=720):
    k = min(ww / width, hh / height)
    w, h = max(1, round(width*k)), max(1, round(height*k))
    return w, h, (ww-w)//2, (hh-h)//2, k


def window_size(ww, hh, width=1280, height=720):
    """Keep a 16:9 window inside the desktop with room for its frame/taskbar."""
    ww, hh = ww or width, hh or height
    # Integer multiples of 16:9 avoid a fractional-pixel aspect mismatch.
    units = max(1, min(int(ww*.90)//16, int(hh*.90)//9))
    return 16*units, 9*units


def start_fullscreen(ww, hh):
    """Use the full native desktop on Full HD and larger monitors."""
    return ww >= 1920 and hh >= 1080


class NativeGuide:
    def __init__(self, target, pg):
        self.target, self.pg = target, pg
        self.k = target.get_width()/1280
        self.ky = target.get_height()/720
        self.clip = pg.Rect(0, 0, 1280, 720)

    def point(self, p):
        return round(p[0]*self.k), round(p[1]*self.ky)

    def region(self, r):
        r = self.pg.Rect(r)
        x,y = self.point(r.topleft)
        a,b = self.point(r.bottomright)
        return self.pg.Rect(x,y,max(0,a-x),max(0,b-y))

    def get_clip(self):
        return self.clip.copy()

    def set_clip(self, r):
        self.clip = self.pg.Rect(r)
        self.target.set_clip(self.region(r))

    def native_text(self, glyph, text, x, y, size, color, face, align):
        image = glyph(str(text), max(1,round(size*self.k)), color, face)
        r = image.get_rect()
        p = self.point((x,y))
        if align == 'right': r.topright = p
        elif align == 'center': r.midtop = p
        else: r.topleft = p
        self.target.blit(image,r)

    def native_rect(self,r,c,rad,width):
        self.pg.draw.rect(self.target,c,self.region(r),max(1,round(width*self.k)) if width else 0,border_radius=round(rad*self.k))

    def native_rule(self,a,b,c):
        self.pg.draw.line(self.target,c,self.point(a),self.point(b),max(1,round(self.k)))

    def native_circle(self,c,p,r):
        self.pg.draw.circle(self.target,c,self.point(p),max(1,round(r*self.k)))

    def native_line(self, color, a, b, width=1):
        self.pg.draw.line(self.target,color,self.point(a),self.point(b),max(1,round(width*self.k)))

    def native_polygon(self, color, points):
        self.pg.draw.polygon(self.target,color,[self.point(p) for p in points])

    def native_aalines(self, color, closed, points):
        self.pg.draw.aalines(self.target,color,closed,[self.point(p) for p in points])

    def blit_crop(self, source, crop, view):
        dst=self.region(view)
        key=(source,tuple(crop),dst.size)
        image=_tour_crop.get(key)
        if image is None:
            image=self.pg.transform.smoothscale(source.subsurface(crop),dst.size)
            _tour_crop.clear()
            _tour_crop.put(key,image,source.get_pitch()*source.get_height())
        self.target.blit(image,dst)

    def spotlight(self, view, focus):
        dst=self.region(view); hole=self.region(focus).move(-dst.x,-dst.y)
        key=(dst.size,tuple(hole))
        shade=_tour_shade.get(key)
        if shade is None:
            shade=self.pg.Surface(dst.size,self.pg.SRCALPHA); shade.fill((3,10,13,158))
            shade.fill((0,0,0,0),hole)
            _tour_shade.clear(); _tour_shade[key]=shade
        self.target.blit(shade,dst)

    def blit(self, image, pos):
        self.blit_source(image,pos,image.get_size())

    def blit_source(self, image, pos, logical_size):
        size = (max(1,round(logical_size[0]*self.k)),max(1,round(logical_size[1]*self.ky)))
        self.target.blit(scaled(self.pg,image,size),self.point(pos))

_scaled = SurfaceCache(80 * 1024**2)
_tour_crop = SurfaceCache(32 * 1024**2)
_tour_shade = SurfaceCache(16 * 1024**2)
def scaled(pg,image,size):
    if image.get_size()==size: return image
    key=(pg,image,size)
    result=_scaled.get(key)
    if result is None:
        result=pg.transform.smoothscale(image,size)
        _scaled.put(key,result,image.get_pitch()*image.get_height())
    return result


def circle(pg,s,color,p,r):
    if hasattr(s,'native_circle'): return s.native_circle(color,p,r)
    return pg.draw.circle(s,color,p,r)

def line(pg,s,color,a,b,width=1):
    if hasattr(s,'native_line'): return s.native_line(color,a,b,width)
    return pg.draw.line(s,color,a,b,width)

def polygon(pg,s,color,points):
    if hasattr(s,'native_polygon'): return s.native_polygon(color,points)
    return pg.draw.polygon(s,color,points)

def aalines(pg,s,color,closed,points):
    if hasattr(s,'native_aalines'): return s.native_aalines(color,closed,points)
    return pg.draw.aalines(s,color,closed,points)
