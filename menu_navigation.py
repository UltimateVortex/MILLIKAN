"""Navegación de menús y versión de distribución; sin dependencias SDL."""
import json
import re


def installed_version(root):
    """Etiqueta del manifiesto instalado, no una verificación de integridad."""
    try:
        manifest=json.loads((root/'MANIFIESTO_SHA256.json').read_text(encoding='utf-8-sig'))
        if not isinstance(manifest,dict):return 'Versión desconocida'
        versions=[]
        for name in manifest:
            m=re.fullmatch(r'CAMBIOS_PASO(\d+)([A-Z]*)(\d*)\.md',name)
            if m:versions.append((int(m[1]),m[2],int(m[3] or 0)))
        if versions:
            n,letters,sub=max(versions)
            return f'Paso {n}{letters}{sub or ""}'
    except (OSError,ValueError,TypeError):pass
    return 'Versión desconocida'


def ordered_keys(buttons, controls, sliders):
    """Solo zonas de controles dibujados y habilitados; sin puntos de la escena."""
    result=[]
    for rect,key in sorted(buttons,key=lambda pair:(pair[0].y,pair[0].x)):
        if (key in controls or key in sliders) and key not in result:
            result.append(key)
    return result


def next_key(keys,current,direction):
    if not keys:return None
    if current not in keys:return keys[0 if direction>0 else -1]
    return keys[(keys.index(current)+direction)%len(keys)]


def adjusted_fraction(value,direction,shift=False):
    return max(0.,min(1.,value+direction*(.05 if shift else .01)))
