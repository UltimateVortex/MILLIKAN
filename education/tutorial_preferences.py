"""Visual guide preferences only; no physical state or action parameters."""
import json
import os
from pathlib import Path

MODES = (('pulse','Latido'), ('halo','Halo'), ('arrow','Flecha'), ('hybrid','Combinado'))
COLORS = {'teal':(121,213,193), 'blue':(134,202,250), 'ice':(201,231,239),
          'gold':(235,179,108), 'white':(231,235,223)}
DEFAULTS = dict(effect='pulse', intensity=50, color='teal', arrows=True)

def normalize(value):
    out=DEFAULTS.copy()
    if not isinstance(value,dict):return out
    for key,choices in [('effect',dict(MODES)),('color',COLORS)]:
        if isinstance(value.get(key),str) and value[key] in choices:out[key]=value[key]
    n=value.get('intensity')
    if type(n) is int:out['intensity']=max(10,min(100,n))
    if type(value.get('arrows')) is bool:out['arrows']=value['arrows']
    return out

def load(path):
    if path is not None:
        try:return normalize(json.loads(Path(path).read_text(encoding='utf-8')))
        except (OSError,ValueError):pass
    return DEFAULTS.copy()

def save(path,value):
    if path is None:return
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(normalize(value),indent=2)+'\n',encoding='utf-8')
    os.replace(tmp,path)
