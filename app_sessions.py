"""Application session workflows (62C2).

No App import, no UI initialization and no I/O at module import. The caller
owns all mutable application state; archive.HOME remains the storage root.
BASE and Director are supplied by App to avoid importing its render layer.
"""
import os
import sys
import time
from pathlib import Path

import archive
import edition_runtime as edition
from app_constants import FX_MODES
from cinematic_roles import preferences as cine_preferences
from errors import UserError
from figure_export import export_package
from physics import Lab, GAP, STANDARD, BIRTH_CHARGE_DEFAULTS, CORONA_DEFAULTS, ION_DEFAULTS, Air
from reading_analysis import ReadingSelection
from session_library import has_experimental_data, catalogue, inspect_session, rename_session, archive_empty

def fail(self,err):
    """Fallo inesperado (un bug): traceback a errores.log y aviso genérico, sin cerrar el juego."""
    import traceback
    sig=(type(err).__name__,str(err))
    if sig!=self.last_fail or time.monotonic()-self.fail_t>30:
        self.last_fail,self.fail_t=sig,time.monotonic()
        try:
            archive.HOME.mkdir(parents=True,exist_ok=True)
            with open(archive.HOME/'errores.log','a',encoding='utf-8') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S')+'\n'+''.join(traceback.format_exception(err))+'\n')
        except OSError:pass
    self.note('Error interno. El detalle quedó en errores.log')

def config(self):
    return dict(excluded_readings=sorted(self.reading_selection.excluded),session_kind=self.session_kind,trace=self.trace,ref=self.ref,cinema=self.cinema,auto_eye=self.auto_eye,audio=self.audio.on,
                menu_music=self.audio.music_enabled,ambient=self.audio.ambience,index=self.index,guide=self.lab.guided,fx=self.fx_mode,
                effects=dict(self.art.effects.flags, ocular_view=self.art.effects.ocular_view, oblivion_overlay_strength=self.art.effects.oblivion_overlay_strength, oblivion_light_levels=dict(self.art.effects.oblivion_light_levels), ocular_profiles=self.art.effects.ocular_profiles.export(), reticle_options=dict(self.art.effects.reticle_options), xray_edge_options=dict(self.art.effects.xray_edge_options), ion_visual_options=dict(self.art.effects.ion_visual_options)),
                oblivion_renderer=self.art.oblivion_renderer,
                cinematics=cine_preferences(self.art.cinematic_preferences),bench3d=self.bench3d.export_layout())

def save(self,silent=False,force=False):
    if self.live.active or self.path is None:return False
    if silent and not force and not self.path.exists() and not has_experimental_data(self.lab):return False
    archive.save(self.path,self.lab,self.config())
    self.session_saved=True
    self.last_auto=time.monotonic()
    if not silent:
        self.audio.play('saved');self.note('Sesión guardada · '+self.path.name)
    return True

def exit_dirty(self):
    # Temporary demonstrations never write to the session library.
    if self.live.active or self.path is None:return False
    if self.recording:return True
    if not self.path.exists():return has_experimental_data(self.lab)
    try:return archive.session_signature(self.lab,self.config())!=getattr(self.lab,'_exit_saved_signature',None)
    except (ValueError,TypeError,OSError):return True

def suspend_experiment(self):
    if self.path is None or self.page not in ('lab','eye','book','capture'):return
    self.bench3d.clear_gesture(self)
    if self.lab.held:self.cancel_press()
    self.drag=None;self.touch_pointer=None
    # Checkpoint before changing screens; failures leave the experiment intact.
    try:self.save(True)
    except (UserError,OSError,archive.sqlite3.Error,archive.zlib.error) as err:
        self.note('No se pudo guardar. Menú cancelado; vuelve a intentar. '+str(err));return
    self.suspended_page='eye' if self.page=='capture' else self.page
    self.page='menu';self.modal=None
    self.paused=False  # page stops the lab clock; do not freeze independent challenges
    self.pinned_info=None
    self.audio.field(None)

def resume_experiment(self):
    if self.page!='menu' or self.modal or self.path is None:return
    page=getattr(self,'suspended_page',None)
    if page not in ('lab','eye','book'):return
    self.page=page;self.suspended_page=None
    self.pinned_info=None;self.drag=None;self.touch_pointer=None
    # Explicit Continue resumes a previously manually paused clock, too.
    self.paused=False

def new(self,guide=False,demo=False,*,base):
    if demo and edition.scientific(self):
        raise UserError("El cuaderno de demostración aún no está disponible en esta edición.")
    if self.live.active:return
    if self.path:
        self.stop_rec();self.save(True)
    if demo:
        self.lab,_=archive.load(base/'demostracion.millikan')
    else:
        gap = self.lab.gap if self.path is None and not self.lab.mounting_locked else GAP
        air = self.lab.air if self.path is None else STANDARD
        charge_options=self.lab.birth_charge_options() if self.path is None else BIRTH_CHARGE_DEFAULTS
        source_options={k:getattr(self.lab,k) for k in (*CORONA_DEFAULTS,*ION_DEFAULTS,'ion_scaling')} if self.path is None else {}
        mode='legacy' if guide else getattr(self,'new_reconstruction_mode','general_weighted')
        self.lab=Lab(8210 if guide else None,guide,reconstruction_mode=mode)
        if not guide:
            for k,v in {**charge_options,**source_options}.items():self.lab.change(k,v)
        self.lab.air = STANDARD if air.legacy else Air(air.temperature_K, air.pressure_Pa)
        self.lab.set_gap(gap)
    self.clock_level=0
    self.corona_visual=None
    self.bench3d.restore_layout()
    self.book_tab='readings'
    self.reading_selection=ReadingSelection();self.reading_plot_cache=None
    self.msg='';self.msg_end=0
    self.art.effects.reset()
    self.art.optics.reset(self.lab.light)
    self.reading_motion.reset(self.lab)
    self.audio.field(None)
    self.path=archive.new_path();self.session_saved=False;self.first_save_attempted=False
    self.session_kind='demo' if demo else 'guided' if guide else 'regular'
    self.suspended_page=None
    self.page='book' if demo else 'lab';self.modal=None;self.trace=False
    self.ref=False;self.paused=False;self.index=max(0,len(self.lab.readings)-1);self.eye_fade=None;self.flashes.clear();self.source_on_tick=None
    self.prior='eye' if demo else 'lab';self.director.start=None;self.fit=self.lab.spacing_note;self.capture_tick=None
    self.last_auto=time.monotonic()
    if has_experimental_data(self.lab):self.save(True)

def opened(self,p,*,director_factory):
    if self.live.active:return
    p=Path(p).resolve()
    if self.path and p==Path(self.path).resolve():
        if getattr(self,'suspended_page',None) and self.page=='menu':
            self.modal=None;self.resume_experiment();return
        self.save(True)
    lab,ui=archive.load(p)
    if edition.scientific(self) and lab.cinematic_locked:
        raise UserError("La sesión contiene una técnica audiovisual pendiente. Finalízala en la edición completa y guarda una copia antes de abrirla aquí.")
    lab.admit_inlet(force=True)
    if self.path and p!=Path(self.path).resolve():
        self.stop_rec();self.save(True)
    self.recording=False
    self.path=p if p.parent==(archive.HOME/'Sesiones').resolve() else archive.new_path()
    self.session_saved=self.path.exists();self.first_save_attempted=False
    self.session_kind=ui.get('session_kind','guided' if lab.guided else 'unknown')
    self.book_tab='readings'
    self.reading_plot_cache=None
    self.reading_selection=ReadingSelection(ui.get('excluded_readings',[]))
    self.reading_selection.excluded.intersection_update(r['rid'] for r in lab.readings)
    self.bench3d.restore_layout(ui.get('bench3d'))
    self.art.effects.load(ui.get('effects'))
    self.art.cinematic_preferences=cine_preferences(ui.get('cinematics'))
    self.art.oblivion_renderer='original' if ui.get('oblivion_renderer')=='original' else 'auto'
    self.art.reset_oblivion()
    self.art.effects.reset()
    self.art.optics.reset(lab.light)
    self.reading_motion.reset(lab)
    self.audio.field(None)
    self.lab=lab;self.clock_level=0;self.trace=ui.get('trace',False);self.ref=ui.get('ref',False)
    self.auto_eye=ui.get('auto_eye',True);self.cinema=ui.get('cinema',True);self.fx_mode=ui.get('fx','ultima') if ui.get('fx','ultima') in FX_MODES else 'ultima';self.index=min(ui.get('index',0),max(0,len(lab.readings)-1))
    self.audio.music_enabled=ui.get('menu_music',True)
    if self.audio.on!=bool(ui.get('audio',True) and self.audio.sounds):
        self.audio.toggle()
    self.audio.ambience=ui.get('ambient',False)
    edition.enforce_visual_policy(self)
    self.audio.room(False)
    self.corona_visual=None
    self.suspended_page=None
    self.page='eye';self.modal=None;self.paused=False;self.director=director_factory();self.flashes={};self.source_on_tick=None;self.eye_fade=None;self.fit=lab.spacing_note
    self.stop_pulse_audio()
    if lab.oblivion_active:self.art.oblivion_fx()  # precargar antes de reanudar el reloj/audio
    elif lab.dedicated_cinematic:self.art.pulse_fx(lab.pulse['style'])
    if lab.captures and 'event_start' in lab.captures[-1] and 'event_end' not in lab.captures[-1]:
        lab.log('fin_captura',motivo='reapertura')
        lab.captures[-1]['event_end']=len(lab.events)
    self.last_auto=time.monotonic();self.save(True,force=True);self.note('Sesión recuperada.')

def save_figure_export(self,bundle):
    l,ids,figures,current,meta,result=self.figure_snapshot
    if l is not self.lab:raise UserError('La sesión cambió; abre nuevamente el exportador.')
    pool=self.fit_measurements(self.reading_selection.results(l))
    if self.figure_revision!=(self.statistics_key(pool),l.candidate,l.tick):
        raise UserError('Los datos cambiaron; abre nuevamente el exportador.')
    selected=figures if bundle else [f for f in figures if f.name==current]
    self.last_export=export_package(archive.HOME/'Exportaciones',selected,self.figure_options,meta,result if bundle else None,
        bundle=bundle,export_data=lambda dest:archive.export(l,False,reading_ids=ids,dest=dest))
    self.modal='figure_exported';self.audio.play('saved')

def refresh_library(self):
    self.library_rows=catalogue(archive.HOME/'Sesiones')

def manage_library(self,move):
    info=self.library_selected
    if info is None:return
    if self.path and self.path.resolve()==info.path.resolve():
        raise UserError('Cierra la sesión activa antes de administrarla.')
    folder=archive.HOME/'Sesiones'
    if move:
        archive_empty(info.path,folder,archive.HOME/'Sesiones_archivadas')
        self.library_selected=None;self.modal='sessions';self.refresh_library()
        self.note('Sesión archivada. No se ha eliminado.')
    else:
        name=self.session_name_dialog()
        if not name:return
        dst=rename_session(info.path,folder,name)
        self.library_selected=inspect_session(dst);self.refresh_library()
        self.note('Sesión renombrada.')

def session_name_dialog(self):
    if sys.platform=='win32':
        import subprocess
        # No user-provided text is interpolated into PowerShell source.
        script=("Add-Type -AssemblyName Microsoft.VisualBasic; "
                "$n=[Microsoft.VisualBasic.Interaction]::InputBox('Nuevo nombre de la sesión','MILLIKAN'); "
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Console]::Write($n)")
        result=subprocess.run(['powershell','-NoProfile','-STA','-Command',script],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise UserError('No fue posible abrir el diálogo de nombre.')
        return result.stdout.decode('utf-8-sig').strip()
    try:
        import tkinter as tk
        from tkinter import simpledialog
        root=tk.Tk();root.withdraw()
        try:return simpledialog.askstring('MILLIKAN','Nuevo nombre de la sesión',initialvalue=self.library_selected.path.stem,parent=root)
        finally:root.destroy()
    except Exception:raise UserError('No fue posible abrir el diálogo de nombre.')

def choose_file(self):
    if sys.platform=='win32':
        # Native Windows chooser; available in the bundled Python runtime.
        import subprocess
        script=("Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.OpenFileDialog; "
                "$d.Filter='Tracker (*.csv;*.txt;*.tsv)|*.csv;*.txt;*.tsv|Todos (*.*)|*.*'; "
                "if($d.ShowDialog() -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Console]::Write($d.FileName)}")
        result=subprocess.run(['powershell','-NoProfile','-STA','-Command',script],capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:raise UserError('Arrastra tu archivo a la ventana de importación.')
        return result.stdout.decode('utf-8-sig').strip()
    try:
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk();root.withdraw()
        try:return filedialog.askopenfilename(filetypes=[('Tracker','*.csv *.tsv *.txt'),('Todos','*')])
        finally:root.destroy()
    except Exception:raise UserError('Arrastra tu archivo a la ventana de importación.')

def ingest(self,p):
    if self.live.active:return
    r=self.lab.readings[self.index]
    row=archive.import_track(p,self.lab,r,self.unit,self.axis,self.relative)
    n=row['tracker_import']['muestras_fuera']
    self.index=len(self.lab.readings)-1;self.modal=None
    self.note(f'Tracker: {row["count"]} muestras; {n} fuera del tramo.' if n else f'Tracker: {row["count"]} muestras incorporadas.')

def select_library(self, path):
    self.library_selected=inspect_session(path);self.modal='session_details'

def export_csv(self, l):
    self.last_export=archive.export(l,self.ref,reading_ids=self.reading_selection.ids(l));self.modal='exported';self.audio.play('saved')

def open_export_folder(self):
    import subprocess
    if sys.platform=='win32':os.startfile(self.last_export)
    else:subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(self.last_export)])

