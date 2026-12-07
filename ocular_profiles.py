"""Preferencias puramente visuales. No importan el modelo físico ni SDL."""
import math

LABELS = {
    'classic':'Clásico',
    'refined':'Refinado',
    'microscopy':'Microscopía',
    'spectral':'Espectral',
    'nocturnal':'Nocturno',
    'thermal':'Térmico',
}
DESCRIPTIONS = {
    'classic':'Apariencia original y controles familiares.',
    'refined':'Halo cálido, luz suave y retícula más contrastada.',
    'microscopy':'Campo oscuro estilizado, gotas compactas y viñeteado.',
    'spectral':'Filtro cian con aire instrumental, inspirado en miras ópticas modernas.',
    'nocturnal':'Versión azul-violeta más cinematográfica y de bajo brillo ambiental.',
    'thermal':'Paleta térmica magenta/naranja con gotas tipo foco y alto contraste.',
}
OPTIONS = {'glow':'Resplandor de las gotas','illumination':'Iluminación del campo',
           'vignette':'Viñeteado periférico','blur':'Desenfoque suave','reticle':'Retícula de alto contraste'}
DEFAULTS = {
    'classic':(False,False,False,False,False),
    'refined':(True,True,False,True,True),
    'microscopy':(True,True,True,True,False),
    'spectral':(True,True,True,True,True),
    'nocturnal':(True,True,True,True,True),
    'thermal':(True,True,True,True,True),
}
RETICLE_ADDS = {
    'classic':(19,21,19,0),
    'refined':(19,21,19,0),
    'microscopy':(8,16,14,0),
    'spectral':(0,30,32,0),
    'nocturnal':(10,8,34,0),
    'thermal':(30,4,22,0),
}
VIGNETTE_STRENGTH = {
    'classic':0.48,
    'refined':0.44,
    'microscopy':0.50,
    'spectral':0.42,
    'nocturnal':0.58,
    'thermal':0.54,
}


# Neutral values reproduce the previous renderer. Each profile owns its levels.
LEVELS = {
    'color': ('Intensidad cromática',100),
    'background': ('Luminosidad del fondo',300),
    'drops': ('Resplandor de gotas',300),
    'grid': ('Contraste de retícula',300),
    'edge': ('Viñeteado',100),
    'reflection': ('Reflejos de lente',100),
    'fringe': ('Borde cromático',100),
    'softness': ('Amplitud del desenfoque',200),
}
NEUTRAL = (100,100,100,100,100,0,0,100)

def default_levels(style):
    values=dict(zip(LEVELS,NEUTRAL))
    values['reflection'],values['fringe']={
        'spectral':(30,20),'nocturnal':(20,15),'thermal':(10,0)
    }.get(style,(0,0))
    return values

def level_value(key,value,fallback):
    if type(value) not in (int,float) or (type(value) is float and not math.isfinite(value)):return fallback
    return max(0,min(LEVELS[key][1],round(value)))

def scaled_rgb(rgb,percent):
    return tuple(max(0,min(255,round(c*percent/100))) for c in rgb)

def adjustable_field(z,rho,style,illumination,vignette,color,background,edge):
    original=field_color(z,rho,'classic',False,False)
    colored=field_color(z,rho,style,illumination,False)
    base=_mix(original,colored,color/100)
    if vignette:
        gain=1-VIGNETTE_STRENGTH.get(style,.48)*(edge/100)*max(0.,min(1.,(rho-.48)/.52))**2
        base=tuple(round(c*gain) for c in base)
    return scaled_rgb(base,background)

def optical_blur(blur,softness):
    # Visual radius only: never alters Lab.focus or coordinates.
    return max(0,min(14,round(blur*softness/100)))

def adjustable_spot(rho,style,color):
    return _mix((255,235,195),spot_rgb(rho,style),color/100)

LENS_COLORS={'classic':(200,220,210),'refined':(220,211,175),
             'microscopy':(174,208,211),'spectral':(97,247,226),
             'nocturnal':(157,158,255),'thermal':(247,125,213)}


def _rgb(a,b,c):
    return (round(a), round(b), round(c))


def _mix(a,b,t):
    t=max(0.,min(1.,t))
    return tuple(round(x + (y-x)*t) for x,y in zip(a,b))


class OcularProfiles:
    def __init__(self, saved=None):
        saved = saved if isinstance(saved,dict) else {}
        active = saved.get('active')
        self.active = active if isinstance(active,str) and active in LABELS else 'classic'
        profiles = saved.get('profiles')
        profiles = profiles if isinstance(profiles,dict) else {}
        self.profiles = {}
        self.levels = {}
        stored_levels=saved.get('levels')
        stored_levels=stored_levels if isinstance(stored_levels,dict) else {}
        for name, values in DEFAULTS.items():
            row = profiles.get(name)
            row = row if isinstance(row,dict) else {}
            self.profiles[name] = {k:row[k] if type(row.get(k)) is bool else v for k,v in zip(OPTIONS,values)}
            defaults=default_levels(name)
            levels=stored_levels.get(name)
            levels=levels if isinstance(levels,dict) else {}
            self.levels[name]={k:level_value(k,levels.get(k),v) for k,v in defaults.items()}
    def select(self,name):
        if name in LABELS:self.active=name
    def toggle(self,key):
        if key in OPTIONS:self.profiles[self.active][key]=not self.profiles[self.active][key]
    def reset(self):
        self.profiles[self.active]=dict(zip(OPTIONS,DEFAULTS[self.active]))
        self.reset_levels()
    def reset_levels(self):self.levels[self.active]=default_levels(self.active)
    def set_level(self,key,value):
        if key in LEVELS:self.levels[self.active][key]=level_value(key,value,self.levels[self.active][key])
    def render_levels(self,enabled=True):
        return dict(self.levels[self.active]) if enabled else dict(zip(LEVELS,NEUTRAL))
    def original(self):
        self.active='classic';self.reset()
    def on(self,key):return self.profiles[self.active][key]
    def export(self):
        return {'active':self.active,'profiles':{k:dict(v) for k,v in self.profiles.items()},'levels':{k:dict(v) for k,v in self.levels.items()}}
    def appearance(self, enabled=True):
        return tuple(self.on(k) and enabled for k in OPTIONS)


def reticle_add(style):
    return RETICLE_ADDS.get(style, RETICLE_ADDS['refined'])


def field_color(z, rho, style, illumination, vignette):
    """z: gradiente original; rho: radio normalizado. Sin cambios de escala."""
    if style == 'microscopy':
        base = _rgb(3+5*z, 6+7*z, 9+9*z) if illumination else _rgb(6+6*z, 10+9*z, 14+10*z)
    elif style == 'spectral':
        base = _rgb(5+7*z, 27+42*z, 30+52*z) if illumination else _rgb(5+4*z, 17+16*z, 20+18*z)
    elif style == 'nocturnal':
        base = _rgb(8+10*z, 10+12*z, 25+38*z) if illumination else _rgb(6+5*z, 8+8*z, 18+19*z)
    elif style == 'thermal':
        base = _rgb(16+22*z, 4+6*z, 24+34*z) if illumination else _rgb(10+10*z, 4+4*z, 16+22*z)
    elif style == 'refined':
        base = _rgb(8+15*z, 16+19*z, 21+20*z) if illumination else _rgb(7+8*z, 15+14*z, 20+12*z)
    else:
        base = _rgb(7+8*z, 15+14*z, 20+12*z)
    if vignette:
        strength = VIGNETTE_STRENGTH.get(style, 0.48)
        gain=1-strength*max(0.,min(1.,(rho-.48)/.52))**2
        base=tuple(round(c*gain) for c in base)
    return base


def spot_alpha(rho, strength, blur, style):
    """PSF estilizada centrada, no es una reconstrucción óptica calibrada."""
    peak= min(255, 248*strength)/(1+.19*blur)
    if style=='microscopy':
        return round(peak*(.89*math.exp(-5*rho*rho)+.11*math.exp(-.9*rho*rho)))
    if style=='spectral':
        return round(peak*(.78*math.exp(-4.5*rho*rho)+.22*math.exp(-1.15*rho*rho)))
    if style=='nocturnal':
        return round(peak*(.67*math.exp(-3.2*rho*rho)+.33*math.exp(-.7*rho*rho)))
    if style=='thermal':
        return round(peak*(.60*math.exp(-2.8*rho*rho)+.40*math.exp(-.58*rho*rho)))
    return round(peak*(.72*math.exp(-3.8*rho*rho)+.28*math.exp(-.8*rho*rho)))


def spot_rgb(rho, style):
    rho=max(0., min(1.35, rho))
    if style=='microscopy':
        return _mix((252,247,232),(214,230,226),min(1.,rho))
    if style=='spectral':
        if rho < .38:return _mix((240,255,250),(175,255,242),rho/.38)
        return _mix((175,255,242),(92,226,210),min(1.,(rho-.38)/.82))
    if style=='nocturnal':
        if rho < .35:return _mix((236,231,255),(191,176,255),rho/.35)
        return _mix((191,176,255),(110,111,244),min(1.,(rho-.35)/.85))
    if style=='thermal':
        if rho < .18:return _mix((255,252,238),(255,236,164),rho/.18)
        if rho < .42:return _mix((255,236,164),(255,184,88),(rho-.18)/.24)
        if rho < .72:return _mix((255,184,88),(255,110,108),(rho-.42)/.30)
        return _mix((255,110,108),(244,84,224),min(1.,(rho-.72)/.63))
    return (248,244,226) if style=='classic' else (255,235,195)
