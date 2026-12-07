"""Fixed-step scheduler for the SDL millisecond clock (no pygame dependency)."""

# Presentation-time multiplier, not a physical parameter of a drop.
MIN_CLOCK_LEVEL = -4
MAX_CLOCK_LEVEL = 4
MAX_SCALED_FRAME_MS = 500  # prevent huge catch-up bursts on slow hardware


def clock_factor(level):
    return 2.0 ** max(MIN_CLOCK_LEVEL, min(MAX_CLOCK_LEVEL, level))


def shift_clock_level(level, key):
    delta = {'clock_up': 1, 'clock_down': -1, 'clock_reset': -level}[key]
    return max(MIN_CLOCK_LEVEL, min(MAX_CLOCK_LEVEL, level + delta))


class FixedClock:
    def __init__(self, hz, max_frame_ms=250):
        self.hz = hz
        self.max_frame_ms = max_frame_ms
        self.remainder = 0  # units: milliseconds * Hz; 1000 units per tick
        self.target = None

    def reset(self):
        self.remainder = 0
        self.target = None

    def advance(self, frame_ms, previous, current, step, *, rate=1.0):
        """Only count time if the same active simulation spans the frame.

        current() returns its identity or None; recheck after every step.
        The caller invalidates previous if an event interrupts the frame.
        """
        target = current()
        if target is None or target is not previous:
            self.reset()
            return 0
        if self.target is not target:
            self.reset()
            self.target = target
        # Multiply elapsed wall time, never the integration step DT.
        # Powers of two are represented exactly, including fractional rates.
        elapsed = min(max(0, frame_ms), self.max_frame_ms) * rate
        if rate > 1:
            elapsed = min(elapsed, MAX_SCALED_FRAME_MS)
        self.remainder += elapsed * self.hz
        count = 0
        while self.remainder >= 1000:
            self.remainder -= 1000
            step()
            count += 1
            if current() is not target:
                self.reset()
                break
        return count
