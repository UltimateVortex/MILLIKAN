"""62C6: literal action dispatch. App retains all mutable state.
App binds its original slider_voltage helper. No import of App.
"""
import math
import edition_runtime as edition
from pathlib import Path
import archive
import app_sessions
from visual import font, glyph, txt, draw
from physics import (BIRTH_CHARGE_RANGES, ION_RANGES, CORONA_RANGES, GAP_MIN, GAP, T_RANGE, P_RANGE,
    BIRTH_CHARGE_DEFAULTS, SOURCE_KINDS, BIRTH_CHARGE_MODELS, PX, CORONA_DEFAULTS, ION_RATE,
    CORONA_SIGNS, CORONA_SIZES, PULSE_STYLES, ULTIMA_MODES, ULTIMA_SIZES, ION_SCALINGS, OILS, optical_center)
from statistics_view import REPLICATES as STAT_REPLICATES
from education import technical, reference
from education.live import blocked
from education.content import PAGES
from equilibrio import BalanceChallenge
from intrusa import IntruderChallenge
from carga import ChargeChallenge
from invasion import Invasion
from cinematic_roles import STYLES as CINE_STYLES, ROLES as CINE_ROLES, next_key as cine_next_key, preferences as cine_preferences
from effects import VIEWS
from book_navigation import active_tab, ROUTES
from errors import UserError
from education.actions import set_reticle_visible, reticle_visible
from spacing import observations, spacing_proposal
from app_constants import FX_MODES


def move_slider(self,data):
    _,key,x,w=data
    if not edition.allowed(self,key):return
    t=min(1,max(0,(self.mouse[0]-x)/w));l=self.lab
    if key=='fourier_anim_progress':
        from fourier_sweep import current
        state=current(self)
        if state is not None:state.seek(t)
        return
    if key=='fourier_build_progress':
        from fourier_construction import visible
        state=getattr(self,'fourier_build',None)
        if state is not None and visible(self):state.seek(round(t*state.total))
        return
    if key=='fourier_cursor':
        if self.page=='book' and self.book_tab=='quantization' and not self.modal and not self.live.active and getattr(self,'guided_demo',None) is None and getattr(self,'action_clock',None) is None and getattr(self,'quant_mode','') in ('fourier','differences','absolute'):
            from fourier_explorer import cursor_frequency
            bounds=getattr(self,'fourier_plot_bounds',None)
            if bounds:self.fourier_cursor=cursor_frequency(bounds,t,getattr(self,'fourier_delta_axis',False))
        return
    if key=='tutorial_intensity':
        if self.modal=='settings' and getattr(self,'settings_section','audio')=='tutorial':
            try:self.education.configure_tutorial(intensity=round(10+90*t))
            except OSError:self.note('No se pudieron guardar los ajustes del tutorial.')
        return
    if key.startswith('birth_charge_'):
        if self.modal=='birth_charge_settings' and key in BIRTH_CHARGE_RANGES and not l.cinematic_locked and not self.live.active and self.guided_demo is None:
            if l.birth_charge_model=='legacy' or (key=='birth_charge_sigma' and l.birth_charge_model!='gaussian'):return
            lo,hi=BIRTH_CHARGE_RANGES[key];l.change(key,lo+(hi-lo)*t)
        return
    if key in ION_RANGES:
        if self.modal=='sources' and key.startswith(getattr(self,'source_settings_kind',l.source_kind)+'_') and not l.cinematic_locked and not self.live.active and self.guided_demo is None:
            lo,hi=ION_RANGES[key];l.change(key,lo+(hi-lo)*t)
        return
    if key.startswith('corona_'):
        if self.modal=='sources' and key in CORONA_RANGES and not l.cinematic_locked:
            lo,hi=CORONA_RANGES[key];l.change(key,round(lo+(hi-lo)*t))
        return
    if key.startswith('volume_'):
        if self.modal=='volume_settings':self.audio.set_volume(key[7:],round(100*t))
        return
    if key.startswith('xray_edge_'):
        from optical_details import XRAY_RANGES
        channel=key[len('xray_edge_'):]
        if self.modal=='ion_visual_settings' and getattr(self,'ion_visual_kind','xray')=='xray' and channel in XRAY_RANGES and self.art.effects.xray_edge_options['enabled'] and not l.cinematic_locked:
            lo,hi=XRAY_RANGES[channel];self.art.effects.xray_edge_options[channel]=round(lo+(hi-lo)*t)
        return
    if key.startswith('ion_visual_'):
        from optical_details import ION_VISUAL_RANGES
        channel=key[len('ion_visual_'):];kind=getattr(self,'ion_visual_kind','xray')
        if self.modal=='ion_visual_settings' and channel in ION_VISUAL_RANGES and channel.startswith(kind+'_') and self.art.effects.flags[kind] and not l.cinematic_locked:
            lo,hi=ION_VISUAL_RANGES[channel]
            self.art.effects.ion_visual_options[channel]=round(lo+(hi-lo)*t)
        return
    if key=='reticle_intensity':
        if self.modal=='reticle_settings' and not l.cinematic_locked:self.art.effects.reticle_options['intensity']=round(100*t)
        return
    if key.startswith('ocular_level_'):
        from ocular_profiles import LEVELS
        channel=key[len('ocular_level_'):]
        if self.modal=='ocular_advanced' and channel in LEVELS and not l.cinematic_locked:
            self.art.effects.ocular_profiles.set_level(channel,round(LEVELS[channel][1]*t))
        return
    if key.startswith('oblivion_light_'):
        from oblivion_light import LEVEL_MAX
        channel=key[len('oblivion_light_'):]
        if self.modal=='oblivion_light_settings' and channel in LEVEL_MAX and not l.cinematic_locked:
            self.art.effects.oblivion_light_levels[channel]=round(LEVEL_MAX[channel]*t)
        return
    if l.cinematic_locked:return
    if key=='intruder_time':
        if self.page=='intruder':self.challenge.seek(t)
        return
    if key=='balance_volt':
        if self.page=='balance' and self.challenge.phase in ('ready','playing'):
            self.challenge.lab.change('volts',slider_voltage(t))
        return
    if key=='frame':self.frame=round((len(self.valid_take(False)['frames'])-1)*t)
    elif key=='gap':
        gap=round((GAP_MIN + t*(GAP-GAP_MIN))*100000)/100000
        if gap!=l.gap:
            l.set_gap(gap)
            self.stop_rec()
    elif key=='reading_page' and self.page=='book' and self.book_tab=='readings' and not self.modal:
        visible=self.reading_selection.visible(l)
        if visible:self.index=visible[round(t*((len(visible)-1)//8))*8]
    elif key=='tracking_page':self.track_book.seek(t)
    elif key=='charge_page' and self.page=='book' and self.book_tab=='tracking_charges' and not self.modal:self.track_book.charge_seek(l,t)
    elif key=='candidate':
        l.candidate=t*self.spacing_limit or None
        self.fit=l.spacing_note='Propuesta manual' if l.candidate else None
        self.reading_motion.fit_age=self.reading_motion.BADGE_TIME
    elif key=='volt':l.change('volts',slider_voltage(t))
    elif key=='temp':
        l.set_air(round(T_RANGE[0]+(T_RANGE[1]-T_RANGE[0])*t,2),l.air.pressure_Pa)
    elif key=='pressure':
        l.set_air(l.air.temperature_K,round(P_RANGE[0]+(P_RANGE[1]-P_RANGE[0])*t))
    else:
        l.change(key,round(t,2))
        if key=='light':
            gate=getattr(self,'action_clock',None)
            if gate is not None and not gate.running:self.art.optics.settle_lamp(l.light,l.tick)
            else:self.art.optics.set_lamp(l.light,l.tick)

def act(self,key):
    if not edition.allowed(self,key):return
    if key=='public_guided':
        if edition.scientific(self):self.start_live()
        return
    if self.modal=='factory_confirm':
        if key in ('close','factory_cancel'):self.modal='settings'
        elif key=='factory_apply':self.restore_factory_preferences()
        return
    if key=='factory_ask' and self.modal=='settings':
        if self.factory_safe():self.modal='factory_confirm'
        else:self.note('Finaliza la captura, la demostración o la cinemática antes de restaurar.')
        return
    if getattr(self,'fourier_draft',None) is not None and key!='fourier_edit':self.fourier_draft=None
    if isinstance(key,str) and key.startswith('fourier_'):
        self.fourier_control(key);return
    if getattr(self,'stat_seed_draft',None) is not None and key!='stat_seed_edit':self.stat_seed_draft=None
    if (getattr(self,'page',None)=='book' and getattr(self,'book_tab',None)=='statistics' and not getattr(self,'modal',None)):
        if key in ('stat_omit_prev','stat_omit_next'):
            self.stat_omission_page=max(0,getattr(self,'stat_omission_page',0)+(1 if key=='stat_omit_next' else -1));return
        if key in ('stat_seed_edit','stat_reset','stat_seed') or (isinstance(key,tuple) and key[0]=='stat_replicates'):
            job=getattr(self,'stat_job',None)
            if job is not None and not job.done.is_set():return
            if key=='stat_seed_edit':
                self.stat_seed_draft='' if getattr(self,'stat_seed_draft',None) is None else None
            elif key=='stat_reset':self.stat_replicates=300;self.stat_seed=53
            elif key=='stat_seed':self.stat_seed=(getattr(self,'stat_seed',53)+1)%1000000
            elif key[1] in STAT_REPLICATES:self.stat_replicates=key[1]
            self.stat_omission_page=0
            return
    if key=='exit_request':self.request_exit();return
    if key=='tutorial_register':
        runner=getattr(self,'action_runner',None)
        if (runner is not None and runner.phase=='waiting' and runner.current.spec.id=='A18'
                and self.page=='eye' and not self.modal and self.lab.tracks.enabled and self.lab.visible):
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
        return
    if self.modal=='exit_confirm':
        if key in ('close','exit_cancel'):self.cancel_exit()
        elif key=='exit_save' and self.exit_has_changes:self.finish_exit(True)
        elif key=='exit_discard':self.finish_exit(False)
        return
    if self.page=='menu' and not getattr(self,'reference_open',False):
        if key=='continue_experiment' and self.modal is None:
            self.resume_experiment();return
        if key=='new_experiment' and self.modal is None:
            self.pinned_info=None
            self.new()
            return
        if key=='home_resources' and self.modal is None:
            self.modal=key;self.pinned_info=None
            return
        # Close the chooser before dispatching to the original handlers.
        if self.modal=='home_resources' and key in ('science_guide','demo','reference_open','technical_open'):
            self.modal=None
    if isinstance(key,tuple) and len(key)==2 and key[0]=='reconstruction_mode':
        l=self.lab
        if (self.modal=='settings' and getattr(self,'settings_section','audio')=='experiment'
                and key[1] in ('general','general_shared','legacy','general_weighted')
                and self.page=='menu' and getattr(self,'suspended_page',None)):
            self.new_reconstruction_mode=key[1];return
        if (self.modal=='settings' and getattr(self,'settings_section','audio')=='experiment'
                and key[1] in ('general','general_shared','legacy','general_weighted')
                and not self.live.active and self.guided_demo is None and not l.guided
                and not l.reconstruction_locked and not l.cinematic_locked):
            l.set_reconstruction_mode(key[1])
            self.new_reconstruction_mode=key[1]
            self.reading_motion.reset(l)
            self.reading_selection.cache=None
            self.stat_reading_cache=None
        return
    if key=='bench3d_skip_film':
        if self.bench3d.film_available(self):self.end_film(False)
        return
    if isinstance(key,tuple) and len(key)==2 and key[0]=='settings_tab':
        if self.modal=='settings' and key[1] in ('audio','display','experiment','effects','tutorial'):
            self.settings_section=key[1];self.pinned_info=None;self.drag=None
        return
    if key in ('tutorial_arrows','tutorial_reset') or (isinstance(key,tuple) and len(key)==2 and key[0] in ('tutorial_effect','tutorial_color')):
        if self.modal!='settings' or getattr(self,'settings_section','audio')!='tutorial':return
        from education.tutorial_preferences import DEFAULTS,MODES,COLORS
        edu=self.education
        if key=='tutorial_reset':changes=DEFAULTS
        elif key=='tutorial_arrows':changes={'arrows':not edu.tutorial_preferences['arrows']}
        elif key[0]=='tutorial_effect' and key[1] in dict(MODES):changes={'effect':key[1]}
        elif key[0]=='tutorial_color' and key[1] in COLORS:changes={'color':key[1]}
        else:return
        try:edu.configure_tutorial(**changes)
        except OSError:self.note('No se pudieron guardar los ajustes del tutorial.')
        return
    if key=='cover_preference' and self.modal=='settings':
        if self.bench3d.enabled:self.bench3d.set_cover_preference(self,not self.bench3d.cover_animated)
        return
    if key=='bench3d_preference' and self.modal=='settings':
        self.bench3d.set_preference(self,not self.bench3d.enabled);return
    if key=='bench3d_toggle':
        self.bench3d.clear_gesture(self);self.bench3d.toggle(self);return
    if key=='bench3d_cut':
        b=self.bench3d
        if b.active(self):
            b.toggle_cut()
        return
    if key=='bench3d_reset' or (isinstance(key,tuple) and key[0] in ('bench3d_select','bench3d_rotate','bench3d_view')):
        b=self.bench3d
        if not b.active(self):return
        if key=='bench3d_reset':b.a[:]=[0,120,240];b.aux[:]=[180,300];b.reset()
        elif key[0]=='bench3d_select':b.selected=key[1]
        elif key[0]=='bench3d_rotate':b.rotate(key[1])
        elif key[0]=='bench3d_view':b.preset(key[1])
        return
    if key=='technical_open' and self.page=='menu' and not self.modal and not getattr(self,'reference_open',False):
        self.technical_reader=technical.Reader(Path(__file__).resolve().parent/'documentacion'/'modelo_fisico')
        self.reference_open=True;self.drag=None;self.buttons.clear();self.control_keys.clear();return
    reader=getattr(self,'technical_reader',None)
    if reader is not None:
        if key in ('reference_close','reference_open'):
            self.technical_reader=None;self.reference_open=False;self.modal='home_resources'
        elif key=='tech_search':reader.focus_search()
        elif key=='tech_clear':reader.search('');reader.focus_search()
        elif isinstance(key,tuple) and len(key)==2:
            reader.focus_search(False)
            if key[0]=='tech_group':reader.change_group(key[1])
            elif key[0]=='tech_select':reader.select(key[1])
            elif key[0]=='tech_index':reader.move_index(key[1])
            elif key[0]=='tech_page':reader.move(key[1])
            elif key[0]=='tech_match':reader.request_match(key[1])
        self.buttons.clear();self.control_keys.clear();return
    if getattr(self,'reference_open',False):
        if key in ('reference_close','reference_open'):
            self.reference_open=False
        elif isinstance(key,tuple) and len(key)==2 and key[0]=='reference_select':
            self.reference_index=max(0,min(len(reference.PAGES)-1,key[1]))
        self.buttons.clear();self.control_keys.clear();return
    if key=='reference_open' and self.page=='menu' and not self.modal:
        self.reference_open=True;self.reference_index=0;self.drag=None
        self.buttons.clear();self.control_keys.clear();return
    if key=='magical_renderer':
        self.toggle_magical_renderer();return
    if key=='graphics_diagnostics':
        self.toggle_graphics_diagnostics();return
    if self.live.active:
        if key in ('menu','live_return'):
            self.end_live();return
        if key=='live_reset':
            self.reset_live();return
        if self.guided_demo is not None:
            if key=='live_next':self.next_guided_demo()
            elif key=='live_free':self.free_guided_demo()
            return
        if blocked(key):
            self.note('Acción no disponible en una demostración temporal.');return
    if self.page in PAGES:
        self.education.act(self,key)
        return
    if self.page=='menu' and not self.modal and key in PAGES:
        self.education.open(self,key)
        return
    l=self.lab
    gate=getattr(self,'action_clock',None)
    if getattr(self,'live_exploration_free',False):
        if key in ('track_enable','track_all','track_chosen','manual','auto','capture','lab','purge','purge_confirm','oblivion','cinematic_ultima','cinematic_magical','ultima_confirm','magical_confirm','oblivion_confirm'):
            return  # keep the completed academic acquisition separate
        if key=='book':
            if getattr(self,'clock_pending',None) is not None or l.pulse is not None or l.held or self.director.start is not None:return
            if l.source:l.change('source',False)
            if l.corona_armed:l.arm_corona(False)
            self.source_on_tick=None
            self.clock_level=0;self.clock_resume_pending=True
            self.live_exploration_free=False;gate.freeze()
    if gate is not None and gate.mode!='free' and (key in ('oblivion','cinematic_ultima','cinematic_magical','purge','purge_confirm','ultima_confirm','magical_confirm','oblivion_confirm') or (key=='source' and l.source_kind=='ultima')):
        self.note('F12: modo libre para ejecutar un pulso.');return
    runner=getattr(self,'action_runner',None)
    if runner is not None and runner.current is not None and runner.current.spec.id in ('A37','A38','A39','A40') and runner.phase in ('waiting','observing'):
        if key in ('track_enable','track_all','track_chosen','manual','auto','capture','field','sign') or (runner.phase=='observing' and isinstance(key,tuple) and key[0]=='srckind'):return
        if runner.current.spec.id in ('A38','A39','A40'):
            if key=='source' and not (runner.current.spec.id=='A39' and runner.phase=='waiting'):return
            if isinstance(key,tuple) and key[0]=='srckind' and runner.current.spec.id!='A38':return
    if l.cinematic_locked and self.page in ('lab','eye','capture') and key not in ('pause','close','save','menu','exit_request'):
        return  # no modificar el experimento durante la purga
    if key in ('clock_down','clock_up','clock_reset'):
        self.change_clock_rate(key)
        return
    if self.page=='menu' and key=='challenges':
        self.page='challenges'
        self.buttons.clear()
        return
    if self.page in ('challenges','balance','intruder','charge','invasion'):
        if key=='challenge_back':
            self.page='menu' if self.page=='challenges' else 'challenges'
            self.challenge=None
        elif self.page=='challenges' and key in ('balance','intruder','charge','invasion'):
            self.page=key
            game_type={'balance':BalanceChallenge,'intruder':IntruderChallenge,'charge':ChargeChallenge,'invasion':Invasion}
            self.challenge=game_type[key]()
        elif self.page=='balance':
            self.balance_action(key)
            return
        elif self.page=='invasion':
            self.arcade_action(key)
            return
        elif self.page=='charge':
            self.charge_action(key)
            return
        elif self.page=='intruder':
            self.intruder_action(key)
            return
        self.buttons.clear()
        self.drag=None
        return
    if key=='birth_charge_settings':
        if self.modal=='settings' and not self.live.active and self.guided_demo is None:
            self.modal=key;self.drag=None;self.pinned_info=None
        return
    if key=='birth_charge_reset':
        if self.modal=='birth_charge_settings' and not self.live.active and self.guided_demo is None:
            for k,v in BIRTH_CHARGE_DEFAULTS.items():l.change(k,v)
        return
    if isinstance(key,tuple):
        if key[0]=='source_settings_tab':
            if self.modal=='sources' and key[1] in SOURCE_KINDS and not self.live.active and self.guided_demo is None:
                self.source_settings_kind=key[1];self.drag=None
        elif key[0]=='ion_visual_tab':
            if self.modal=='ion_visual_settings' and key[1] in SOURCE_KINDS:
                self.ion_visual_kind=key[1];self.drag=None;self.menu_focus=None
        elif key[0]=='birth_charge_model':
            if self.modal=='birth_charge_settings' and not self.live.active and self.guided_demo is None and key[1] in BIRTH_CHARGE_MODELS:
                l.change('birth_charge_model',key[1])
        elif key[0]=='effect':
            flags=self.art.effects.flags
            flags[key[1]]=not flags[key[1]]
            if key[1] in ('master','book'):self.reading_motion.observe(l,False)
            if key[1]=='master' and not flags['master'] and self.director.start is not None:
                self.end_film(False)
            self.sync_fx_audio()
        elif key[0]=='effect_strength' and key[1]=='oblivion_overlay':
            self.art.effects.cycle_overlay_strength()
        elif key[0] in ('cine_role','cine_key','cine_scope') and self.modal=='cinematics_settings' and l.pulse is None and key[1] in CINE_STYLES:
            cfg=self.art.cinematic_preferences;style=key[1];row=cfg[style]
            if key[0]=='cine_role':row['role']=CINE_ROLES[(CINE_ROLES.index(row['role'])+1)%len(CINE_ROLES)]
            elif key[0]=='cine_key':row['key']=cine_next_key(cfg,style)
            elif row['role'] not in ('purge','visual'):row['scope']='ocular' if row['scope']=='all' else 'all'
        elif key[0] in ('reticle_toggle','reticle_color') and self.modal=='reticle_settings':
            from optical_details import RETICLE_TOGGLES, RETICLE_COLORS
            p=self.art.effects.reticle_options
            if key[0]=='reticle_toggle' and key[1] in RETICLE_TOGGLES:p[key[1]]=not p[key[1]]
            elif key[0]=='reticle_color' and key[1] in RETICLE_COLORS:p['color']=key[1]
        elif key[0]=='ocular_profile' and self.modal=='ocular_profiles':
            self.art.effects.ocular_profiles.select(key[1])
        elif key[0]=='ocular_option' and self.modal=='ocular_profiles':
            self.art.effects.ocular_profiles.toggle(key[1])
        elif key[0]=='ocular_view' and key[1] in VIEWS:
            self.art.effects.ocular_view=key[1]
        elif key[0]=='effect_info':
            self.pinned_info=None if self.pinned_info==key[1] else key[1]
        elif key[0]=='track_drop':
            tr=l.tracks
            if tr.enabled and tr.chosen_only and (key[1] in l.visible or key[1] in tr.chosen):
                tr.toggle_drop(key[1])
        elif key[0]=='segment':
            self.track_book.open_segment(key[1])
            if getattr(self,'action_runner',None) is not None:
                self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,'segment')
        elif key[0]=='track_include' and self.page=='book' and self.book_tab=='tracking' and not self.modal:
            if l.set_track_excluded(l.track_excluded() ^ {key[1]}):self.reading_selection_changed()
        elif key[0] in ('charge_sort','charge_choice') and self.page=='book' and self.book_tab=='tracking_charges' and not self.modal:
            b=self.track_book;b.refresh(l.tracks)
            if key[0]=='charge_sort':b.charge_sort_by(key[1])
            elif b.charge_picker.picker==key[1]:
                b.charge_picker.set_filter(l,key[1],key[2]);b.charge_page=0
        elif key[0] in ('track_sort','track_choice') and self.page=='book' and self.book_tab=='tracking' and not self.modal:
            b=self.track_book;b.refresh(l.tracks);b.sync_excluded(l.track_excluded())
            if key[0]=='track_sort':b.sort_by(key[1])
            elif b.picker.picker==key[1]:
                b.picker.set_filter(l,key[1],key[2]);b.apply_filters()
        elif key[0] in ('read_sort','read_choice','read_picker_page') and self.page=='book' and self.book_tab=='readings' and not self.modal:
            selection=self.reading_selection
            reset=False
            if key[0]=='read_sort':selection.sort_by(key[1]);reset=True
            elif key[0]=='read_choice' and selection.picker==key[1]:selection.set_filter(l,key[1],key[2]);reset=True
            elif key[0]=='read_picker_page' and selection.picker is not None:selection.picker_scroll(l,key[1])
            visible=selection.visible(l)
            if reset:self.index=visible[0] if visible else 0
            elif visible and self.index not in visible:self.index=visible[0]
        elif key[0]=='reading_include' and self.page=='book' and self.book_tab=='readings' and not self.modal:
            if any(r['rid']==key[1] for r in l.readings):
                self.reading_selection.toggle(key[1]);self.reading_selection_changed()
        elif key[0] in ('result_sort','result_choice') and self.page=='book' and self.book_tab=='results' and not self.modal:
            p=getattr(self,'result_picker',None)
            if p is not None:
                if key[0]=='result_sort':p.sort_by(key[1]);self.result_index=0
                elif p.picker==key[1]:p.set_filter(l,key[1],key[2]);self.result_index=0
        elif key[0]=='result_row' and active_tab(self.book_tab)=='results':self.result_index=key[1]
        elif key[0]=='figure_choice' and self.modal=='figure_export' and getattr(self,'figure_picker',None)==key[1]:
            self.figure_options=self.figure_options.choose(key[1],key[2]);self.figure_picker=None
        elif key[0]=='row':self.index=key[1]
        elif key[0] in ('visible','pin'):
            collection=l.tracks.hidden if key[0]=='visible' else l.tracks.pinned
            collection.symmetric_difference_update({key[1]})
        elif key[0]=='info':self.pinned_info=None if self.pinned_info==key[1] else key[1]
        elif key[0]=='srckind':self.set_kind(key[1])
        elif key[0]=='library_filter' and self.modal=='sessions':self.library_filter=key[1];self.library_page=0
        elif key[0]=='library_select' and self.modal=='sessions':
            app_sessions.select_library(self, key[1])
        elif key[0]=='load':self.opened(key[1])
        elif key[0]=='slider':self.drag=key;self.move_slider(key)
        return
    if key in ('new','demo','guided'):self.new(key=='guided',key=='demo')
    elif key=='menu':
        self.suspend_experiment()
    elif key=='capture':
        if self.recording:
            self.stop_rec()
            frames=len(l.captures[-1]['frames'])
            if frames:
                self.note(f'Toma de {frames} cuadros · Cuaderno → Lecturas → Revisar capturas')
            else:
                self.note('Toma vacía. Deja avanzar el ocular antes de detener REC.')
        else:
            if self.director.start is not None:
                l.admit_inlet(force=True);self.art.optics.handoff(l.tick)
            self.page='eye';self.modal=None;self.director.start=None;self.eye_fade=None
            self.recording=True;self.capture_tick=None
            l.captures.append(dict(center=l.center,placas_m=l.gap,px_m=PX,frames=[],event_offsets=[],event_start=len(l.events),brown_at_start=l.brown))
            l.log('inicio_captura',centro_m=l.center,source=l.source,
                  air=l.air.data(),px_m=PX,**l.electrical_state())
    elif key in ('lab','eye','book'):
        if getattr(self,'reading_selection',None) is not None:self.reading_selection.picker=None
        if getattr(getattr(self,'track_book',None),'picker',None) is not None:self.track_book.picker.close_picker()
        if getattr(getattr(self,'track_book',None),'charge_picker',None) is not None:self.track_book.charge_picker.close_picker()
        if getattr(self,'result_picker',None) is not None:self.result_picker.close_picker()
        self.cancel_press()
        if key!='eye':self.stop_rec()
        if self.director.start is not None:
            l.admit_inlet(force=True);self.art.optics.handoff(l.tick)
        l.finish();self.director.start=None
        if key=='book':
            self.index=max(0,len(l.readings)-1)
            if not l.readings and l.tracks.rows:
                self.book_tab='tracking' if self.live.active else 'charges' if any(r['q_C'] is not None for r in l.track_results()) else 'tracking'
        self.page=key;self.modal=None
    elif key=='pause' and not self.live.active:
        if self.page in ('lab','eye','capture') and not self.modal:
            if self.lab.held:self.cancel_press()
            self.paused=not self.paused
    elif key in ('settings','help','sessions','pause'):
        self.cancel_press();self.modal=key;self.pinned_info=None
        if key=='sessions':
            self.library_page=0;self.library_filter='data';self.library_selected=None;self.refresh_library()
    elif key=='purge':
        if self.page not in ('lab','eye') or self.modal:return
        if l.pulse is not None or l.held or self.director.start is not None:
            raise UserError('Espera a que termine el pulso o la pulverización antes de limpiar.')
        if not l.live:self.note('La cámara ya está vacía.');return
        if self.art.effects.flags['oblivion_confirm']:
            self.modal='purge';self.drag=None
        else:self.execute_purge(False)
    elif key in ('oblivion','cinematic_ultima','cinematic_magical'):
        style='oblivion' if key=='oblivion' else key.split('_')[1]
        self.request_cinematic(style)
    elif key=='cine_defaults' and self.modal=='cinematics_settings' and l.pulse is None:
        self.art.cinematic_preferences=cine_preferences()
        for style in CINE_STYLES:
            self.art.effects.flags[style+'_sound']=True
            self.art.effects.flags[style+'_confirm']=False
    elif key=='oblivion_renderer':
        if self.modal!='oblivion_settings' or l.pulse is not None:return
        self.art.oblivion_renderer='original' if self.art.oblivion_renderer=='auto' else 'auto'
        self.art.reset_oblivion()
        self.art.refresh_oblivion()
    elif key=='purge_confirm':
        if self.modal=='purge' and self.page in ('lab','eye'):self.execute_purge(False)
    elif key in ('ultima_confirm','magical_confirm','oblivion_confirm'):
        if self.modal==key and self.page in ('lab','eye'):self.execute_cinematic(key.split('_')[0])
    elif key=='close':self.modal=None
    elif key=='save':self.save()
    elif key=='press':
        gate=getattr(self,'action_clock',None)
        runner=getattr(self,'action_runner',None)
        if gate is not None and gate.mode!='free' and not (runner is not None and runner.preparing_bulb and self.page in ('lab','eye')):
            self.note('F12: modo libre para preparar el pulso.');return
        if self.bench3d.film_available(self):return
        if not l.held and not self.paused:
            l.press();self.audio.play('aspirate')
    elif key=='field':l.change('field',not l.field);self.audio.play('relay')
    elif key=='sign':
        self.art.effects.flip(l)
        l.change('sign',-l.sign);self.audio.play('relay')
    elif key=='source':
        runner=getattr(self,'action_runner',None)
        corona_step=runner is not None and runner.current is not None and runner.current.spec.id=='A37'
        if corona_step and (runner.phase!='waiting' or l.source_kind!='corona' or l.corona_count>runner.initial.corona_count):return
        if l.source_kind=='corona' and (corona_step or getattr(self,'live_exploration_free',False)) and getattr(self,'live_guided',False) and self.page=='eye':
            if l.tracks.enabled or l.record is not None or not l.live:return
            affected=l.fire_chamber_corona()
            for i in affected:
                if i in l.visible:self.flashes[i]=(l.tick,'corona')
            self.audio.play('shutter')
            return
        if l.source_kind=='corona':
            l.arm_corona(not l.corona_armed)
            self.audio.play('relay')
            if runner is None or runner.current is None or runner.current.spec.id!='A39':
                self.note('Corona preparada para la próxima pulverización.' if l.corona_armed else 'Corona cancelada.')
        elif l.source_kind=='ultima':
            # Paso 38B: cargar el atlas antes del reloj y del audio, no durante el destello.
            if (not edition.scientific(self) and l.pulse_style=='magical' and self.fx_mode=='ultima' and
                    self.art.effects.on('pulse') and self.page in ('eye','capture')):
                self.art.magical_fx()
            l.fire_ultima()
            self.stop_pulse_audio()
            style=l.pulse['style']
            if self.fx_mode=='ultima' and self.art.effects.on('pulse') and self.page in ('eye','capture') and style in self.audio.sounds:
                self.audio.play(style)
            else:self.audio.play('shutter')
        else:
            l.change('source',not l.source)
            self.art.effects.xray_tick=None
            self.source_on_tick=l.tick if l.source else None
            self.audio.play('shutter')
    elif key in ('corona_reset','ion_source_reset') and self.modal=='sources':
        kind='corona' if key=='corona_reset' else getattr(self,'source_settings_kind',l.source_kind)
        if kind=='corona':
            for k,v in CORONA_DEFAULTS.items():l.change(k,v)
        elif kind in ION_RATE:l.reset_ion_parameters(kind)
    elif key=='ion_source_scaling' and self.modal=='sources':
        kind=getattr(self,'source_settings_kind',l.source_kind)
        if kind in ION_RATE:l.change(kind+'_scaling','fixed' if l.ion_parameters(kind)['scaling']=='area' else 'area')
    elif key in ('corona_sign','corona_size') and self.modal=='sources':
        options=CORONA_SIGNS if key=='corona_sign' else CORONA_SIZES
        l.change(key,options[(options.index(getattr(l,key))+1)%len(options)])
    elif key in ('pulse_style','ultima_mode','ultima_size','ion_scaling'):
        options={'pulse_style':PULSE_STYLES,'ultima_mode':ULTIMA_MODES,'ultima_size':ULTIMA_SIZES,'ion_scaling':ION_SCALINGS}[key]
        l.change(key,options[(options.index(getattr(l,key))+1)%len(options)])
    elif key=='volume_reset' and self.modal=='volume_settings':self.audio.reset_volumes()
    elif key=='oblivion_light_reset' and self.modal=='oblivion_light_settings':
        from oblivion_light import normalize_levels
        self.art.effects.oblivion_light_levels=normalize_levels(None)
    elif key=='xray_edge_toggle' and self.modal=='ion_visual_settings' and getattr(self,'ion_visual_kind','xray')=='xray':
        p=self.art.effects.xray_edge_options;p['enabled']=not p['enabled']
    elif key=='ion_visual_reset' and self.modal=='ion_visual_settings':
        from optical_details import xray_preferences, ION_VISUAL_DEFAULTS
        fx=self.art.effects;kind=getattr(self,'ion_visual_kind','xray')
        fx.flags[kind]=True
        if kind=='xray':fx.xray_edge_options=xray_preferences()
        if kind in ('xray','uv'):fx.flags['ions_'+kind]=True
        for k,v in ION_VISUAL_DEFAULTS.items():
            if k.startswith(kind+'_'):fx.ion_visual_options[k]=v
    elif key=='reticle_reset' and self.modal=='reticle_settings':
        from optical_details import reticle_preferences
        self.art.effects.reticle_options=reticle_preferences()
    elif key=='ocular_levels_reset' and self.modal=='ocular_advanced':self.art.effects.ocular_profiles.reset_levels()
    elif key=='ocular_reset' and self.modal=='ocular_profiles':self.art.effects.ocular_profiles.reset()
    elif key=='ocular_original' and self.modal=='ocular_profiles':self.art.effects.ocular_profiles.original()
    elif key in ('sources','effects','oblivion_settings','cinematics_settings','volume_settings','oblivion_light_settings','ocular_profiles','ocular_advanced','reticle_settings','ion_visual_settings'):
        self.modal=key;self.drag=None;self.pinned_info=None
        if key=='sources':self.source_settings_kind=l.source_kind if l.source_kind in SOURCE_KINDS else 'xray'
        if key=='ion_visual_settings':self.ion_visual_kind=l.source_kind if l.source_kind in SOURCE_KINDS else 'xray'
        if key=='oblivion_settings':self.art.refresh_oblivion()
    elif key=='mount':self.modal='mount';self.drag=None
    elif key in ROUTES:
        if getattr(self,'reading_selection',None) is not None:self.reading_selection.picker=None
        if getattr(getattr(self,'track_book',None),'picker',None) is not None:self.track_book.picker.close_picker()
        if getattr(getattr(self,'track_book',None),'charge_picker',None) is not None:self.track_book.charge_picker.close_picker()
        if getattr(self,'result_picker',None) is not None:self.result_picker.close_picker()
        self.book_tab=ROUTES[key]
        if getattr(self,'action_runner',None) is not None and self.page=='book':
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
        if key=='book_charges':
            from result_inspector import ResultPicker
            self.book_tab='results';self.result_owner=l;self.result_source='tracking';self.result_index=0;self.result_mode='force';self.result_picker=ResultPicker();self.result_detail_cache=None
        if self.book_tab in ('tracking','charges','tracking_charges'):self.track_book.refresh(l.tracks)
        self.drag=None
    elif key in ('result_individual','result_tracking','result_combined'):
        self.result_source=key.removeprefix('result_');self.result_index=0;self.book_tab='results'
        if getattr(self,'result_picker',None) is not None:self.result_picker.filters.clear();self.result_picker.close_picker()
    elif key in ('stat_summary','stat_convergence','stat_bootstrap','stat_sensitivity'):
        self.stat_mode=key.removeprefix('stat_')
    elif key=='stat_rep':
        self.stat_replicates=STAT_REPLICATES[(STAT_REPLICATES.index(getattr(self,'stat_replicates',300))+1)%len(STAT_REPLICATES)]
    elif key=='stat_seed':self.stat_seed=(getattr(self,'stat_seed',53)+1)%1000000
    elif key=='stat_run':self.start_statistics()
    elif key=='stat_cancel':
        if getattr(self,'stat_job',None):self.stat_job.cancel()
    elif key=='quant_uncertainties':
        if self.page=='book' and self.book_tab=='quantization' and getattr(self,'action_clock',None) is not None and not self.modal:
            self.quant_mode='uncertainties'
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
    elif key in ('quant_distribution','quant_histogram','quant_residuals'):
        self.quant_mode=key.removeprefix('quant_')
    elif key in ('quant_fourier','quant_differences','quant_absolute') and self.page=='book' and self.book_tab=='quantization' and not self.modal:
        if not self.live.active and getattr(self,'guided_demo',None) is None and getattr(self,'action_clock',None) is None:
            new_mode=key.removeprefix('quant_')
            if key=='quant_fourier' and getattr(self,'quant_mode','') in ('fourier','differences','absolute'):return
            if (getattr(self,'quant_mode','')=='absolute')!=(new_mode=='absolute'):
                job=getattr(self,'fourier_job',None)
                if job is not None:job.cancel()
                self.fourier_detail=False;self.fourier_view='spectrum'
            self.quant_mode=new_mode;self.fourier_cursor=None
    elif key in ('result_filter_id','result_filter_method','result_filter_state','result_clear') and self.page=='book' and self.book_tab=='results' and not self.modal:
        p=getattr(self,'result_picker',None)
        if p is not None:
            if key=='result_clear':p.filters.clear();p.close_picker();self.result_index=0
            else:p.open_picker(l,key.removeprefix('result_filter_'))
    elif key in ('result_force','result_compare','result_estimators'):
        mode=key.removeprefix('result_')
        if (getattr(self,'result_mode','force')=='estimators')!=(mode=='estimators'):
            self.result_index=0
            if getattr(self,'result_picker',None) is not None:self.result_picker.filters.clear();self.result_picker.close_picker()
        self.result_mode=mode
        if key=='result_force' and getattr(self,'action_runner',None) is not None and self.page=='book' and self.book_tab=='results':
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
    elif key in ('result_prev','result_next'):
        i=getattr(self,'result_index',0);n=getattr(self,'result_view_count',0)
        if getattr(self,'result_picker',None) is not None:
            target=max(0,min(max(0,(n-1)//8),i//8+(1 if key=='result_next' else -1)))
            if target!=i//8:self.result_index=target*8
        else:self.result_index=max(0,i+(1 if key=='result_next' else -1))
    elif key in ('track_data_prev','track_data_next'):
        self.track_book.sample_page=max(0,self.track_book.sample_page+(1 if key=='track_data_next' else -1))
    elif key in ('charge_filter_id','charge_filter_state','charge_clear') and self.page=='book' and self.book_tab=='tracking_charges' and not self.modal:
        b=self.track_book;b.refresh(l.tracks)
        if key=='charge_clear':b.charge_picker.filters.clear();b.charge_picker.close_picker();b.charge_page=0
        else:b.charge_picker.open_picker(l,key.removeprefix('charge_filter_'))
    elif key in ('charge_prev','charge_next'):
        if self.book_tab=='tracking_charges':self.track_book.charge_turn(l,1 if key=='charge_next' else -1)
        else:self.track_book.charge_page+=1 if key=='charge_next' else -1
    elif key in ('trackbook_prev','trackbook_next'):
        self.track_book.turn(-1 if key=='trackbook_prev' else 1)
    elif key=='track_id':
        if l.tracks.rows:
            raise UserError('Esta serie ya tiene identificadores. Elige el modo en una nueva sesión.')
        l.tracks.interrupt()
        l.tracks.chosen.clear()
        l.tracks.by_observation=not l.tracks.by_observation
        l.tracks.pinned.clear();l.tracks.hidden.clear()
    elif key=='tracks':self.modal='tracks';self.track_page=0
    elif key=='track_enable':
        l.tracks.enabled=not l.tracks.enabled;l.tracks.interrupt()
        l.log('rastreo',value=l.tracks.enabled)
    elif key in ('track_all','track_chosen'):
        tr=l.tracks
        chosen_only=key=='track_chosen'
        if tr.chosen_only!=chosen_only:
            tr.split()
            tr.chosen_only=chosen_only
        if not tr.enabled:
            self.act('track_enable')
    elif key in ('track_include_all','track_exclude_all','track_filter_id','track_filter_voltage','track_filter_V','track_clear','track_position','track_residuals','track_samples','track_data'):
        if self.page=='book' and self.book_tab=='tracking' and not self.modal:
            b=self.track_book
            if key in ('track_filter_id','track_filter_V','track_filter_voltage'):
                b.refresh(l.tracks);b.picker.open_picker(l,'id' if key=='track_filter_id' else 'V')
            elif key=='track_clear':
                b.picker.filters.clear();b.picker.close_picker();b.apply_filters()
            elif key=='track_samples':b.samples_mode=not b.samples_mode;b.sample_page=0
            elif key=='track_data':b.mode='data';b.samples_mode=False;b.sample_page=0
            elif key in ('track_position','track_residuals'):
                b.mode='position' if key=='track_position' else 'residuals';b.samples_mode=False
                if getattr(self,'action_runner',None) is not None:
                    self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
            else:
                scope=set(b.ids);excluded=l.track_excluded()
                if l.set_track_excluded(excluded-scope if key=='track_include_all' else excluded|scope):self.reading_selection_changed()
    elif key=='track_speeds':l.tracks.show_speeds=not l.tracks.show_speeds
    elif key=='track_prev':self.track_page=max(0,self.track_page-1)
    elif key=='track_next':self.track_page+=1
    elif key=='trace':self.trace=not self.trace
    elif key=='tutorial_reticle':
        if self.page=='eye' and getattr(self,'action_clock',None) is not None and not self.modal:
            set_reticle_visible(self.art,not reticle_visible(self.art))
    elif key=='pick':
        x,y=self.mouse
        found=[(math.hypot(x-418-a,y-408-b),i) for i,(a,b) in l.visible.items()]
        if found and min(found)[0]<19:
            drop=min(found)[1]
            if l.tracks.enabled and l.tracks.chosen_only:
                l.tracks.toggle_drop(drop)
            else:
                l.select(drop)
            self.audio.play('mark')
        else:self.note('Haz clic sobre una gota luminosa y distinguible.')
    elif key in ('auto','manual'):
        method='Manual' if key=='manual' else 'Asistido'
        # Same guard for a mouse click, keyboard shortcut and scripted action.
        if l.record and l.record['method']!=method:
            return
        l.begin(method)
        if key=='manual' and getattr(self,'action_runner',None) is not None:
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
        self.audio.play('mark')
    elif key=='oil':
        oils=list(OILS);l.change('oil',oils[(oils.index(l.oil)+1)%len(oils)])
    elif key in ('centerup','centerdown'):
        target=optical_center(l.gap,l.center+(.0005 if key=='centerup' else -.0005))
        if target!=l.center:
            if self.recording:
                self.stop_rec();self.note('Toma cerrada al desplazar el campo de visión.')
            l.change('center',target)
    elif key in ('read_all','read_none','read_position','read_residuals'):
        if self.page=='book' and self.book_tab=='readings' and not self.modal:
            if key in ('read_position','read_residuals'):self.reading_selection.mode='position' if key=='read_position' else 'residuals'
            else:
                before=set(self.reading_selection.excluded)
                self.reading_selection.set_scope(l,key=='read_all')
                if before!=self.reading_selection.excluded:self.reading_selection_changed()
    elif key in ('read_filter_id','read_filter_method','read_filter_V','read_clear','read_picker_close','read_prev_page','read_next_page') and self.page=='book' and self.book_tab=='readings' and not self.modal:
        sel=self.reading_selection
        if key=='read_clear':sel.filters.clear();sel.close_picker()
        elif key=='read_picker_close':sel.close_picker()
        elif key in ('read_prev_page','read_next_page'):self.index=sel.page_target(l,self.index,1 if key=='read_next_page' else -1)
        else:
            field=key.removeprefix('read_filter_');sel.open_picker(l,field)
        visible=sel.visible(l)
        if key=='read_clear':self.index=visible[0] if visible else 0
        elif visible and self.index not in visible:self.index=visible[0]
    elif key in ('prev','next'):
        selection=getattr(self,'reading_selection',None)
        visible=selection.visible(l) if selection is not None else list(range(len(l.readings)))
        if visible:
            pos=visible.index(self.index) if self.index in visible else 0
            self.index=visible[max(0,min(len(visible)-1,pos+(1 if key=='next' else -1)))]
    elif key in ('review','takenext','takeprev'):
        valid=[i for i,take in enumerate(l.captures) if take['frames']]
        if not valid:raise UserError('Primero registra una toma con REC en el ocular.')
        if key=='review':self.take=valid[-1]
        else:self.take=valid[((valid.index(self.take) if self.take in valid else len(valid)-1)+(1 if key=='takenext' else -1))%len(valid)]
        self.frame=0;self.mark0=0;self.mark1=len(l.captures[self.take]['frames'])-1
        self.review_id=None;self.modal='review'
    elif key=='review_pick':
        dx,dy=self.mouse;fr=self.valid_take()['frames'][self.frame]
        found=[(math.hypot(458+x*302/502-dx,335+y*302/502-dy),i) for i,x,y,_,_ in fr[2]]
        if found and min(found)[0]<=14:self.review_id=min(found)[1]
    elif key=='mark0':self.mark0=self.frame
    elif key=='mark1':self.mark1=self.frame
    elif key=='read_take':
        take=self.valid_take()
        archive.read_capture(l,take,self.mark0,self.mark1,self.review_id)
        self.index=len(l.readings)-1;self.modal=None
    elif key=='compare':
        if not l.readings:raise UserError('Selecciona una lectura para comparar.')
        self.modal='compare'
    elif key=='reference':self.ref=not self.ref
    elif key=='export_figure' and self.page=='book' and not self.live.active and self.guided_demo is None:
        self.prepare_figure_export()
    elif key=='quant_bins' and self.page=='book' and self.book_tab=='quantization' and not self.modal:
        values=(None,10,20,30,40,60)
        self.quant_bins=values[(values.index(getattr(self,'quant_bins',None))+1)%len(values)]
    elif key in ('figure_style','figure_format','figure_width','figure_dpi','figure_line_scale','figure_point_scale','figure_font_scale') and self.modal=='figure_export':
        field=key.removeprefix('figure_')
        self.figure_picker=None if getattr(self,'figure_picker',None)==field else field
    elif key=='figure_picker_close' and self.modal=='figure_export':self.figure_picker=None
    elif key in ('figure_title','figure_legend','figure_grid') and self.modal=='figure_export':
        self.figure_options=self.figure_options.change(key.removeprefix('figure_'))
    elif key in ('figure_save','figure_bundle') and self.modal=='figure_export':
        self.save_figure_export(key=='figure_bundle')
    elif key=='export':
        app_sessions.export_csv(self, l)
    elif key=='folder':
        app_sessions.open_export_folder(self)
    elif key=='tracker':
        if not l.readings:raise UserError('Primero marca un tramo para vincular el seguimiento externo.')
        self.modal='tracker'
    elif key=='unit':self.unit={'m':'mm','mm':'µm','µm':'m'}[self.unit]
    elif key=='axis':self.axis*=-1
    elif key=='relative':self.relative=not self.relative
    elif key=='choose':
        p=self.choose_file()
        if p:self.ingest(p)
    elif key in ('fit','track_fit'):
        if getattr(self,'action_runner',None) is not None and self.page=='book':
            self.tutorial_interaction=(getattr(self,'tutorial_interaction',(0,''))[0]+1,key)
        pool=l.track_results() if key=='track_fit' else self.fit_measurements(self.reading_selection.results(l))
        measurements=[r for r in pool if r['q_C'] is not None and r['q_C']!=0]
        resolved=[(r,s) for r,s in observations(l,measurements,reading_ids=self.reading_selection.ids(l)) if abs(r['q_C'])>2*s]
        fit,note=spacing_proposal([(r['q_C'],s) for r,s in resolved])
        self.reading_motion.compatible=False
        if fit is None:
            l.candidate=None
            self.fit=l.spacing_note=('Se necesitan dos cargas medibles.' if len(resolved)<2 else note)
            return
        l.candidate,levels,count=fit['spacing_C'],fit['levels'],fit['count']
        self.fit=l.spacing_note=note
        distinct=len({r.get('drop_id',r['id']) for r,_ in resolved})
        if self.art.effects.on('book'):
            self.reading_motion.fit([abs(r['q_C']) for r,_ in resolved],l.candidate,distinct)
        if l.guided and levels>1 and distinct>=8:
            l.guide_level=4;self.modal='completed';self.audio.play('saved')
    elif key in ('sea','mexico'):
        l.set_air(293.15,101325. if key=='sea' else 77000.)
    elif key=='audio':self.audio.toggle()
    elif key=='menu_music':self.audio.music_enabled=not self.audio.music_enabled
    elif key=='ambient':
        self.audio.ambience=not self.audio.ambience
        self.audio.room(self.page in ('lab','eye','capture'))
    elif key=='auto_eye':self.auto_eye=not self.auto_eye
    elif key=='fx':
        self.fx_mode=FX_MODES[(FX_MODES.index(self.fx_mode)+1)%len(FX_MODES)]
        self.stop_pulse_audio()
    elif key=='cinema':
        self.cinema=not self.cinema
        if not self.cinema and self.director.start is not None:self.end_film(False)
    elif key=='brown':l.change('brown',not l.brown)
    elif key=='full':self.toggle_fullscreen()
    elif key=='render_quality':self.toggle_render_quality()
    elif key=='library_refresh' and self.modal=='sessions':self.refresh_library()
    elif key=='library_back' and self.modal in ('session_details','session_archive_confirm'):self.modal='sessions';self.refresh_library()
    elif key=='library_archive_ask' and self.modal=='session_details':self.modal='session_archive_confirm'
    elif key=='library_cancel_archive' and self.modal=='session_archive_confirm':self.modal='session_details'
    elif key=='library_rename' and self.modal=='session_details':self.manage_library(False)
    elif key=='library_archive_do' and self.modal=='session_archive_confirm':self.manage_library(True)
    elif key=='fileprev':self.library_page=max(0,self.library_page-1)
    elif key=='filenext':self.library_page+=1
