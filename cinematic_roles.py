"""Independent cinematic actions and validated, collision-free keyboard bindings."""
STYLES = ('ultima', 'magical', 'oblivion')
ROLES = ('neutral', 'restore', 'random', 'purge', 'visual')
ROLE_LABELS = dict(neutral='Neutralizar', restore='Restaurar carga', random='Carga aleatoria', purge='Purgar cámara', visual='Solo visual')
DEFAULT_ROLES = dict(zip(STYLES, ('neutral', 'restore', 'purge')))
DEFAULT_KEYS = dict(zip(STYLES, ('u', 'shift+m', 'o')))
# These combinations are free in the experimental pages. Never steal a measuring,
# atomizer, field, source, save, or navigation shortcut.
KEYS = ('u', 'shift+m', 'o', 'j', 'k', 'l', 'b', 'h', 'v', 'y', 'z', 'shift+g', 'shift+u', 'shift+o')
SCOPES = ('all', 'ocular')


def preferences(saved=None):
    """Migrate old sessions and repair invalid/duplicate bindings deterministically."""
    saved = saved if isinstance(saved, dict) else {}
    result = {}
    used = set()
    for style in STYLES:
        row = saved.get(style)
        row = row if isinstance(row, dict) else {}
        key = row.get('key', DEFAULT_KEYS[style])
        if key not in KEYS or key in used:
            key = next(k for k in (DEFAULT_KEYS[style], *KEYS) if k not in used)
        used.add(key)
        role = row.get('role')
        scope = row.get('scope')
        result[style] = dict(role=role if role in ROLES else DEFAULT_ROLES[style], key=key,
                             scope=scope if scope in SCOPES else 'all')
    return result


def next_key(config, style):
    used = {row['key'] for name, row in config.items() if name != style}
    i = KEYS.index(config[style]['key'])
    return next(KEYS[(i+n)%len(KEYS)] for n in range(1,len(KEYS)+1) if KEYS[(i+n)%len(KEYS)] not in used)


def key_label(key):
    return key.upper().replace('SHIFT+', 'Mayús+')


def match_key(config, letter, shift=False, forbidden=False):
    if forbidden:return None
    name = ('shift+' if shift else '') + letter.lower()
    return next((style for style in STYLES if config[style]['key'] == name), None)
