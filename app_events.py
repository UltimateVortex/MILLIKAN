"""62C7: literal keyboard and event dispatch. Mutable state stays in App."""
import pygame as pg
import time
from pathlib import Path
from education.content import PAGES
from education.hidpi import viewport
from menu_navigation import ordered_keys, next_key, adjusted_fraction
from book_navigation import next_tab_key
from bench3d.controller import NAMES as BENCH3D_NAMES
from intrusa import SAMPLE_TICKS, END as INTRUDER_END
from cinematic_roles import match_key as cine_match_key


def nudge_voltage(self, steps, modifiers):
    if self.lab.cinematic_locked:return
    step = 1 if modifiers & pg.KMOD_SHIFT else 10
    lab=self.lab
    if self.page=='balance':
        if self.challenge.phase not in ('ready','playing'):return
        lab=self.challenge.lab
    lab.change('volts', lab.volts + steps*step)

def keyboard_menu(self):
    return self.modal=='exit_confirm' or (not getattr(self,'reference_open',False) and self.page not in PAGES
            and self.guided_demo is None and (bool(self.modal) or self.page in ('menu','challenges')))

def sync_focus_context(self):
    context=(self.page,self.modal,getattr(self,'reference_open',False),getattr(self,'settings_section','audio') if self.modal=='settings' else None)
    if context!=self.focus_context:
        self.focus_context=context;self.menu_focus=None

def navigation_keys(self):
    return ordered_keys(self.buttons,self.control_keys,self.slider_positions if self.modal else {})

def navigate_menu(self,k,mods):
    if not self.keyboard_menu():return False
    keys=self.navigation_keys()
    focus=self.menu_focus
    if k in (pg.K_LEFT,pg.K_RIGHT) and self.modal and focus in self.slider_positions and focus in keys:
        _,_,x,w=focus
        fraction=adjusted_fraction(self.slider_positions[focus],1 if k==pg.K_RIGHT else -1,bool(mods&pg.KMOD_SHIFT))
        previous=self.mouse
        try:
            self.mouse=(x+w*fraction,previous[1]);self.move_slider(focus)
            self.slider_positions[focus]=fraction
        finally:self.mouse=previous
        return True
    if k in (pg.K_TAB,pg.K_UP,pg.K_DOWN,pg.K_LEFT,pg.K_RIGHT):
        direction=-1 if k in (pg.K_UP,pg.K_LEFT) or (k==pg.K_TAB and mods&pg.KMOD_SHIFT) else 1
        current=focus if focus in keys else self.hovered_control if k!=pg.K_TAB else None
        self.menu_focus=next_key(keys,current,direction)
        if self.menu_focus is not None:self.audio.play('cambiar_de_opcion')
        return True
    if k==pg.K_RETURN:
        if focus in keys and focus in self.control_keys:self.activate_control(focus,keep_focus=True)
        elif self.modal=='exit_confirm' and focus is None and 'exit_cancel' in keys:
            self.activate_control('exit_cancel')  # Enter sin selección nunca confirma el cierre.
        elif self.page=='menu' and focus is None:
            default={None:'continue_experiment' if 'continue_experiment' in keys else 'new_experiment','home_resources':'science_guide'}.get(self.modal)
            if default in keys:self.activate_control(default)
        return True
    return False

def activate_control(self,key,keep_focus=False):
    # Keyboard shortcuts and clicks confirm the same visible controls.
    if key in self.control_keys and key!='audio':self.audio.play('oprimir')
    screen=(self.page,self.modal,getattr(self,'reference_open',False),getattr(self,'settings_section','audio') if self.modal=='settings' else None,self.book_tab if self.page=='book' else None)
    previous_playback_panel=getattr(self,'playback_panel','video')
    previous_source=getattr(self,'source_settings_kind',None)
    previous_ion_visual=getattr(self,'ion_visual_kind',None)
    previous_bank=getattr(self.bench3d,'enabled',None)
    self.act(key)
    changed=screen!=(self.page,self.modal,getattr(self,'reference_open',False),getattr(self,'settings_section','audio') if self.modal=='settings' else None,self.book_tab if self.page=='book' else None) or previous_source!=getattr(self,'source_settings_kind',None) or previous_bank!=getattr(self.bench3d,'enabled',None) or previous_ion_visual!=getattr(self,'ion_visual_kind',None)
    changed=changed or previous_playback_panel!=getattr(self,'playback_panel','video')
    if changed:
        self.bench3d.clear_gesture(self)
        self.hovered_control=None
        self.buttons.clear();self.control_keys.clear();self.slider_positions.clear()
        self.sync_focus_context()
    if changed or not keep_focus:self.menu_focus=None

def active_read_picker(self):
    if self.page=='book' and self.book_tab=='readings' and not self.modal:
        selection=getattr(self,'reading_selection',None)
        if selection is not None and selection.picker is not None:return selection
    if self.page=='book' and self.book_tab=='tracking' and not self.modal:
        selection=getattr(getattr(self,'track_book',None),'picker',None)
        if selection is not None and selection.picker is not None:return selection
    if self.page=='book' and self.book_tab=='tracking_charges' and not self.modal:
        selection=getattr(getattr(self,'track_book',None),'charge_picker',None)
        if selection is not None and selection.picker is not None:return selection
    if self.page=='book' and self.book_tab=='results' and not self.modal:
        selection=getattr(self,'result_picker',None)
        if selection is not None and selection.picker is not None:return selection
    return None

def read_picker_key(self,k):
    sel=self.active_read_picker()
    if sel is None:return False
    if k==pg.K_ESCAPE or k==pg.K_TAB:sel.close_picker();return True
    if k in (pg.K_UP,pg.K_DOWN,pg.K_PAGEUP,pg.K_PAGEDOWN,pg.K_HOME,pg.K_END):
        n=len(sel.choices(self.lab,sel.picker))
        sel.picker_move(self.lab,{pg.K_UP:-1,pg.K_DOWN:1,pg.K_PAGEUP:-7,pg.K_PAGEDOWN:7,pg.K_HOME:-n,pg.K_END:n}[k]);return True
    if k==pg.K_RETURN:
        options=sel.choices(self.lab,sel.picker)
        if options:self.activate_control((getattr(sel,'prefix','read')+'_choice',sel.picker,options[sel.picker_index][0]))
        return True
    return False

def read_picker_event(self,e):
    sel=self.active_read_picker()
    if sel is None:return False
    from reading_analysis import PICKER_FIELDS,picker_rect,picker_bounds
    fields=getattr(sel,'fields',PICKER_FIELDS);geometry=getattr(sel,'picker_rect',picker_rect);bounds=getattr(sel,'picker_bounds',picker_bounds);prefix=getattr(sel,'prefix','read')
    if e.type==pg.MOUSEBUTTONDOWN:
        if e.button==1:
            for field in fields:
                x,y,w,h=geometry(field);px,py=self.mouse
                if x<=px<x+w and y<=py<y+h:
                    self.activate_control(prefix+'_filter_'+field);return True
            key=sel.picker_hit(self.lab,self.mouse)
            if key is not None:self.activate_control(key);return True
            x,y,w,h=bounds(sel.picker,len(sel.choices(self.lab,sel.picker)))
            if not (x<=self.mouse[0]<x+w and y<=self.mouse[1]<y+h):sel.close_picker()
        else:sel.close_picker()
        return True
    if e.type==pg.MOUSEWHEEL:
        sel.picker_scroll(self.lab,-e.y);return True
    if e.type==pg.WINDOWFOCUSLOST:sel.close_picker()
    return False

def keydown(self,k,modifiers=None):
    mods=pg.key.get_mods() if modifiers is None else modifiers
    if getattr(self,'fourier_draft',None) is not None:
        if self.page!='book' or self.book_tab!='quantization' or self.modal:self.fourier_draft=None
        elif k in (pg.K_ESCAPE,pg.K_TAB):self.fourier_draft=None;return
        elif k in (pg.K_RETURN,pg.K_KP_ENTER):
            from fourier_spacing import parse_bounds
            try:bounds=parse_bounds(self.fourier_draft)
            except ValueError as exc:self.note(str(exc));return
            job=getattr(self,'fourier_job',None)
            if job is not None:job.cancel()
            self.fourier_bounds=bounds;self.fourier_window=(0,10);self.fourier_detail=False;self.fourier_view='spectrum';self.fourier_draft=None;return
        elif k==pg.K_BACKSPACE:self.fourier_draft=self.fourier_draft[:-1];return
        elif pg.K_0<=k<=pg.K_9:
            if len(self.fourier_draft)<40:self.fourier_draft+=str(k-pg.K_0)
            return
        elif k in (pg.K_SPACE,pg.K_PERIOD,pg.K_COMMA,pg.K_MINUS,pg.K_e):
            if len(self.fourier_draft)<40:self.fourier_draft+={pg.K_SPACE:' ',pg.K_PERIOD:'.',pg.K_COMMA:'.',pg.K_MINUS:'-',pg.K_e:'e'}[k]
            return
        elif k==pg.K_a and mods&pg.KMOD_CTRL:self.fourier_draft='';return
        elif k!=pg.K_F11 and not (k==pg.K_F4 and mods&pg.KMOD_ALT):return
    if getattr(self,'stat_seed_draft',None) is not None:
        if self.page!='book' or self.book_tab!='statistics' or self.modal:self.stat_seed_draft=None
        elif k in (pg.K_ESCAPE,pg.K_TAB):self.stat_seed_draft=None;return
        elif k in (pg.K_RETURN,pg.K_KP_ENTER):
            if self.stat_seed_draft:self.stat_seed=int(self.stat_seed_draft);self.stat_omission_page=0
            self.stat_seed_draft=None;return
        elif k==pg.K_BACKSPACE:self.stat_seed_draft=self.stat_seed_draft[:-1];return
        elif pg.K_0<=k<=pg.K_9:
            if len(self.stat_seed_draft)<6:self.stat_seed_draft+=str(k-pg.K_0)
            return
        elif k!=pg.K_F11 and not (k==pg.K_F4 and mods&pg.KMOD_ALT):return
    if k==pg.K_F4 and mods&pg.KMOD_ALT:self.activate_control('exit_request');return
    if getattr(self,'read_picker_key',lambda k:False)(k):return
    if self.modal=='factory_confirm':
        if k==pg.K_ESCAPE:self.activate_control('factory_cancel')
        else:self.navigate_menu(k,mods)
        return
    if self.modal=='exit_confirm':
        if k==pg.K_ESCAPE:self.activate_control('exit_cancel')
        elif k==pg.K_F11:self.toggle_fullscreen()
        else:self.navigate_menu(k,mods)
        return
    reader=getattr(self,'technical_reader',None)
    if reader is not None and k!=pg.K_F11:
        if k==pg.K_f and mods&pg.KMOD_CTRL:reader.focus_search();return
        if k==pg.K_TAB:reader.focus_search(not reader.search_focused);return
        if k==getattr(pg,'K_F3',None):reader.request_match(-1 if mods&getattr(pg,'KMOD_SHIFT',0) else 1);return
        if reader.search_focused:
            if k==pg.K_F2:self.activate_control('reference_close')
            elif k==pg.K_ESCAPE:reader.focus_search(False)
            elif k in (pg.K_RETURN,pg.K_KP_ENTER):reader.confirm_search()
            else:
                actions={pg.K_LEFT:'left',pg.K_RIGHT:'right',pg.K_HOME:'home',pg.K_END:'end',pg.K_BACKSPACE:'backspace',pg.K_DELETE:'delete'}
                if k in actions:reader.edit(actions[k])
            return
        if k in (pg.K_F2,pg.K_ESCAPE):self.activate_control('reference_close')
        elif k in (pg.K_RETURN,pg.K_KP_ENTER):reader.confirm_search()
        elif k in (pg.K_LEFT,pg.K_UP,pg.K_PAGEUP):reader.move(-1)
        elif k in (pg.K_RIGHT,pg.K_DOWN,pg.K_PAGEDOWN):reader.move(1)
        return
    if getattr(self,'reference_open',False) and k!=pg.K_F11:
        if k in (pg.K_F2,pg.K_ESCAPE):self.activate_control('reference_close')
        elif k in (pg.K_LEFT,pg.K_UP,pg.K_RIGHT,pg.K_DOWN):
            self.activate_control(('reference_select',self.reference_index+(-1 if k in (pg.K_LEFT,pg.K_UP) else 1)))
        elif pg.K_1<=k<=pg.K_9:self.activate_control(('reference_select',k-pg.K_1))
        return
    if k==pg.K_F2 and self.page=='menu' and (not self.modal or self.modal=='home_resources'):
        self.activate_control('reference_open');return
    if k==pg.K_F4 and self.page in ('eye','lab','capture'):
        self.toggle_magical_renderer();return
    if k==pg.K_F9:
        self.toggle_graphics_diagnostics();return
    if k==pg.K_F10:
        self.toggle_render_quality();return
    if k==pg.K_F11:
        self.toggle_fullscreen();return
    if k==getattr(pg,'K_F12',-1) and getattr(self,'action_clock',None) is not None:
        mods=pg.key.get_mods() if modifiers is None else modifiers
        self.toggle_action_clock(bool(mods&pg.KMOD_SHIFT));return
    if self.live.active and k in (pg.K_F6,pg.K_F8):
        self.activate_control('live_reset' if k==pg.K_F6 else 'live_return');return
    if getattr(self,'action_runner',None) is not None and k in (pg.K_F5,pg.K_F7):return
    if self.live_coach is not None and k in (pg.K_F5,pg.K_F7):
        if k==pg.K_F5:self.live_coach.visible=not self.live_coach.visible
        else:self.live_coach.skip()
        return
    if self.guided_demo is not None:
        if k==pg.K_F7:self.next_guided_demo()
        elif k==pg.K_F5:self.free_guided_demo()
        elif k in (pg.K_1,pg.K_2,pg.K_3):
            if self.guided_demo.choose({pg.K_1:'ultima',pg.K_2:'magical',pg.K_3:'both'}[k]):
                self.note('Recorrido de pulsos actualizado.')
        return
    if self.page in PAGES:
        self.education.keydown(self,k)
        return
    mods=pg.key.get_mods() if modifiers is None else modifiers
    if self.bench3d.active(self) and not self.lab.held:
        if k==pg.K_TAB and mods&pg.KMOD_CTRL:
            b=self.bench3d;b.selected=(b.selected+1)%5;self.note(f'{BENCH3D_NAMES[b.selected]} · {b.angle():.0f}°');return
        if k in (pg.K_LEFT,pg.K_RIGHT) and mods&pg.KMOD_SHIFT:
            b=self.bench3d;b.rotate(-5 if k==pg.K_LEFT else 5);self.note(f'{BENCH3D_NAMES[b.selected]} · {b.angle():.0f}°');return
    if self.page=='book' and not self.modal and k==pg.K_TAB and mods&pg.KMOD_CTRL:
        self.activate_control(next_tab_key(self.book_tab,-1 if mods&pg.KMOD_SHIFT else 1));return
    if self.navigate_menu(k,mods):return
    if self.modal:
        if k in (pg.K_ESCAPE,pg.K_SPACE):self.activate_control('close')
        return
    if self.page=='challenges':
        action={pg.K_ESCAPE:'challenge_back',pg.K_1:'balance',pg.K_2:'intruder',pg.K_3:'charge',pg.K_4:'invasion'}.get(k)
        if action:self.activate_control(action)
        return
    if self.page=='invasion':
        action={pg.K_ESCAPE:'challenge_back',pg.K_RETURN:'arc_main',pg.K_SPACE:'invasion_pause',
                pg.K_UP:('arc_field',1),pg.K_DOWN:('arc_field',-1),pg.K_f:'arc_toggle',pg.K_p:'arc_flip'}.get(k)
        if action:self.activate_control(action)
        return
    if self.page=='charge':
        game=self.challenge
        if k==pg.K_ESCAPE:self.activate_control('challenge_back')
        elif k==pg.K_SPACE:self.activate_control('charge_pause')
        elif k in (pg.K_m,pg.K_g):self.activate_control(('charge_measure','Manual' if k==pg.K_m else 'Asistido'))
        elif k==pg.K_RETURN:self.activate_control('charge_new' if game.phase=='result' else 'charge_submit')
        return
    if self.page=='intruder':
        game=self.challenge
        if k==pg.K_ESCAPE:self.activate_control('challenge_back')
        elif k==pg.K_SPACE:self.activate_control('intruder_pause')
        elif k==pg.K_RETURN:
            action={'ready':'intruder_start','review':'intruder_submit','result':'intruder_new'}.get(game.phase)
            if action:self.activate_control(action)
        elif k in (pg.K_1,pg.K_2,pg.K_3):self.activate_control(('suspect',k-pg.K_1+1))
        elif k in (pg.K_LEFT,pg.K_RIGHT) and game.phase=='review':
            mark=game.mark if game.mark is not None else INTRUDER_END//2
            game.seek((mark+(SAMPLE_TICKS if k==pg.K_RIGHT else -SAMPLE_TICKS))/INTRUDER_END)
        return
    if self.page=='balance':
        if k in (pg.K_UP,pg.K_DOWN):
            self.nudge_voltage(1 if k==pg.K_UP else -1,pg.key.get_mods() if modifiers is None else modifiers)
        else:
            action={pg.K_ESCAPE:'challenge_back',pg.K_RETURN:'balance_start',pg.K_p:'balance_sign',
                    pg.K_SPACE:'balance_pause',pg.K_r:'balance_retry'}.get(k)
            if action:self.activate_control(action)
        return
    if self.page=='menu':
        if k==pg.K_F1:self.activate_control('help')
        return
    if self.director.start is not None and (self.live.active or k!=pg.K_SPACE):
        self.end_film(False);return
    mods=pg.key.get_mods() if modifiers is None else modifiers
    if self.page in ('lab','eye') and pg.K_a<=k<=pg.K_z:
        style=cine_match_key(self.art.cinematic_preferences,chr(k),bool(mods&pg.KMOD_SHIFT),
                            bool(mods&(pg.KMOD_CTRL|pg.KMOD_ALT|pg.KMOD_GUI)))
        if style:
            self.activate_control('oblivion' if style=='oblivion' else 'cinematic_'+style);return
        if mods&(pg.KMOD_CTRL|pg.KMOD_ALT|pg.KMOD_GUI):return
    if self.page=='capture':
        if k in (pg.K_c,pg.K_ESCAPE):self.activate_control('eye');return
        if k not in (pg.K_f,pg.K_p,pg.K_a,pg.K_r,pg.K_UP,pg.K_DOWN,pg.K_s,pg.K_m,pg.K_g,pg.K_1,pg.K_2,pg.K_3):return
    if k==pg.K_ESCAPE:
        self.activate_control('pause' if self.live.active else 'menu')
    elif k==pg.K_s:self.activate_control('save')
    elif k==pg.K_F1:self.activate_control('help')
    elif k==pg.K_TAB:self.activate_control('lab' if self.page=='eye' else 'eye')
    elif k==pg.K_n:self.activate_control('eye' if self.page=='book' else 'book')
    elif self.page!='book':
        if k==pg.K_SPACE:self.activate_control('pause')
        elif k in (pg.K_UP,pg.K_DOWN):
            self.nudge_voltage(1 if k==pg.K_UP else -1,pg.key.get_mods() if modifiers is None else modifiers)
        else:
            key={pg.K_f:'field',pg.K_p:'sign',pg.K_r:'source',pg.K_a:'press',pg.K_c:'capture',
                 pg.K_g:'auto',pg.K_m:'manual',pg.K_t:'trace',
                 pg.K_1:('srckind','xray'),pg.K_2:('srckind','uv'),pg.K_3:('srckind',self.source_choices()[2])}.get(k)
            if key and (key not in ('auto','manual','trace') or self.page in ('eye','capture')):self.activate_control(key)

def event(self,e):
    if e.type==pg.QUIT:
        if getattr(self,'clock_pending',None) is not None:self.cancel_clock_technique()
        self.request_exit();return
    if e.type==pg.KEYDOWN and e.key==pg.K_F4 and getattr(e,'mod',pg.key.get_mods())&pg.KMOD_ALT:
        if getattr(self,'clock_pending',None) is not None:self.cancel_clock_technique()
        self.request_exit();return
    if self.live.active and e.type==pg.DROPFILE:return
    # A prepared run owns the bulb and voltage; do not let a stray release,
    # wheel event or focus change alter its scripted measurement intervals.
    if self.guided_demo is not None and e.type in (pg.KEYUP,pg.MOUSEBUTTONUP,pg.MOUSEWHEEL,pg.WINDOWFOCUSLOST):
        self.drag=None;self.touch_pointer=None;return
    if e.type in (pg.FINGERDOWN,pg.FINGERMOTION,pg.FINGERUP):
        if e.touch_id==-1:return  # mouse-emulated finger
        pointer=(e.touch_id,e.finger_id)
        if e.type==pg.FINGERDOWN:
            if self.touch_pointer is not None:return
            self.touch_pointer=pointer
        if pointer!=self.touch_pointer:return
        w,h=self.win.get_size()
        kind={pg.FINGERDOWN:pg.MOUSEBUTTONDOWN,pg.FINGERMOTION:pg.MOUSEMOTION,
              pg.FINGERUP:pg.MOUSEBUTTONUP}[e.type]
        self.event(pg.event.Event(kind,pos=(round(e.x*(w-1)),round(e.y*(h-1))),button=1,from_finger=True))
        if e.type==pg.FINGERUP:self.touch_pointer=None
        return
    if e.type in (pg.MOUSEMOTION,pg.MOUSEBUTTONDOWN,pg.MOUSEBUTTONUP) and getattr(e,'touch',False):
        return  # SDL also emits a mouse event for the finger already processed.
    if e.type in (pg.MOUSEMOTION,pg.MOUSEBUTTONDOWN,pg.MOUSEBUTTONUP):
        _,_,x,y,self.scale=viewport(*self.win.get_size())
        self.offset=(x,y)
        self.mouse=tuple((v-offset)/self.scale for v,offset in zip(e.pos,self.offset))
    if getattr(self,'stat_seed_draft',None) is not None and e.type==pg.MOUSEBUTTONDOWN:
        if not any(key=='stat_seed_edit' and r.collidepoint(self.mouse) for r,key in self.buttons):self.stat_seed_draft=None
    if getattr(self,'read_picker_event',lambda e:False)(e):return
    if self.modal in ('exit_confirm','factory_confirm'):
        if e.type==pg.KEYDOWN and not getattr(e,'repeat',False):
            self.keydown(e.key,getattr(e,'mod',None))
        elif e.type==pg.MOUSEMOTION:self.menu_focus=None
        elif e.type==pg.MOUSEBUTTONDOWN and e.button==1:
            self.menu_focus=None
            for r,key in reversed(self.buttons):
                if key in self.control_keys and r.collidepoint(self.mouse):self.activate_control(key);break
        return
    reader=getattr(self,'technical_reader',None)
    if reader is not None:
        if e.type==pg.KEYDOWN:
            char=getattr(e,'unicode','')
            if reader.search_focused and char and char.isprintable() and not getattr(e,'mod',0)&(pg.KMOD_CTRL|pg.KMOD_ALT):reader.edit('insert',char)
            else:self.keydown(e.key,getattr(e,'mod',None))
        elif e.type==pg.MOUSEWHEEL:
            if self.mouse[0]<390:reader.move_index(-e.y)
            else:reader.move(-e.y)
        elif e.type==pg.MOUSEBUTTONDOWN and e.button==1:
            reader.focus_search(False)
            for rect_,key in reversed(self.buttons):
                if key in self.control_keys and rect_.collidepoint(self.mouse):self.activate_control(key);break
        elif e.type==pg.WINDOWFOCUSLOST:reader.focus_search(False);self.touch_pointer=None;self.hovered_control=None
        return
    if getattr(self,'reference_open',False) and e.type in (pg.KEYUP,pg.DROPFILE,pg.MOUSEWHEEL,pg.MOUSEBUTTONUP,pg.WINDOWFOCUSLOST):
        if e.type==pg.MOUSEWHEEL:self.activate_control(('reference_select',self.reference_index-e.y))
        elif e.type==pg.WINDOWFOCUSLOST:self.touch_pointer=None;self.hovered_control=None
        elif e.type==pg.MOUSEBUTTONUP:self.drag=None
        return
    if self.page in PAGES and e.type in (pg.KEYUP,pg.DROPFILE,pg.WINDOWFOCUSLOST,pg.MOUSEBUTTONUP,pg.MOUSEWHEEL):
        if e.type==pg.MOUSEWHEEL:self.education.scroll(self,-e.y)
        elif e.type==pg.WINDOWFOCUSLOST:self.touch_pointer=None;self.hovered_control=None
        elif e.type==pg.MOUSEBUTTONUP:self.drag=None
        return
    # The 3D stage owns its own pointer gestures, never the physical controls.
    if self.bench3d.event(self,e,pg):return
    if e.type==pg.KEYDOWN and e.key==pg.K_a and self.bench3d.drag and self.bench3d.drag['mode']=='bulb':return
    if e.type==pg.KEYUP and e.key==pg.K_a and self.bench3d.drag and self.bench3d.drag['mode']=='bulb':return
    if e.type==pg.WINDOWFOCUSLOST:
        self.touch_pointer=None
        self.hovered_control=None;self.menu_focus=None
        if self.page in ('challenges','balance','intruder','charge','invasion'):
            self.drag=None
            if self.challenge and self.challenge.phase=='playing':
                self.act(self.page+'_pause')
        else:self.cancel_press()
    elif e.type==pg.WINDOWRESIZED and self.recording and self.page in ('lab','eye','capture'):
        self.stop_rec();self.note('Tamaño cambiado. Inicia una nueva toma calibrada.')
    elif e.type==pg.KEYDOWN and not getattr(e,'repeat',False):self.keydown(e.key,getattr(e,'mod',None))
    elif e.type==pg.KEYUP and e.key==pg.K_a and self.page not in ('challenges','balance','intruder','charge','invasion'):self.release()
    elif e.type==pg.MOUSEMOTION:
        self.menu_focus=None
        if self.drag:self.move_slider(self.drag)
        elif not getattr(e,'from_finger',False):
            key=next((key for box,key in reversed(self.buttons) if box.collidepoint(self.mouse)),None)
            control=key if key in self.control_keys else None
            if control is not None and control!=self.hovered_control:
                self.audio.play('cambiar_de_opcion')
            self.hovered_control=control
    elif e.type==pg.MOUSEBUTTONDOWN and e.button==1:
        self.menu_focus=None
        if self.art.effects.flags['master'] and self.s.get_rect().collidepoint(self.mouse):
            self.touch_rings=self.touch_rings[-5:]+[(self.mouse,time.monotonic())]
        for r,key in reversed(self.buttons):
            # Dropdown options are dispatched from current geometry above;
            # never use stale option hitboxes after closing in this frame.
            if isinstance(key,tuple) and key[0] in ('read_choice','track_choice','charge_choice','result_choice'):continue
            if r.collidepoint(self.mouse):self.activate_control(key);break
    elif e.type==pg.MOUSEBUTTONUP and e.button==1:
        self.drag=None
        if self.page not in ('challenges','balance','intruder','charge','invasion'):self.release()
    elif e.type==pg.MOUSEWHEEL and self.page=='balance':
        self.nudge_voltage(e.y,pg.key.get_mods())
    elif e.type==pg.MOUSEWHEEL and not self.modal and self.page in ('lab','eye'):
        if any(isinstance(key,tuple) and key[:2]==('slider','volt') and r.collidepoint(self.mouse)
               for r,key in self.buttons):
            self.nudge_voltage(e.y,pg.key.get_mods())
    elif e.type==pg.MOUSEBUTTONDOWN and e.button==3 and self.page=='book' and not self.modal and getattr(self,'plot_active',False):
        from book_interaction import inside
        if inside(self.plot_viewport.rect,self.mouse):self.plot_viewport.reset()
    elif e.type==pg.MOUSEWHEEL and self.page=='book' and not self.modal:
        if getattr(self,'plot_active',False) and self.book_tab==self.plot_viewport.key[1] and self.plot_viewport.wheel(self.mouse,e.y,bool(pg.key.get_mods() & pg.KMOD_SHIFT)):return
        if self.book_tab=='tracking':self.track_book.turn(-e.y)
        elif self.book_tab=='tracking_charges':self.track_book.charge_turn(self.lab,-e.y)
        elif self.book_tab in ('results','charges'):self.act('result_prev' if e.y>0 else 'result_next')
        elif self.book_tab=='readings':
            selection=self.reading_selection
            if selection.picker is not None:selection.picker_page-=e.y
            else:self.act('prev' if e.y>0 else 'next')
    elif e.type==pg.DROPFILE and self.page not in ('challenges','balance','intruder','charge','invasion'):
        if e.file.lower().endswith('.millikan'):self.opened(e.file)
        elif self.modal=='tracker':self.ingest(e.file)
        else:self.note('Selecciona un tramo y abre «Importar Tracker».')
