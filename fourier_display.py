"""61A: presentation-only selectors; no spectrum or data mutation."""
COMPONENTS=('mod','re','im')

def visible_components(app):
    value=getattr(app,'fourier_visible_components',None)
    if value is None:return ('re','im') if getattr(app,'fourier_components',False) else ('mod',)
    return tuple(k for k in COMPONENTS if k in value) or ('mod',)

def toggle_component(current,key):
    if key not in COMPONENTS:return current
    active=set(current)
    if key in active:
        if len(active)>1:active.remove(key)
    else:active.add(key)
    return tuple(k for k in COMPONENTS if k in active)

def axis_buttons(app,delta,x,y,w,h):
    half=(w-4)//2
    app.button('fourier_axis_f','Frecuencia',x,y,half,h,'normal' if delta else 'on',center_label=True)
    app.button('fourier_axis_delta','Separación',x+half+4,y,w-half-4,h,'on' if delta else 'normal',center_label=True)
