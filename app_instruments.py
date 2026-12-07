"""62C5: instrument and acquisition panels. App retains instance state.
App binds its existing voltage_position helper after importing this module.
No App import, GPU initialization, or module-owned mutable state.
"""
import time
import pygame as pg
from visual import font, glyph, txt, rect, rule, draw, AMBER, BG, DIM, LINE, MUTED, PANEL, RED, SEA, SKY, TEXT
from native_render import surface as raster_surface, smoothscale as raster_resize, raw as raw_surface
from physics import HZ, VMAX, optical_bounds, SOURCE_KINDS, BIRTH_CHARGE_MODELS, BIRTH_CHARGE_RANGES, CORONA_RANGES, R_REF
from app_constants import KIND_LABELS, STYLE_SHORT, STYLE_LAUNCH, SCALING_LABELS
from simulation_clock import MAX_CLOCK_LEVEL, MIN_CLOCK_LEVEL, clock_factor
from cinematics import LENGTH
from bench3d.controller import AREA as BENCH3D_AREA
from education.actions import reticle_visible
from tracking import segment_slopes
import edition_runtime as edition


def guide(self):
    l=self.lab
    if not l.shots:return 'Mantén A para preparar el pulso. Suelta para pulverizar.'
    if l.tracks.enabled:
        return 'Rastrea las mismas gotas a 0 V y con campo. Consulta Cuaderno → Resultados → Cargas de rastreo.'
    if not l.selected:return 'Entra al ocular y selecciona una gota luminosa.'
    if l.record:
        key = 'M' if l.record['method']=='Manual' else 'G'
        return f'Midiendo la gota {l.selected}. Pulsa {key} de nuevo para cerrar el tramo.'
    if not any(r['V']==0 for r in l.readings):
        return 'Apaga el campo con F para medir la caída.' if l.voltage else 'Pulsa G, observa la caída durante 2–4 s y vuelve a pulsar G.'
    if not any(r['V']>0 for r in l.readings):return 'Aplica campo positivo y mide la misma gota.'
    if not any(r['V']<0 for r in l.readings):return 'Invierte el campo y registra el tercer tramo.'
    if not any(e['event']=='ionizacion' for e in l.events):return 'Abre la fuente y observa si cambia la velocidad.'
    if len({r['id'] for r in l.results() if r['q_C'] is not None})<8:return 'Repite con otras gotas hasta reunir ocho cargas.'
    return 'Abre el cuaderno y ajusta la separación elemental.'

def instrument(self):
    l=self.lab;s=self.s;lab=self.page=='lab'
    self.head('Banco de óptica' if lab else 'Microscopio')
    txt(s,'Banco experimental' if lab else 'Ocular de medición',31,79,30,TEXT,'serif')
    tip=self.guide() if l.guided else ('Mantén A para llenar el bulbo. Suelta para pulverizar.' if lab else 'Selecciona una gota para seguir su movimiento.')
    if not lab and l.tracks.enabled and l.tracks.chosen_only:
        tip = 'Haz clic en las gotas que quieras seguir. Otro clic retira la gota del rastreo.'
    if self.guided_demo is not None:tip=self.guided_demo.stage.cue
    coaching=self.live_coach is not None and self.live_coach.visible
    if coaching:tip=self.live_coach.cue(l,self.page,self.director.start is not None).text
    runner=getattr(self,'action_runner',None)
    if runner is not None:
        tip=('Exploración libre · Clock Up / Down · Rayos X / UV / Corona · Abre el cuaderno para continuar'
             if getattr(self,'live_exploration_free',False) else '')
    txt(s,tip,33,124,15,AMBER if runner is not None or l.guided or self.guided_demo or coaching else MUTED)
    if lab:
        r=pg.Rect(26,166,824,463)
        is_3d=False;film_3d=None
        if self.director.start is not None:
            film_3d=self.bench3d.draw_film(self,pg,raw_surface(s.subsurface(r)),LENGTH,HZ)
            if film_3d is None:self.director.view(raw_surface(s.subsurface(r)),self.art,l,self.auto_eye)
            else:is_3d=True
        elif self.bench3d.active(self):
            stage=pg.Rect(BENCH3D_AREA)
            is_3d=self.bench3d.draw(self,pg,raw_surface(s.subsurface(stage)),HZ)
            if is_3d:self.draw_bench3d_controls(stage)
            else:s.blit(raster_resize(pg,self.art.apparatus(l),r.size),r)
        else:
            s.blit(raster_resize(pg,self.art.apparatus(l),r.size),r)
        rect(s,r,LINE,6,1)
        if self.director.start is None and not is_3d:
            for name,key in [('bulb','press'),('eye','eye'),('source','source'),('oil','oil')]:
                u,v=self.art.g[name];self.zone(key,(r.x+u*r.w/1200-34,r.y+v*r.h/675-30,68,60))
        if film_3d is not None:
            txt(s,film_3d.title,33,637,14,SEA,'mono')
            rect(s,(33,656,530,3),LINE,1)
            if film_3d.progress>0:rect(s,(33,656,max(1,round(530*film_3d.progress)),3),SEA,1)
            self.button('bench3d_skip_film','Saltar plano',690,632,154,26,'normal','Esc')
        elif not is_3d:
            txt(s,'ATOMIZADOR',47,640,12,DIM,'mono')
            txt(s,f'PLACAS   {l.gap*1000:.2f} mm',420,640,12,MUTED,'mono','center')
            txt(s,'MICROSCOPIO',835,640,12,DIM,'mono','right')
        else:
            txt(s,'Aerosol y campo esquemáticos',33,642,12,MUTED)
            txt(s,'Clic: usar · arrastre: orbitar · doble clic: mover · clic: fijar',844,642,11,MUTED,'mono','right')
    else:
        if self.recording:self.capture()
        effect,age = self.fx_state()
        ocular_start=time.perf_counter()
        self.art.ocular(s,l,418,408,self.trace,source_age=age,effect=effect,
                        after_drops=self.flash_overlay)
        self.ocular_ms=(time.perf_counter()-ocular_start)*1000
        if self.eye_fade is not None and self.art.effects.flags['master']:
            age=l.tick-self.eye_fade
            if age<8:                                   # la película ya cerró el iris sobre el vidrio: solo se suaviza el corte
                veil=raster_surface(pg,(502,502));veil.fill(BG);veil.set_alpha(round(110*(1-age/8)))
                s.blit(veil,(167,157))
            else:self.eye_fade=None
        self.zone('pick',(169,159,498,498))
        txt(s,'RETÍCULA',35,174,12,DIM,'mono');txt(s,'0.20 mm / div',35,193,14,MUTED,'mono')
        if getattr(self,'action_clock',None) is not None:
            shown=reticle_visible(self.art)
            self.button('tutorial_reticle','Retícula '+('ON' if shown else 'OFF'),31,212,124,25,'on' if shown else 'normal')
        if self.art.effects.on('field'):
            txt(s,'CAMPO',35,245,12,DIM,'mono')
            field_value=l.voltage/l.gap/1000
            arrow='↑' if field_value>0 else '↓' if field_value<0 else '·'
            txt(s,f'{arrow} {abs(field_value):.1f} kV/m',35,265,14,SEA if field_value else MUTED,'mono')
        self.draw_ion_indicator(s)
        # El tutorial usa la misma interfaz: solo cambia la disponibilidad.
        self.draw_clock_controls(s)
        label=l.tracks.labels.get(l.selected) if l.tracks.by_observation else l.selected
        txt(s,'ID OBS.' if l.tracks.by_observation else 'GOTA',705,174,12,DIM,'mono')
        txt(s,'—' if label is None else f'{label:02}',705,191,24,SEA,'mono')
        if self.recording:
            txt(s,'● REC',36,548,17,RED,'bold')
            txt(s,f'{l.time:08.3f} s',34,574,14,TEXT,'mono')
            txt(s,f"#{len(l.captures[-1]['frames']):08d}",34,597,13,MUTED,'mono')
            txt(s,f'{l.voltage:+} V',34,619,13,AMBER,'mono')
            rule(s,(298,648),(528,648),TEXT)
            rule(s,(298,644),(298,652),TEXT);rule(s,(528,644),(528,652),TEXT)
            txt(s,'1.000 mm',412,651,12,TEXT,'mono','center')
        self.slider('light','Lámpara',l.light,699,294,143,f'{l.light:.0%}')
        self.slider('focus','Enfoque',l.focus,699,359,143,f'{l.focus:.0%}')
        txt(s,'Profundidad óptica',699,400,12,DIM)
        runner=getattr(self,'action_runner',None)
        if runner is not None and runner.current is not None and runner.current.spec.id=='A18':
            self.button('tutorial_register','Registrar tramo',30,487,128,33,'primary',disabled=runner.phase!='waiting')
        self.button('centerup','Subir',693,548,75,32)
        self.button('centerdown','Bajar',775,548,75,32)
        lo,hi=optical_bounds(l.gap)
        limit=' · máx.' if abs(l.center-hi)<1e-9 else ' · mín.' if abs(l.center-lo)<1e-9 else ''
        txt(s,'Altura del campo',693,592,12,DIM);txt(s,f'{l.center*1000:.2f} mm'+limit,693,612,13,TEXT,'mono')
    rect(s,(870,83,383,587),PANEL,10);x=890;w=343
    txt(s,'Fuente de voltaje',x,99,23 if lab else 21,TEXT,'serif')
    txt(s,f"{l.volts:03d} V",x,136 if lab else 128,37 if lab else 34,AMBER,'mono')
    txt(s,f'Aplicado {l.voltage:+} V',x+w,148 if lab else 140,13,SEA if l.voltage else MUTED,'mono','right')
    self.slider('volt','Tensión ajustada',voltage_position(l.volts),x,190 if lab else 168,w,f'0 – {VMAX} V')
    self.button('field','Campo '+('ON' if l.field else 'OFF'),x,235 if lab else 211,166,35 if lab else 34,'on' if l.field else 'normal','F')
    self.button('sign','Polaridad '+('+' if l.sign>0 else '−'),x+177,235 if lab else 211,166,35 if lab else 34,'normal','P')
    rule_y=284 if lab else 254
    rule(s,(x,rule_y),(x+w,rule_y))
    if lab:
        txt(s,'Atomizador',x,295,22,TEXT,'serif')
        if l.held:txt(s,f'{l.compression:.0%}',x+w,300,15,AMBER,'mono','right')
        self.button('press','Preparar pulso' if not l.held else ('Cebando…' if l.prime_left else 'Al tope · suelta' if l.compression>=1 else 'Expandiendo…'),x,330,w,40,'primary','A')
        rect(s,(x,375,w,4),LINE);rect(s,(x,375,max(1,w*l.compression),4),AMBER)
        self.button('oil','Aceite · '+l.oil,x,391,w,32,'normal','›')
        self.slider('light','Lámpara',l.light,x,435,160,f'{l.light:.0%}')
        self.slider('focus','Enfoque',l.focus,x+184,435,159,f'{l.focus:.0%}')
        self.kind_selector(x,478,w,26)
        self.source_action(x,510,w,32,'Fuente ionizante · ')
        rule(s,(x,550),(x+w,550))
        txt(s,'Acciones especiales',x,556,20,TEXT,'serif')
        b=self.bench3d
        if b.active(self) and b.focus_target and time.monotonic()<b.focus_until:
            box={'voltage':(x-5,183,w+10,92),'ionizer':(x-5,473,w+10,74),'sprayer':(x-5,325,w+10,59)}.get(b.focus_target)
            if box:draw.rect(s,SEA,pg.Rect(*box),2,border_radius=7)
    else:
        self.draw_ocular_instruments(x,w)
    self.draw_cinematic_controls(x)
    self.footer()

def draw_ocular_instruments(self,x,w):
    """56V: same geometry with a lighter, more compact typographic hierarchy."""
    s=self.s;l=self.lab
    txt(s,'Ionización',x,262,20,TEXT,'serif')
    self.kind_selector(x,291,w,30)
    self.source_action(x,326,w,30,'Fuente ionizante · ')
    rule(s,(x,363),(x+w,363))
    txt(s,'Medición individual',x,371,20,TEXT,'serif')
    active=l.record['method'] if l.record else None
    if active:
        dt=l.time-l.record['points'][0][0]
        txt(s,f'{dt:06.2f} s',x+w,377,13,SEA,'mono','right')
    half=(w-11)//2
    for i,(key,method,label,stop,shortcut) in enumerate((
            ('manual','Manual','Por extremos','Cerrar extremos','M'),
            ('auto','Asistido','Por ajuste','Cerrar ajuste','G'))):
        self.button(key,stop if active==method else label,x+i*(half+11),400,half,30,
                    'on' if active==method else 'normal',shortcut,
                    disabled=active is not None and active!=method)
    self.button('trace','Ocultar rastro' if self.trace else 'Mostrar rastro',x,435,w,30,
                'on' if self.trace else 'normal','T')
    rule(s,(x,472),(x+w,472))
    txt(s,'Adquisición de datos',x,480,20,TEXT,'serif')
    if l.tracks.enabled:
        status=f'Elegidas: {len(l.tracks.chosen)}' if l.tracks.chosen_only else '10 Hz · activo'
        txt(s,status,x+w,486,11,SEA,'mono','right')
    opt_w=96;track_w=w-opt_w-6
    self.button('track_enable','Rastreo múltiple · '+('ON' if l.tracks.enabled else 'OFF'),
                x,509,track_w,30,'on' if l.tracks.enabled else 'normal')
    self.button('tracks','Opciones',x+track_w+6,509,opt_w,30,'normal')
    rec_w=w-115
    self.button('capture','■  Detener REC' if self.recording else '●  Iniciar REC',
                x,544,rec_w,30,'on' if self.recording else 'primary','C')
    takes=sum(bool(take['frames']) for take in l.captures)
    txt(s,f'Tramos {len(l.readings):02}',x+w,543,12,MUTED,'mono','right')
    txt(s,f'Tomas REC {takes:02}',x+w,559,12,MUTED,'mono','right')
    rule(s,(x,579),(x+w,579))

def draw_clock_controls(self,s):
    restricted=((self.live.active and not getattr(self,'live_exploration_free',False)) or self.guided_demo is not None
                or (getattr(self,'action_clock',None) is not None and not getattr(self,'live_exploration_free',False)))
    level=0 if restricted else getattr(self,'clock_level',0)
    pending=getattr(self,'clock_pending',None) is not None
    locked=restricted or self.lab.pulse is not None
    visual_off=not edition.scientific(self) and not self.art.effects.on('pulse')
    # 58Q: tono de claro a oscuro y factor neto dentro del botón activo.
    # El HUD no invade la circunferencia ni la lectura de GOTA.
    for i,(key,label,limit,active) in enumerate((
            ('clock_up','Clock Up',MAX_CLOCK_LEVEL,max(0,level)),
            ('clock_down','Clock Down',MIN_CLOCK_LEVEL,max(0,-level)))):
        style=f'{key}_{active}' if active else 'normal'
        self.button(key,edition.label(self,key,label),31,357+i*39,124,32,style,
                    disabled=locked or pending or visual_off or level==limit,
                    trailing=f'×{clock_factor(level):g}' if active else None)
    tone=(117,208,190) if level>0 else (211,162,239) if level<0 else MUTED
    txt(s,f'×{clock_factor(level):g}',842,112,24,tone,'mono','right')
    self.button('clock_reset',edition.label(self,'clock_reset','Clock Reset'),31,440,124,27,'normal',
                disabled=locked or (level==0 and not pending),center_label=True)

def draw_ion_indicator(self,s):
    # Physical source status is independent of cosmetic effects switches.
    l=self.lab;effects=self.art.effects
    kind=l.source_kind
    if kind=='xray' and l.source:
        label,color,dot='RAYOS X',SKY,effects.indicator_color(l.tick)
    elif kind=='uv' and l.source:
        label,color,dot='UV',(194,159,242),(194,159,242)
    elif kind=='corona':
        from optical_details import corona_visual_ticks, ion_visual_preferences
        last=getattr(l,'corona_last_tick',None)
        replay=getattr(self,'corona_visual',None)
        if last is not None and replay and replay[0] is l and replay[1]==last:last=replay[2]
        duration=corona_visual_ticks(getattr(effects,'ion_visual_options',ion_visual_preferences()),HZ)
        if last is not None and 0<=l.tick-last<duration:
            label,color,dot='CORONA PULSO',AMBER,(255,223,166)
        elif l.corona_armed:
            label,color,dot='CORONA LISTA',AMBER,AMBER
        else:return
    else:return
    draw.circle(s,dot,(40,323),4)
    txt(s,label,52,315,13,color,'mono')

def draw_bench3d_controls(self,stage):
    from bench3d.interaction import LABELS, MODULE
    b=self.bench3d;s=self.s
    moving=b.drag and b.drag['mode']=='move'
    target=b.drag['target'] if moving else b.hover
    if target in LABELS:
        name=LABELS[target]
        if target in MODULE:name+=f' · {(b.a+b.aux)[MODULE[target]]:.0f}°'
        if moving and b.drag.get('sticky'):name+=' · Clic: fijar / Esc: cancelar'
        txt(s,name,38,177,14,AMBER if moving else SEA,'mono')
    elif b.warnings:txt(s,'Aviso: módulos próximos',38,177,13,AMBER)
    state=b.instruments
    txt(s,f'Aplicado {state.voltage:+.0f} V · Campo {"ON" if state.field else "OFF"} · d = {self.lab.gap*1000:.2f} mm',38,197,12,MUTED,'mono')
    if moving:
        # Angle is shown on the actual circular locus, not in permanent chiplets.
        import math
        rad=(103,79,84,157,151)[b.selected];z=(22,24,22,16,-18)[b.selected]
        points=[b.project((rad*math.cos(math.radians(a)),rad*math.sin(math.radians(a)),z)) for a in range(0,360,6)]
        for i in range(0,len(points),2):
            p,q=points[i],points[(i+1)%len(points)]
            if stage.collidepoint(*p) and stage.collidepoint(*q):draw.line(s,AMBER,p,q,1)
    x=30
    for name,w in [('Principal',112),('Superior',112),('Frontal',103),('Lateral',101),('Cámara',99)]:
        self.button(('bench3d_view',name),name,x,601,w,24);x+=w+5
    self.button('bench3d_reset','120° · Restab.',x,601,130,24);x+=135
    self.button('bench3d_cut','Cerrar corte' if b.cut else 'Corte',x,601,125,24,'on' if b.cut else 'normal')

def kind_selector(self,x,y,w,h=28):
    """Selector de fuente: Rayos X, UV (continuas) o Ultima (pulso). Teclas 1, 2 y 3."""
    gap=5;seg=(w-2*gap)//3
    for j,kind in enumerate(self.source_choices()):
        self.button(('srckind',kind),self.kind_label(kind),x+j*(seg+gap),y,seg,h,'on' if self.lab.source_kind==kind else 'normal',str(j+1))

def source_choices(self):
    # Preserve the scripted legacy teaching demonstrations.
    if getattr(self,'live_guided',False):return SOURCE_KINDS
    return ('xray','uv','ultima') if self.live.active or self.guided_demo is not None else SOURCE_KINDS

def kind_label(self,kind):
    return (STYLE_SHORT[self.lab.pulse_style] if self.live.active and self.live_coach is None else 'Pulso') if kind=='ultima' else KIND_LABELS[kind]

def source_action(self,x,y,w,h,prefix='Fuente · '):
    """Un solo botón (tecla R): enciende o apaga la fuente continua, o lanza el pulso Ultima."""
    l=self.lab
    if l.source_kind=='corona':
        if getattr(self,'live_guided',False) and getattr(self,'page',None)=='eye' and (getattr(self,'live_exploration_free',False) or (getattr(self,'action_runner',None) is not None and self.action_runner.current is not None and self.action_runner.current.spec.id=='A37' and self.action_runner.phase in ('waiting','observing'))):
            self.button('source','Aplicar Corona',x,y,w,h,'primary','R');return
        self.button('source','Corona · preparada' if l.corona_armed else 'Preparar corona',x,y,w,h,'on' if l.corona_armed else 'primary','R')
        return
    if l.source_kind!='ultima':
        self.button('source',prefix+('ON' if l.source else 'OFF'),x,y,w,h,'on' if l.source else 'normal','R')
        return
    state=l.ultima_state()
    label,style={'listo':(STYLE_LAUNCH[l.pulse_style],'primary'),'cargando':(f'Cargando… {l.ultima_eta():.1f} s','on'),
                 'onda':('Pulso en curso','on'),
                 'sin_spray':('Pulveriza primero','normal'),'sin_gotas':('Sin gotas','normal')}[state]
    self.button('source',label,x,y,w,h,style,'R')

def birth_charge_panel(self):
    s=self.s;l=self.lab
    txt(s,'Carga de nacimiento · antes de la descarga Corona',310,178,16,MUTED)
    for j,(mode,label) in enumerate(zip(BIRTH_CHARGE_MODELS,('Uniforme simétrica','Gaussiana discreta','Clásica (histórica)'))):
        self.button(('birth_charge_model',mode),label,310+j*220,214,214,40,'on' if l.birth_charge_model==mode else 'normal')
    if l.birth_charge_model!='legacy':
        lo,hi=BIRTH_CHARGE_RANGES['birth_charge_limit']
        self.slider('birth_charge_limit','Carga máxima absoluta',(l.birth_charge_limit-lo)/(hi-lo),310,288,654,f'±{l.birth_charge_limit} e')
        if l.birth_charge_model=='gaussian':
            lo,hi=BIRTH_CHARGE_RANGES['birth_charge_sigma']
            self.slider('birth_charge_sigma','Parámetro de dispersión s',(l.birth_charge_sigma-lo)/(hi-lo),310,365,654,f'{l.birth_charge_sigma:.1f} e')
        txt(s,'Ambos signos y gotas neutras; el modelo es simétrico.',310,449,15,MUTED)
    else:
        txt(s,'Estados históricos: −3, −2, +1, +2, +3, +4, +5, +6.',310,300,16,MUTED)
        txt(s,'Solo para reproducir sesiones y demostraciones anteriores.',310,338,15,MUTED)
    txt(s,'Solo afecta a las gotas nuevas; no limita la carga por ionización.',310,487,15,MUTED)
    txt(s,'Distribuciones fenomenológicas, sin calibración del atomizador.',310,513,14,MUTED)
    self.button('settings','Volver a ajustes',310,578,204,40)
    self.button('birth_charge_reset','Restablecer',794,578,170,40)

def corona_panel(self):
    s=self.s;l=self.lab
    kind=getattr(self,'source_settings_kind',l.source_kind)
    if kind not in SOURCE_KINDS:kind='xray'
    for j,k in enumerate(SOURCE_KINDS):
        self.button(('source_settings_tab',k),KIND_LABELS[k],310+j*220,176,214,36,'on' if k==kind else 'normal')
    rule(s,(310,224),(964,224))
    if kind=='corona':
        txt(s,'Una descarga por pulverización · parámetros antes del recorte',310,236,15,MUTED)
        for key,label,y in [('corona_mean','Magnitud nominal',267),('corona_spread','Dispersión nominal',325),('corona_probability','Probabilidad por gota',383)]:
            lo,hi=CORONA_RANGES[key];v=getattr(l,key)
            self.slider(key,label,(v-lo)/(hi-lo),310,y,654,f'{v} '+('%' if key=='corona_probability' else 'e'))
        self.button('corona_sign','Signo · '+{'positive':'Positivo','negative':'Negativo','mixed':'Mixto'}[l.corona_sign],310,443,322,36)
        self.button('corona_size','Tamaño · '+{'none':'Sin escala','area':'Por superficie'}[l.corona_size],642,443,322,36)
        txt(s,'Modelo fenomenológico; R prepara/cancela la siguiente descarga.',310,505,14,MUTED)
        txt(s,'Se consume una vez al pulverizar; no actúa sobre gotas anteriores.',310,526,14,MUTED)
    else:
        p=l.ion_parameters(kind)
        txt(s,'Ionización continua · saltos discretos de carga ±e',310,238,16,MUTED)
        self.slider(kind+'_rate','Frecuencia de referencia',p['rate']/2,310,281,654,f'{p["rate"]:.2f} Hz')
        self.slider(kind+'_plus','Probabilidad de salto positivo',p['plus'],310,358,654,f'{100*p["plus"]:.0f} %')
        self.button('ion_source_scaling','Frecuencia · '+SCALING_LABELS[p['scaling']],310,433,654,36)
        txt(s,f'Radio de referencia: {R_REF*1e6:.2f} µm. Por superficie: frecuencia proporcional a r².',310,500,14,MUTED)
        txt(s,'Parámetros fenomenológicos; no son tasas experimentales calibradas.',310,523,14,MUTED)
    self.button('settings','Volver a ajustes',310,578,204,40)
    self.button('ion_source_reset','Restablecer fuente',754,578,210,40)

def track_panel(self):
    tr=self.lab.tracks; s=self.s
    # Franja superior: configuración del rastreo.
    self.button('track_enable','Registrar a 10 Hz',310,177,210,36,'on' if tr.enabled else 'normal')
    self.button('track_speeds','Velocidades',532,177,175,36,'on' if tr.show_speeds else 'normal')
    self.button('track_id','ID por observación' if tr.by_observation else 'ID asistido',719,177,247,36)
    if not tr.rows:
        txt(s,'Elige el tipo de ID antes de registrar la primera muestra.',310,216,12,MUTED)

    visible=tr.visible_labels(self.lab.visible)
    pending=tr.chosen if tr.chosen_only and not tr.by_observation else set()
    ids=sorted(tr.known | visible.keys() | pending, key=lambda i:(i not in tr.pinned, i not in visible, i))
    self.track_page=max(0,min(self.track_page,(len(ids)-1)//6 if ids else 0))

    speeds={}
    if tr.show_speeds:
        owner,count,speeds=self.speed_cache
        if owner is not tr or count!=len(tr.rows):
            speeds={i:(seg,vy) for i,seg,n,vx,vy in segment_slopes(tr.rows)}
            self.speed_cache=(tr,len(tr.rows),speeds)

    # Tabla central.
    table_x,table_y,table_w,table_h=310,248,656,238
    rect(s,(table_x,table_y,table_w,table_h),BG,7)
    rect(s,(table_x,table_y,table_w,table_h),LINE,7,1)
    rule(s,(table_x,table_y+30),(table_x+table_w,table_y+30),LINE)
    chosen_col=tr.chosen_only and tr.enabled
    header_y=table_y+10
    txt(s,'Gota',table_x+12,header_y,14,MUTED)
    txt(s,'Traza',table_x+166,header_y,14,MUTED)
    txt(s,'Fijada',table_x+278,header_y,14,MUTED)
    if chosen_col:
        txt(s,'Seguir',table_x+360,header_y,14,MUTED)
        txt(s,'Último tramo · vy',table_x+430,header_y,14,MUTED)
    else:
        txt(s,'Último tramo · vy',table_x+404,header_y,14,MUTED)

    page_ids=ids[self.track_page*6:self.track_page*6+6]
    row_y=table_y+42
    for j,i in enumerate(page_ids):
        y=row_y+31*j
        if j>0:
            rule(s,(table_x+10,y-7),(table_x+table_w-10,y-7),LINE)
        txt(s,f'{i:03}  '+('en ocular' if i in visible else 'fuera'),table_x+12,y+3,13,TEXT,'mono')
        self.button(('visible',i),'[x]' if i not in tr.hidden else '[ ]',table_x+152,y-4,72,26,'on' if i not in tr.hidden else 'normal')
        self.button(('pin',i),'[x]' if i in tr.pinned else '[ ]',table_x+264,y-4,72,26,'on' if i in tr.pinned else 'normal')
        speed_x=table_x+404
        if chosen_col:
            drop=visible.get(i) if tr.by_observation else i
            if i in visible or drop in tr.chosen:
                chosen=drop in tr.chosen
                self.button(('track_drop',drop),'[x]' if chosen else '[ ]',table_x+346,y-4,64,26,'on' if chosen else 'normal')
            speed_x=table_x+430
        if i in speeds:
            seg,vy=speeds[i]
            txt(s,f'{seg}  {vy*1e6:+.1f} µm/s',speed_x,y+3,12,SEA,'mono')
    if not ids:
        txt(s,'Pulveriza y sitúa gotas en el ocular.',table_x+18,table_y+104,16,MUTED)

    # Pie: modo de seguimiento, paginación y ayuda.
    self.button('track_all','Seguir todas las visibles',310,506,308,34,
                'on' if tr.enabled and not tr.chosen_only else 'normal')
    self.button('track_chosen','Seguir gotas elegidas',658,506,308,34,
                'on' if tr.enabled and tr.chosen_only else 'normal')
    self.button('track_prev','Anterior',310,552,128,34)
    total_pages=max(1,(len(ids)-1)//6+1)
    txt(s,f'Página {self.track_page+1:02} / {total_pages:02}',520,562,14,MUTED,'mono','center')
    self.button('track_next','Siguiente',610,552,142,34)
    hint=('Cierra este panel y haz clic en las gotas. Repite el clic para retirar una.'
          if tr.chosen_only else 'Las gotas fijadas aparecen primero y se identifican en ámbar.')
    txt(s,hint,310,607,14,MUTED)
