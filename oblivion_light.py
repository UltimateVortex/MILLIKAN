"""Paso 48: visual-only rose-magenta illumination for the integrated ocular.

No access to the model, the experimental clock or the cinematic archive.
"""

COLOR = (255, 65, 180)


def _ease(x):
    x = max(0., min(1., x))
    return x*x*(3.-2.*x)


# Independent controls. Percentages are artistic strengths, not physical units.
LEVEL_DEFAULTS = {'drops': 220, 'reticle': 260, 'background': 120, 'spread': 0}
LEVEL_MAX = {'drops': 300, 'reticle': 300, 'background': 300, 'spread': 200}


def normalize_levels(saved):
    saved = saved if isinstance(saved, dict) else {}
    return {k: max(0, min(LEVEL_MAX[k], saved[k]))
            if type(saved.get(k)) is int else v for k,v in LEVEL_DEFAULTS.items()}


def tint_envelope(t):
    # Keep the chroma until the overlay has vanished, not until the feathers fade.
    return _ease((t-2.85)/.15) if 2.85 < t < 4.28 else 0.


def illumination(t):
    """Light envelope: same disappearance boundary as the integrated overlays."""
    return tint_envelope(t)*(1.-_ease((t-3.85)/.43))


def spread_radius(t, setting):
    """Logical pixels; smooth growth after transformation, zero disables halo."""
    if not 2.85 < t < 4.28:return 0.
    return 6.*max(0,min(200,setting))/100*_ease((t-2.85)/.70)


def color_weights(power):
    """Base RGB and per-pass luminance gain for four additive passes."""
    p=max(0.,min(3.,power))
    tint=min(1.,p)
    base=tuple(round(255*(1-.90*tint)) for _ in range(3))
    gain=min(1.,.35*p)
    return base,tuple(round(255*gain*c) for c in (1.,.20,.73))



def drop_tint_envelope(t):
    """Gradual chromatic rise after the feathers transform, no abrupt white flash."""
    return _ease((t-2.85)/.80) if 2.85 < t < 4.28 else 0.


def drop_color_weights(power):
    """Blend the ordinary sprite into violet; add a white core independently."""
    mix=max(0.,min(1.,power/2.))
    neutral=round(255*(1.-mix))
    violet=tuple(round(mix*c) for c in (160,50,255))
    return neutral,violet,round(255*mix)


def illuminated_drops(pg, source, power, centers):
    """Color-only compositing; the original alpha, focus and aperture are unchanged.

    centers: logical (x,y,blur,large) for already drawn visible droplets.
    The small white core lies within the original sprite, not an expanded halo.
    """
    from native_render import raw, NativeSurface
    out=source.copy()
    if power<=0:return out
    dst=raw(out); src=raw(source)
    neutral,violet,white=drop_color_weights(power)
    lum=pg.transform.grayscale(src)
    lum.fill(violet,special_flags=pg.BLEND_RGB_MULT)
    dst.fill((neutral,)*3,special_flags=pg.BLEND_RGB_MULT)
    dst.blit(lum,(0,0),special_flags=pg.BLEND_RGB_ADD)
    core=pg.Surface(src.get_size());core.fill((0,0,0))
    k=source.k if isinstance(source,NativeSurface) else 1.
    ky=source.ky if isinstance(source,NativeSurface) else 1.
    for x,y,blur,large in centers:
        pos=(round(x*k),round(y*ky))
        radius=max(1,round((1.0+.35*large+.20*blur)*k))
        pg.draw.circle(core,(round(white*.42),)*3,pos,max(radius,round(radius*1.5)))
        pg.draw.circle(core,(white,)*3,pos,radius)
    dst.blit(core,(0,0),special_flags=pg.BLEND_RGB_ADD)
    return out

def background_alpha(power, light):
    """Up to 120/255 at maximum setting; modest lamp dependence."""
    return round(40*max(0.,min(3.,power))*(.8+.2*max(0.,min(1.,light))))


def illuminated_copy(pg, source, power):
    """Saturated rose core with luminance gain; original alpha is preserved."""
    from native_render import raw
    out=source.copy()
    if power <= 0:return out
    base, gain=color_weights(power)
    lum=pg.transform.grayscale(raw(source))
    lum.fill(gain,special_flags=pg.BLEND_RGB_MULT)
    dst=raw(out)
    dst.fill(base,special_flags=pg.BLEND_RGB_MULT)
    for _ in range(4):dst.blit(lum,(0,0),special_flags=pg.BLEND_RGB_ADD)
    return out


def halo_layer(pg, source, mask, width, power, opacity):
    """Additive halo from the actual colored, alpha-premultiplied core.

    Expand on a reduced raster, then smoothscale to a soft edge. Never expand
    coordinates/diameters in the model or draw outside the aperture.
    """
    from native_render import raw, NativeSurface
    if width <= 0 or power <= 0 or opacity <= 0:return None
    src=raw(source); w,h=src.get_size()
    k=source.k if isinstance(source,NativeSurface) else 1.
    # Use a premultiplied image so invisible sprite pixels contribute no light.
    # RGB target starts black and intentionally has no alpha channel: SDL's
    # RGB_ADD uses explicit RGB energy, rather than relying on source alpha.
    reduced=(max(1,w//3),max(1,h//3))
    small=pg.transform.smoothscale(src.premul_alpha(),reduced)
    seed=pg.Surface(reduced);seed.fill((0,0,0))
    seed.blit(small,(0,0),special_flags=pg.BLEND_RGB_ADD)
    r=max(1,round(width*k/3))
    expanded=seed.copy()
    for dx,dy in ((r,0),(-r,0),(0,r),(0,-r),(r,r),(-r,r),(r,-r),(-r,-r)):
        expanded.blit(seed,(dx,dy),special_flags=pg.BLEND_RGB_MAX)
    # A second interpolation pass makes the widened outline diffuse.
    soft=pg.transform.smoothscale(expanded,(max(1,reduced[0]//2),max(1,reduced[1]//2)))
    out=pg.transform.smoothscale(soft,(w,h))
    a=round(255*min(1.,power/2)*opacity/255)
    out.fill((a,a,a),special_flags=pg.BLEND_RGB_MULT)
    out.blit(raw(mask),(0,0),special_flags=pg.BLEND_RGB_MULT)
    return NativeSurface(out,pg,source.get_size(),k) if isinstance(source,NativeSurface) else out


def radial_wash(pg, radius):
    """Static soft illumination, clipped to the interior of the ocular."""
    from native_render import surface, Draw
    layer=surface(pg,(2*radius+1,)*2,pg.SRCALPHA)
    draw=Draw(pg)
    # Full per-pixel alpha at center, fading to zero at the aperture edge;
    # the small time-dependent surface alpha supplies the actual strength.
    for r in range(radius-1,0,-1):
        a=round(255*_ease(1-r/radius))
        draw.circle(layer,(*COLOR,a),(radius,radius),r)
    return layer
