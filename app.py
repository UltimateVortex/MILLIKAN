"""MILLIKAN — laboratorio interactivo de la gota de aceite."""
import os
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import math
import sys
import time
from pathlib import Path
from graphics_diagnostics import (enable_windows_dpi, window_details, render_route,
    size_label, mode_label, diagnostic_rows)
DPI_SETUP = enable_windows_dpi()  # antes de importar SDL/Pygame
import pygame as pg
from native_render import Draw, surface as raster_surface, smoothscale as raster_resize, raw as raw_surface, rendering, raster_scale, blit_anchor, NativeSurface
draw = Draw(pg)
import archive
from session_library import has_experimental_data, catalogue, filtered, inspect_session, rename_session, archive_empty
from errors import UserError
from simulation_clock import FixedClock, clock_factor, shift_clock_level, MIN_CLOCK_LEVEL, MAX_CLOCK_LEVEL
from carga import ChargeChallenge, CHARGES, VOLTAGES
from invasion import Invasion, sprite as arcade_sprite
from equilibrio import BalanceChallenge
from intrusa import IntruderChallenge, SAMPLE_TICKS, END as INTRUDER_END
from physics import (Lab, E, GAP, GAP_MIN, HZ, PX, RIM, OILS, INITIAL_FOCUS, velocity, VMAX, Air, STANDARD, T_RANGE, P_RANGE,
    recorded_air, take_air, BIRTH_CHARGE_MODELS, BIRTH_CHARGE_DEFAULTS, BIRTH_CHARGE_RANGES, SOURCE_KINDS, CORONA_RANGES, CORONA_DEFAULTS, CORONA_SIGNS, CORONA_SIZES, ION_DEFAULTS, PULSE_STYLES, ULTIMA_MODES, ULTIMA_SIZES, ION_SCALINGS, ION_RATE, ION_PLUS, ION_RANGES, R_REF, R_MAX,
    ULTIMA_FIRE, ULTIMA_FIRE_TICKS, ULTIMA_TICKS, pulse_ticks, optical_bounds, optical_center)
from notebook import ReadingMotion, TrackNotebook
from reading_analysis import ReadingSelection, trajectory, plot_bounds, display_points
from result_inspector import result_key, result_rows, force_details, comparable_rows, reference_values
from estimator_comparison import compare_estimators, LABELS as ESTIMATOR_LABELS
from book_navigation import ROUTES, active_tab, tab_layout, selected_result, result_counts, next_tab_key, subtab_layout, status_text, STATUS_RECT, GUIDED_RECT
from sound import Audio
from audio_levels import CONTROLS as VOLUME_CONTROLS
from spacing import spacing_proposal, observations
from quantization_view import charge_pool, resolved_charges, histogram, diagnostics as quant_diagnostics, grid_levels
from statistics_view import dataset as stat_dataset, AnalysisJob, REPLICATES as STAT_REPLICATES, MAX_ROWS as MAX_STAT_ROWS
from tracking import segment_slopes
from track_analysis import segment_trajectory
from figure_export import (Options as FigureOptions, trajectory_figures, force_figure, quant_figures,
    statistics_figures, scene as export_scene, export_package)
from visual import *
from control_style import colors as control_colors, layout as control_layout, fit as control_fit, value_layout as control_value_layout
from menu_navigation import installed_version, ordered_keys, next_key, adjusted_fraction
from effects import OPTIONS, VIEWS, strength
from bench3d.controller import Bench3D, AREA as BENCH3D_AREA, NAMES as BENCH3D_NAMES
from bench3d.home_cover import HomeCover
from cinematic_roles import (STYLES as CINE_STYLES, ROLES as CINE_ROLES, ROLE_LABELS,
    preferences as cine_preferences, next_key as cine_next_key, key_label as cine_key_label, match_key as cine_match_key)
from cinematics import Director, SHOTS, LENGTH, FLASH_TICKS
from education.controller import Education
from education import reference, technical, technical_view
from education.hidpi import NativeGuide, viewport, window_size, start_fullscreen, _scaled
from education.content import PAGES
from education.live import LiveSession, demo_lab, blocked
from education.action_clock import ActionClock
from education.actions import ActionRunner, Observation, academic_recipe
from education.action_overlay import ActionOverlay
from education.guided_demo import GuidedDemo, STAGES
from education.live_coach import ShortLiveCoach, matches as cue_matches

from app_constants import V_BREAK, SLIDER_BREAK

def slider_voltage(fraction):
    t = max(0., min(1., fraction))
    if t <= SLIDER_BREAK:
        return round(V_BREAK*t/SLIDER_BREAK)
    return round(V_BREAK + (VMAX-V_BREAK)*(t-SLIDER_BREAK)/(1-SLIDER_BREAK))

def voltage_position(volts):
    if volts <= V_BREAK:
        return SLIDER_BREAK*volts/V_BREAK
    return SLIDER_BREAK + (1-SLIDER_BREAK)*(volts-V_BREAK)/(VMAX-V_BREAK)

from app_constants import SETTING_HELP, FX_MODES, STYLE_NAMES, STYLE_SHORT
CINE_SUBTITLES={**ROLE_LABELS,'neutral':'Neutralizar carga','purge':'Purga total'}
from app_constants import (STYLE_LAUNCH, STYLE_TEXT, FX_LABELS, KIND_LABELS,
    KIND_NOTES, MODE_LABELS, MODE_TEXT, SIZE_LABELS, SCALING_LABELS)

import app_sessions

import app_notebook
import app_overlays
import app_instruments
app_instruments.voltage_position = voltage_position
import app_actions
app_actions.slider_voltage = slider_voltage
import app_events
import app_runtime
import edition_runtime as edition

class App:
    def __init__(self):
        self.edition_config=edition.load_edition(Path(__file__).resolve().parent/'edition.json')
        from factory_preferences import migrate
        factory_error=None
        try:migrate(archive.HOME, scientific=edition.scientific(self))
        except OSError as err:factory_error=str(err)
        pg.mixer.pre_init(44100,-16,2,512);pg.init();font.cache_clear();glyph.cache_clear()
        screen=pg.display.Info()
        dw,dh=screen.current_w or W,screen.current_h or H
        self.desktop_size=(dw,dh)
        self.rest=window_size(dw,dh)
        self.full=start_fullscreen(dw,dh)
        self.win=pg.display.set_mode((0,0),pg.FULLSCREEN) if self.full else pg.display.set_mode(self.rest,pg.RESIZABLE)
        _,_,x,y,self.scale=viewport(*self.win.get_size())
        self.offset=(x,y)
        pg.display.set_icon(pg.image.load(str(BASE/'icon.png')))
        pg.display.set_caption('MILLIKAN  •  Laboratorio de la gota de aceite')
        self.s=pg.Surface((W,H));self.art=Art();self.art.effects.restore_factory();self.audio=Audio(BASE,archive.HOME/'audio.json',allowed=edition.audio_allowlist(self))
        if not edition.scientific(self):raise ValueError("Esta distribución requiere la edición científica.")
        self.clock_level=0  # session-local playback speed, not a Lab parameter
        self.clock_pending=None  # (laboratory, target level, technique)
        self.clock_resume_pending=False
        self.native_render=True
        self.render_size=(W,H)
        self.graphics_overlay=False
        self.graphics_details={}
        self.graphics_details_at=-float("inf")
        self.graphics_fps=None;self.graphics_frame_ms=None
        self.new_reconstruction_mode="general_weighted"
        self.suspended_page=None
        self.lab=Lab(reconstruction_mode=self.new_reconstruction_mode);self.path=None;self.session_saved=False;self.session_kind='regular';self.first_save_attempted=False;self.page='menu';self.modal=None
        self.bench3d=Bench3D(archive.HOME/'bench3d.json')
        self.home_cover=HomeCover()
        self.education=Education(BASE/'education'/'content.json',archive.HOME/'tutorial_visual.json')
        self.reference_open=False;self.reference_index=0;self.technical_reader=None
        self.live=LiveSession()
        self.action_clock=None;self.action_runner=None
        self.guided_demo=None;self.live_guided=False;self.live_coach=None
        self.pinned_info=None;self.buttons=[];self.mouse=(0,0);self.drag=None
        self.hovered_control=None
        self.menu_focus=None
        self.focus_context=None;self.slider_positions={}
        self.version_label=self.edition_config["version"] if edition.scientific(self) else installed_version(Path(__file__).resolve().parent)
        self.control_keys=set()
        self.touch_pointer=None
        self.touch_rings=[]
        self.cinema=True;self.trace=False;self.ref=False;self.paused=False
        self.director=Director();self.auto_eye=True;self.flashes={};self.source_on_tick=None;self.eye_fade=None;self.msg='';self.msg_end=0;self.index=0;self.fx_mode='ultima'
        self.speed_cache=(None,None,{})
        self.track_book=TrackNotebook()
        self.challenge=None
        self.reading_motion=ReadingMotion()
        self.reading_motion.reset(self.lab)
        self.book_tab="readings"
        self.reading_selection=ReadingSelection()
        self.track_page=0;self.library_page=0;self.library_filter='data';self.library_rows=[];self.library_selected=None;self.prior='lab';self.unit='m';self.axis=1;self.relative=True
        self.last_auto=0;self.running=True;self.last_export=None;self.capture_tick=None;self.recording=False
        self.fit=None
        self.take=0;self.frame=0;self.mark0=0;self.mark1=0;self.review_id=None;self.last_fail=None;self.fail_t=0.
        self.fourier_delta_axis=True
        edition.enforce_visual_policy(self)
        if factory_error:self.note('No se pudieron restaurar las preferencias 61D: '+factory_error)
    def demo_state(self, guided=False):
        lab=demo_lab(); lab.change('birth_charge_model','legacy')
        if guided:lab.set_reconstruction_mode('general')
        else:lab.set_reconstruction_mode('general_weighted')  # demostración larga, método vigente
        art=Art(); motion=ReadingMotion(); motion.reset(lab)
        art.magical_renderer=self.art.magical_renderer
        art.oblivion_renderer=self.art.oblivion_renderer
        art.cinematic_preferences=cine_preferences(self.art.cinematic_preferences)
        art.effects.oblivion_light_levels=dict(self.art.effects.oblivion_light_levels)
        if not guided:
            from ocular_profiles import OcularProfiles
            art.effects.ocular_profiles=OcularProfiles(self.art.effects.ocular_profiles.export())
            art.effects.reticle_options=dict(self.art.effects.reticle_options)
            art.effects.xray_edge_options=dict(self.art.effects.xray_edge_options)
            art.effects.ion_visual_options=dict(self.art.effects.ion_visual_options)
            for key in ('uv','xray','corona','ions_xray','ions_uv'):
                art.effects.flags[key]=self.art.effects.flags[key]
        for key in (*[f'{style}_{suffix}' for style in CINE_STYLES for suffix in ('confirm','sound')], 'oblivion_overlay'):
            art.effects.flags[key]=self.art.effects.flags[key]
        if guided:
            # Fixed, temporary academic setup; LiveSession restores the original Art.
            # 61P: match the approved edge-on polarity animation in the short demo.
            art.effects.ocular_view='edge'
            art.effects.flags['ocular_field']=True
            art.effects.flags['ocular_spin']=True
            art.effects.flags['ocular_edge_lines']=True
            art.cinematic_preferences=cine_preferences()
            for style in CINE_STYLES:
                art.effects.flags[style+'_confirm']=False
            art.effects.flags['magical_sound']=False
        return dict(lab=lab, art=art, reading_motion=motion, track_book=TrackNotebook(), reading_selection=ReadingSelection(), reading_plot_cache=None,
                    guided_demo=None, live_guided=guided, live_exploration_free=False, live_coach=ShortLiveCoach() if guided else None,
                    bench3d=Bench3D(None), action_clock=ActionClock(HZ) if guided else None, action_runner=None, tutorial_interaction=(0,''), quant_mode='distribution', quant_cache=None, quant_bins=None,
                    reading_segment_count=None, result_owner=None, result_picker=None, result_index=0, result_source='individual', result_mode='force', result_detail_cache=None, result_view_count=0, estimator_compare_cache=None, plot_viewport=None, plot_active=False,
                    stat_job=None, stat_reading_cache=None, stat_mode='summary', stat_replicates=300, stat_seed=53, stat_seed_draft=None, stat_omission_page=0,
                    path=None, page='lab', modal=None, drag=None, pinned_info=None, clock_level=0,
                    buttons=[], control_keys=set(), hovered_control=None, menu_focus=None,
                    touch_rings=[], trace=False, ref=False, paused=False, director=Director(),
                    flashes={}, source_on_tick=None, eye_fade=None, msg='', msg_end=0,
                    index=0, speed_cache=(None,None,{}), book_tab='readings', track_page=0,
                    prior='lab', fit=None, capture_tick=None, recording=False, take=0,
                    frame=0, mark0=0, mark1=0, review_id=None, spacing_limit=0.,
                    last_export=None, cinema=False if guided else self.cinema, auto_eye=False if guided else self.auto_eye,
                    fx_mode='ultima' if guided else self.fx_mode, unit='m', axis=1, relative=True)
    def start_live(self):
        if self.live.active:return
        if self.page!='menu' or self.modal or getattr(self,'reference_open',False):return
        guided=True
        fresh=self.demo_state(guided)
        # Never keep two GPU contexts alive. The original bench retains pose/layout.
        self.bench3d.close()
        self.live.begin(self,fresh)
        edition.enforce_visual_policy(self)
        self.start_academic_demo()
    def reset_live(self):
        if not self.live.active:return
        fresh=self.demo_state(self.live_guided)
        if getattr(self,'clock_pending',None) is not None:self.cancel_clock_technique()
        self.cancel_press();self.stop_pulse_audio();self.audio.field(None)
        self.bench3d.close()
        job=getattr(self,'stat_job',None)
        if job is not None:job.cancel()
        self.live.reset(self,fresh)
        edition.enforce_visual_policy(self)
        if self.live_guided:self.start_academic_demo()
        else:self.note('Demostración reiniciada con la misma semilla.')

    def start_academic_demo(self):
        # Never consult or mutate personal recipes. The academic procedure is fixed.
        recipe=academic_recipe(self.action_clock.hz)
        if self.run_recipe(recipe):
            self.action_runner.academic=True
            self.action_runner.academic_without_film=edition.scientific(self)
        else:
            self.action_clock.freeze()
            self.note('No se pudo iniciar el recorrido académico · F6: reiniciar · F8: volver')

    def next_guided_demo(self):
        guide=self.guided_demo
        if guide is None:return
        if not edition.scientific(self) and guide.next_pulse=="magical" and self.art.effects.on("pulse"):
            self.art.magical_fx()
        index=guide.next(self.lab,self.art.effects.flip)
        if index is None:return
        if index==1:self.audio.play('aspirate')
        elif index==2:
            self.page='eye';self.trace=True;self.lab.tracks.show_speeds=True
        elif index==3:self.audio.play('relay')
        elif index==4:
            self.audio.play('relay')
        elif self.lab.pulse is not None:
            self.stop_pulse_audio()
            style=self.lab.pulse['style']
            if self.art.effects.on('pulse') and style in self.audio.sounds:self.audio.play(style)
            else:self.audio.play('shutter')
        elif guide.finished:
            self.page='book';self.book_tab='charges';self.lab.finish()
        self.buttons.clear();self.control_keys.clear();self.note(guide.stage.cue)

    def free_guided_demo(self):
        # Do not interrupt a spray or pulse. Reset returns to the guided route.
        if self.guided_demo is not None and not self.guided_demo.running:
            self.guided_demo=None
            self.note('Modo libre temporal · F6: volver al recorrido · F8: regresar')

    def end_live(self):
        if not self.live.active:return
        if getattr(self,'clock_pending',None) is not None:self.cancel_clock_technique()
        self.cancel_press();self.stop_pulse_audio();self.audio.field(None)
        self.bench3d.close()
        job=getattr(self,'stat_job',None)
        if job is not None:job.cancel()
        self.live.end(self)
        self.buttons=[];self.control_keys=set();self.drag=None
        self.hovered_control=None;self.touch_pointer=None

    def run_recipe(self,recipe):
        gate=getattr(self,'action_clock',None)
        if gate is None or not self.live.active or self.page not in ('lab','eye','book') or self.modal is not None:return False
        if self.lab.held or self.lab.pulse is not None or self.director.start is not None or self.paused or gate.mode=='timed':
            self.note('Termina la operación antes de iniciar la secuencia.');return False
        old=getattr(self,'action_runner',None)
        if old is not None and old.phase in ('waiting','observing','blocked'):
            self.note('Reinicia la experiencia con F6 o vuelve al menú con F8.');return False
        state=Observation.from_app(self)
        runner=ActionRunner(gate,recipe.checked(gate.hz).steps)
        runner.start(state)
        runner.recipe_name=recipe.name
        self.action_runner=runner;self.modal=None;self.msg='';self.msg_end=0
        return True

    def update_action_pilot(self, elapsed):
        runner=getattr(self,'action_runner',None)
        if runner is not None:
            if not self.modal and not self.paused and self.page in ('lab','eye'):runner.advance_bulb(self.lab,elapsed)
            runner.update(Observation.from_app(self),self.lab.tick,elapsed,
                          enabled=not self.modal and not self.paused and self.page in ('lab','eye','book'),
                          track_rows=self.lab.tracks.rows)
            # A22 is a real continuation point, not a departure from the recipe.
            if (self.live.active and getattr(runner,'academic',False)
                    and runner.current is not None and runner.current.spec.id=='A22'
                    and runner.phase=='waiting' and self.page=='eye' and not self.modal
                    and not getattr(self,'live_exploration_free',False)
                    and not self.lab.tracks.enabled and self.lab.record is None):
                self.live_exploration_free=True
                self.clock_level=0;self.clock_resume_pending=True
                self.action_clock.free()

    def toggle_action_clock(self, timed=False):
        runner=getattr(self,'action_runner',None)
        if runner is not None:
            if runner.phase in ('waiting','observing','blocked'):return
            self.action_runner=None
        gate=getattr(self,'action_clock',None)
        if gate is None or not self.live.active or self.modal or self.page not in ('lab','eye','capture'):
            return
        if self.lab.held or self.lab.pulse is not None or self.director.start is not None:
            self.note('Termina la operación antes de cambiar el reloj.');return
        if timed:
            if gate.mode=='frozen':gate.start(self.lab.tick,5.)
        elif gate.mode=='free' or gate.mode=='timed':gate.freeze()
        else:gate.free()

    def note(self,m):
        self.msg=str(m);self.msg_end=time.monotonic()+4.2
    def fail(self,err):
        """Fallo inesperado (un bug): traceback a errores.log y aviso genérico, sin cerrar el juego."""
        return app_sessions.fail(self, err)
    def valid_take(self,strict=True):
        """Devuelve la toma abierta tras validar toma, cuadro y marcas; nunca deja índices fuera de rango."""
        return app_notebook.valid_take(self, strict)
    def review_open(self):
        return app_notebook.review_open(self)
    def config(self):
        return app_sessions.config(self)
    def save(self,silent=False,force=False):
        return app_sessions.save(self, silent, force)
    def exit_dirty(self):
        return app_sessions.exit_dirty(self)

    def request_exit(self):
        """Normal close: checkpoint first; only ask when saving fails."""
        if self.modal=='exit_confirm' or not self.running:return
        if self.live.active:self.end_live()
        self.begin_exit_dialog()
        self.finish_exit(self.exit_has_changes)

    def begin_exit_dialog(self):
        self.exit_previous_modal=self.modal
        self.exit_error=''
        self.drag=None;self.touch_pointer=None
        self.bench3d.clear_gesture(self)
        if self.lab.held:self.cancel_press()
        self.exit_has_changes=self.exit_dirty()
        self.modal='exit_confirm'
        self.buttons.clear();self.control_keys.clear();self.slider_positions.clear()
        self.hovered_control=None;self.menu_focus=None

    def cancel_exit(self):
        if self.modal!='exit_confirm':return
        self.modal=self.exit_previous_modal
        self.exit_error=''

    def finish_exit(self,save=False):
        if self.modal!='exit_confirm':return
        if save:
            try:
                self.stop_rec()
                if not self.save(silent=True,force=True):raise UserError('No se pudo guardar la sesión.')
            except (UserError,OSError,archive.sqlite3.Error,archive.zlib.error) as err:
                self.exit_error=str(err);return
            except Exception as err:
                self.fail(err);self.exit_error='Error interno al guardar. Consulta errores.log.';return
        # No autosave after this point: discard means discard since last save.
        self.running=False

    def suspend_experiment(self):
        return app_sessions.suspend_experiment(self)

    def resume_experiment(self):
        return app_sessions.resume_experiment(self)


    def new(self,guide=False,demo=False):
        return app_sessions.new(self, guide, demo, base=BASE)
    def opened(self,p):
        return app_sessions.opened(self, p, director_factory=Director)
    def button(self,key,label,x,y,w,h=38,style='normal',shortcut=None,subtitle=None,disabled=False,center_label=False,trailing=None):
        if not edition.allowed(self,key):return
        r=pg.Rect(x,y,w,h)
        unavailable=self.live.active and blocked(key)
        guided_locked=(self.guided_demo is not None and self.modal!='exit_confirm' and key not in ('live_next','live_free','live_reset','menu')) or (self.lab.cinematic_locked and self.page in ('lab','eye','capture') and not self.modal and key not in ('pause','save','menu','exit_request'))
        exploration_locked=(getattr(self,'live_exploration_free',False) and key in ('track_enable','track_all','track_chosen','manual','auto','capture','lab','purge','oblivion','cinematic_ultima','cinematic_magical'))
        locked=unavailable or guided_locked or disabled or exploration_locked
        first=key not in self.control_keys
        if not locked:self.control_keys.add(key)
        focused=not locked and first and self.keyboard_menu() and key==self.menu_focus
        hot=not locked and (focused if self.keyboard_menu() and self.menu_focus is not None else r.collidepoint(self.mouse))
        if style.startswith('picker_'):
            from picker_ui import paint_control
            k=self.s.k if isinstance(self.s,NativeSurface) else 1.
            ky=self.s.ky if isinstance(self.s,NativeSurface) else 1.
            def measure_picker(text,size,face):
                tw,th=font(max(1,round(size*k)),face).size(text)
                return math.ceil(tw/k),math.ceil(th/ky)
            paint_control(self.s,rect,txt,rule,measure_picker,(x,y,w,h),label,style,hot,locked)
            if not locked:self.buttons.append((r,key))
            return
        fill,border,co,key_fill,key_co=control_colors(style,hot,locked)
        rad=5 if h<=28 else 7
        if style in ('subtab','subtab_on','segment','segment_on') and not locked:
            if hot or style=='segment_on':rect(self.s,r,fill,4)
            if style=='subtab_on':rect(self.s,(x+8,y+h-3,w-16,3),SEA,1)
        else:
            rect(self.s,r,fill,rad);rect(self.s,r,border,rad,1)
        # Selección y foco diferenciados del simple paso del puntero.
        if style=='on' and not locked:
            rect(self.s,(x+2,y+max(5,h//4),3,max(4,h//2)),SEA,1)
        if focused:
            draw.rect(self.s,AMBER,r.inflate(6,6),2,border_radius=rad+2)
        k=self.s.k if isinstance(self.s,NativeSurface) else 1.
        ky=self.s.ky if isinstance(self.s,NativeSurface) else 1.
        def measure(text,size,face):
            tw,th=font(max(1,round(size*k)),face).size(text)
            return math.ceil(tw/k),math.ceil(th/ky)
        if unavailable:label,shortcut,subtitle,trailing='No disponible',None,None,None
        title_h=23 if subtitle else h
        # 56V: only the ocular's right-hand instrument panel uses smaller labels.
        compact=(self.page=='eye' and x>=890 and 211<=y<=574 and
                 (key in ('field','sign','source','manual','auto','trace','track_enable','tracks','capture')
                  or (isinstance(key,tuple) and key[:1]==('srckind',))))
        value_item=None
        if trailing is not None:
            item,value_item=control_value_layout(label,str(trailing),w,title_h,measure);cap=None
        else:
            item,cap=control_layout(label,shortcut,w,title_h,style if not locked else 'disabled',measure,
                                    label_size=13 if compact else None)
        text,size,lx,ly,face=item
        if text:
            if (style in ('subtab','subtab_on','segment','segment_on') and not locked) or (center_label and not cap):
                txt(self.s,text,x+w//2,y+ly,size,co,face,'center')
            else:txt(self.s,text,x+lx,y+ly,size,co,face)
        if value_item:
            st,ss,vx,vy,vface=value_item
            if st:txt(self.s,st,x+vx,y+vy,ss,co,vface,'right')
        if cap:
            st,ss,kx,ky,kw,kh,sh=cap
            rect(self.s,(x+kx,y+ky,kw,kh),key_fill,4)
            txt(self.s,st,x+kx+kw//2,y+ky+(kh-sh)//2,ss,key_co,'mono','center')
        if subtitle:
            sub_h=h-title_h-4
            sub,ss,_,sh=control_fit(subtitle,w-16,sub_h,11,'sans',measure,minimum=9)
            if sub:txt(self.s,sub,x+8,y+title_h+max(0,(sub_h-sh)//2-2),ss,co if locked else key_co,'sans')
        if not locked:self.buttons.append((r,key))
    def zone(self,key,r):
        if not edition.allowed(self,key):return
        if self.guided_demo is None:self.buttons.append((pg.Rect(r),key))
    def slider(self,key,label,value,x,y,w,display,disabled=False):
        if not edition.allowed(self,key):return
        txt(self.s,label,x,y,14,DIM if disabled else MUTED);txt(self.s,display,x+w,y-1,15,DIM if disabled else TEXT,'mono','right')
        r=pg.Rect(x,y+26,w,6);rect(self.s,r,(43,60,64),3)
        fraction=max(0.,min(1.,value))
        if fraction:rect(self.s,(x,y+26,max(1,round(w*fraction)),6),DIM if disabled else AMBER,3)
        cx=int(x+w*fraction)
        draw.circle(self.s,BG,(cx,y+29),8)
        draw.circle(self.s,DIM if disabled else AMBER,(cx,y+29),6)
        draw.circle(self.s,DIM if disabled else (255,224,175),(cx,y+29),2)
        if disabled:return
        slider_key=('slider',key,x,w)
        if self.modal and not self.lab.cinematic_locked and self.guided_demo is None:
            self.slider_positions[slider_key]=fraction
            if self.menu_focus==slider_key:
                draw.rect(self.s,AMBER,pg.Rect(x-9,y-3,w+18,46),2,border_radius=5)
        self.zone(slider_key,(x-7,y+18,w+14,24))
    def head(self,title):
        s=self.s;rect(s,(0,0,W,64),(17,29,33));rule(s,(0,64),(W,64))
        draw.circle(s,AMBER,(40,32),13,1);draw.circle(s,AMBER,(40,32),4)
        txt(s,'MILLIKAN',65,12,27,TEXT,'serif');txt(s,title.upper(),249,24,12,MUTED,'mono')
        if not self.live.active:
            if self.path:
                for key,label,x,w in [('lab','Banco',480,79),('eye','Ocular',567,79),('book','Cuaderno',654,92)]:
                    self.button(key,label,x,15,w,34,'on' if self.page==key else 'plain')
                self.button('save','Guardar',754,15,86,34)
            self.button('settings','Ajustes',848,15,83,34)
            self.button('help','Ayuda',939,15,72,34)
            self.button('pause','Reanudar' if self.paused else 'Pausa',1019,15,86,34,'on' if self.paused else 'plain',disabled=self.page=='book')
            self.button('menu','Menú',1113,15,82,34)
            self.button('exit_request','Salir',1203,15,48,34,'plain')
        else:
            if self.path or self.live.active:
                for key,label,x in [('lab','Banco',588),('eye','Ocular',687),('book','Cuaderno',786)]:
                    self.button(key,label,x,15,91,34,'on' if self.page==key else 'plain')
                if self.live.active:self.button('live_reset','Reiniciar',906,15,91,34)
                else:self.button('save','Guardar',906,15,91,34)
            if self.guided_demo is not None:
                self.button('live_next','Avanzar',1020,15,91,34,'primary' if not self.guided_demo.running else 'plain','F7')
                self.button('live_free','Libre',1120,15,77,34,'plain','F5')
            else:
                self.button('settings','Ajustes',1020,15,91,34);self.button('help','Ayuda',1120,15,77,34)
            self.button('menu' if self.live.active else 'pause','↩' if self.live.active else '≡',1210,15,41,34)
        if self.live.active:
            rect(s,(245,12,325,40),(17,29,33),4)
            txt(s,'DEMO EN VIVO · F8 volver' if getattr(getattr(self,'action_runner',None),'recipe_name',None) else 'EXPERIENCIA GUIADA · F8 volver' if getattr(self,'action_runner',None) is not None else 'DEMO EN VIVO · F12 reloj · F8 volver' if self.live_coach is not None else 'DEMO GUIADA · F7 avanzar · F8 volver' if self.guided_demo else 'DEMOSTRACIÓN TEMPORAL · F8 volver',249,24,12,AMBER,'mono')
    def footer(self):
        s=self.s;l=self.lab
        gate=getattr(self,'action_clock',None)
        pending=getattr(self,'clock_pending',None)
        frozen=(gate is not None and not gate.running) or pending is not None
        rule(s,(26,674),(1254,674));draw.circle(s,AMBER if self.paused or l.pulse is not None or frozen else SEA,(34,697),4)
        msg=('Tiempo experimental en pausa · '+STYLE_SHORT[l.pulse.get('style','ultima')]) if l.pulse is not None else (self.msg if time.monotonic()<self.msg_end else ('Pausa' if self.paused or self.page=='book' else 'Sesión en curso'))
        if l.oblivion_active:
            msg='Tiempo experimental en pausa · '+self.art.oblivion_availability()
        if self.guided_demo is not None:
            gd=self.guided_demo
            state='En curso' if gd.running else 'F8: volver' if gd.finished else 'F7: siguiente'
            msg=f'{gd.index+1}/{len(gd.stages)} · {gd.stage.title} · {state} · F6: reiniciar · F5: libre'
            if gd.index==4 and not gd.running:
                msg=f'Pulsos: {dict(both="ambos",ultima="Ultima",magical="Magical")[gd.style]} · 1: Ultima · 2: Magical · 3: ambos · F7: lanzar'
        if self.live_coach is not None and self.live_coach.visible and l.pulse is None:
            coach=self.live_coach
            if self.page=='book' and coach.index==len(coach.titles)-1:
                msg=coach.cue(l,self.page,book_tab=self.book_tab).text+' · F8: volver' if self.book_tab!='charges' else coach.cue(l,self.page,book_tab=self.book_tab).text
            else:
                msg=f'{coach.index+1}/{len(coach.titles)} · {coach.titles[coach.index]} · F7: otra indicación · F5: ocultar · F8: volver'
        if gate is not None and gate.mode!='free':
            msg=('Tiempo físico congelado · Mayús+F12: 5 s · F12: libre' if frozen else
                 f'Ventana física · {gate.remaining(l.tick):.2f} s restantes · F12: congelar')
        runner=getattr(self,'action_runner',None)
        if runner is not None:
            msg='Tiempo físico congelado' if frozen else 'Tiempo físico en evolución'
            if runner.phase=='blocked':msg=(runner.instruction or '')+((' · F6: reiniciar · F8: volver al menú' if edition.scientific(self) else ' · F6: reiniciar · F8: resultados') if getattr(runner,'academic',False) else ' · F6: reiniciar · F8: volver')
        level=getattr(self,'clock_level',0) if not self.live.active or getattr(self,'live_exploration_free',False) else 0
        rate_label=f'×{clock_factor(level):g} · ' if level else ''
        if level and self.page in ('lab','eye','capture') and self.clock_rate()==1:
            rate_label='×1 temporal · '
        if pending is not None:
            msg=f'Tiempo experimental congelado · Clock {"Up" if pending[2]=="clock_up" else "Down"} · ×{clock_factor(level):g} → ×{clock_factor(pending[1]):g}'
        txt(s,msg[:94 if level else 116],48,686,14,MUTED)
        txt(s,rate_label+('t = %07.2f s'%l.time),1249,687,14,AMBER,'mono','right')
    def home(self):
        s=self.s
        cover_rect=pg.Rect(385,128,895,510)
        cover_mode=self.home_cover.draw(self,pg,raw_surface(s.subsurface(cover_rect)),self.art.hero,
                             animate=not self.modal and pg.key.get_focused())
        if cover_mode=='loading':txt(s,'Preparando montaje 3D…',830,385,16,MUTED,'mono','center')
        rule(s,(45,70),(1235,70));txt(s,'LABORATORIO DE FÍSICA CONTEMPORÁNEA',47,37,14,MUTED,'mono')
        txt(s,'Experimento de la gota de aceite',48,165,18,AMBER)
        txt(s,'Millikan',40,193,84,TEXT,'serif')
        suspended=bool(getattr(self,'suspended_page',None) and getattr(self,'path',None))
        if suspended:
            self.button('continue_experiment','Continuar experimento',49,300,287,44,'primary','↵')
            self.button('new_experiment','Nuevo experimento',49,352,287,44)
            self.button('sessions','Abrir sesión',49,404,287,44)
            self.button('home_resources','Recursos',49,456,287,44)
            self.button('public_guided','Experiencia guiada',49,508,287,44)
            self.button('challenges','Retos',49,560,287,44)
            txt(s,f'Experimento suspendido · t = {self.lab.time:.2f} s',49,612,13,MUTED)
        else:
            self.button('new_experiment','Nuevo experimento',49,300,287,44,'primary','↵')
            self.button('sessions','Abrir sesión',49,358,287,44)
            self.button('home_resources','Recursos',49,416,287,44)
            self.button('public_guided','Experiencia guiada',49,474,287,44)
            self.button('challenges','Retos',49,532,287,44)
        if getattr(self,'msg_end',0)>0 and getattr(self,'msg','') and self.msg_end>time.monotonic():
            txt(s,self.msg[:105],385,615,13,AMBER)
        # La navegación del laboratorio y las acciones de sistema quedan separadas.
        rule(s,(45,639),(1235,639));self.button('help','Guía de controles',49,657,174,35,'plain');self.button('settings','Ajustes',235,657,95,35,'plain')
        self.button('exit_request','Salir de MILLIKAN',342,657,164,35,'plain')
        txt(s,'MILLIKAN  /  '+self.version_label,1234,665,13,MUTED,'mono','right')
    def challenges_page(self):
        s=self.s
        txt(s,'MILLIKAN',45,18,27,TEXT,'serif')
        rule(s,(45,70),(1235,70))
        self.button('challenge_back','Volver al inicio',1037,16,198,37,'plain','Esc')
        txt(s,'Retos del laboratorio',45,102,43,TEXT,'serif')
        choices=(
            ('Gota en equilibrio','Mantén una gota entre dos marcas.','balance'),
            ('Gota intrusa','Reconoce un cambio de carga en el ocular.','intruder'),
            ('Carga desconocida','Deduce la carga con hasta tres tramos.','charge'),
            ('Invasión de gotas','Rescata las gotas en tres oleadas.','invasion'))
        for j,(title,line,key) in enumerate(choices):
            x=45+(j%2)*604
            y=204+(j//2)*218
            rect(s,(x,y,582,193),PANEL,10)
            txt(s,title,x+22,y+22,26,TEXT,'serif')
            txt(s,line,x+23,y+72,16,MUTED)
            self.button(key,'Abrir reto',x+23,y+124,210,42,'normal',str(j+1))
            cx,cy=x+496,y+95
            if key=='invasion':
                for k in range(3):
                    icon=arcade_sprite(k!=1,0)
                    s.blit(icon,icon.get_rect(center=(cx+35*(k-1),cy+(k%2)*17)))
            else:
                lens=raster_resize(pg,self.art.scope,(125,125))
                s.blit(lens,lens.get_rect(center=(cx,cy)))
                if key=='balance':
                    for yy in (-8,8):rule(s,(cx-49,cy+yy),(cx+49,cy+yy),SEA)
                    draw.circle(s,AMBER,(cx-15,cy),4)
                elif key=='intruder':
                    for dx,dy,color in ((-24,12,AMBER),(0,-14,SEA),(24,3,SKY)):
                        draw.circle(s,color,(cx+dx,cy+dy),4)
                else:
                    txt(s,'q = ?',cx,cy-13,18,AMBER,'mono','center')

    def guide(self):
        return app_instruments.guide(self)
    def instrument(self):
        return app_instruments.instrument(self)
    def draw_ocular_instruments(self,x,w):
        return app_instruments.draw_ocular_instruments(self, x, w)
    def draw_clock_controls(self,s):
        return app_instruments.draw_clock_controls(self, s)

    def draw_ion_indicator(self,s):
        return app_instruments.draw_ion_indicator(self, s)

    def draw_cinematic_controls(self,x):
        if edition.scientific(self):
            for key,style,dx,y in (('cinematic_ultima','ultima',0,583),('cinematic_magical','magical',177,583),('oblivion','oblivion',0,626)):
                row=edition.technique(self,style)
                self.button(key,edition.label(self,style,STYLE_SHORT[style]),x+dx,y,166,40,'normal',cine_key_label(row['key']))
            return
        cfg=self.art.cinematic_preferences
        for key,style,dx,y in (('cinematic_ultima','ultima',0,583),('cinematic_magical','magical',177,583),
                               ('purge',None,0,626),('oblivion','oblivion',177,626)):
            if style is None:
                self.button(key,'Limpiar cámara',x+dx,y,166,40,'normal',subtitle='Retirar gotas')
            else:
                row=cfg[style]
                self.button(key,STYLE_SHORT[style],x+dx,y,166,40,'normal',cine_key_label(row['key']),
                            subtitle=CINE_SUBTITLES[row['role']])
    def draw_bench3d_controls(self,stage):
        return app_instruments.draw_bench3d_controls(self, stage)

    def kind_selector(self,x,y,w,h=28):
        return app_instruments.kind_selector(self, x, y, w, h)
    def source_choices(self):
        return app_instruments.source_choices(self)
    def kind_label(self,kind):
        return app_instruments.kind_label(self, kind)
    def fx_label(self):
        return f'{STYLE_SHORT[self.lab.pulse_style]} {FX_LABELS["ultima"]}' if self.fx_mode=='ultima' else FX_LABELS[self.fx_mode]
    def stop_pulse_audio(self):
        self.audio.stop_oblivion()
        for style in PULSE_STYLES:
            self.audio.stop_cinematic(style);self.audio.stop(style)
    def source_action(self,x,y,w,h,prefix='Fuente · '):
        return app_instruments.source_action(self, x, y, w, h, prefix)
    def fx_state(self):
        """(efecto, edad en ticks) que se dibuja en el ocular. Solo lee el estado; no lo cambia."""
        l=self.lab;p=l.pulse
        if p is not None and edition.scientific(self):return 'none',None
        if l.cinematic_locked:return p.get('style','oblivion'),l.pulse_age
        if p is None and self.art.effects.on('corona'):
            last=getattr(l,'corona_last_tick',None)
            replay=getattr(self,'corona_visual',None)
            if replay and replay[0] is l and replay[1]==last:last=replay[2]
            from optical_details import corona_visual_ticks, ion_visual_preferences
            duration=corona_visual_ticks(getattr(self.art.effects,'ion_visual_options',ion_visual_preferences()),HZ)
            if last is not None and 0<=l.tick-last<duration:return 'corona',l.tick-last
        if not self.art.effects.on('pulse'):return 'none',None
        if p is not None and self.fx_mode=='ultima':return p.get('style','ultima'),l.pulse_age
        if p is not None and self.fx_mode=='dome':
            age=l.pulse_age-pulse_ticks(p.get('style','ultima'))[0]
            if age>=0:return 'dome',age
        elif ((self.live.active or self.guided_demo is not None) and self.fx_mode=='dome' and l.source and self.source_on_tick is not None
              and self.art.effects.on(l.source_kind)):
            return 'dome',l.tick-self.source_on_tick
        return 'none',None
    def birth_charge_panel(self):
        return app_instruments.birth_charge_panel(self)
    def corona_panel(self):
        return app_instruments.corona_panel(self)
    def set_kind(self,kind):
        l=self.lab
        if kind==l.source_kind:return
        l.change('source_kind',kind)
        self.art.effects.xray_tick=None
        if not l.source:self.source_on_tick=None
        self.audio.play('relay')
        runner=getattr(self,'action_runner',None)
        key=runner.current.spec.id if runner is not None and runner.current is not None and runner.phase=='waiting' else None
        if kind=='corona' and key=='A38':return  # the following visual piece supplies the cue
        self.note('Corona en cámara · pulso idealizado con R.' if kind=='corona' and (key=='A37' or getattr(self,'live_exploration_free',False)) else KIND_NOTES[kind].format(STYLE_SHORT[l.pulse_style]))
    def capture(self):
        """Record at most one calibrated observation per displayed simulation tick."""
        if not self.recording or getattr(self,'clock_pending',None) is not None:return
        l=self.lab
        if l.pulse is None and self.capture_tick!=l.tick and (getattr(self,'action_clock',None) is None or self.action_clock.running):
            # Pure projection: REC never updates the periodic observation cache,
            # selected reading, labels, or active tracking segments.
            visible=l.optical_projection()
            l.frames.append([l.tick,l.time,l.center,l.voltage,PX,*self.win.get_size()]);self.capture_tick=l.tick
            if l.captures:
                take=l.captures[-1]
                changes=take.setdefault('air_changes', [])
                if not changes or changes[-1][1]!=l.air.data():
                    changes.append([l.tick, l.air.data()])
                dots=[[i,x,y,l.drops[i].epoch,l.drops[i].n] for i,(x,y) in visible.items()]
                take['frames'].append([l.tick,l.voltage,dots])
                take.setdefault('event_offsets',[]).append(len(l.events))
    def fit_measurements(self,readings,*,all_epochs=False):
        return app_notebook.fit_measurements(self, readings, all_epochs=all_epochs)

    def book(self):
        return app_notebook.book(self, AMBER=AMBER, MUTED=MUTED, NativeSurface=NativeSurface, TEXT=TEXT, font=font, txt=txt)

    def reading_selection_changed(self):
        return app_notebook.reading_selection_changed(self)

    def book_analysis_readings(self,res,sel):
        return app_notebook.book_analysis_readings(self, res, sel, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, txt=txt)

    def book_trajectory_plot(self,points,fit,residual):
        return app_notebook.book_trajectory_plot(self, points, fit, residual, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, SEA=SEA, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_readings_table(self,motion):
        return app_notebook.book_readings_table(self, motion, AMBER=AMBER, LINE=LINE, MUTED=MUTED, PANEL=PANEL, TEXT=TEXT, graph=graph, rect=rect, txt=txt)
    def book_individual(self,res,sel):
        return app_notebook.book_individual(self, res, sel, AMBER=AMBER, DIM=DIM, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, txt=txt)

    def book_results(self,res,tracked,sel):
        return app_notebook.book_results(self, res, tracked, sel, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, rule=rule, txt=txt)

    def book_results_legacy(self,res,tracked,sel):
        return app_notebook.book_results_legacy(self, res, tracked, sel, AMBER=AMBER, BG=BG, DIM=DIM, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, txt=txt)

    def book_measurement_compare(self,selected,matches):
        return app_notebook.book_measurement_compare(self, selected, matches, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, rect=rect, rule=rule, txt=txt)

    def book_estimator_matrix(self,comparison):
        return app_notebook.book_estimator_matrix(self, comparison, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, rect=rect, rule=rule, txt=txt)

    def book_estimator_compare(self,comparison):
        return app_notebook.book_estimator_compare(self, comparison, AMBER=AMBER, DIM=DIM, MUTED=MUTED, SEA=SEA, TEXT=TEXT, rect=rect, txt=txt)

    def book_force_plot(self,data):
        return app_notebook.book_force_plot(self, data, AMBER=AMBER, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_force_plot_legacy(self,data):
        return app_notebook.book_force_plot_legacy(self, data, AMBER=AMBER, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_quantization(self,res,tracked):
        return app_notebook.book_quantization(self, res, tracked, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, rule=rule, txt=txt)

    def fourier_result(self,resolved):
        return app_notebook.fourier_result(self, resolved)

    def fourier_validation_key(self,grouped):
        return app_notebook.fourier_validation_key(self, grouped)

    def fourier_control(self,key):
        return app_notebook.fourier_control(self, key)

    def book_fourier(self,resolved,candidate,mode):
        return app_notebook.book_fourier(self, resolved, candidate, mode, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_fourier_construction(self,resolved,mode,include_all,grouped,data,f,delta_axis):
        return app_notebook.book_fourier_construction(self, resolved, mode, include_all, grouped, data, f, delta_axis, AMBER=AMBER, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_fourier_animation(self,data,f,delta_axis,view):
        return app_notebook.book_fourier_animation(self, data, f, delta_axis, view, AMBER=AMBER, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_uncertainties_plot(self, resolved):
        return app_notebook.book_uncertainties_plot(self, resolved, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_quant_plot(self,charges,diag,candidate,mode):
        return app_notebook.book_quant_plot(self, charges, diag, candidate, mode, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, SEA=SEA, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_spacing(self,res,motion,legacy=False):
        return app_notebook.book_spacing(self, res, motion, legacy, AMBER=AMBER, DIM=DIM, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, draw=draw, rule=rule, txt=txt)

    def statistics_key(self,pool):
        return app_notebook.statistics_key(self, pool)

    def start_statistics(self):
        return app_notebook.start_statistics(self)

    def book_statistics(self,res,tracked):
        return app_notebook.book_statistics(self, res, tracked, AMBER=AMBER, BG=BG, DIM=DIM, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, rule=rule, txt=txt)

    def book_stat_plot(self,data,delta,mode):
        return app_notebook.book_stat_plot(self, data, delta, mode, AMBER=AMBER, BG=BG, LINE=LINE, MUTED=MUTED, SEA=SEA, draw=draw, rect=rect, rule=rule, txt=txt)

    def book_legacy_summary(self,res,sel,motion):
        return app_notebook.book_legacy_summary(self, res, sel, motion, AMBER=AMBER, DIM=DIM, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, rect=rect, txt=txt)

    def track_panel(self):
        return app_instruments.track_panel(self)

    def effects_panel(self):
        return app_overlays.effects_panel(self)

    def reticle_panel(self):
        return app_overlays.reticle_panel(self)

    def ion_visual_panel(self):
        return app_overlays.ion_visual_panel(self)

    def factory_safe(self):
        return app_overlays.factory_safe(self)

    def restore_factory_preferences(self):
        return app_overlays.restore_factory_preferences(self)

    def draw_settings(self):
        return app_overlays.draw_settings(self)

    def draw_tutorial_preview(self,pref):
        return app_overlays.draw_tutorial_preview(self, pref)

    def prepare_figure_export(self):
        return app_notebook.prepare_figure_export(self)

    def draw_export_options(self):
        return app_notebook.draw_export_options(self, MUTED=MUTED, SEA=SEA, TEXT=TEXT, draw=draw, rect=rect, txt=txt)

    def save_figure_export(self,bundle):
        return app_sessions.save_figure_export(self, bundle)

    def draw_session_details(self):
        """57N: ficha compacta, exclusivamente presentación de la cabecera guardada."""
        return app_notebook.draw_session_details(self, AMBER=AMBER, LINE=LINE, MUTED=MUTED, PANEL=PANEL, SEA=SEA, TEXT=TEXT, font=font, rect=rect, rule=rule, txt=txt)

    def overlay(self):
        return app_overlays.overlay(self)

    def prepare_raster(self, k):
        """Recreate only display resources on resolution changes, never the lab."""
        if getattr(self,'_cache_scale',None) != k:
            self._cache_scale=k
            self.clear_raster_caches()
        if self.art.raster_scale == k:return
        old=self.art
        old.release_oblivion_reader()
        with rendering(k):
            self.art=Art()
        self.art.magical_renderer=old.magical_renderer
        self.art.oblivion_renderer=old.oblivion_renderer
        self.art.cinematic_preferences=old.cinematic_preferences
        self.art.optics=old.optics
        self.art.effects=old.effects
        self.art.effects._add=self.art.effects._mask=self.art.effects._trail=None
        self.director.bases.clear();self.director.plates.clear()

    def clear_raster_caches(self):
        from effects import _halo_sprite, uv_glass, xray_ring_mask
        from optics import bokeh_sprite, mist_texture
        for cache in (_halo_sprite,uv_glass,xray_ring_mask,bokeh_sprite,mist_texture,ion_marker,arcade_sprite):
            cache.cache_clear()
        _scaled.clear()

    def draw(self):
        (w,h,x,y,self.scale),direct,size=self.graphics_route();self.offset=(x,y)
        # At exactly 720p the legacy buffer already has the target raster size.
        k=self.scale if direct else 1.0
        self.prepare_raster(k)
        # Precalentar el efecto elegido al entrar al ocular, no al pulsar la fuente.
        # No cargar el pesado atlas HQ mientras esté seleccionado el procedural.
        if not edition.scientific(self) and self.page in ('eye','capture') and self.art.magical_renderer=='procedural':
            self.art.magical_fx()
        if (not edition.scientific(self) and self.page in ('lab','eye','capture') and
                (self.lab.oblivion_active or (self.modal=='oblivion_confirm' and self.art.effects.on('pulse')))):
            self.art.oblivion_fx()
        else:
            self.art.release_oblivion_reader()
        self.win.fill((4,8,10))
        original=self.s
        if direct:
            self.s=NativeSurface(self.win.subsurface((x,y,w,h)),pg,(W,H))
        self.render_size=size
        try:
            with rendering(k):
                self.sync_focus_context()
                self.s.fill(BG);self.buttons=[];self.control_keys.clear();self.slider_positions.clear()
                if self.live_coach is not None and getattr(self,'action_runner',None) is None:
                    self.live_coach.update(self.lab,self.page,self.director.start is not None)
                if getattr(self,'technical_reader',None) is not None:technical_view.draw(self)
                elif getattr(self,'reference_open',False):reference.draw(self)
                elif self.page=='menu':self.home()
                elif self.page in PAGES:self.education.draw(self)
                elif self.page=='challenges':self.challenges_page()
                elif self.page in ('intruder','charge','invasion'):self.challenge.draw(self)
                elif self.page=='balance':self.challenge.draw(self,voltage_position(self.challenge.lab.volts))
                elif self.page=='capture':self.page='eye';self.instrument()
                elif self.page=='book':self.book()
                else:self.instrument()
                if self.modal:
                    self.buttons=[];self.control_keys.clear();self.slider_positions.clear();self.overlay()
                if self.keyboard_menu() and self.menu_focus not in self.navigation_keys():self.menu_focus=None
                self.draw_live_cue()
                self.draw_touch_rings()
        finally:
            self.s=original
        if not direct:
            self.win.blit(self.s if (w,h)==(W,H) else pg.transform.smoothscale(self.s,(w,h)),self.offset)
        if self.graphics_overlay:
            self.draw_graphics_diagnostics((w,h),direct)
        pg.display.flip()
    def draw_live_cue(self):
        runner=getattr(self,'action_runner',None)
        if runner is not None:
            if self.modal or getattr(self,'live_exploration_free',False):
                return  # unobscured ocular during optional exploration
            if self.page not in ('lab','eye','book'):
                return
            if not hasattr(runner,'visual_overlay'):
                runner.visual_overlay=ActionOverlay()
            targets=self.buttons
            if getattr(runner,'phase',None)=='waiting' and runner.current.spec.id in ('A02','A03','A04') and self.bench3d.active(self):
                targets=list(targets)
                if runner.current.spec.id in ('A02','A03'):targets.append((BENCH3D_AREA,'tutorial_bench'))
                else:
                    bounds=self.bench3d.tutorial_bulb_bounds()
                    if bounds:targets.append((bounds,'tutorial_bulb'))
            runner.visual_overlay.draw(pg,raw_surface(self.s),(W,H),targets,runner,font,
                                       preferences=getattr(getattr(self,'education',None),'tutorial_preferences',None))
            return
        coach=self.live_coach
        if coach is None or not coach.visible or self.modal:return
        cue=coach.cue(self.lab,self.page,self.director.start is not None,self.book_tab)
        # Outline the real hit targets without adding zones or intercepting input.
        for area,key in self.buttons:
            if cue_matches(key,cue.key):
                if cue.key=='press':
                    rect(self.s,area.inflate(10,10),(12,23,26),9,5)
                    rect(self.s,area.inflate(10,10),(255,242,195),9,3)
                else:rect(self.s,area.inflate(6,6),AMBER,7,3)

    def graphics_route(self):
        enabled=self.page not in PAGES or self.education.native_enabled(self.page)
        return render_route(self.win.get_size(),self.native_render,enabled)

    def render_quality_label(self):
        (w,h,_,_,_),direct,size=self.graphics_route()
        return mode_label(self.native_render,direct,size,(w,h))

    def magical_renderer_label(self):
        from av_availability import available
        if not available('magical_atlas',root=BASE.parent):return 'Magical · Procedural · Atlas no disponible'
        return 'Magical · '+('Procedural' if self.art.magical_renderer=='procedural' else 'Atlas')+' · F4'

    def toggle_magical_renderer(self):
        if edition.scientific(self):return
        if self.lab.pulse is not None:
            self.note('Espera a que termine el pulso para cambiar Magical.');return
        from av_availability import available
        if not available('magical_atlas',root=BASE.parent):
            self.note(self.magical_renderer_label());return
        self.art.magical_renderer='atlas' if self.art.magical_renderer=='procedural' else 'procedural'
        self.art.magical=None  # libera el modo anterior; el procedural se prepara en draw()
        self.note(self.magical_renderer_label())

    def toggle_graphics_diagnostics(self):
        self.graphics_overlay=not self.graphics_overlay
        self.graphics_details_at=-float('inf')

    def draw_graphics_diagnostics(self,area,direct):
        # Se dibuja al final, directamente en SDL, incluso en modo 720p.
        now=time.monotonic()
        if now-self.graphics_details_at>=.5:
            self.graphics_details=window_details(pg)
            self.graphics_details_at=now
        rows=diagnostic_rows(self.graphics_details,self.win.get_size(),area,
            self.render_size,direct,self.native_render,bool(self.win.get_flags() & pg.FULLSCREEN),self.scale,
            self.graphics_fps,self.graphics_frame_ms)
        rows.insert(0,('Versión instalada',self.version_label))
        if self.page=='eye':
            from ocular_profiles import LABELS
            ms=getattr(self,'ocular_ms',None)
            rows.append(('Ocular · perfil',LABELS[self.art.effects.ocular_profiles.active]))
            rows.append(('Ocular · dibujo / caché',f'{ms:.2f} ms · {len(self.art.profile_scopes)} fondos / {len(self.art.profile_motes)} sprites' if ms is not None else 'Sin muestra'))
        rows.append(('Magical', 'Procedural' if self.art.magical_renderer=='procedural' else 'Atlas'))
        rows.append(('Oblivion',self.art.oblivion_availability()))
        if self.art.oblivion is not None:
            rows.append(('Oblivion · caché raster',f'{self.art.oblivion.cache_bytes()/1024**2:.1f} MiB'))
            if hasattr(self.art.oblivion,'diagnostics'):
                rows.extend(self.art.oblivion.diagnostics())
        ww,hh=self.win.get_size()
        # Una escala propia evita que el panel resulte ilegible en ventanas pequeñas.
        k=min(1.5,ww/780,hh/max(560,110+22*len(rows)))
        fs=max(9,round(14*k)); header=max(11,round(18*k)); step=round(22*k)
        pad=max(5,round(12*k))
        labels=[glyph(a,fs,MUTED,'sans') for a,_ in rows]
        values=[glyph(b,fs,TEXT,'mono') for _,b in rows]
        head=glyph('Diagnóstico gráfico · F9',header,SEA,'bold')
        foot=glyph('F4: Magical  ·  F10: dibujo  ·  F11: pantalla completa',fs,DIM,'sans')
        width=max(head.get_width(),foot.get_width(),max(a.get_width() for a in labels)+max(b.get_width() for b in values)+2*pad)+2*pad
        height=3*pad+head.get_height()+len(rows)*step+foot.get_height()
        panel=pg.Surface((width,height),pg.SRCALPHA)
        panel.fill((10,20,24,246));pg.draw.rect(panel,LINE,panel.get_rect(),1,border_radius=5)
        panel.blit(head,(pad,pad));y=2*pad+head.get_height()
        for a,b in zip(labels,values):
            panel.blit(a,(pad,y));panel.blit(b,(width-pad-b.get_width(),y));y+=step
        panel.blit(foot,(pad,y))
        self.win.blit(panel,(max(0,ww-width-pad),pad))

    def toggle_render_quality(self):
        self.native_render=not self.native_render
        if self.native_render:
            self.education.native_guide=True
        self.note(self.render_quality_label())

    def refresh_library(self):
        return app_sessions.refresh_library(self)

    def manage_library(self,move):
        return app_sessions.manage_library(self, move)

    def session_name_dialog(self):
        return app_sessions.session_name_dialog(self)

    def choose_file(self):
        return app_sessions.choose_file(self)
    def ingest(self,p):
        return app_sessions.ingest(self, p)
    def release(self):
        l=self.lab
        if l.held:
            runner=getattr(self,'action_runner',None)
            if runner is not None and runner.preparing_bulb and l.compression<1.-1e-9:
                self.cancel_press();return
            self.audio.stop('aspirate')
            academic=bool(runner is not None and getattr(runner,'academic',False) and runner.preparing_bulb)
            # The academic spray owns the complete film/ocular handoff, not a separate navigation action.
            if academic and self.page=='lab':self.auto_eye=True
            requested=not edition.scientific(self) and self.page=='lab' and (academic or self.cinema and self.art.effects.flags['master'])
            delayed=requested and self.auto_eye and (academic or not getattr(getattr(self,'live',None),'active',False)) and getattr(self,'guided_demo',None) is None
            ids=l.release(entry_delay=LENGTH if delayed else 0)
            if l.events and l.events[-1]['event']=='pulverizacion':
                film=bool(ids and requested)
                self.art.optics.spray(ids,l.tick+LENGTH if film else l.tick)
                if ids and self.page=='lab':
                    if self.auto_eye:
                        # Set the future ocular before rendering the first cinematic frame.
                        l.change('center',optical_bounds(l.gap)[1])
                    if film:
                        radii=[l.spray_radius(i) for i in ids[:8]]
                        self.director.begin(l.tick,len(ids),radii,ids[:8])
                    elif self.auto_eye:
                        self.page='eye'
                self.audio.play(SHOTS[0].sound)
                if not ids:
                    if academic:self.auto_eye=False
                    self.note('Pulso breve. Ninguna gota entró al campo observado.')
                elif l.source_kind=='corona' and l.corona_last_tick==l.tick:
                    self.audio.play('shutter')
                    if runner is None or runner.current is None or runner.current.spec.id!='A40':self.note('Corona aplicada al aerosol · descarga consumida.')
    def end_film(self, fade=True):
        self.lab.admit_inlet(force=True)
        self.art.optics.handoff(self.lab.tick)
        last=self.lab.corona_last_tick
        if last is not None and self.director.start==last and self.auto_eye:
            self.corona_visual=(self.lab,last,self.lab.tick)
        self.director.start=None
        if self.auto_eye:
            self.page='eye'
            self.eye_fade=self.lab.tick if fade else None
        if getattr(self,'live_guided',False):self.auto_eye=False

    def advance(self):
        return app_runtime.advance(self)

    def draw_touch_rings(self):
        now=time.monotonic()
        if not self.art.effects.flags['master']:
            self.touch_rings.clear()
        self.touch_rings=[(p,start) for p,start in self.touch_rings if now-start<.30]
        for point,start in self.touch_rings:
            if self.recording and self.page=='eye' and math.dist(point,(418,408))<258:continue
            age=(now-start)/.30
            radius=round(6+17*(1-(1-age)**2))
            layer=raster_surface(pg,(52,52),pg.SRCALPHA)
            draw.circle(layer,(*SEA,round(220*(1-age))),(26,26),radius,2)
            self.s.blit(layer,(round(point[0])-26,round(point[1])-26))

    def sync_fx_audio(self):
        """La música de Ultima sigue al reloj de la simulación: se corta al salir del ocular o apagar la fuente y se pausa con los menús."""
        self.audio.menu_music(self.page in ('menu','challenges'))
        self.audio.room(self.page in ('lab','eye','capture'))
        gate=getattr(self,'action_clock',None)
        physical_audio=gate is None or gate.running
        self.audio.xray_tube(physical_audio and self.lab.source and self.lab.source_kind=='xray'
                             and self.page in ('lab','eye','capture') and not self.modal and not self.paused)
        hum=(physical_audio and self.art.effects.on('hum') and self.lab.voltage and self.page in ('lab','eye','capture')
             and not self.modal and not self.paused and (self.guided_demo is None or self.guided_demo.running))
        self.audio.field(min(3,int(4*strength(self.lab))) if hum else None)
        p=self.lab.pulse
        # Oblivion is a purge, independent of the ionization style and source.
        self.audio.sync_oblivion(p if self.lab.oblivion_active else None,
                                 self.lab.pulse_age/HZ,
                                 self.page in ('eye','capture') and not self.modal
                                 and not self.paused and self.clock_running()
                                 and self.art.effects.flags['oblivion_sound'])
        for style in PULSE_STYLES:
            if self.lab.dedicated_cinematic:
                self.audio.sync_cinematic(style,p if p['style']==style else None,self.lab.pulse_age/HZ,
                    self.page in ('eye','capture') and not self.modal and not self.paused and self.clock_running()
                    and self.art.effects.flags[style+'_sound'])
                continue
            self.audio.stop_cinematic(style)
            if style not in self.audio.channels:continue
            if (self.page not in ('eye','capture') or p is None or self.fx_mode!='ultima'
                    or p.get('style','ultima')!=style or not self.art.effects.on('pulse')):
                self.audio.stop(style)
            else:
                self.audio.hold(style,bool(self.modal) or self.paused)

    def flash_overlay(self,s,cx,cy):
        if not self.art.effects.on('ions'):return
        for i,event in self.flashes.items():
            tick,kind=event if isinstance(event,tuple) else (event,self.lab.source_kind)
            if kind in ('xray','uv') and not self.art.effects.on('ions_'+kind):continue
            if i not in self.lab.visible:continue
            x,y=self.lab.visible[i]
            age = self.lab.tick - tick
            if 0 <= age < FLASH_TICKS:
                s.blit(ion_marker(age,FLASH_TICKS),(cx+x-3,cy+y-3))

    def cancel_press(self):
        self.lab.held=False;self.lab.prime_left=0;self.lab.compression=0;self.lab.dose=0;self.lab.suction=0;self.drag=None;self.audio.stop('aspirate')
    def move_slider(self,data):
        return app_actions.move_slider(self, data)
    def act(self,key):
        return app_actions.act(self, key)
    def toggle_fullscreen(self):
        """One display switch for the lab, menu and guide."""
        self.stop_rec()
        self.drag=None
        self.bench3d.clear_gesture(self)
        self.bench3d.close()  # release offscreen context before SDL mode switch
        if self.full:
            new_win=pg.display.set_mode(self.rest,pg.RESIZABLE)
        else:
            self.rest=self.win.get_size()
            new_win=pg.display.set_mode((0,0),pg.FULLSCREEN)
        self.win=new_win
        self.graphics_details_at=-float("inf")
        self.full=not self.full
        _,_,x,y,self.scale=viewport(*self.win.get_size())
        self.offset=(x,y)

    def stop_rec(self):
        if self.recording:
            self.recording=False
            self.lab.log('fin_captura')
            self.lab.captures[-1]['event_end']=len(self.lab.events)

    def request_cinematic(self,style):
        if self.page not in ('lab','eye') or self.modal:return
        l=self.lab;cfg=edition.technique(self,style)
        if l.pulse is not None or l.held or self.director.start is not None:
            raise UserError('Espera a que termine el pulso o la pulverización.')
        if not l.live and cfg['role']!='visual':self.note('La cámara está vacía.');return
        if not edition.scientific(self) and not self.art.effects.on('pulse'):raise UserError('Activa los efectos de pulso en Ajustes.')
        if self.art.effects.flags[style+'_confirm']:
            self.modal=style+'_confirm';self.drag=None
            if style=='oblivion' and not edition.scientific(self):self.art.refresh_oblivion()
        else:self.execute_cinematic(style)

    def execute_cinematic(self,style):
        l=self.lab;cfg=edition.technique(self,style)
        if l.pulse is not None or l.held or self.director.start is not None:
            raise UserError('Espera a que termine el pulso o la pulverización.')
        if edition.scientific(self):
            if self.page not in ('lab','eye'):return
            if not l.live:self.modal=None;self.note('La cámara está vacía.');return
            edition.apply_without_film(l,style,cfg['role'],cfg['scope'])
            if cfg['role']=='purge':self.stop_rec();self.flashes.clear()
            self.modal=None;self.drag=None;self.page='eye';self.eye_fade=None
            self.stop_pulse_audio()
            self.clock_resume_pending=True
            self.note(edition.label(self,style,STYLE_SHORT[style])+' · operación aplicada')
            return
        if not self.art.effects.on('pulse'):raise UserError('Activa los efectos de pulso en Ajustes.')
        if style=='oblivion':
            self.art.refresh_oblivion();self.art.oblivion_fx()
        else:self.art.pulse_fx(style)
        l.fire_cinematic(style,cfg['role'],cfg['scope'])
        self.modal=None;self.drag=None;self.page='eye';self.eye_fade=None
        self.stop_pulse_audio()
        self.note(STYLE_SHORT[style]+' · '+ROLE_LABELS[cfg['role']])

    def execute_purge(self, cinematic):
        if cinematic:return self.execute_cinematic('oblivion')
        l=self.lab
        if l.pulse is not None or l.held or self.director.start is not None:
            raise UserError('Espera a que termine el pulso o la pulverización antes de limpiar.')
        if not l.live:self.modal=None;self.note('La cámara ya está vacía.');return
        count=l.purge_chamber()
        self.stop_rec();self.flashes.clear();self.modal=None;self.drag=None
        self.note(f'Cámara limpia · {count} gotas retiradas · registros conservados.')

    def balance_action(self,key):
        challenge=self.challenge
        if key=='balance_retry' and challenge.phase!='ready':
            self.challenge=BalanceChallenge()
            self.challenge.phase='playing'
        elif key=='balance_start' and challenge.phase=='ready':
            challenge.phase='playing'
        elif key=='balance_pause' and challenge.phase in ('playing','paused'):
            challenge.phase='paused' if challenge.phase=='playing' else 'playing'
        elif challenge.phase in ('ready','playing') and key=='balance_sign':
            challenge.lab.change('sign',-challenge.lab.sign)
            self.audio.play('relay')
            return
        elif isinstance(key,tuple) and key[:2]==('slider','balance_volt'):
            self.drag=key
            self.move_slider(key)
            return
        else:
            return
        self.drag=None
        self.buttons.clear()

    def arcade_action(self,key):
        game=self.challenge
        if key=='arc_main':
            if game.phase=='cleared':game.next_wave()
            elif game.phase=='won':self.challenge=Invasion()
            elif game.phase=='lost':game.prepare()
            elif game.phase in ('ready','paused'):game.phase='playing'
            elif game.phase=='playing':game.phase='paused'
        elif key=='invasion_pause' and game.phase in ('playing','paused'):
            game.phase='paused' if game.phase=='playing' else 'playing'
        elif game.phase in ('ready','playing'):
            lab=game.lab
            if isinstance(key,tuple) and key[0]=='arc_field':
                game.command(key[1])
            elif key=='arc_flip':lab.change('sign',-lab.sign)
            elif key=='arc_toggle':game.command(0 if lab.field else lab.sign)
            else:return
            self.audio.play('relay')
        self.buttons.clear()

    def charge_action(self,key):
        game=self.challenge
        if isinstance(key,tuple):
            action,value=key
            if action=='charge_voltage' and game.phase=='plan' and value in VOLTAGES:
                game.voltage=value
            elif action=='charge_measure' and value in ('Manual','Asistido'):
                if game.phase=='playing' and value==game.method:game.finish()
                else:game.begin(value)
            elif action=='charge_answer' and game.phase=='plan' and value in CHARGES:
                game.answer=value
        elif key=='charge_finish':game.finish()
        elif key=='charge_pause' and game.phase in ('playing','paused'):
            game.phase='paused' if game.phase=='playing' else 'playing'
        elif key=='charge_submit':
            game.submit()
            if game.phase=='result':self.audio.play('mark')
        elif key=='charge_new' and game.phase=='result':self.challenge=ChargeChallenge()
        self.buttons.clear()

    def intruder_action(self,key):
        game=self.challenge
        if key=='intruder_start' and game.phase=='ready':
            game.phase='playing'
        elif key=='intruder_pause' and game.phase in ('playing','paused'):
            game.phase='paused' if game.phase=='playing' else 'playing'
        elif isinstance(key,tuple) and key[0]=='suspect' and game.phase=='review':
            game.choice=key[1]
        elif isinstance(key,tuple) and key[:2]==('slider','intruder_time') and game.phase=='review':
            self.drag=key
            self.move_slider(key)
            return
        elif key=='intruder_submit' and game.phase=='review':
            game.submit()
            if game.phase=='result':self.audio.play('mark')
        elif key=='intruder_new' and game.phase=='result':
            self.challenge=IntruderChallenge()
        else:
            return
        self.drag=None
        self.buttons.clear()

    def nudge_voltage(self, steps, modifiers):
        return app_events.nudge_voltage(self, steps, modifiers)

    def keyboard_menu(self):
        return app_events.keyboard_menu(self)

    def sync_focus_context(self):
        return app_events.sync_focus_context(self)

    def navigation_keys(self):
        return app_events.navigation_keys(self)

    def navigate_menu(self,k,mods):
        return app_events.navigate_menu(self, k, mods)

    def activate_control(self,key,keep_focus=False):
        return app_events.activate_control(self, key, keep_focus)

    def active_read_picker(self):
        return app_events.active_read_picker(self)

    def read_picker_key(self,k):
        return app_events.read_picker_key(self, k)

    def read_picker_event(self,e):
        return app_events.read_picker_event(self, e)

    def keydown(self,k,modifiers=None):
        return app_events.keydown(self, k, modifiers)
    def event(self,e):
        return app_events.event(self, e)
    def guarded(self, operation, *args):
        return app_runtime.guarded(self, operation, *args)

    def advance_book(self,elapsed):
        return app_runtime.advance_book(self, elapsed)

    def cancel_clock_technique(self):
        return app_runtime.cancel_clock_technique(self)

    def change_clock_rate(self,key):
        return app_runtime.change_clock_rate(self, key)

    def clock_rate(self):
        return app_runtime.clock_rate(self)

    def clock_running(self):
        return app_runtime.clock_running(self)

    def clock_target(self):
        return app_runtime.clock_target(self)

    def run(self):
        return app_runtime.run(self)
if __name__=='__main__':App().run()
