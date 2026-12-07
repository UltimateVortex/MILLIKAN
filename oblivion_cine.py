"""46N: validated frame archive and tick-indexed ocular movie; no production dependencies."""
import hashlib
import io
import json
import struct
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / 'assets' / 'oblivion_cine' / 'oblivion_cine.zip'
AUDIO = ROOT / 'assets' / 'oblivion.wav'
FPS, COUNT, HZ = 30, 225, 120
BUDGET = 32 * 1024**2
PROFILES = {'draft': (480,270), 'balanced': (960,540), 'high': (1440,810), 'full': (1920,1080)}


def availability(renderer, status, error, package_present):
    """Explain the effective renderer rather than silently reporting Auto as Cine."""
    if renderer=='original':return 'Oblivion · Original seleccionado'
    if error:return 'Oblivion · Original (paquete Cine no válido)'
    if not package_present:return 'Oblivion · Original (paquete Cine no instalado)'
    if status.startswith('Cine'):return 'Oblivion · '+status
    return 'Oblivion · paquete Cine presente; se verificará al activar'


def frame_index(tick):
    """The model tick is authoritative; never advance independently of audio/physics."""
    return min(COUNT, max(1, int(tick)*FPS//HZ+1))


def frame_path(i):
    return f'frames/shot_{"a" if i<=129 else "b"}_{i:04}.png'


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CinePackage:
    def __init__(self, path=PACKAGE, audio=AUDIO):
        self.path=Path(path)
        self._reader=None
        self._signature=self.signature()
        self.opens=0
        with zipfile.ZipFile(self.path) as z:
            infos=z.infolist(); names={i.filename:i for i in infos}
            expected={'manifest.json','audio/oblivion.wav',*(frame_path(i) for i in range(1,COUNT+1))}
            if len(infos)!=len(expected) or set(names)!=expected:
                raise ValueError('Paquete Cine incompleto o con entradas inesperadas')
            if names['manifest.json'].file_size>256*1024 or names['audio/oblivion.wav'].file_size>4*1024**2:
                raise ValueError('Metadatos Cine demasiado grandes')
            m=json.loads(z.read('manifest.json'))
            if not isinstance(m,dict):raise ValueError('Manifiesto Cine inválido')
            checks={'schema':1,'fps':FPS,'frame_count':COUNT,'duration':7.5,'shot_b_first':130,
                    'purge_frame':178,'purge_time':5.9,'alpha':'straight','audio':'audio/oblivion.wav'}
            if any(m.get(k)!=v for k,v in checks.items()):raise ValueError('Línea temporal Cine incompatible')
            size=PROFILES.get(m.get('profile'))
            if size is None or size!=(m.get('width'),m.get('height')):raise ValueError('Resolución Cine incompatible')
            self.size=size;self.profile=m['profile']
            if sha(z.read(m['audio']))!=m.get('audio_sha256') or sha(Path(audio).read_bytes())!=m['audio_sha256']:
                raise ValueError('El audio Cine no coincide con Oblivion')
            frames=m.get('frames')
            if not isinstance(frames,list) or len(frames)!=COUNT:raise ValueError('Lista Cine incompleta')
            self.hashes={}
            for i,f in enumerate(frames,1):
                name=frame_path(i)
                if not isinstance(f,dict) or f.get('frame')!=i or f.get('path')!=name:
                    raise ValueError('Orden de fotogramas Cine inválido')
                digest=f.get('sha256')
                if not isinstance(digest,str) or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
                    raise ValueError('Huella Cine inválida')
                if not 33<=names[name].file_size<=size[0]*size[1]*4+1024**2:
                    raise ValueError('Tamaño PNG Cine inválido')
                self.hashes[i]=digest

    def signature(self):
        st=self.path.stat()
        return st.st_size,st.st_mtime_ns,st.st_ctime_ns,st.st_ino

    def close(self):
        """Release the ZIP handle when playback ends; reopening remains lazy."""
        if self._reader is not None:
            self._reader.close()
            self._reader=None

    def read(self,i):
        if not 1<=i<=COUNT:raise ValueError('Fotograma Cine fuera de rango')
        name=frame_path(i)
        try:
            if self.signature()!=self._signature:
                raise ValueError('Paquete Cine modificado; volver a activar Oblivion')
            if self._reader is None:
                self._reader=zipfile.ZipFile(self.path)
                self.opens+=1
            z=self._reader
            if z.getinfo(name).file_size>self.size[0]*self.size[1]*4+1024**2:
                raise ValueError('PNG Cine demasiado grande')
            data=z.read(name)
            if sha(data)!=self.hashes[i]:raise ValueError(f'SHA-256 incorrecto: {name}')
            if (len(data)<33 or data[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR' or
                struct.unpack('>II',data[16:24])!=self.size or data[24:26]!=b'\x08\x06'):
                raise ValueError(f'PNG RGBA incompatible: {name}')
            return data
        except Exception:
            self.close()
            raise


class CineFX:
    """Decode at most one requested frame on a cache miss; crop centrally to ocular."""
    def __init__(self, package, radius):
        import pygame as pg
        from native_render import surface,raw,NativeSurface
        from oblivion_cache import RasterCache
        self.pg=pg;self.package=package;self.radius=radius
        self.logical_size=(2*radius+1,)*2
        prototype=surface(pg,self.logical_size,pg.SRCALPHA)
        self.native=isinstance(prototype,NativeSurface)
        self.k=prototype.k if self.native else 1.0
        self.size=raw(prototype).get_size()
        self.mask=pg.Surface(self.size,pg.SRCALPHA)
        center=tuple(n//2 for n in self.size)
        pg.draw.circle(self.mask,(255,255,255,255),center,min(self.size)//2-1)
        self._last=None;self.layer=None
        self.decode_count=0;self.decode_last_ms=0.;self.decode_max_ms=0.
        self.skipped_indices=0
        self.read_last_ms=0.;self.read_max_ms=0.
        # Keep the verified flash outside the LRU, but inside the same memory budget.
        self.flash=self._decode(178)
        self.flash_bytes=self.flash.get_pitch()*self.flash.get_height()
        if 2*self.flash_bytes>BUDGET:
            raise ValueError('Ocular demasiado grande para la caché Cine')
        self.cache=RasterCache(BUDGET-self.flash_bytes)
        self.prepared=min(4,max(1,self.cache.budget//self.flash_bytes))
        for i in range(1,self.prepared+1):self.cache.get((i,),self._decode)

    def _decode(self,i):
        start=time.perf_counter()
        pg=self.pg
        data=self.package.read(i)
        self.read_last_ms=(time.perf_counter()-start)*1000
        self.read_max_ms=max(self.read_max_ms,self.read_last_ms)
        im=pg.image.load(io.BytesIO(data),'frame.png').convert_alpha()
        if im.get_size()!=self.package.size:raise ValueError('Tamaño decodificado inválido')
        if i==178:
            # The maximum flash is a physical synchronization boundary.
            # Validate the original full frame, not just the cropped area.
            pixels=pg.image.tostring(im,"RGBA")
            if pixels.count(b"\xff")!=len(pixels):raise ValueError('Fotograma de purga no blanco')
        w,h=im.get_size();n=min(w,h)
        cropped=im.subsurface(((w-n)//2,(h-n)//2,n,n))
        dst=pg.transform.smoothscale(cropped,self.size)
        dst.blit(self.mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        self.decode_last_ms=(time.perf_counter()-start)*1000
        self.decode_max_ms=max(self.decode_max_ms,self.decode_last_ms)
        self.decode_count+=1
        return dst

    def render(self,t):
        from native_render import NativeSurface
        if not 0<=t<7.5:
            self.package.close()
            return None
        i=frame_index(round(t*HZ))
        if self._last!=i:
            if self._last is not None:
                if i<self._last:self.skipped_indices=0
                else:self.skipped_indices+=max(0,i-self._last-1)
            dst=self.flash if i==178 else self.cache.get((i,),self._decode)
            self.layer=NativeSurface(dst,self.pg,self.logical_size,self.k) if self.native else dst
            self._last=i
        return self.layer

    def cache_bytes(self):return self.flash_bytes+self.cache.bytes

    def diagnostics(self):
        return (('Cine · PNG último / máximo',f'{self.decode_last_ms:.1f} / {self.decode_max_ms:.1f} ms'),
                ('Cine · lectura / máximo',f'{self.read_last_ms:.1f} / {self.read_max_ms:.1f} ms'),
                ('Cine · aperturas ZIP',str(self.package.opens)),
                ('Cine · PNG decodificados',str(self.decode_count)),
                ('Cine · índices omitidos',str(self.skipped_indices)))
