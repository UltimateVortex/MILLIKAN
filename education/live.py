"""Temporary demonstration state; never owns a persistent session path."""
from physics import Lab

SEED = 8210
BLOCKED = frozenset(('save','export','export_figure','figure_save','figure_bundle','folder','tracker','choose','sessions','new','demo','guided','reference','audio','ambient','menu_music'))

class LiveSession:
    def __init__(self):
        self.previous = None

    @property
    def active(self):
        return self.previous is not None

    def begin(self, app, fresh):
        if self.active:
            raise RuntimeError('Demostración ya activa.')
        self.previous = {key: (key in vars(app), vars(app).get(key)) for key in fresh}
        vars(app).update(fresh)

    def reset(self, app, fresh):
        if not self.active or set(fresh) != set(self.previous):
            raise RuntimeError('Estado de demostración incompatible.')
        vars(app).update(fresh)

    def end(self, app):
        if not self.active:
            return
        for key, (exists, value) in self.previous.items():
            if exists:
                setattr(app, key, value)
            else:
                vars(app).pop(key, None)
        self.previous = None


def demo_lab():
    return Lab(SEED, False)


def blocked(key):
    return (key in BLOCKED if isinstance(key, str) else
            isinstance(key, tuple) and bool(key) and key[0] == 'load')
