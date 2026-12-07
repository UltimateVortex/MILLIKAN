"""Physical-time gate for temporary tutorials; UI uses its own wall clock.
No physical state is synthesized here. Each tick must come from Lab.step().
"""
from math import isfinite

class ActionClock:
    def __init__(self, hz):
        if type(hz) is not int or hz <= 0:
            raise ValueError('Frecuencia física inválida.')
        self.hz = hz
        self.mode = 'free'
        self.deadline = None

    @property
    def running(self):
        return self.mode != 'frozen'

    def freeze(self):
        self.mode, self.deadline = 'frozen', None

    def free(self):
        self.mode, self.deadline = 'free', None

    def start(self, tick, seconds):
        if self.mode != 'frozen':
            raise RuntimeError('Congela el reloj antes de iniciar una ventana.')
        if not isfinite(seconds) or seconds <= 0:
            raise ValueError('Duración positiva y finita requerida.')
        count = round(seconds * self.hz)
        if count < 1:
            raise ValueError('Duración inferior a un paso físico.')
        self.mode, self.deadline = 'timed', tick + count

    def after_step(self, tick):
        if self.mode == 'timed' and tick >= self.deadline:
            self.freeze()

    def remaining(self, tick):
        return max(0, self.deadline - tick) / self.hz if self.mode == 'timed' else None
