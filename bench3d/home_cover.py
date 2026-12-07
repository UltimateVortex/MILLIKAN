"""Menu-only cover: live render by default, optional static cover and feathered edges."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COVER_BG = (13,23,27)


def cover_kind(enabled, rendered, animated=True):
    if not enabled:return 'classic'
    if not animated:return 'static'
    return 'live' if rendered else 'loading'


class HomeCover:
    def __init__(self):
        self.sources = {}
        self.scaled = {}
        self.size = None
        self.classic_source = None

    def resize(self, size):
        if self.size != size:
            self.size = size
            self.scaled.clear()

    def asset(self, pg, name, size):
        self.resize(size)
        if name not in self.sources:
            self.sources[name] = pg.image.load(str(ROOT / name)).convert_alpha()
        if name not in self.scaled:
            self.scaled[name] = pg.transform.smoothscale(self.sources[name], size)
        return self.scaled[name]

    def draw(self, app, pg, destination, classic, animate=True, now=None):
        # The render controller decides if a graphics failure requires fallback.
        b = app.bench3d
        animated = b.cover_animated
        rendered = b.draw_cover(app, pg, destination, animate=animate, now=now) if animated and b.enabled else False
        mode = cover_kind(b.enabled, rendered, animated)
        size = destination.get_size()
        if mode == 'classic':
            self.resize(size)
            if self.classic_source is not classic or 'classic' not in self.scaled:
                self.classic_source = classic
                self.scaled['classic'] = pg.transform.smoothscale(classic, size)
            destination.blit(self.scaled['classic'], (0,0))
        elif mode == 'static':
            destination.blit(self.asset(pg, 'cover_initial.png', size), (0,0))
        elif mode == 'loading':
            destination.fill(COVER_BG)
        destination.blit(self.asset(pg, 'cover_edge.png', size), (0,0))
        return mode
