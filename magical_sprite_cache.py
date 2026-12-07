"""Deterministic procedural sprite cache: small static volumes, not animation frames."""
from functools import lru_cache
from pathlib import Path
import zlib

SPRITES = tuple((name, 192 if name.startswith('cloud') else 256)
                for name in ('glow', 'core', 'whiteout', *(f'cloud{i}' for i in range(6))))
CACHE = Path(__file__).resolve().parent / 'assets' / 'magical_procedural.rgba.zlib'


def generate_cache():
    from magical_scene import sprite_pixels
    return zlib.compress(b''.join(sprite_pixels(name, n) for name, n in SPRITES), 9)


@lru_cache(maxsize=1)
def load_sprites():
    """Decode once across resolution changes. No per-pixel Python loop at launch."""
    try:
        data = zlib.decompress(CACHE.read_bytes())
    except FileNotFoundError:
        # Development checkout without generated assets; distribution includes cache.
        data = zlib.decompress(generate_cache())
    if len(data) != sum(n*n*4 for _, n in SPRITES):
        raise ValueError('Caché de texturas de Magical incompleta.')
    result = {}
    offset = 0
    for name, n in SPRITES:
        end = offset + n*n*4
        result[name] = (n, data[offset:end])
        offset = end
    return result


def source_bytes(name):
    return load_sprites()[name]
