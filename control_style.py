"""Paleta y distribución de controles compartidos; independiente de SDL."""
from functools import lru_cache
from ui_palette import MUTED, INACTIVE, DISABLED

# fondo, borde, texto, fondo de tecla, texto de tecla
PALETTE = {
    'normal': ((32,46,51),(69,90,91),(238,234,217),(20,32,36),MUTED),
    'plain': ((17,29,33),(57,76,77),(224,229,215),(11,21,25),MUTED),
    'on': ((37,70,65),(117,208,190),(237,247,234),(24,52,49),(184,238,222)),
    'primary': ((236,182,110),(248,210,151),(18,29,31),(205,151,84),(18,29,31)),
    'subtab': ((15,25,29),(15,25,29),INACTIVE,(15,25,29),INACTIVE),
    'subtab_on': ((15,25,29),(15,25,29),(117,208,190),(15,25,29),(117,208,190)),
    'segment': ((15,25,29),(15,25,29),INACTIVE,(15,25,29),INACTIVE),
    'segment_on': ((47,69,72),(47,69,72),(238,234,217),(47,69,72),(238,234,217)),
    'disabled': ((23,35,39),(49,64,66),DISABLED,(17,27,31),DISABLED),
}

# Clock: profundidad cromática discreta del nivel temporal neto (claro a oscuro). Conserva el estado
# activo incluso al alcanzar el límite (botón sin interacción, no apagado).
_CLOCK = {}
for _key,_fills,_border,_caption in (
    ('clock_up',((37,73,67),(40,97,89),(42,121,109),(50,143,128)),(117,208,190),(176,245,228)),
    ('clock_down',((57,44,75),(76,51,103),(96,61,130),(120,72,158)),(211,162,239),(239,213,255)),
):
    for _i,_fill in enumerate(reversed(_fills),1):
        # En el turquesa más luminoso, texto oscuro para mantener contraste.
        _text=(13,23,27) if _key=='clock_up' and _i==1 else (255,250,236) if _key=='clock_up' and _i==2 else (238,234,217)
        _CLOCK[f'{_key}_{_i}']=(_fill,_border,_text,(20,32,36),_caption)
PALETTE.update(_CLOCK)

def colors(style, hot=False, locked=False):
    style = 'disabled' if locked and style not in _CLOCK else style if style in PALETTE else 'normal'
    fill, border, text, key_fill, key_text = PALETTE[style]
    if hot and not locked:
        if style not in _CLOCK:fill = tuple(min(255, c+12) for c in fill)
        border = tuple(min(255, c+23) for c in border)
    return fill, border, text, key_fill, key_text


def fit(text, max_width, max_height, size, face, measure, minimum=10):
    """Reduce solo si hace falta. measure devuelve dimensiones lógicas."""
    text = str(text)
    for n in range(size, minimum-1, -1):
        w,h = measure(text,n,face)
        if w <= max_width and h <= max_height:
            return text,n,w,h
    n=minimum
    if measure('…',n,face)[0] > max_width or measure('…',n,face)[1] > max_height:
        return '',n,0,0
    while text and measure(text+'…',n,face)[0] > max_width:
        text=text[:-1]
    text=text.rstrip()+'…'
    w,h=measure(text,n,face)
    return text,n,w,h


def layout(label, shortcut, w, h, style, measure, *, label_size=None):
    """Reserva primero el atajo y centra verticalmente ambos textos."""
    pad = 8 if h<=28 or w<100 else 12
    gap=5
    face='bold' if style=='primary' else 'sans'
    if label_size is None:label_size=13 if h<=28 else 14
    key=None
    right=w-pad
    if shortcut:
        st,ss,sw,sh=fit(shortcut,max(0,min(w//2,right-pad)-8),h-8,11 if h<=28 else 12,'mono',measure)
        if st:
            kw=sw+10; kh=sh+4
            key=(st,ss,right-kw,(h-kh)//2,kw,kh,sh)
            right-=kw+gap
    lt,ls,lw,lh=fit(label,max(0,right-pad),h-6,label_size,face,measure)
    left=(w-lw)//2 if not key and len(str(label))==1 else pad
    return (lt,ls,left,(h-lh)//2,face),key


def value_layout(label, value, w, h, measure):
    """Texto de acción y valor alineado a la derecha, sin cápsula de atajo."""
    pad=8;gap=5
    for size in range(14,9,-1):
        lw,lh=measure(label,size,'sans');vw,vh=measure(value,size,'mono')
        if lw+vw+gap<=w-2*pad and max(lh,vh)<=h-6:
            return (label,size,pad,(h-lh)//2,'sans'),(value,size,w-pad,(h-vh)//2,'mono')
    v,vs,vw,vh=fit(value,w-2*pad,h-6,10,'mono',measure)
    l,ls,lw,lh=fit(label,max(0,w-2*pad-vw-gap),h-6,10,'sans',measure)
    return (l,ls,pad,(h-lh)//2,'sans'),(v,vs,w-pad,(h-vh)//2,'mono')
