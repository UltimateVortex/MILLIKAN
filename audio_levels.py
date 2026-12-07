"""User-wide mixer preferences. Values are percentages of the original mix."""
import json
import math
import os
from pathlib import Path
import tempfile

CONTROLS = (
    ('master', 'Volumen general'), ('music', 'Música del menú'),
    ('cinematics', 'Todas las cinemáticas'), ('buttons', 'Botones y navegación'),
    ('ultima', 'Ultima'), ('magical', 'Magical'),
    ('oblivion', 'Oblivion'), ('apparatus', 'Sonidos del aparato'),
    ('ambient', 'Ambiente del laboratorio'), ('feedback', 'Mediciones y avisos'),
)
DEFAULTS = dict.fromkeys((key for key, _ in CONTROLS), 100)
BASE = {'cambiar_de_opcion': .26, 'oprimir': .42, 'tubo_x': .36, 'music': .34}
CINEMATICS = frozenset(('ultima', 'magical', 'oblivion'))
BUTTONS = frozenset(('cambiar_de_opcion', 'oprimir'))
APPARATUS = frozenset(('aspirate', 'spray', 'relay', 'shutter', 'tubo_x', 'ion'))


def normalize(raw):
    raw = raw if isinstance(raw, dict) else {}
    return {key: max(0, min(100, round(raw[key])))
            if type(raw.get(key)) is int or (type(raw.get(key)) is float and math.isfinite(raw[key])) else default
            for key, default in DEFAULTS.items()}


def category(key):
    if key in ('clock_cinema', 'clock_down_cinema'): return 'cinematics'
    if key in CINEMATICS: return key
    if key == 'music': return 'music'
    if key in BUTTONS: return 'buttons'
    if key == 'room': return 'ambient'
    if key in APPARATUS or key.startswith('campo_'): return 'apparatus'
    return 'feedback'


def gain(key, levels):
    cat = category(key)
    value = BASE.get(key, 1.) * levels['master']/100 * levels[cat]/100
    if cat in CINEMATICS: value *= levels['cinematics']/100
    return value


def load(path):
    try:
        return normalize(json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return DEFAULTS.copy()


def save(path, levels):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(normalize(levels), f, indent=2)
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists(): temp.unlink()
