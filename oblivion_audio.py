"""Audio transport for Oblivion, slaved to the saved cinematic clock."""


def pcm_offset(seconds, rate, sample_bits, channels, size):
    """Offset in the mixer format, rounded to a complete interleaved frame."""
    frame_bytes = abs(sample_bits) // 8 * channels
    if rate <= 0 or frame_bytes <= 0:
        raise ValueError('Formato PCM inválido')
    return min(size // frame_bytes, max(0, round(seconds * rate))) * frame_bytes


class OblivionAudioClock:
    """One playback segment per pulse. Resume/seek from the current age, not zero.

    A large wall-clock mismatch (e.g. a stalled render) restarts the remaining
    PCM segment. Normal mixer buffering is deliberately tolerated.
    """
    tolerance = .18

    def __init__(self, key='oblivion'):
        self.key = key
        self.pulse = None
        self.age = self.wall = 0.

    def stop(self, stop):
        if self.pulse is not None:
            stop(self.key)
        self.pulse = None

    def sync(self, pulse, seconds, running, now, play_from, stop):
        if pulse is None or not running:
            self.stop(stop)
            return
        if (pulse is not self.pulse or
                abs((seconds - self.age) - (now - self.wall)) > self.tolerance):
            self.stop(stop)
            play_from(self.key, seconds)
            self.pulse, self.age, self.wall = pulse, seconds, now
