"""62C8: literal temporal coordination and main loop. State stays in App."""
import pygame as pg
import time
import archive
from errors import UserError
from simulation_clock import FixedClock, clock_factor, shift_clock_level
from physics import HZ
from session_library import has_experimental_data
from cinematic_roles import ROLE_LABELS
from app_constants import STYLE_SHORT
from cinematics import LENGTH, FLASH_TICKS
import edition_runtime as edition


def advance(self):
    if self.guided_demo is not None and not self.guided_demo.running:return
    if self.page in ('balance','intruder','charge','invasion'):
        current=self.challenge.phase
        contacts=len(self.challenge.impacts) if self.page=='invasion' else 0
        self.challenge.step()
        if self.page=='invasion' and len(self.challenge.impacts)>contacts:
            self.audio.play('relay')
        if current=='playing' and self.challenge.phase in ('won','cleared'):
            self.audio.play('mark')
        return
    l=self.lab
    start=len(l.events)
    self.art.optics.set_lamp(l.light,l.tick)
    l.step()
    gate=getattr(self,'action_clock',None)
    if gate is not None:gate.after_step(l.tick)
    for event in l.events[start:]:
        if event['event']=='ionizacion' and event.get('fuente')!='ultima' and event['id'] in l.visible:
            self.flashes[event['id']]=(l.tick,event.get('fuente'))
            if event.get('fuente')=='xray':self.art.effects.xray_tick=l.tick
            if self.page in ('eye','capture'):
                self.audio.play('ion')
        elif event['event']=='oblivion_purga':
            self.stop_rec();self.flashes.clear()
            self.note(f"Oblivion · {event['cantidad']} gotas retiradas · registros conservados.")
        elif event['event']=='cinematica_aplicada':
            style=event['estilo'];role=event['modo'];n=event['cantidad']
            if role=='purge':
                self.stop_rec();self.flashes.clear()
                msg=f'{n} gotas retiradas · registros conservados.'
            elif role=='visual':msg='Solo visual · sin cambios experimentales.'
            else:msg=f'{ROLE_LABELS[role]} · {n} gotas cambiaron de carga.'
            self.note(STYLE_SHORT[style]+' · '+msg)
        elif event['event']=='ultima_fin':
            self.note(f"Pulso {STYLE_SHORT[event.get('estilo','ultima')]} aplicado · {event['afectadas']} gotas cambiaron de carga.")
    self.flashes={i:t for i,t in self.flashes.items() if l.tick-(t[0] if isinstance(t,tuple) else t)<FLASH_TICKS}
    if self.director.start is not None and l.tick-self.director.start>=LENGTH:
        self.end_film()
    if self.guided_demo is not None and self.guided_demo.after_step(l,self.release):
        self.note('Etapa terminada · F7: continuar')

def guarded(self, operation, *args):
    try:
        operation(*args)
    except (UserError, OSError, archive.sqlite3.Error, archive.zlib.error) as err:
        self.note(err)
    except Exception as err:
        self.fail(err)

def advance_book(self,elapsed):
    from fourier_construction import tick
    from fourier_sweep import tick as spectral_tick
    tick(self,elapsed);spectral_tick(self,elapsed)
    if self.page=='book' and self.book_tab in ('readings','quantization') and not self.modal and self.art.effects.on('book'):
        self.reading_motion.advance(elapsed)

def cancel_clock_technique(self):
    """Abort a pending transition without applying its target multiplier."""
    if getattr(self,'clock_pending',None) is None:return
    self.clock_pending=None
    self.clock_resume_pending=True
def change_clock_rate(self,key):
    if (self.page!='eye' or (self.live.active and not getattr(self,'live_exploration_free',False)) or self.guided_demo is not None
            or (getattr(self,'action_clock',None) is not None and not getattr(self,'live_exploration_free',False)) or self.modal
            or self.lab.pulse is not None):
        return
    level=getattr(self,'clock_level',0)
    if key=='clock_reset':
        pending=getattr(self,'clock_pending',None) is not None
        if pending:self.cancel_clock_technique()
        if level or pending:
            self.clock_level=0
            self.note('Tiempo simulado · ×1')
        return
    if (getattr(self,'clock_pending',None) is not None or getattr(self.lab,'held',False)
            or getattr(self,'drag',None) is not None):return
    next_level=shift_clock_level(level,key)
    if next_level==level:return
    self.clock_level=next_level
    self.clock_resume_pending=True
    self.note(f'Tiempo simulado · ×{clock_factor(self.clock_level):g}')

def clock_rate(self):
    # Keep academic/arcade clocks and existing tick-based cinematics at
    # their original rate; personal speed resumes afterward.
    if (self.page not in ('lab','eye','capture') or (self.live.active and not getattr(self,'live_exploration_free',False))
            or self.guided_demo is not None or (getattr(self,'action_clock',None) is not None and not getattr(self,'live_exploration_free',False))
            or self.lab.pulse is not None or self.director.start is not None):
        return 1.0
    return clock_factor(getattr(self,'clock_level',0))

def clock_running(self):
    if getattr(self,'clock_pending',None) is not None:return False
    if self.paused or self.modal=='exit_confirm':return False
    gate=getattr(self,'action_clock',None)
    if gate is not None and not gate.running:return False
    if self.page in ('balance','intruder','charge','invasion'):
        return self.challenge.phase=='playing'
    if self.guided_demo is not None and not self.guided_demo.running:return False
    return (self.path is not None or self.live.active) and not self.modal and self.page in ('lab','eye','capture')

def clock_target(self):
    if not self.running or not self.clock_running():return None
    return self.challenge if self.page in ('balance','intruder','charge','invasion') else self.lab

def run(self):
    clock=pg.time.Clock();fixed=FixedClock(HZ);self.guarded(self.draw)
    while self.running:
        frame_ms=clock.tick(30 if self.page=='menu' else 60)
        self.graphics_frame_ms=frame_ms
        self.graphics_fps=clock.get_fps()
        elapsed=min(frame_ms/1000,.25)
        previous=self.clock_target()
        previous_rate=self.clock_rate()
        for ev in pg.event.get():
            self.guarded(self.event,ev)
            if not self.running:break
            if self.clock_target() is not previous:
                fixed.reset();previous=None
        if not self.running:break
        self.guarded(self.bench3d.update_gesture,self)
        # A click changes future elapsed time, not the interval before
        # the input was handled. Preserve the sub-tick accumulator.
        rate=self.clock_rate()
        if getattr(self,'clock_resume_pending',False):
            fixed.reset();previous=None;self.clock_resume_pending=False
        fixed.advance(frame_ms if rate==previous_rate else 0,previous,self.clock_target,
                      lambda:self.guarded(self.advance),rate=rate)
        self.guarded(self.update_action_pilot,elapsed)
        job=getattr(self,'stat_job',None)
        if job is not None and not job.done.is_set() and (job.key[0] is not self.lab or self.page!='book'):
            job.cancel()
        spectral=getattr(self,'fourier_job',None)
        if spectral is not None and not spectral.done.is_set() and (spectral.key[0] is not self.lab or self.page!='book' or self.book_tab!='quantization' or self.live.active or getattr(self,'quant_mode','distribution') not in ('fourier','differences','absolute')):spectral.cancel()
        self.advance_book(elapsed)
        self.guarded(self.sync_fx_audio)
        if self.lab.last_msg:self.note(self.lab.last_msg);self.lab.last_msg=''
        if self.path and not self.live.active and self.page in ('lab','eye','book','capture') and self.modal!='exit_confirm':
            now=time.monotonic()
            first=(not self.session_saved and not self.first_save_attempted and has_experimental_data(self.lab))
            if first or now-self.last_auto>35:
                if first:self.first_save_attempted=True
                self.guarded(self.save,True)
                self.last_auto=now
        if self.running and self.page=='menu' and not self.modal and not self.reference_open and self.bench3d.cover_animated:
            self.guarded(self.bench3d.warm_step,self)
        if self.running:
            self.guarded(self.draw)
    # Exit already handled the checkpoint; never overwrite a discarded one.
    try:
        if getattr(self,'stat_job',None):self.stat_job.cancel()
        if getattr(self,'fourier_job',None):self.fourier_job.cancel()
        if self.live.active:self.guarded(self.end_live)
        self.guarded(self.art.release_oblivion_reader)
        self.guarded(self.bench3d.close)
    finally:pg.quit()
