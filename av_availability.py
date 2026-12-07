"""Presence of optional audiovisual resources; no rendering or state changes."""
from pathlib import Path


def available(feature, *, root, home=None, variant=None):
    """Check required files, not their contents or runtime decoder capability."""
    root=Path(root)
    if feature=='magical_atlas':
        files=('assets/magical38b/whiteout.png',)+tuple(f'assets/magical38b/page_{i:02}.png' for i in range(6))
    else:raise ValueError('Capacidad audiovisual desconocida: '+feature)
    return all((root/name).is_file() for name in files)
