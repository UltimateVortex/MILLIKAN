from pathlib import Path
import time
from array import array
import pygame as pg
from oblivion_audio import OblivionAudioClock, pcm_offset
from audio_levels import DEFAULTS, gain, load, save
def amplified_room_pcm(data):
    """Bounded gain for quiet signed-16-bit mixer PCM; never clips or attenuates."""
    samples=array('h');samples.frombytes(data)
    peak=max((abs(v) for v in samples),default=0)
    if not peak:return data
    factor=max(1.,min(8.,(.35*32767)/peak))
    if factor==1.:return data
    return array('h',(round(v*factor) for v in samples)).tobytes()

class Audio:
    def __init__(self,base,preferences=None,allowed=None):
        self.volume_path=Path(preferences) if preferences is not None else None
        self.volumes=load(self.volume_path) if self.volume_path is not None else DEFAULTS.copy()
        self.volume_error=False
        self.on=True;self.ambience=False;self.sounds={};self.channels={}
        self.field_band=None
        self.channel_sounds={}
        self.oblivion_clock=OblivionAudioClock()
        self.cinematic_clocks={key:OblivionAudioClock(key) for key in ('ultima','magical')}
        self.music_enabled=allowed is None
        self.menu_playing=False
        self.music_file=Path(base)/'menu_theme.mp3' if allowed is None else None
        self.music_loaded=False
        self.music_exit=None
        self.tube_playing=False
        self.room_playing=False
        try:
            if not pg.mixer.get_init():pg.mixer.init(44100,-16,2,512)
            pg.mixer.set_reserved(3)
            if allowed is None:
                files=Path(base).glob('*.wav')
            else:
                # Validation of the explicit list is also done in load_edition.
                root=Path(base).resolve()
                permitted={'assets/ion.wav',*(f'assets/campo_{i}.wav' for i in range(4))}
                if any(name not in permitted for name in allowed):raise ValueError('Audio no autorizado.')
                files=(root/Path(name).name for name in allowed)
            for fn in files:
                if allowed is not None and (fn.is_symlink() or not fn.is_file() or fn.resolve().parent!=root):continue
                self.sounds[fn.stem]=pg.mixer.Sound(str(fn))
            if 'room' in self.sounds and pg.mixer.get_init()[1]==-16:
                try:self.sounds['room']=pg.mixer.Sound(buffer=amplified_room_pcm(self.sounds['room'].get_raw()))
                except (pg.error,ValueError,OverflowError):pass
            self.apply_volumes()
        except pg.error:self.on=False
    def apply_volumes(self):
        # Sound gain applies to all its active channels, including the reserved
        # apparatus channels. Offset WAVs are separate Sound instances.
        if not pg.mixer.get_init():return
        try:
            for key,sound in self.sounds.items():sound.set_volume(gain(key,self.volumes))
            for key,sound in self.channel_sounds.items():sound.set_volume(gain(key,self.volumes))
            fade=1. if self.music_exit is None else max(0.,1-(time.monotonic()-self.music_exit)/.20)
            pg.mixer.music.set_volume(gain('music',self.volumes)*fade)
        except pg.error:
            pass

    def store_volumes(self):
        if self.volume_path is not None:
            try:save(self.volume_path,self.volumes);self.volume_error=False
            except OSError:self.volume_error=True

    def set_volume(self,key,value):
        if key not in DEFAULTS:return
        value=max(0,min(100,round(value)))
        if self.volumes[key]==value:return
        self.volumes[key]=value
        self.apply_volumes()
        self.store_volumes()

    def reset_volumes(self):
        self.volumes=DEFAULTS.copy()
        self.apply_volumes()
        self.store_volumes()

    def play(self,key,loop=False):
        if self.on and key in self.sounds:
            self.stop(key);self.channels[key]=self.sounds[key].play(-1 if loop else 0)
    def play_from(self,key,seconds):
        """Play an offset of a preloaded WAV, using the actual mixer PCM format."""
        if not self.on or key not in self.sounds or not pg.mixer.get_init():return
        self.stop(key)
        sound=self.sounds[key]
        try:
            if seconds>0:
                rate,bits,channels=pg.mixer.get_init()
                data=sound.get_raw()
                start=pcm_offset(seconds,rate,bits,channels,len(data))
                if start>=len(data):return
                sound=pg.mixer.Sound(buffer=data[start:])
                sound.set_volume(self.sounds[key].get_volume())
            channel=sound.play(fade_ms=8 if seconds>0 else 0)
            if channel is not None:
                self.channels[key]=channel
                self.channel_sounds[key]=sound
        except (pg.error,ValueError):
            # Audio is optional; a device failure never interrupts a purge.
            return

    def sync_oblivion(self,pulse,seconds,running):
        self.oblivion_clock.sync(pulse,seconds,running and self.on and 'oblivion' in self.sounds,
                                  time.monotonic(),self.play_from,self.stop)

    def sync_cinematic(self, style, pulse, seconds, running):
        self.cinematic_clocks[style].sync(pulse,seconds,running and self.on and style in self.sounds,
                                          time.monotonic(),self.play_from,self.stop)

    def stop_cinematic(self, style):
        self.cinematic_clocks[style].stop(self.stop)

    def stop_oblivion(self):
        self.oblivion_clock.stop(self.stop)

    def stop(self,key):
        c=self.channels.pop(key,None)
        sound=self.channel_sounds.pop(key,self.sounds.get(key))
        if c and (not isinstance(c,pg.mixer.Channel) or c.get_sound() is sound):
            c.stop()
    def hold(self,key,flag):
        """Pausa o reanuda un canal sin perder su posición."""
        c=self.channels.get(key)
        if c and (not isinstance(c,pg.mixer.Channel) or c.get_sound() is self.channel_sounds.get(key,self.sounds.get(key))):
            c.pause() if flag else c.unpause()
    def field(self,band):
        """Channel zero is reserved for the low-voltage supply hum."""
        band=band if self.on and f'campo_{band}' in self.sounds else None
        if band==self.field_band:return
        self.field_band=band
        if not pg.mixer.get_init():return
        channel=pg.mixer.Channel(0)
        if band is None:channel.stop()
        else:channel.play(self.sounds[f'campo_{band}'],loops=-1,fade_ms=45)
    def menu_music(self,visible):
        active=bool(visible and self.on and self.music_enabled and self.music_file)
        if not pg.mixer.get_init():return
        if not active and self.menu_playing and self.on and self.music_enabled:
            now=time.monotonic()
            if self.music_exit is None:self.music_exit=now
            remaining=1-(now-self.music_exit)/.20
            if remaining>0:
                pg.mixer.music.set_volume(gain('music',self.volumes)*remaining)
                return
        elif active and self.music_exit is not None:
            pg.mixer.music.set_volume(gain('music',self.volumes))
        self.music_exit=None
        if active==self.menu_playing:return
        if active:
            try:
                if not self.music_loaded:
                    pg.mixer.music.load(str(self.music_file))
                    self.music_loaded=True
                pg.mixer.music.set_volume(gain('music',self.volumes))
                pg.mixer.music.play(loops=-1,fade_ms=350)
            except (pg.error,OSError):
                self.music_file=None
                return
        else:
            # SDL_mixer music.fadeout can block the UI during the transition.
            pg.mixer.music.stop()
        self.menu_playing=active

    def xray_tube(self,active):
        active=bool(active and self.on and 'tubo_x' in self.sounds)
        if active==self.tube_playing or not pg.mixer.get_init():return
        channel=pg.mixer.Channel(1)
        if active:channel.play(self.sounds['tubo_x'],loops=-1,fade_ms=95)
        else:channel.fadeout(70)
        self.tube_playing=active

    def room(self,visible):
        """Reserved ambient channel; no restarts per frame, nonblocking fade."""
        active=bool(visible and self.on and self.ambience and 'room' in self.sounds)
        if not pg.mixer.get_init():return
        if active==self.room_playing:return
        channel=pg.mixer.Channel(2)
        if active:channel.play(self.sounds['room'],loops=-1,fade_ms=350)
        else:channel.fadeout(250)
        self.room_playing=active

    def toggle(self):
        if self.sounds:
            self.on=not self.on
            if not self.on:
                self.field(None)
                self.menu_music(False)
                self.xray_tube(False)
                self.room(False)
                self.stop_oblivion()
                for style in self.cinematic_clocks:self.stop_cinematic(style)
                pg.mixer.stop()
                self.channels.clear();self.channel_sounds.clear()
