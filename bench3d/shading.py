"""Lightweight, purely visual refinements; geometry stays in millimetres."""
import numpy as np

# (specular strength, exponent, metallic tint). Art-directed, not measured BRDFs.
FINISH = {
    'silver': (.46, 48., .75), 'white': (.14, 28., 0.),
    'graphite': (.16, 34., .12), 'black': (.075, 22., 0.),
    'rubber': (.025, 12., 0.), 'gasket': (.035, 14., 0.),
    'glass': (.54, 75., 0.), 'lens': (.60, 80., .08),
    'oil': (.12, 24., 0.), 'aerosol': (.27, 38., 0.), 'air': (.12, 24., 0.),
    'gray': (.18, 35., .2), 'floor': (0., 12., 0.),
    'red': (.10, 24., 0.), 'terminalBlue': (.10, 24., 0.),
}
DEFAULT_FINISH = (.10, 25., 0.)

def smooth_normals(data, crease_deg=35.):
    """Average coincident corner normals only within the crease threshold.

    The input is a triangle soup of xyz + normal. Deduplicate normal directions
    at each position so triangulation does not bias the average. No vertex moves.
    """
    result = data.copy()
    if not len(data): return result
    pos = np.round(data[:, :3].astype('f8'), 4)
    _, inverse = np.unique(pos, axis=0, return_inverse=True)
    order = np.argsort(inverse, kind='stable')
    bounds = np.r_[0, np.flatnonzero(np.diff(inverse[order])) + 1, len(order)]
    threshold = np.cos(np.deg2rad(crease_deg))
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        idx = order[lo:hi]
        if len(idx) < 2: continue
        ns = data[idx, 3:].astype('f8')
        lengths = np.linalg.norm(ns, axis=1)
        valid = lengths > 1e-8
        if not valid.any(): continue
        ns = ns[valid] / lengths[valid, None]
        unique = np.unique(np.round(ns, 5), axis=0)
        unique /= np.linalg.norm(unique, axis=1, keepdims=True)
        if len(unique) == 1: continue
        weights = (ns @ unique.T >= threshold)
        avg = weights @ unique
        avg /= np.maximum(np.linalg.norm(avg, axis=1, keepdims=True), 1e-12)
        result[idx[valid], 3:] = avg
    return result
