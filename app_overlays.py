"""62C4: settings and modal panels. App retains all instance state."""
import time
import edition_runtime as edition
import pygame as pg
import archive
from visual import font, glyph, txt, rule, rect, draw, AMBER, BG, DIM, MUTED, SEA, TEXT, LINE, PANEL, W, H
from native_render import NativeSurface, raw as raw_surface, smoothscale as raster_resize, surface as raster_surface
from physics import Lab, E, GAP, GAP_MIN, HZ, ION_PLUS, ION_RATE, R_MAX, R_REF, P_RANGE, T_RANGE, pulse_ticks, recorded_air, velocity
from app_constants import SETTING_HELP, MODE_LABELS, MODE_TEXT, SCALING_LABELS, SIZE_LABELS, STYLE_NAMES, STYLE_SHORT, STYLE_TEXT
from effects import OPTIONS, VIEWS
from graphics_diagnostics import size_label
from control_style import fit as control_fit
from session_library import has_experimental_data, filtered
from notebook import TrackNotebook
from reading_analysis import ReadingSelection
from figure_export import Options as FigureOptions
from bench3d.home_cover import HomeCover
from cinematic_roles import STYLES as CINE_STYLES, ROLE_LABELS, preferences as cine_preferences, key_label as cine_key_label
from education.hidpi import start_fullscreen
from audio_levels import CONTROLS as VOLUME_CONTROLS


def effects_panel(self):
    s=self.s;fx=self.art.effects;flags=fx.flags
    self.button(('effect','master'),'Efectos visuales   ·   '+('ON' if flags['master'] else 'OFF'),
                310,176,654,38,'on' if flags['master'] else 'normal')
    options={key:(title,description) for key,title,description,_ in OPTIONS}
    help_key=self.pinned_info
    def group(title,x,y,keys):
        nonlocal help_key
        txt(s,title,x,y,19,TEXT,'serif')
        for j,key in enumerate(keys):
            ry=y+28+34*j
            self.button(('effect',key),options[key][0],x,ry,275,30,
                        'on' if fx.on(key) else 'normal','ON' if flags[key] else 'OFF')
            self.button(('effect_info',key),'i',x+281,ry,32,30,'plain')
            if pg.Rect(x,ry,313,30).collidepoint(self.mouse):help_key=key
    group('Banco e instrumentos',310,224,('bench_refined','field','hum'))
    group('Óptica y cuaderno',310,356,('bokeh','warmth','mist','book'))
    group('Campo en el ocular',650,224,('ocular_field','ocular_spin','ocular_trail','ocular_flow','ocular_edge_lines'))
    rule(s,(650,429),(963,429))
    txt(s,'Vista del giro de polaridad',650,441,15,TEXT)
    for index,(view,label) in enumerate(VIEWS.items()):
        self.button(('ocular_view',view),label,650+105*index,463,100,32,
                    'on' if view==fx.ocular_view else 'normal')
    rule(s,(310,525),(964,525))
    message=options.get(help_key,('', 'Pulsa la i junto a una opción para consultar su efecto.'))[1]
    lines=[];line=''
    for word in message.split():
        candidate=(line+' '+word).strip()
        if line and font(14,'sans').size(candidate)[0]>650:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    for i,line in enumerate(lines):txt(s,line,310,536+i*17,14,MUTED)
    self.button('settings','Volver a ajustes',310,584,210,40)
    self.button('ion_visual_settings','Efectos de ionización',532,584,210,40)
    self.button('ocular_profiles','Perfiles del ocular',754,584,210,40)

def reticle_panel(self):
    from optical_details import RETICLE_TOGGLES, RETICLE_COLORS
    s=self.s;p=self.art.effects.reticle_options
    txt(s,'Escala vertical · 0.20 mm/div · subdivisión de 0.04 mm',310,177,16,MUTED)
    for j,(key,label) in enumerate(RETICLE_TOGGLES.items()):
        row,col=divmod(j,2)
        self.button(('reticle_toggle',key),label,310+332*col,215+55*row,322,42,'on' if p[key] else 'normal','ON' if p[key] else 'OFF')
    rule(s,(310,332),(964,332))
    txt(s,'Color de la retícula',310,351,19,TEXT,'serif')
    for j,(key,(label,_)) in enumerate(RETICLE_COLORS.items()):
        self.button(('reticle_color',key),label,310+166*j,382,156,38,'on' if p['color']==key else 'normal')
    self.slider('reticle_intensity','Intensidad',p['intensity']/100,310,446,654,f"{p['intensity']} %")
    txt(s,'Los números indican divisiones relativas, no alturas absolutas.',310,517,15,MUTED)
    txt(s,'No se modifica la calibración ni el movimiento de las gotas.',310,540,14,MUTED)
    self.button('ocular_profiles','Volver a perfiles',310,592,235,38)
    self.button('reticle_reset','Restablecer retícula',704,592,260,38)

def ion_visual_panel(self):
    from optical_details import XRAY_RANGES, ION_VISUAL_RANGES
    fx=self.art.effects;s=self.s;p=fx.xray_edge_options;q=fx.ion_visual_options
    kind=getattr(self,'ion_visual_kind','xray')
    for j,(k,label) in enumerate((('xray','Rayos X'),('uv','UV'),('corona','Corona'))):
        self.button(('ion_visual_tab',k),label,310+220*j,176,214,36,'on' if k==kind else 'normal')
    rule(s,(310,224),(964,224))
    def toggle(key,label,x,y,w=322):
        flag=fx.flags[key]
        self.button(('effect',key),label,x,y,w,36,'on' if flag else 'normal','ON' if flag else 'OFF')
    if kind=='xray':
        toggle('xray','Testigo exterior',310,238)
        toggle('ions_xray','Destello de la gota',642,238)
        self.button('xray_edge_toggle','Destellos en el borde',310,284,654,36,'on' if p['enabled'] else 'normal','ON' if p['enabled'] else 'OFF')
        for j,(key,label,unit) in enumerate((('intensity','Intensidad','%'),('frequency','Frecuencia visual','/s'),('duration','Duración','ms'),('extent','Extensión del halo','% radio'))):
            lo,hi=XRAY_RANGES[key];row,col=divmod(j,2)
            self.slider('xray_edge_'+key,label,(p[key]-lo)/(hi-lo),310+338*col,339+65*row,300,f'{p[key]} {unit}',disabled=not p['enabled'])
        txt(s,'Indicador de actividad: no representa radiación visible.',310,485,15,MUTED)
        txt(s,'La frecuencia visual no modifica la tasa de ionización.',310,510,14,MUTED)
    elif kind=='uv':
        toggle('uv','Iluminación violeta',310,238)
        toggle('ions_uv','Destello de la gota',642,238)
        self.slider('ion_visual_uv_intensity','Intensidad de iluminación',q['uv_intensity']/100,310,315,654,f"{q['uv_intensity']} %",disabled=not fx.flags['uv'])
        txt(s,'Falso color mientras la fuente UV está activa.',310,410,15,MUTED)
        txt(s,'100 % conserva el aspecto del paso 54K.',310,438,14,MUTED)
    else:
        toggle('corona','Halo de descarga',310,238,654)
        self.slider('ion_visual_corona_intensity','Intensidad del halo',q['corona_intensity']/100,310,315,654,f"{q['corona_intensity']} %",disabled=not fx.flags['corona'])
        lo,hi=ION_VISUAL_RANGES['corona_duration']
        self.slider('ion_visual_corona_duration','Duración del halo',(q['corona_duration']-lo)/(hi-lo),310,390,654,f"{q['corona_duration']/1000:.2f} s",disabled=not fx.flags['corona'])
        txt(s,'Efecto transitorio tras la descarga en la pulverización.',310,485,15,MUTED)
        txt(s,'No cambia la magnitud ni el signo de la carga.',310,510,14,MUTED)
    txt(s,'Interruptor general de efectos: '+('ON' if fx.flags['master'] else 'OFF')+' · Solo visualización.',310,553,14,MUTED)
    self.button('effects','Volver a efectos',310,592,235,38)
    self.button('ion_visual_reset','Restablecer fuente',704,592,260,38)

def factory_safe(self):
    return (not self.live.active and self.guided_demo is None and not self.recording
            and not self.lab.held and not self.lab.cinematic_locked
            and self.director.start is None and self.clock_pending is None and self.page!='capture')

def restore_factory_preferences(self):
    from factory_preferences import restore, reset_analysis
    from education.tutorial_preferences import DEFAULTS as TUTORIAL
    from audio_levels import DEFAULTS as AUDIO
    if not self.factory_safe():
        self.modal='settings';self.note('No se puede restaurar durante una captura o cinemática.');return
    try:restore(archive.HOME, scientific=edition.scientific(self))
    except OSError as err:
        self.note('No se pudieron guardar los valores de fábrica: '+str(err));return
    # Do not replace an active Lab or its measurements. The next experiment is independent.
    if self.path is None and not has_experimental_data(self.lab) and not self.lab.shots:
        self.lab=Lab(reconstruction_mode='general_weighted')
        self.reading_motion.reset(self.lab);self.track_book=TrackNotebook()
        self.reading_selection=ReadingSelection();self.art.optics.reset(self.lab.light)
    self.new_reconstruction_mode='general_weighted'
    self.bench3d.set_preference(self,True);self.bench3d.set_cover_preference(self,True)
    self.bench3d.restore_layout();self.home_cover=HomeCover()
    self.art.effects.restore_factory();self.art.magical_renderer='procedural';self.art.magical=None
    self.art.cinematic_preferences=cine_preferences();self.art.oblivion_renderer='auto';self.art.reset_oblivion()
    self.cinema=True;self.auto_eye=True;self.fx_mode='ultima';self.trace=False;self.ref=False
    self.audio.volumes=AUDIO.copy();self.audio.apply_volumes()
    self.audio.music_enabled=True;self.audio.ambience=False;self.audio.room(False)
    if not self.audio.on and self.audio.sounds:self.audio.toggle()
    self.education.tutorial_preferences=TUTORIAL.copy()
    edition.enforce_visual_policy(self)
    self.native_render=True;self.education.native_guide=True
    self.graphics_overlay=False;self.clock_level=0;self.clock_resume_pending=True
    screen=pg.display.Info();dw,dh=getattr(self,'desktop_size',(screen.current_w,screen.current_h))
    if self.full!=start_fullscreen(dw,dh):self.toggle_fullscreen()
    reset_analysis(self);self.figure_options=FigureOptions()
    self.modal='settings';self.settings_section='display';self.pinned_info=None;self.drag=None
    self.note('Configuración de fábrica restaurada. Sesiones conservadas.')

def draw_settings(self):
    """Compact tabs, retaining the original actions and modal style."""
    s=self.s;l=self.lab;b=self.bench3d
    tabs=(('audio','Audio'),('display','Pantalla'),('experiment','Experimento'),('effects','Efectos'),('tutorial','Tutorial'))
    section=getattr(self,'settings_section','audio')
    if section not in dict(tabs):section='audio'
    for i,(key,title) in enumerate(tabs):
        self.button(('settings_tab',key),title,310+i*110,176,104,36,'on' if key==section else 'normal')
    rule(s,(310,224),(964,224))
    hovered=None
    def info(key,x,y):
        nonlocal hovered
        box=pg.Rect(x-12,y-12,24,24)
        hot=box.collidepoint(self.mouse)
        draw.circle(s,AMBER if hot or self.pinned_info==key else DIM,(x,y),9,1)
        txt(s,'i',x,y-8,13,TEXT,'bold','center')
        self.zone(('info',key),box)
        if hot:hovered=key
    def row(key,label,flag,y,value=None,help_key=None,shortcut=None):
        txt(s,label,310,y+8,16,TEXT)
        if help_key:info(help_key,741,y+18)
        self.button(key,value if value is not None else ('Activado' if flag else 'Apagado'),
                    766,y,198,36,'on' if flag else 'normal',shortcut)
    if section=='audio':
        txt(s,'Sonido',310,239,20,TEXT,'serif')
        row('audio','Audio general',self.audio.on,278,help_key='audio')
        if not edition.scientific(self):
            row('menu_music','Música del menú',self.audio.music_enabled,329)
            row('ambient','Ambiente sonoro del laboratorio',self.audio.ambience,380,help_key='ambient')
        else:txt(s,'Solo sonidos autorizados; música y ambiente excluidos.',310,331,15,MUTED)
        rule(s,(310,430),(964,430))
        self.button('volume_settings','Ajustar volúmenes',310,447,654,40)
        if not self.audio.sounds:txt(s,'Sin sonidos autorizados o disponibles.' if edition.scientific(self) else 'Audio sin dispositivo disponible.',310,500,15,AMBER)
    elif section=='display':
        txt(s,'Visualización',310,239,20,TEXT,'serif')
        row('full','Modo de pantalla',self.full,275,'Pantalla completa' if self.full else 'Ventana','full')
        row('bench3d_preference','Banco experimental',b.enabled,320,'Tridimensional' if b.enabled else 'Clásico',shortcut='3D' if b.enabled else '2D')
        if b.enabled:row('cover_preference','Portada',b.cover_animated,365,'Animada' if b.cover_animated else 'Fija')
        else:
            txt(s,'Portada · requiere 3D',310,373,16,MUTED)
            self.button('cover_preference','Fija',766,365,198,36,disabled=True)
        rule(s,(310,411),(964,411))
        txt(s,'Resolución de dibujo',310,430,16,TEXT)
        self.button('render_quality',self.render_quality_label(),566,420,398,36,'on' if self.native_render else 'normal','F10')
        self.button('graphics_diagnostics','Diagnóstico gráfico',310,474,654,36,'on' if self.graphics_overlay else 'normal','F9')
        txt(s,'Salida SDL: '+size_label(self.win.get_size()),310,520,13,MUTED,'mono')
    elif section=='experiment':
        row('brown','Movimiento browniano',l.brown,237,help_key='brown')
        txt(s,'Atmósfera',310,287,20,TEXT,'serif')
        for key,title,pressure,x in [('sea','Nivel del mar',101325,310),('mexico','Ciudad de México',77000,650)]:
            active=(l.air.temperature_K==293.15 and l.air.pressure_Pa==pressure)
            self.button(key,title,x,318,274,35,'on' if active else 'normal')
            info(key,x+294,335)
        for key,label,value,bounds,display,x in [
                ('temp','Temperatura',l.air.temperature_K,T_RANGE,f'{l.air.temperature_K:.2f} K',310),
                ('pressure','Presión',l.air.pressure_Pa,P_RANGE,f'{l.air.pressure_Pa/1000:.3f} kPa',650)]:
            self.slider(key,label,(value-bounds[0])/(bounds[1]-bounds[0]),x,377,276,display)
            info(key,x+298,384)
        txt(s,f'Densidad del aire   {l.air.density:.5f} kg/m³',310,438,15,MUTED,'mono')
        txt(s,f'η   {l.air.eta*1e6:.3f} µPa·s',964,438,15,MUTED,'mono','right')
        rule(s,(310,469),(964,469))
        self.button('mount',f'Placas · {l.gap*1000:.2f} mm',310,483,214,40)
        self.button('sources','Fuentes ionizantes',530,483,214,40)
        self.button('birth_charge_settings','Carga inicial',750,483,214,40)
        locked=l.reconstruction_locked or l.guided or self.live.active or self.guided_demo is not None or l.cinematic_locked
        methods=(('general','General · por época'),('general_weighted','General ponderado'),('general_shared','Radio común'),('legacy','Anterior · 0 V'))
        future=self.page=='menu' and bool(getattr(self,'suspended_page',None))
        if future:locked=False
        mode=self.new_reconstruction_mode if future else l.reconstruction_mode
        status=('Fijado: '+dict(methods)[mode]) if locked else ('Próximo experimento' if self.page=='menu' else 'Configurable antes de pulverizar')
        txt(s,'Método de reconstrucción',310,532,15,TEXT)
        txt(s,status,964,533,13,MUTED,'sans','right')
        for j,(key,label) in enumerate(methods):
            self.button(('reconstruction_mode',key),label,310+j*165,552,159,32,'on' if key==mode else 'normal',disabled=locked)
    elif section=='tutorial':
        from education.tutorial_preferences import DEFAULTS,MODES,COLORS
        pref=getattr(getattr(self,'education',None),'tutorial_preferences',DEFAULTS)
        txt(s,'Guía visual',310,239,22,TEXT,'serif')
        txt(s,'Efecto de atención',310,271,14,MUTED)
        rect(s,(310,293,654,37),BG,6)
        for j,(mode,label) in enumerate(MODES):
            self.button(('tutorial_effect',mode),label,314+j*162,296,158,31,
                        'segment_on' if mode==pref['effect'] else 'segment')
        self.draw_tutorial_preview(pref)
        self.slider('tutorial_intensity','Intensidad del efecto',(pref['intensity']-10)/90,310,474,654,f"{pref['intensity']} %")
        rule(s,(310,522),(964,522))
        txt(s,'Color de atención',310,536,15,TEXT)
        names=('Turquesa','Azul','Hielo','Dorado','Blanco')
        for j,(key,color) in enumerate(COLORS.items()):
            x=570+j*80
            self.button(('tutorial_color',key),names[j],x,528,74,30,'segment_on' if key==pref['color'] else 'segment')
            rect(s,(x+17,560,40,4),color,2)
        row('tutorial_arrows','Mostrar flechas indicadoras',pref['arrows'],568)
        txt(s,'Aplicable a las experiencias guiadas.',310,614,12,MUTED)
        self.button('tutorial_reset','Restablecer',766,610,198,27,'normal')
        return
    else:
        txt(s,'Pulverización y cámara',310,239,20,TEXT,'serif')
        if not edition.scientific(self):row('cinema','Cámara cinematográfica',self.cinema,275,help_key='cinema')
        row('auto_eye','Entrar al ocular al pulverizar',self.auto_eye,320,help_key='auto_eye')
        rule(s,(310,371),(964,371))
        txt(s,'Efectos y animaciones',310,385,20,TEXT,'serif')
        txt(s,'Fuentes: efectos propios. Pulsos: herramientas idealizadas.',310,425,14,MUTED)
        self.button('effects','Efectos visuales',310,471,322,40)
        if not edition.scientific(self):self.button('cinematics_settings','Cinemáticas',642,471,322,40)
    # Help has a dedicated area; it never hides controls or overlaps sliders.
    footer=593 if section=='experiment' else 550
    rule(s,(310,footer),(964,footer))
    key=hovered or self.pinned_info
    message=SETTING_HELP.get(key,{
        'audio':'Ajusta la música, el ambiente y los niveles de sonido.',
        'display':'Configura la portada, el montaje y la resolución de la aplicación.',
        'experiment':'El método se fija al pulverizar o comenzar las mediciones.',
        'effects':'Configura la cámara de pulverización y las animaciones del laboratorio.'}[section])
    words=message.split();lines=[];line=''
    for word in words:
        candidate=(line+' '+word).strip()
        if line and font(14,'sans').size(candidate)[0]>630:
            lines.append(line);line=word
        else:line=candidate
    if line:lines.append(line)
    for i,line in enumerate(lines):txt(s,line,310,footer+15+i*17,14,MUTED)

def draw_tutorial_preview(self,pref):
    from education.action_overlay import draw_preview
    x,y,w,h=310,338,654,128
    target=raw_surface(self.s)
    if isinstance(self.s,NativeSurface):region=self.s.region((x,y,w,h))
    else:region=pg.Rect(x,y,w,h)
    draw_preview(pg,target.subsurface(region),font,pref)

def overlay(self):
    s=self.s;l=self.lab;veil=raster_surface(pg,(W,H),pg.SRCALPHA);veil.fill((4,10,13,205));s.blit(veil,(0,0))
    if self.modal=='session_details':
        self.draw_session_details();return
    if self.modal=='exit_confirm':
        # Diálogo compacto, centrado y sin reutilizar el panel de ajustes.
        dirty=self.exit_has_changes
        x,w=316,648
        h=250 if dirty else 230
        if self.exit_error:h+=106
        y=(H-h)//2
        rect(s,(x,y,w,h),PANEL,12);rect(s,(x,y,w,h),LINE,12,1)
        txt(s,'Salir de MILLIKAN',x+24,y+20,30,TEXT,'serif')
        if self.keyboard_menu():
            txt(s,'Tab / ↑↓←→ · Enter',x+w-24,y+30,11,MUTED,'mono','right')
        rule(s,(x+24,y+66),(x+w-24,y+66))
        if dirty:
            txt(s,'Hay cambios en la sesión sin guardar.',x+24,y+86,19,TEXT)
            txt(s,'Sin guardar, se conserva el último guardado automático o manual.',x+24,y+119,15,MUTED)
        else:
            title='¿Deseas cerrar el simulador?'
            txt(s,title,x+24,y+86,20,TEXT)
            if self.live.active:detail='La demostración temporal no se guardará.'
            else:detail='No hay mediciones pendientes de guardar.'
            txt(s,detail,x+24,y+119,15,MUTED)
        if self.exit_error:
            # Incluye errores de rutas largas sin cortar fuera del cuadro.
            message=' '.join(str(self.exit_error).replace('\x00','').split())
            f=font(14,'sans');lines=[]
            while message and len(lines)<3:
                end=len(message)
                while end>1 and f.size(message[:end]+'…')[0]>w-48:end-=1
                if end<len(message):
                    split=message.rfind(' ',0,end+1)
                    if split>0:end=split
                lines.append(message[:end].strip());message=message[end:].lstrip()
            if message and lines:lines[-1]+='…'
            ey=y+(178 if dirty else 152)
            txt(s,'No se cerró la aplicación. Puedes reintentar o cancelar.',x+24,ey,15,AMBER)
            for j,line in enumerate(lines):txt(s,line,x+24,ey+24+18*j,14,MUTED)
        by=y+h-68
        rule(s,(x+24,by-15),(x+w-24,by-15))
        self.button('exit_cancel','Cancelar',x+24,by,148,44,'primary' if not dirty else 'normal','Esc')
        if dirty:
            self.button('exit_discard','Salir sin guardar',x+184,by,216,44,'normal')
            self.button('exit_save','Guardar y salir',x+412,by,212,44,'primary')
        else:
            self.button('exit_discard','Salir',x+w-24-230,by,230,44,'normal')
        return
    rect(s,(274,74,732,571),PANEL,12);rect(s,(274,74,732,571),LINE,12,1)
    titles={'mount':'Montaje del condensador','tracks':'Rastreo de gotas','help':'Guía del instrumento','sessions':'Sesiones guardadas','settings':'Ajustes del laboratorio','tracker':'Importar seguimiento','pause':'Sesión en pausa','exported':'Exportación terminada','compare':'Comparación de mediciones','completed':'Medición completada','review':'Revisión de captura','sources':'Fuentes ionizantes'}
    titles['factory_confirm']='Restaurar de fábrica'
    titles['figure_export']='Exportar gráfica e informe'
    titles['figure_exported']='Exportación terminada'
    titles['session_details']='Detalles de la sesión'
    titles['session_archive_confirm']='Archivar sesión'
    titles['home_resources']='Recursos'
    titles['effects']='Efectos visuales'
    titles['ocular_profiles']='Ajustes · Perfiles del ocular'
    titles['ocular_advanced']='Ocular · Ajustes ópticos'
    titles['birth_charge_settings']='Distribución inicial de carga'
    titles['reticle_settings']='Ocular · Retícula'
    titles['ion_visual_settings']='Efectos de ionización'
    titles['purge']='Limpiar cámara'
    titles['oblivion_confirm']='Activar Oblivion'
    titles['oblivion_settings']='Ajustes · Oblivion'
    titles['volume_settings']='Ajustes · Volumen'
    titles['oblivion_light_settings']='Oblivion · Iluminación integrada'
    titles['cinematics_settings']='Ajustes · Cinemáticas'
    titles['ultima_confirm']='Activar Ultima'
    titles['magical_confirm']='Activar Magical'
    if edition.scientific(self) and self.modal in ('ultima_confirm','magical_confirm','oblivion_confirm'):
        titles[self.modal]=edition.label(self,self.modal.split('_')[0],titles[self.modal])
    txt(s,titles[self.modal],307,103,31,TEXT,'serif')
    if self.modal!='home_resources':self.button('close','Cerrar',881,105,92,34)
    if self.modal=='settings':self.button('factory_ask','Restaurar todo',690,105,181,34)
    if self.keyboard_menu():
        # Shared header: compact keyboard help above the title/close row.
        txt(s,'Tab / ↑↓: navegar · Enter: seleccionar · ←→: ajustar',973,83,10,MUTED,'mono','right')
    rule(s,(307,161),(973,161))
    if self.modal=='factory_confirm':
        txt(s,'Volver a la configuración oficial de MILLIKAN.',310,205,21,TEXT,'serif')
        txt(s,'Portada 3D animada, audio, óptica y efectos.',310,253,16,MUTED)
        txt(s,'También se restablecen las vistas y opciones de análisis.',310,285,16,MUTED)
        txt(s,'Se conservan las mediciones y las condiciones de sesiones existentes.',310,335,16,SEA)
        txt(s,'Los próximos experimentos parten de los valores de fábrica.',310,368,16,MUTED)
        txt(s,'Tiempo simulado: ×1. Se conservan las sesiones.',310,407,14,MUTED)
        txt(s,'Se respaldan las preferencias anteriores.',310,434,14,MUTED)
        self.button('factory_apply','Restaurar todo',310,490,640,46,'primary')
        self.button('factory_cancel','Cancelar',310,550,640,40)
    elif self.modal=='home_resources':
        self.button('science_guide','Fundamentos del experimento',310,195,640,40,'primary')
        txt(s,'Principios físicos, ecuaciones y procedimiento.',310,242,16,MUTED)
        self.button('technical_open','Documentación técnica',310,278,640,40)
        txt(s,'Fichas originales del modelo, implementación y análisis.',310,325,16,MUTED)
        if not edition.scientific(self):
            self.button('demo','Cuaderno de demostración',310,361,640,40)
            txt(s,'Explora una sesión de ejemplo con mediciones.',310,408,16,MUTED)
        academic_y=361 if edition.scientific(self) else 444
        self.button('reference_open','Información académica',310,academic_y,640,40,'normal','F2')
        txt(s,'Datos del proyecto y referencias.',310,academic_y+47,16,MUTED)
        self.button('close','Volver',310,565,190,40,'plain','Esc')
    elif self.modal=='purge':
        txt(s,f'Retirar {len(l.live)} gotas suspendidas de toda la cámara.',310,207,21,TEXT)
        txt(s,'Las mediciones, el cuaderno y la configuración se conservan.',310,264,17,MUTED)
        txt(s,'Se cierran las lecturas y los rastreos activos.',310,301,17,MUTED)
        txt(s,'No se borran los depósitos de aceite de las placas.',310,338,17,MUTED)
        txt(s,'Purga idealizada, sin radiación ni reinicio de la sesión.',310,390,16,AMBER)
        self.button('purge_confirm','Confirmar limpieza',310,490,640,46,'primary')
        self.button('close','Cancelar',310,550,640,40)
    elif self.modal in ('ultima_confirm','magical_confirm','oblivion_confirm'):
        style=self.modal.split('_')[0];cfg=edition.technique(self,style);role=cfg['role']
        txt(s,ROLE_LABELS[role],310,203,24,TEXT,'serif')
        txt(s,('Sin modificar las gotas ni su carga.' if role=='visual' else
               f'Gotas suspendidas: {len(l.live)} · '+('toda la cámara' if role=='purge' or cfg['scope']=='all' else 'ocular probabilístico')),310,251,17,TEXT)
        txt(s,'Herramienta idealizada de simulación, no una fuente física.',310,297,16,AMBER)
        txt(s,'Aplicación inmediata, sin avanzar el tiempo experimental.' if edition.scientific(self) else 'El reloj experimental se pausa durante la reproducción.',310,335,17,MUTED)
        txt(s,'Las mediciones y la configuración se conservan.',310,370,17,MUTED)
        if not edition.scientific(self):txt(s,'La cinemática contiene efectos luminosos intensos.',310,415,15,MUTED)
        self.button(self.modal,'Confirmar' if edition.scientific(self) else 'Activar '+STYLE_SHORT[style],310,490,640,46,'primary')
        self.button('close','Cancelar',310,550,640,40)
    elif self.modal=='cinematics_settings':
        cfg=self.art.cinematic_preferences;flags=self.art.effects.flags
        txt(s,'Herramientas idealizadas · independientes de las fuentes.',310,174,15,MUTED)
        # Two non-overlapping rows; the shortcut sits below the name.
        for j,style in enumerate(CINE_STYLES):
            y=204+j*112;row=cfg[style]
            txt(s,STYLE_SHORT[style],310,y+6,19,AMBER,'serif')
            self.button(('cine_role',style),ROLE_LABELS[row['role']],446,y,244,34)
            if style=='magical':
                self.button('magical_renderer','Renderizador · '+('Procedural' if self.art.magical_renderer=='procedural' else 'Atlas'),700,y,264,34)
            elif style=='oblivion':
                self.button('oblivion_settings','Ajustes visuales',700,y,264,34)
            self.button(('cine_key',style),'Atajo · '+cine_key_label(row['key']),310,y+43,126,34)
            self.button(('cine_scope',style),'No aplica' if row['role']=='visual' else 'Toda cámara' if row['role']=='purge' or row['scope']=='all' else 'Ocular · prob.',446,y+43,182,34,
                        'plain' if row['role'] in ('purge','visual') else 'normal')
            self.button(('effect',style+'_sound'),'Sonido · '+('Sí' if flags[style+'_sound'] else 'No'),638,y+43,140,34,'on' if flags[style+'_sound'] else 'normal')
            self.button(('effect',style+'_confirm'),'Confirmar · '+('Sí' if flags[style+'_confirm'] else 'No'),788,y+43,176,34,'on' if flags[style+'_confirm'] else 'normal')
            rule(s,(310,y+96),(964,y+96))
        txt(s,'Visual: sin efecto físico. Oblivion: purga total; confirmar incluye la limpieza.',310,548,13,MUTED)
        self.button('settings','Volver a ajustes',310,584,204,36)
        self.button('cine_defaults','Restablecer',794,584,170,36)
    elif self.modal=='oblivion_settings':
        flags=self.art.effects.flags
        txt(s,'Animación de Oblivion',310,190,20,TEXT,'serif')
        self.button('oblivion_renderer','Cine / automático' if self.art.oblivion_renderer=='auto' else 'Original',700,182,264,38,
                    'on' if self.art.oblivion_renderer=='auto' else 'normal')
        status=self.art.oblivion_availability()
        txt(s,status,310,239,15,AMBER if 'no ' in status.lower() else MUTED)
        hint=('Paquete Cine disponible · no requiere Blender.' if 'no instalado' not in status and 'no válido' not in status and self.art.oblivion_renderer=='auto' else 'Original disponible; Cine usa assets/oblivion_cine/oblivion_cine.zip.')
        txt(s,hint,310,266,14,MUTED)
        rule(s,(310,300),(964,300))
        txt(s,'Composición visual',310,320,20,TEXT,'serif')
        txt(s,'Superposición en cine',310,374,16,TEXT)
        self.button(('effect','oblivion_overlay'),'Integrada' if flags['oblivion_overlay'] else 'Cine puro',760,363,204,38,
                    'on' if flags['oblivion_overlay'] else 'normal')
        self.button('oblivion_light_settings','Ajustar iluminación integrada',310,421,654,38)
        txt(s,'Gotas, retícula, fondo y expansión del halo configurables.',310,470,14,MUTED)
        txt(s,'Sonido y confirmación se configuran en Cinemáticas.',310,501,14,MUTED)
        txt(s,'Oblivion contiene un destello intenso. Usa limpieza instantánea para evitarlo.',310,550,13,AMBER)
        self.button('cinematics_settings','Volver a cinemáticas',310,602,245,30)
    elif self.modal=='oblivion_light_settings':
        from oblivion_light import LEVEL_MAX
        levels=self.art.effects.oblivion_light_levels
        txt(s,'Afecta solo a la composición Integrada. 0 % desactiva esa iluminación.',310,182,15,MUTED)
        for j,(key,label) in enumerate((('drops','Gotas'),('reticle','Retícula y graduación'),('background','Fondo del ocular'),('spread','Ensanchamiento del halo'))):
            value=levels[key]
            self.slider('oblivion_light_'+key,label,value/LEVEL_MAX[key],310,221+j*77,654,f'{value} %')
        txt(s,'Halo opcional · 0 % conserva el tamaño óptico de las gotas.',310,547,14,MUTED)
        self.button('oblivion_settings','Volver a Oblivion',310,602,230,30)
        self.button('oblivion_light_reset','Restablecer iluminación',680,602,284,30)
    elif self.modal=='ocular_profiles':
        from ocular_profiles import LABELS, DESCRIPTIONS, OPTIONS as OPTICAL_OPTIONS
        p=self.art.effects.ocular_profiles
        txt(s,'Seis estilos independientes · solo cambia el dibujo del ocular.',310,177,16,MUTED)
        for j,(name,label) in enumerate(LABELS.items()):
            row,col=divmod(j,3)
            self.button(('ocular_profile',name),label,310+219*col,205+44*row,211,36,'on' if name==p.active else 'normal')
        txt(s,DESCRIPTIONS[p.active],310,294,14,TEXT)
        for j,(key,label) in enumerate(OPTICAL_OPTIONS.items()):
            self.button(('ocular_option',key),label,310,321+j*38,654,32,'on' if p.on(key) else 'normal','ON' if p.on(key) else 'OFF')
        self.button('ocular_advanced','Ajustes ópticos avanzados',310,518,322,38)
        self.button('reticle_settings','Retícula',642,518,322,38)
        txt(s,'Los tres últimos son filtros estilizados, no mediciones espectrales o térmicas.',310,564,13,MUTED)
        self.button('effects','Volver a efectos',310,592,204,38)
        self.button('ocular_reset','Restablecer perfil',524,592,210,38)
        self.button('ocular_original','Restaurar original',744,592,220,38)
    elif self.modal=='reticle_settings':self.reticle_panel()
    elif self.modal=='ion_visual_settings':self.ion_visual_panel()
    elif self.modal=='ocular_advanced':
        from ocular_profiles import LABELS, LEVELS
        p=self.art.effects.ocular_profiles
        txt(s,'Perfil: '+LABELS[p.active]+' · los valores se guardan con la sesión.',310,178,16,TEXT)
        for j,(key,(label,maximum)) in enumerate(LEVELS.items()):
            row,col=divmod(j,2);value=p.levels[p.active][key]
            self.slider('ocular_level_'+key,label,value/maximum,310+338*col,221+76*row,300,f'{value} %')
        txt(s,'100 % = intensidad base (reflejos y borde: 0 % = apagado).',310,532,13,MUTED)
        txt(s,'El desenfoque depende también de Bokeh; la escala y las posiciones no cambian.',310,553,13,MUTED)
        self.button('ocular_profiles','Volver a perfiles',310,592,235,38)
        self.button('ocular_levels_reset','Restablecer intensidades',660,592,304,38)
    elif self.modal=='effects':self.effects_panel()
    elif self.modal=='tracks':self.track_panel()
    elif self.modal=='mount':
        txt(s,'Separación de las placas',310,203,24,TEXT,'serif')
        if l.mounting_locked:
            txt(s,f'{l.gap*1000:.2f} mm   ·   Montaje fijado',310,275,20,AMBER)
            txt(s,'Elige otra separación antes del primer pulso en una partida nueva.',310,335,16,MUTED)
        else:
            self.slider('gap','Distancia entre electrodos',(l.gap-GAP_MIN)/(GAP-GAP_MIN),
                        310,270,641,f'{l.gap*1000:.2f} mm')
            txt(s,'4.00 mm',310,320,14,MUTED,'mono')
            txt(s,'8.00 mm',950,320,14,MUTED,'mono','right')
        txt(s,f'Campo con la tensión ajustada: {l.volts/l.gap/1000:.2f} kV/m',310,415,18,TEXT)
        txt(s,'La retícula conserva 0.20 mm por división.',310,466,16,MUTED)
        self.button('settings','Volver a ajustes',310,553,204,40)
    elif self.modal=='birth_charge_settings':self.birth_charge_panel()
    elif self.modal=='sources' and not (self.live.active or self.guided_demo is not None):
        self.corona_panel()
    elif self.modal=='sources':
        def row(y,title,key,label,lines):
            txt(s,title,310,y,17,TEXT)
            self.button(key,label,700,y-7,264,34,'normal')
            for k,line in enumerate(lines):txt(s,line,310,y+27+17*k,13,MUTED)
        row(182,'Pulso clásico · estilo','pulse_style',STYLE_NAMES[l.pulse_style],(STYLE_TEXT[l.pulse_style],))
        rule(s,(307,238),(973,238))
        row(250,'Pulso clásico · efecto','ultima_mode',MODE_LABELS[l.ultima_mode],MODE_TEXT[l.ultima_mode])
        rule(s,(307,320),(973,320))
        row(334,'Pulso clásico · tamaño','ultima_size',SIZE_LABELS[l.ultima_size],
            (f'Con «Superficie», la probabilidad se multiplica por (r / {R_MAX*1e6:.2f} µm)²: las gotas','grandes cambian más que las pequeñas. Con «Ninguna» solo cuenta la distancia.'))
        rule(s,(307,404),(973,404))
        row(418,'Rayos X y UV · frecuencia','ion_scaling',SCALING_LABELS[l.ion_scaling],
            ('Por superficie: el ritmo crece con r². Fija: igual para todas las gotas. Es una','aproximación del simulador, no una tasa calibrada experimentalmente.'))
        rule(s,(307,488),(973,488))
        txt(s,f'Rayos X   {ION_RATE["xray"]:.2f} saltos/s con r = {R_REF*1e6:.2f} µm   ·   signo ± equiprobable',310,498,13,TEXT,'mono')
        txt(s,f'UV        {ION_RATE["uv"]:.2f} saltos/s con r = {R_REF*1e6:.2f} µm   ·   +1 con probabilidad {ION_PLUS["uv"]:.0%}',310,518,13,TEXT,'mono')
        txt(s,f'Pulso     repetible   ·   la onda llega {pulse_ticks(l.pulse_style)[0]/HZ:.1f} s tras el disparo',310,538,13,TEXT,'mono')
        self.button('settings','Volver a ajustes',310,578,204,40)
    elif self.modal=='help':
        items=[('A  •  Bulbo','Mantén A o el bulbo 3D hasta el tope. Suelta para pulverizar.'),
         ('Tab  •  Ocular','Haz clic en una gota visible. T muestra u oculta su rastro.'),
         ('F / P  •  Campo','F enciende, P invierte. Rueda o ↑/↓: 10 V; Mayús: 1 V.'),
         ('M / G  •  Medir','M usa dos posiciones. G ajusta una recta. Pulsa la misma tecla al inicio y al final.'),
         ('C  •  Captura','Inicia o detén REC en el ocular. Los controles siguen disponibles.'),
         ('N  •  Cuaderno','Revisa cada tramo, revela la referencia o exporta los datos.'),
         ('S / Espacio','Guarda la sesión o pausa/reanuda el reloj.'),
         ('R / 1 2 3  •  Fuentes','1 Rayos X, 2 UV, 3 Corona. R activa o prepara la fuente seleccionada.'),
         ('Cinemáticas · '+ ' / '.join(cine_key_label(self.art.cinematic_preferences[v]['key']) for v in CINE_STYLES),'Ultima, Magical y Oblivion: funciones y teclas en Ajustes → Cinemáticas.')]
        if edition.scientific(self):items[-1]=('Técnicas · '+ ' / '.join(cine_key_label(self.art.cinematic_preferences[v]['key']) for v in CINE_STYLES),'Neutralizar, restaurar o purgar: operaciones idealizadas sin cinemáticas.')
        for j,(a,b) in enumerate(items):
            yy=174+50*j;txt(s,a,310,yy,15,AMBER,'bold');txt(s,b,310,yy+23,15,TEXT)
    elif self.modal=='volume_settings':
        txt(s,'100 % conserva el nivel original de cada sonido.',310,182,15,MUTED)
        controls=tuple((key,label) for key,label in VOLUME_CONTROLS if not edition.scientific(self) or key in ('master','apparatus','feedback'))
        for j,(key,label) in enumerate(controls):
            value=self.audio.volumes[key]
            self.slider('volume_'+key,label,value/100,310+340*(j%2),216+68*(j//2),302,f'{value} %')
        if not edition.scientific(self):txt(s,'Las cinemáticas combinan su volumen individual con el general de cinemáticas.',310,563,13,MUTED)
        if self.audio.volume_error:txt(s,'No se pudo guardar la preferencia en disco.',310,580,13,AMBER)
        elif not self.audio.sounds:txt(s,'Audio sin dispositivo disponible; puedes guardar los niveles.',310,580,13,AMBER)
        self.button('settings','Volver a ajustes',310,602,204,30)
        self.button('volume_reset','Restablecer volúmenes',690,602,274,30)
    elif self.modal=='settings':
        self.draw_settings()
    elif self.modal=='sessions':
        rows=filtered(self.library_rows,self.library_filter)
        modes=(('data','Con datos',155),('all','Todas',110),('empty','Sin mediciones',181),('demo','Guiadas / demo',174))
        x=310
        for mode,label,w in modes:
            self.button(('library_filter',mode),label,x,158,w,34,'on' if self.library_filter==mode else 'normal');x+=w+6
        self.library_page=min(self.library_page,max(0,(len(rows)-1)//5))
        txt(s,f'{len(rows)} de {len(self.library_rows)} sesiones · selecciona una para consultar',310,201,14,MUTED)
        for j,info in enumerate(rows[self.library_page*5:self.library_page*5+5]):
            y=227+56*j
            self.button(('library_select',info.path),info.path.stem,310,y,655,49,'normal','›',info.summary)
        if not rows:txt(s,'No hay sesiones en este filtro. Prueba «Todas».',310,255,16,MUTED)
        self.button('fileprev','Anterior',310,518,120,35);self.button('filenext','Siguiente',440,518,120,35)
        txt(s,f'{self.library_page+1} / {max(1,(len(rows)+4)//5)}',572,528,13,MUTED,'mono')
        self.button('library_refresh','Actualizar',805,518,160,35)
        txt(s,'También puedes arrastrar un archivo .millikan a la ventana.',310,580,15,MUTED)
    elif self.modal=='session_archive_confirm':
        info=self.library_selected
        if info is None:
            self.button('library_back','Volver',310,565,160,42)
        else:
            self.button('library_back','Volver a sesiones',310,160,210,36)
            self.button(('load',info.path),'Abrir sesión',735,160,230,36,'primary')
            label,sz,_,_=control_fit(info.path.stem,650,35,20,'sans',lambda t,z,f:font(z,f).size(t))
            txt(s,label,310,220,sz,TEXT)
            if info.error:txt(s,info.summary,310,265,15,AMBER)
            else:
                txt(s,f'Lecturas: {info.readings}   ·   Rastreo: {info.tracking} muestras',310,265,17,TEXT)
                txt(s,f'Cuadros REC: {info.frames}   ·   Observaciones pasivas: {info.samples}',310,301,16,MUTED)
                txt(s,f'Tiempo experimental: {info.tick/HZ:.2f} s   ·   '+('Lectura en curso' if info.pending else 'Sin lectura en curso'),310,337,16,MUTED)
            txt(s,'Se moverá a Sesiones_archivadas; no se borrará.',310,405,18,AMBER)
            self.button('library_archive_do','Confirmar archivo',310,490,315,46,'primary')
            self.button('library_cancel_archive','Cancelar',650,490,315,46)
    elif self.modal=='tracker':
        txt(s,'Vincular al tramo seleccionado del cuaderno.',310,183,17,TEXT)
        txt(s,'Elige unidades y orientación del eje vertical en tu archivo.',310,213,15,MUTED)
        self.button('unit','Unidad vertical   '+self.unit,310,267,311,41)
        self.button('axis','Eje positivo   '+('arriba' if self.axis==1 else 'abajo'),646,267,317,41)
        self.button('relative','Tiempo   '+('relativo al tramo' if self.relative else 'del simulador'),310,330,653,41)
        txt(s,'Arrastra aquí el CSV o TXT de Tracker, con columnas t, y.',310,407,16,TEXT)
        txt(s,'Una sola gota. Tiempo relativo: el primer dato marca el inicio del tramo.',310,440,15,MUTED)
        txt(s,'Solo se usan muestras dentro del tramo. Exporta con precisión completa.',310,464,14,MUTED)
        self.button('choose','Seleccionar archivo…',310,510,286,44,'primary')
        if time.monotonic()<self.msg_end:txt(s,self.msg[:80],310,580,14,AMBER)
    elif self.modal=='review' and self.review_open():
        take=self.valid_take(False);frames=take['frames'];fr=frames[self.frame]
        self.art.sync_reticle()
        side=302;thumb=raster_resize(pg,self.art.scope,(side,side));s.blit(thumb,(307,184))
        for i,dx,dy,epoch,n in fr[2]:
            u,v=round(458+dx*side/502),round(335+dy*side/502)
            draw.circle(s,TEXT,(u,v),2)
            if i==self.review_id:draw.circle(s,SEA,(u,v),8,1)
        self.zone('review_pick',(307,184,side,side))
        txt(s,f'Toma {self.take+1} de {len(l.captures)}',631,190,18,TEXT,'bold')
        self.button('takeprev','‹ Toma',631,230,135,33)
        self.button('takenext','Toma ›',779,230,136,33)
        txt(s,f't = {fr[0]/HZ:.3f} s    {fr[1]:+d} V',631,284,15,AMBER,'mono')
        txt(s,'Gota   '+(str(self.review_id) if self.review_id else 'selecciona en la imagen'),631,319,14,TEXT)
        self.button('mark0','Marcar inicio',631,366,145,35)
        self.button('mark1','Marcar final',792,366,145,35)
        txt(s,f'{frames[self.mark0][0]/HZ:.2f} → {frames[self.mark1][0]/HZ:.2f} s',631,416,15,MUTED,'mono')
        self.slider('frame','Cuadro de la toma',self.frame/max(1,len(frames)-1),311,499,645,f'{self.frame+1} / {len(frames)}')
        self.button('read_take','Medir tramo seleccionado',311,559,311,40,'primary')
        if time.monotonic()<self.msg_end:txt(s,self.msg[:75],313,612,12,AMBER)
    elif self.modal=='compare':
        from statistics import stdev
        row=l.readings[self.index];i=row['id']
        included=set(self.reading_selection.ids(l))
        analysis_rows=[r for r in l.readings if r['rid'] in included]
        txt(s,f"Gota {i:02}    ·    tramo {row['rid']:02}    ·    campo {row['V']:+d} V",309,184,17,AMBER,'mono')
        for col,xx in [('Método',310),('v (µm/s)',485),('r (µm)',657),('q (10⁻¹⁹ C)',793)]:
            txt(s,col,xx,237,14,MUTED,'mono')
        for j,method in enumerate(['Manual','Asistido','Tracker','Referencia']):
            yy=278+49*j;txt(s,method,310,yy,16,TEXT);vals=['—']*3
            if method=='Referencia' and self.ref:
                d=l.drops[i];vals=[f"{velocity(d.r,d.oil,row['n_ref'],row['V'],recorded_air(row),l.gap)*1e6:+.2f}",f"{d.r*1e6:.3f}",f"{row['n_ref']*E*1e19:+.3f}"]
            elif method!='Referencia':
                # Compare slopes for the same interval; use the closest endpoints if clipped by one sample.
                matches=[v for v in analysis_rows if v['id']==i and recorded_air(v)==recorded_air(row) and v['epoch']==row['epoch'] and v['method']==method and v['V']==row['V'] and abs(v['t0_s']-row['t0_s'])<.05 and abs(v['t1_s']-row['t1_s'])<.05]
                if matches:vals[0]=f"{matches[-1]['v_m_s']*1e6:+.2f}"
                fit=next((r for r in self.reading_selection.results(l) if (r['id'],r['epoch'],r['method'])==(i,row['epoch'],method)),None)
                if fit:
                    if fit['r_m'] is not None:vals[1]=f"{fit['r_m']*1e6:.3f}"
                    if fit['q_C'] is not None:vals[2]=f"{fit['q_C']*1e19:+.3f}"
            for val,xx in zip(vals,[485,657,793]):txt(s,val,xx,yy,16,SEA if method!='Referencia' else AMBER,'mono')
        txt(s,'v: mismo intervalo. r y q: solo tramos incluidos.',310,494,15,MUTED)
        repeats=[r['v_m_s']*1e6 for r in analysis_rows if recorded_air(r)==recorded_air(row) and (r['id'],r['V'],r['epoch'],r['method'])==(i,row['V'],row['epoch'],row['method'])]
        if len(repeats)>1:txt(s,f'Dispersión de velocidades repetidas: {stdev(repeats):.2f} µm/s (s muestral).',310,536,15,TEXT)
        self.button('reference','Revelar / ocultar referencia',310,578,265,36)
    elif self.modal=='completed':
        txt(s,'Escala compatible con tus mediciones.',310,204,28,TEXT,'serif')
        txt(s,f'Tu propuesta: {l.candidate/1e-19:.3f} × 10⁻¹⁹ C',310,287,22,AMBER,'mono')
        txt(s,f'Referencia: 1.602176634 × 10⁻¹⁹ C',310,338,17,MUTED,'mono')
        txt(s,f'Diferencia relativa: {abs(l.candidate/E-1)*100:.2f} %',310,383,17,TEXT)
        self.button('close','Volver a las lecturas',310,506,300,45,'primary')
    elif self.modal=='figure_export':
        self.draw_export_options()
    elif self.modal=='figure_exported':
        txt(s,'Figuras y datos exportados a una carpeta nueva.',309,210,17,TEXT)
        txt(s,str(self.last_export.parent)[-65:],309,278,15,MUTED,'mono')
        txt(s,self.last_export.name,309,307,17,SEA,'mono')
        self.button('folder','Abrir carpeta',309,398,220,42,'primary')
    elif self.modal=='exported':
        txt(s,'CSV: datos completos y resultados de los tramos incluidos.',309,210,17,TEXT)
        txt(s,str(self.last_export.parent)[-65:],309,278,15,MUTED,'mono')
        txt(s,self.last_export.name,309,307,17,SEA,'mono')
        self.button('folder','Abrir carpeta',309,398,220,42,'primary')
    elif self.modal=='pause':
        self.button('close','Continuar',312,210,650,52,'primary')
        if self.live.active:
            self.button('live_reset','Reiniciar demostración',312,288,650,47)
            self.button('menu','Volver al inicio',312,356,650,47)
