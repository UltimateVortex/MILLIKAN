"""Experimental notebook workflows and panels (62C3).

App owns all state, including hitboxes, selection, scrolling, captures and
caches. Rendering helpers and palette values are passed from the existing
App namespace; importing this module requires no SDL, OpenGL or App.
Scientific algorithms remain in their original lower-level modules.
"""
import math
from errors import UserError
from physics import HZ, recorded_air, velocity
from reading_analysis import trajectory, plot_bounds, display_points
from result_inspector import result_key, result_rows, force_details, comparable_rows, reference_values
from estimator_comparison import compare_estimators, LABELS as ESTIMATOR_LABELS
from book_navigation import ROUTES, active_tab, tab_layout, selected_result, result_counts, subtab_layout, STATUS_RECT, GUIDED_RECT
from control_style import fit as control_fit
from spacing import observations
from quantization_view import charge_pool, resolved_charges, histogram, diagnostics as quant_diagnostics, grid_levels
from statistics_view import dataset as stat_dataset, AnalysisJob, MAX_ROWS as MAX_STAT_ROWS
from track_analysis import segment_trajectory
from figure_export import (Options as FigureOptions, trajectory_figures, force_figure,
    quant_figures, statistics_figures, scene as export_scene)

def valid_take(self,strict=True):
    """Devuelve la toma abierta tras validar toma, cuadro y marcas; nunca deja índices fuera de rango."""
    l=self.lab
    good=[i for i,t in enumerate(l.captures) if t['frames']]
    if not good:raise UserError('Primero registra una toma con REC en el ocular.')
    if self.take not in good:
        self.take=good[-1];self.frame=0;self.mark0=0;self.mark1=len(l.captures[self.take]['frames'])-1;self.review_id=None
        if strict:raise UserError('La toma elegida ya no existe; se abrió la última toma.')
    top=len(l.captures[self.take]['frames'])-1
    old=(self.frame,self.mark0,self.mark1)
    self.frame,self.mark0,self.mark1=[max(0,min(top,int(v))) for v in old]
    if strict and old!=(self.frame,self.mark0,self.mark1):
        raise UserError('El cuadro o las marcas quedaron fuera de la toma; se ajustaron. Revisa el intervalo y repite.')
    return l.captures[self.take]

def review_open(self):
    try:self.valid_take(False);return True
    except UserError as err:self.modal=None;self.note(err);return False

def fit_measurements(self,readings,*,all_epochs=False):
    from session_reconstruction import measurement_pool
    return measurement_pool(self.lab,readings,all_epochs=all_epochs)

def book(self, *, AMBER, MUTED, NativeSurface, TEXT, font, txt):
    self.head('Registro experimental');s=self.s;l=self.lab
    self.plot_active=False;self.fourier_plot_bounds=None
    if self.book_tab=='charges':
        # Legacy saved route, canonicalized to the current tracking results.
        from result_inspector import ResultPicker
        self.book_tab='results';self.result_owner=l;self.result_source='tracking';self.result_index=0;self.result_mode='force';self.result_picker=ResultPicker();self.result_detail_cache=None
    txt(s,'Cuaderno de laboratorio',32,82,32,TEXT,'serif')
    motion=self.reading_motion
    res=motion.observe(l,self.art.effects.on('book'))
    res=self.reading_selection.results(l,res)
    tracked=l.track_results()
    from session_reconstruction import measurement_pool
    key=(l,len(l.tracks.rows))
    cached=getattr(self,'reading_segment_count',None)
    if cached is None or cached[0]!=key:
        cached=(key,len({r[6] for r in l.tracks.rows}));self.reading_segment_count=cached
    status=f'{len(l.readings)} lecturas · {cached[1]} tramos de rastreo · {len(measurement_pool(l,res))} cargas combinadas'
    # Medir el texto real evita invadir las subpestañas incluso con contadores grandes.
    k=self.s.k if isinstance(self.s,NativeSurface) else 1.
    ky=self.s.ky if isinstance(self.s,NativeSurface) else 1.
    def measure(text,size,face):
        tw,th=font(max(1,round(size*k)),face).size(text)
        return math.ceil(tw/k),math.ceil(th/ky)
    x,y,w,h=STATUS_RECT
    label,size,_,_=control_fit(status,w,h,14,'mono',measure,minimum=11)
    txt(s,label,x,y,size,MUTED,'mono')
    # Pausa y tiempo ya están en el pie: no duplicar el estado en el encabezado.
    if self.guided_demo is not None:
        x,y,w,h=GUIDED_RECT
        label,size,_,_=control_fit('Época inicial · datos del recorrido actual',w,h,12,'sans',measure,minimum=10)
        txt(s,label,x,y,size,AMBER)
    for key,label,view,(x,y,w,h) in tab_layout():
        self.button(key,label,x,y,w,h,'on' if active_tab(self.book_tab)==view else 'normal')
    if self.book_tab in ('tracking','tracking_charges'):
        for key,label,(x,y,w,h) in subtab_layout('tracking'):
            self.button(key,label,x,y,w,h,'subtab_on' if ROUTES[key]==self.book_tab else 'subtab')
        if self.book_tab=='tracking':self.track_book.draw(self)
        else:self.track_book.draw_charges(self)
    elif self.book_tab=='quantization':
        self.book_quantization(res, tracked)
    elif self.book_tab=='statistics':
        # Reconstruct selected individual results only when data change.
        stat_key=(l,len(l.readings),len(l.events),l.gap,tuple(self.reading_selection.ids(l)))
        stat_cache=getattr(self,'stat_reading_cache',None)
        if stat_cache is None or stat_cache[0]!=stat_key:
            stat_cache=(stat_key,self.reading_selection.results(l));self.stat_reading_cache=stat_cache
        self.book_statistics(stat_cache[1], tracked)
    else:
        rows=l.readings;self.index=max(0,min(self.index,len(rows)-1))
        sel=rows[self.index] if rows else None
        if self.book_tab=='results':
            self.book_results(res, tracked, sel)
        else:
            self.book_analysis_readings(res,sel)
    self.footer()

def reading_selection_changed(self):
    # A previously fitted separation belongs to the old analysis pool.
    self.lab.candidate=None
    self.fit=self.lab.spacing_note='Selección modificada; vuelve a ajustar.'
    self.reading_motion.compatible=False

def book_analysis_readings(self,res,sel, *, BG, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, txt):
    s=self.s;l=self.lab;selection=self.reading_selection
    rows=l.readings;included=len(selection.ids(l));visible=selection.visible(l)
    if visible and self.index not in visible:self.index=visible[0]
    sel=rows[self.index] if visible else None
    rect(s,(27,170,560,470),PANEL,9);rect(s,(600,170,650,470),PANEL,9)
    txt(s,'Lecturas experimentales',46,184,22,TEXT,'serif')
    txt(s,f'{included}/{len(rows)} incluidas · {len(visible)} visibles',46,214,14,SEA,'mono')
    from reading_analysis import method_label,filter_label,picker_rect,picker_bounds
    from picker_ui import trigger_style,draw_menu
    for field,label in (('id','Gota'),('method','Método'),('V','Voltaje')):
        x,y,w,h=picker_rect(field);val=selection.filters.get(field)
        txt(s,label,x,y-16,12,MUTED)
        self.button('read_filter_'+field,'0 V' if field=='V' and val==0 else filter_label(field,val),x,y,w,h,trigger_style(selection,field))
    self.button('read_all',f'Incluir ({len(visible)})',46,288,135,29,disabled=not visible)
    self.button('read_none',f'Excluir ({len(visible)})',189,288,135,29,disabled=not visible)
    if l.captures:self.button('review','Revisar REC',332,288,112,29)
    self.button('read_clear','Limpiar filtros',450,288,107,29,'plain',disabled=not selection.filters and selection.picker is None)
    start=(visible.index(self.index)//8*8) if visible else 0
    cols=[('use','Usar',46,44),('rid','ID',92,48),('id','Gota',142,58),('method','Método',202,130),('V','V (V)',335,73),('duration','Δt (s)',411,64),('v_m_s','v_y (µm/s)',477,93)]
    rect(s,(40,323,532,224),BG,5)
    rect(s,(40,323,532,21),(32,47,51),4)
    for field,label,x,w in cols:
        active=selection.sort_field==field
        mx,my=getattr(self,'mouse',(-1,-1))
        hovered=x<=mx<x+w and 323<=my<344
        if active or hovered:rect(s,(x-2,323,w,21),(38,62,60),3)
        txt(s,label,x,326,11 if field in ('use','v_m_s') else 12,SEA if active or hovered else MUTED,'mono')
        if active:txt(s,'↑' if selection.sort_ascending else '↓',x+w-5,326,11,SEA,'mono','right')
        self.zone(('read_sort',field),(x,323,w,21))
    for j,i in enumerate(visible[start:start+8]):
        r=rows[i];yy=346+j*25;on=r['rid'] not in selection.excluded
        if i==self.index:rect(s,(41,yy-2,530,24),(45,67,66),3)
        elif j%2==0:rect(s,(41,yy-2,530,24),(21,34,38),2)
        rect(s,(48,yy+2,17,17),SEA if on else LINE,3,0 if on else 1)
        if on:txt(s,'✓',50,yy,13,BG)
        self.zone(('reading_include',r['rid']),(40,yy-2,39,24))
        self.zone(('row',i),(80,yy-2,492,24))
        for val,x in [(r['rid'],92),(r['id'],142),(method_label(r['method']),202)]:
            txt(s,val,x,yy,12,TEXT if on else DIM,'mono')
        for val,x in [(f"{r['V']:+}" if r['V'] else "0",401),(f"{r['t1_s']-r['t0_s']:.2f}",469),(f"{r['v_m_s']*1e6:+.2f}",563)]:
            txt(s,val,x,yy,12,TEXT if on else DIM,'mono','right')
    if visible:
        self.button('read_prev_page','Anterior',46,560,111,30,disabled=start==0)
        self.button('read_next_page','Siguiente',164,560,112,30,disabled=start+8>=len(visible))
        txt(s,f'{start+1}–{min(start+8,len(visible))} / {len(visible)}',562,568,13,MUTED,'mono','right')
        if len(visible)>16:
            last=(len(visible)-1)//8
            self.slider('reading_page','Página',(start//8)/last,286,550,166,f'{start//8+1}/{last+1}')
    else:txt(s,'No hay lecturas con estos filtros.' if rows else 'Todavía no hay lecturas registradas.',46,348,16,MUTED)
    txt(s,'Ordena por columna · Incluir/Excluir abarca todas las páginas del filtro.',46,605,12,DIM)
    draw_menu(self,selection,rect,picker_bounds,'read')
    txt(s,'Trayectoria del tramo',620,184,22,TEXT,'serif')
    rect(s,(617,217,291,41),BG,6)
    self.button('read_position','Posición',620,220,138,35,'segment_on' if selection.mode=='position' else 'segment')
    self.button('read_residuals','Residuos',767,220,138,35,'segment_on' if selection.mode=='residuals' else 'segment')
    if sel:
        # Describe the line actually drawn, not a regression for the endpoint method.
        if selection.mode=='position':
            legend='Turquesa: datos · Dorado: secante' if sel['method']=='Manual' else 'Turquesa: datos · Dorado: regresión'
            txt(s,legend,1227,231,12,MUTED,'sans','right')
        elif sel['method']!='Manual':
            txt(s,'Turquesa: residuos · Dorado: cero',1227,231,12,MUTED,'sans','right')
        key=(l,sel['rid'],id(sel))
        cached=getattr(self,'reading_plot_cache',None)
        if cached is None or cached[0]!=key:
            cached=(key,trajectory(l,sel));self.reading_plot_cache=cached
        data=cached[1]
        txt(s,f"Gota {sel['id']} · Tramo {sel['rid']} · {method_label(sel['method'])} · {sel['V']} V",620,265,14,TEXT,'mono')
        if data is not None:
            residual=selection.mode=='residuals'
            points=data['residuals'] if residual else data['points']
            fit=[] if residual else data['fit']
            if points is None:
                txt(s,'Medición por extremos: sin residuos de regresión.',620,341,14,MUTED)
            else:self.book_trajectory_plot(points,fit,residual)
            txt(s,data['source']+' · '+('Recta entre extremos' if data['manual'] else 'Regresión lineal'),620,508,13,MUTED)
            txt(s,f"N={data['count']}  ·  RMS "+('—' if data['rms_um'] is None else f"{data['rms_um']:.2f} µm"),1228,508,13,MUTED,'mono','right')
        else:txt(s,'Sin muestras verificables para reconstruir la gráfica.',620,341,15,MUTED)
        txt(s,f"v_y = {sel['v_m_s']*1e6:+.2f} µm/s  ·  Δt = {sel['t1_s']-sel['t0_s']:.2f} s",620,537,14,SEA,'mono')
        air=recorded_air(sel)
        txt(s,f'{air.temperature_K:.2f} K · {air.pressure_Pa/1000:.2f} kPa',1228,537,12,MUTED,'mono','right')
        rr=selected_result(res,sel)
        txt(s,('Tramo excluido · ' if sel['rid'] in selection.excluded else '')+('Consulta el radio y la carga en Resultados.' if rr and rr['q_C'] is not None else rr['status']+' · consulta Resultados.' if rr and rr.get('estimator')=='general' else 'Radio disponible; falta carga.' if rr else 'Sin radio reconstruido para este grupo.'),620,561,13,DIM)
    else:txt(s,'Selecciona una lectura para inspeccionar sus datos.',620,342,15,MUTED)
    self.button('tracker','Importar Tracker',620,590,181,34)
    if getattr(self,'guided_demo',None) is None:self.button('export_figure','Exportar figura',809,590,180,34)
    self.button('export','Exportar CSV',997,590,230,34,'primary')

def book_trajectory_plot(self,points,fit,residual, *, AMBER, BG, DIM, LINE, MUTED, SEA, draw, rect, rule, txt):
    from book_interaction import Viewport,ticks,inside,visible_points,clip_line,nearest
    s=self.s;x,y,w,h=695,303,520,163
    a,b,c,d=plot_bounds(points,fit,residual)
    if residual:
        span=max(abs(c),abs(d));c,d=-span,span
    vp=getattr(self,'plot_viewport',None)
    if vp is None:vp=self.plot_viewport=Viewport()
    key=(self.lab,self.book_tab,self.track_book.selected if self.book_tab=='tracking' else self.index,residual)
    a,b=vp.prepare(key,(a,b),(x,y,w,h));self.plot_active=True
    def xy(t,v):return (round(x+(t-a)/(b-a)*w),round(y+h-(v-c)/(d-c)*h))
    rect(s,(x,y,w,h),BG,3)
    for t in ticks(a,b):
        xx=xy(t,c)[0];rule(s,(xx,y),(xx,y+h),LINE);txt(s,f'{t:.4g}',xx,y+h+6,11,MUTED,'mono','center')
    for v in ticks(c,d):
        yy=xy(a,v)[1];rule(s,(x,yy),(x+w,yy),LINE);txt(s,f'{v:.4g}',x-8,yy-6,11,MUTED,'mono','right')
    txt(s,'Residuo (µm)' if residual else 'Δy (µm)',x,y-17,11,MUTED)
    txt(s,'Tiempo desde inicio (s)',x+w//2,y+h+21,11,MUTED,'sans','center')
    line=clip_line(fit,(a,b))
    if residual:rule(s,xy(a,0),xy(b,0),AMBER)
    elif line:rule(s,xy(*line[0]),xy(*line[-1]),AMBER)
    shown=visible_points(points,(a,b));path=[xy(t,v) for t,v in display_points(shown)]
    if len(path)>1:draw.aalines(s,SEA,False,path)
    for p in path:
        if len(path)<=180:draw.circle(s,SEA,p,2)
    mouse=getattr(self,'mouse',(-1,-1));hint='Rueda: zoom · Mayús+rueda: mover · clic der.: reset'
    if not getattr(self,'modal',None) and inside(vp.rect,mouse):
        t=a+(mouse[0]-x)/w*(b-a);dt=12*(b-a)/w
        p=nearest(visible_points(shown,(t-dt,t+dt)),mouse,xy)
        if p is not None:
            px,py=xy(*p);draw.circle(s,AMBER,(px,py),4,1)
            hint=f't={p[0]:.5g} s · y={p[1]:.5g} µm'
    txt(s,hint,x+w,y-17,11,SEA if hint.startswith('t=') else DIM,'mono','right')

def book_readings_table(self,motion, *, AMBER, LINE, MUTED, PANEL, TEXT, graph, rect, txt):
    s=self.s;l=self.lab
    x=34;rect(s,(27,170,733,470),PANEL,9)
    txt(s,'Lecturas',46,184,22,TEXT,'serif')
    rows=l.readings;self.index=max(0,min(self.index,len(rows)-1))
    sel=rows[self.index] if rows else None
    start=self.index//6*6
    for title,xx in [('Tramo',48),('Gota',127),('Método',213),('Voltaje',365),('Δt (s)',485),('v (µm/s)',603)]:
        txt(s,title,xx,228,13,MUTED,'mono')
    for j,r in enumerate(rows[start:start+6]):
        yy=257+j*32
        progress=motion.row_progress(r['rid'])
        offset=round(12*(1-progress)**2)
        if start+j==self.index:rect(s,(40,yy-3,705,30),(45,67,66),3)
        if progress<1:
            rect(s,(41,yy,2,23),tuple(round(a+(b-a)*progress) for a,b in zip(AMBER,LINE)),1)
        for val,xx in [(r['rid'],50),(r['id'],130),(r['method'],213),(f"{r['V']:+} V",365),(f"{r['t1_s']-r['t0_s']:.2f}",485),(f"{r['v_m_s']*1e6:+.2f}",605)]:
            txt(s,val,xx+offset,yy,14,TEXT,'mono')
        self.zone(('row',j+start),(40,yy-3,705,31))
    if not sel:
        txt(s,'Consulta Resultados → Cargas de rastreo.' if l.tracks.rows else
            'Las mediciones que hagas en el ocular aparecerán aquí.',48,278,16,MUTED)
        self.button('eye','Ir al ocular',48,321,149,40,'primary')
    else:
        air = recorded_air(sel)
        txt(s, f'{l.gap*1000:.2f} mm · {air.temperature_K:.2f} K · {air.pressure_Pa/1000:.3f} kPa',738,470,12,MUTED,'mono','right')
        self.button('prev','Anterior',47,461,109,29)
        self.button('next','Siguiente',163,461,112,29)
        txt(s,f"Tramo {sel['rid']:02}   ·   y(t)   ·   {sel['t0_s']:.2f} – {sel['t1_s']:.2f} s",48,504,13,MUTED,'mono')
        rms=sel.get('rms_m')
        if rms is not None:
            txt(s,f"RMS {rms*1e6:.2f} µm · N={sel['count']}",738,504,12,MUTED,'mono','right')
        pp=sel.get('external',sel.get('observed'))
        if pp is None:
            pp=[(t/HZ,y) for t,i,xx,y in l.samples if i==sel['id'] and y is not None and sel['t0_s']-1e-6<=t/HZ<=sel['t1_s']+1e-6]
        graph(s,pp,(50,542,675,70))

def book_individual(self,res,sel, *, AMBER, DIM, MUTED, PANEL, SEA, TEXT, rect, txt):
    s=self.s;l=self.lab
    rect(s,(777,170,473,470),PANEL,9);x=796
    txt(s,'Resultado individual',x,185,22,TEXT,'serif')
    rr=selected_result(res,sel)
    if rr and rr['r_m'] is not None:
        txt(s,f"Radio     {rr['r_m']*1e6:.3f} µm",x,226,16,TEXT,'mono')
        q=rr['q_C'];txt(s,'Carga     '+(f'{q/1e-19:+.3f} × 10⁻¹⁹ C' if q is not None else 'requiere otro campo'),x,251,15,SEA,'mono')
    else:
        txt(s,'Registra caída libre y un tramo con campo',x,229,15,MUTED);txt(s,'en la misma gota con el mismo método.',x,252,15,MUTED)
    if not self.live.active:self.button('reference','Referencia '+('visible' if self.ref else 'oculta'),x,286,204,33,'on' if self.ref else 'normal')
    self.button('compare','Comparar métodos',x+215,286,213,33)
    if l.captures:self.button('review','Revisar capturas',x,399,218,35)
    if self.ref and sel and sel['id'] in l.drops:
        d=l.drops[sel['id']]
        txt(s,f"r = {d.r*1e6:.3f} µm   q = {sel['n_ref']:+d} e",x,331,14,AMBER,'mono')
        txt(s,f"v terminal = {velocity(d.r,d.oil,sel['n_ref'],sel['V'],recorded_air(sel),l.gap)*1e6:+.2f} µm/s",x,353,13,MUTED,'mono')
    else:txt(s,'El valor asignado se revela a petición.' if not self.ref else 'Referencia no disponible para este tramo.',x,338,14,DIM)
    txt(s,f'Resultados con {len(self.reading_selection.ids(l))}/{len(l.readings)} lecturas incluidas.',x,375,13,DIM)
    self.button('book_readings' if self.book_tab=='results' else 'book_results',
                'Ver lecturas' if self.book_tab=='results' else 'Ver resultados',x,452,205,35,'primary')
    self.button('book_quantization','Cuantización',x+215,452,213,35)
    if not self.live.active:
        self.button('tracker','Importar Tracker',x,589,195,35)
        self.button('export','Exportar CSV',x+210,589,218,35,'primary')

def book_results(self,res,tracked,sel, *, AMBER, BG, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, rule, txt):
    from result_inspector import ResultPicker, result_method, result_state, result_value
    from result_math import formula, quantity
    s=self.s;l=self.lab
    new_view=getattr(self,'result_owner',None) is not l
    if new_view:
        self.result_owner=l;self.result_index=0;self.result_mode='force'
        self.result_source='tracking' if self.book_tab=='charges' else 'individual' if l.readings else 'tracking' if l.tracks.rows else 'individual'
        self.result_detail_cache=None;self.result_picker=ResultPicker()
    source=self.result_source
    for key,label,(x,y,w,h) in subtab_layout('results'):
        self.button(key,label,x,y,w,h,'subtab_on' if key=='result_'+source else 'subtab')
    rows=result_rows(source,res,tracked,self.fit_measurements(res,all_epochs=True))
    estimator_view=self.result_mode=='estimators'
    comparisons=[]
    if estimator_view:
        ids=tuple(self.reading_selection.ids(l))
        key=(l,source,ids,len(l.readings),len(l.events),len(l.tracks.rows),len(l.tracks.context),l.track_excluded(),l.gap,l.reconstruction_mode,l.tick)
        cached=getattr(self,'estimator_compare_cache',None)
        if cached is None or cached[0]!=key:
            cached=(key,compare_estimators(l,reading_ids=ids,source=source));self.estimator_compare_cache=cached
        comparisons=cached[1]
        rows=[]
        for c in comparisons:
            a=c['anchor'];m=next(m for m in c['models'] if m['principal'])
            rows.append(dict(a,estimator='general' if m['estimator']!='legacy' else 'legacy',r_m=m['r_m'] if m['resolved'] or m['estimator']=='legacy' else None,q_C=m['q_C'] if m['resolved'] else None,point_r_m=m['r_m'],point_q_C=m['q_C']))
    p=getattr(self,'result_picker',None)
    if p is None:p=self.result_picker=ResultPicker()
    p.rows=rows;all_rows=rows;order=p.indices(rows);rows=[rows[i] for i in order]
    if estimator_view:comparisons=[comparisons[i] for i in order]
    self.result_view_count=len(rows)
    if new_view and getattr(getattr(self,'action_runner',None),'academic',False) and source=='tracking':
        # Start the teaching inspection with an actual resolved fit if one exists.
        # This is display selection only: it does not change the pool.
        valid=[i for i,r in enumerate(rows) if r.get('q_C') is not None and r.get('r_m') is not None]
        if valid:self.result_index=max(valid,key=lambda i:len({v for v,_ in rows[i].get('velocity_points',())}))
    self.result_index=max(0,min(self.result_index,len(rows)-1))
    rr=rows[self.result_index] if rows else None
    rect(s,(27,170,446,470),PANEL,9);rect(s,(486,170,764,470),PANEL,9)
    txt(s,'Registros a comparar' if estimator_view else 'Resultados reconstruidos',46,184,22,TEXT,'serif')
    txt(s,f"{len(rows)}/{len(all_rows)} visibles · {sum(r['q_C'] is not None for r in all_rows)} resueltas",46,217,12,SEA,'mono')
    self.button('result_clear','Limpiar filtros',327,210,132,28,'plain',disabled=not p.filters and p.picker is None)
    from picker_ui import trigger_style,draw_menu
    for field,label in zip(p.fields,('ID','Método','Reconstrucción')):
        x,y,w,h=p.picker_rect(field);v=p.filters.get(field)
        txt(s,label,x,y-16,12,MUTED)
        val=dict(p.choices(l,field)).get(v,'Todos')
        self.button('result_filter_'+field,val,x,y,w,h,trigger_style(p,field))
    cols=(('id','ID',46,47),('epoch','Época',93,62),('method','Método',155,119),('r','r (µm)',274,78),('q','q (10⁻¹⁹ C)',352,107))
    rect(s,(40,305,421,231),BG,5);rect(s,(40,305,421,24),(32,47,51),4)
    mx,my=getattr(self,'mouse',(-1,-1))
    for field,label,x,w in cols:
        active=p.sort_field==field;hover=x<=mx<x+w and 305<=my<329
        if active or hover:rect(s,(x-2,305,w,24),(38,62,60),3)
        if field in ('r','q'):formula(s,'header_'+field,x,307,12,SEA if active or hover else MUTED)
        else:txt(s,label,x,310,12,SEA if active or hover else MUTED,'mono')
        if active:txt(s,'↑' if p.sort_ascending else '↓',x+w-4,310,11,SEA,'mono','right')
        self.zone(('result_sort',field),(x,305,w,24))
    start=self.result_index//8*8
    for j,r in enumerate(rows[start:start+8]):
        y=330+j*25;state=result_state(r)
        if j+start==self.result_index:rect(s,(41,y,419,24),(45,67,66),3)
        elif j%2==0:rect(s,(41,y,419,24),(21,34,38),2)
        self.zone(('result_row',j+start),(40,y,421,24))
        for field,label,x,w in cols:
            value=result_value(r,field);co=TEXT
            if field=='method':value=result_method(r['method'])
            elif value is None:value='—';co=DIM
            elif field=='epoch':value=str(value+1)
            elif field in ('r','q'):
                value=(f'{value*1e6:.3f}' if field=='r' else f'{value*1e19:+.3f}')+('*' if state=='provisional' and r.get('r_m' if field=='r' else 'q_C') is None else '')
                co=AMBER if state=='provisional' else TEXT
            right=field in ('r','q')
            txt(s,str(value),x+w-8 if right else x,y+4,12,co,'mono','right' if right else 'left')
    last=max(0,(len(rows)-1)//8)
    self.button('result_prev','Anterior',46,560,111,30,disabled=start==0)
    self.button('result_next','Siguiente',164,560,112,30,disabled=start//8>=last)
    txt(s,f'{start+1}–{min(start+8,len(rows))} / {len(rows)}' if rows else '0 / 0',459,568,12,MUTED,'mono','right')
    if not rows:txt(s,'No hay resultados con estos filtros.' if all_rows else 'No hay reconstrucciones para esta fuente.',46,349,13,MUTED)
    description=('Comparación: registros de ambas fuentes, sin selección combinada.' if estimator_view and source=='combined' else
        'Comparación de modelos sobre la selección de tramos.' if estimator_view else
        'Todas las épocas; Cuantización usa una por gota.' if source=='combined' and l.reconstruction_mode=='general_shared' else
        'Combinado: prioridad individual; una por ID y época.' if source=='combined' and l.reconstruction_mode!='legacy' else
        'Selección combinada de fuentes.' if source=='combined' else
        'General · radio común por ID y método.' if l.reconstruction_mode=='general_shared' else
        'General ponderado · por ID y época.' if l.reconstruction_mode=='general_weighted' else 'General · por ID, época y método.' if l.reconstruction_mode=='general' else 'Anterior · reconstrucción con 0 V.')
    # The narrow table needs short, truthful descriptions.
    if estimator_view:description='Comparación de modelos · selección de tramos.' if source!='combined' else 'Ambas fuentes, sin selección combinada.'
    elif source=='combined':description='Todas las épocas; una carga por gota en Cuantización.' if l.reconstruction_mode=='general_shared' else 'Combinado: selección de fuentes por ID y época.'
    txt(s,description,46,597,11,MUTED)
    txt(s,'* Provisional: fuera de Cuantización · filtros visuales.',46,615,11,DIM)
    txt(s,'Comparación de modelos' if estimator_view else 'Comparación de mediciones' if self.result_mode=='compare' else 'Inspector del resultado',505,184,22,TEXT,'serif')
    self.button('result_estimators' if not estimator_view else 'result_force','Comparar modelos' if not estimator_view else 'Volver al resultado',991,184,236,29,'on' if estimator_view else 'normal')
    if not rr:
        txt(s,'No hay resultados coincidentes.' if all_rows else 'Selecciona una fuente con mediciones válidas.',505,330,15,MUTED)
    elif estimator_view:self.book_estimator_compare(comparisons[self.result_index])
    else:
        epoch=rr['epoch']+1 if rr['epoch'] is not None else '—'
        txt(s,f"ID {rr['id']} · Época {epoch} · {result_method(rr['method'])}",505,221,14,TEXT,'mono')
        general=rr.get('estimator')=='general'
        rect(s,(502,245,474,37),BG,6)
        self.button('result_force','Velocidad–voltaje' if general else 'Fuerza–voltaje',505,248,224,31,'segment_on' if self.result_mode=='force' else 'segment')
        self.button('result_compare','Comparar mediciones',733,248,240,31,'segment_on' if self.result_mode=='compare' else 'segment')
        self.button('reference','Ocultar referencia' if self.ref else 'Mostrar referencia',986,248,241,31,'on' if self.ref else 'normal')
        if self.result_mode=='compare':
            self.book_measurement_compare(rr,comparable_rows(l,rr,res,tracked))
        else:
            ids=tuple(self.reading_selection.ids(l))
            key=(result_key(rr),rr['r_m'],rr['q_C'],l.reconstruction_mode,repr(rr.get('fit')),ids,len(l.readings),len(l.events),len(l.tracks.rows),l.track_excluded(),l.gap)
            cached=self.result_detail_cache
            if cached is None or cached[0]!=key:
                cached=(key,force_details(l,rr,ids));self.result_detail_cache=cached
            data=cached[1]
            if data:self.book_force_plot(data)
            else:txt(s,rr.get('status','No hay datos suficientes para el ajuste.'),505,410,15,MUTED)
        if self.result_mode!='compare':
            rule(s,(505,535),(1227,535),LINE)
            radius=result_value(rr,'r');charge=result_value(rr,'q');provisional=result_state(rr)=='provisional'
            txt(s,'Radio reconstruido',505,540,12,MUTED);txt(s,'Carga reconstruida',875,540,12,MUTED)
            quantity(s,'r',(f'{radius*1e6:.4f}' if radius is not None else '—')+('*' if provisional and radius is not None else ''),'unit_r',505,555,18,TEXT)
            quantity(s,'q',(f'{charge*1e19:+.4f}' if charge is not None else '—')+('*' if provisional and charge is not None else ''),'unit_q',875,555,18,AMBER if provisional else SEA)
            ur=rr.get('u_r_m');uq=rr.get('u_q_C')
            quantity(s,'ur',f'{ur*1e6:.3g}' if ur is not None else '—','unit_r',505,579,13,MUTED)
            quantity(s,'uq',f'{uq*1e19:.3g}' if uq is not None else '—','unit_q',875,579,13,MUTED)
            from session_reconstruction import ORIGIN
            fit=rr.get('fit') or {};shared=rr.get('shared_epoch_tramos');status=rr.get('status','')
            if general:
                status+=(' · radio común' if shared else '')+' · '+ORIGIN.get(fit.get('origin'),'Sin ajuste')
                if 'incompatible_intercepts_screen' in fit.get('flags',[]):status='Revisar · interceptos discordantes'
                elif rr.get('diagnostic','').startswith('Radio independiente:'):status='Radio independiente · revisar condiciones entre épocas'
            txt(s,status,505,602,11,SEA if rr['q_C'] is not None else AMBER)
            if self.ref:
                ref=reference_values(l,rr)
                txt(s,f'Ref. simulada: r={ref[0]*1e6:.4f} µm · q={ref[1]:+d} e' if ref else 'Referencia histórica no disponible.',505,617,11,AMBER)
            elif general:txt(s,'u: condicional al ajuste',505,617,11,MUTED)
    if not estimator_view and rr:self.button('export_figure','Exportar figura',875,601,168,29)
    self.button('export','Exportar CSV',1051,601,176,29,'primary')
    draw_menu(self,p,rect)

def book_results_legacy(self,res,tracked,sel, *, AMBER, BG, DIM, MUTED, PANEL, SEA, TEXT, rect, txt):
    s=self.s;l=self.lab
    if getattr(self,'result_owner',None) is not l:
        self.result_owner=l;self.result_index=0;self.result_mode='force'
        self.result_source='tracking' if self.book_tab=='charges' else 'individual' if l.readings else 'tracking' if l.tracks.rows else 'individual'
        self.result_detail_cache=None
    source=self.result_source
    for key,label,(x,y,w,h) in subtab_layout('results'):
        self.button(key,label,x,y,w,h,'subtab_on' if key=='result_'+source else 'subtab')
    rows=result_rows(source,res,tracked,self.fit_measurements(res,all_epochs=True))
    estimator_view=self.result_mode=='estimators'
    comparisons=[]
    if estimator_view:
        ids=tuple(self.reading_selection.ids(l))
        key=(l,source,ids,len(l.readings),len(l.events),len(l.tracks.rows),len(l.tracks.context),l.track_excluded(),l.gap,l.reconstruction_mode,l.tick)
        cached=getattr(self,'estimator_compare_cache',None)
        if cached is None or cached[0]!=key:
            cached=(key,compare_estimators(l,reading_ids=ids,source=source));self.estimator_compare_cache=cached
        comparisons=cached[1]
        rows=[]
        for c in comparisons:
            a=c['anchor'];m=next(m for m in c['models'] if m['principal'])
            rows.append(dict(a,estimator='general' if m['estimator']!='legacy' else 'legacy',r_m=m['r_m'] if m['resolved'] or m['estimator']=='legacy' else None,q_C=m['q_C'] if m['resolved'] else None,point_r_m=m['r_m'],point_q_C=m['q_C']))
    self.result_index=max(0,min(self.result_index,len(rows)-1))
    rr=rows[self.result_index] if rows else None
    rect(s,(27,170,560,470),PANEL,9);rect(s,(600,170,650,470),PANEL,9)
    txt(s,'Registros a comparar' if estimator_view else 'Resultados reconstruidos',46,184,22,TEXT,'serif')
    txt(s,f"{len(rows)} registros · {sum(r['q_C'] is not None for r in rows)} cargas completas",46,221,14,SEA,'mono')
    if estimator_view:txt(s,'Valores del método principal; no cambia Cuantización.',46,250,13,MUTED)
    elif source=='combined':txt(s,'Todas las épocas; Cuantización usa una por gota.' if l.reconstruction_mode=='general_shared' else 'Mismo conjunto de cargas que usa Cuantización.',46,250,13,MUTED)
    else:txt(s,('Radio común por ID y método · carga por época.' if l.reconstruction_mode=='general_shared' else 'General ponderado · una regresión por ID y época.' if l.reconstruction_mode=='general_weighted' else 'General · una regresión por ID, época y método.' if l.reconstruction_mode=='general' else 'Una reconstrucción por ID, estado y método.'),46,250,13,MUTED)
    for label,x in [('ID',46),('Estado',104),('Método',175),('r (µm)',350),('q (10⁻¹⁹ C)',440)]:txt(s,label,x,293,12,MUTED,'mono')
    start=self.result_index//8*8
    for j,r in enumerate(rows[start:start+8]):
        yy=317+j*29
        if j+start==self.result_index:rect(s,(40,yy-2,532,27),(45,67,66),3)
        self.zone(('result_row',j+start),(40,yy-2,532,27))
        provisional=r.get('estimator')=='general' and r['q_C'] is None
        rp=r.get('point_r_m') if provisional else r['r_m'];qp=r.get('point_q_C') if provisional else r['q_C']
        vals=(r['id'],r['epoch']+1 if r['epoch'] is not None else '—','Rastreo' if r['method']=='Rastreo múltiple' else r['method'],f'{rp*1e6:.3f}'+('*' if provisional else '') if rp is not None else '—',f'{qp*1e19:+.3f}'+('*' if provisional else '') if qp is not None else '—')
        for val,x in zip(vals,(46,104,175,350,440)):txt(s,val,x,yy,13,TEXT,'mono')
    if rows:
        self.button('result_prev','Anterior',46,560,111,30);self.button('result_next','Siguiente',164,560,112,30)
        txt(s,f'{start+1}–{min(start+8,len(rows))} / {len(rows)}',562,568,13,MUTED,'mono','right')
    else:txt(s,'No hay reconstrucciones para esta fuente.',46,349,15,MUTED)
    txt(s,'* Provisional. Radio común: Cuantización usa una carga por gota.' if l.reconstruction_mode=='general_shared' else '* Provisional: excluido de Cuantización. Selección: Lecturas / Rastreo.' if l.reconstruction_mode in ('general','general_weighted') else 'Selección de tramos: Lecturas / Rastreo.',46,605,12,DIM)
    if getattr(self,'action_clock',None) is not None and self.live.active:
        self.button('book_track_charges','Cargas por gota',991,590,236,34,'plain')
    txt(s,'Inspector del resultado',620,184,22,TEXT,'serif')
    if not self.live.active and getattr(self,'guided_demo',None) is None:
        self.button('result_estimators' if not estimator_view else 'result_force','Comparar estimadores' if not estimator_view else 'Volver al resultado',991,184,236,29,'on' if estimator_view else 'normal')
    if not rr:
        txt(s,'Selecciona una fuente con mediciones válidas.',620,330,15,MUTED)
    elif estimator_view:
        self.book_estimator_compare(comparisons[self.result_index])
    else:
        state=rr['epoch']+1 if rr['epoch'] is not None else '—'
        txt(s,f"ID {rr['id']} · Estado {state} · {rr['method']}",620,221,14,TEXT,'mono')
        general=rr.get('estimator')=='general'
        radius=rr.get('point_r_m') if general else rr['r_m']
        charge=rr.get('point_q_C') if general else rr['q_C']
        txt(s,'Radio: '+(f'{radius*1e6:.4f} µm' if radius is not None else '—')+('*' if general and rr['q_C'] is None and radius is not None else ''),620,252,17,TEXT,'mono')
        txt(s,'Carga: '+(f'{charge*1e19:+.4f} × 10⁻¹⁹ C'+('*' if general and rr['q_C'] is None else '') if charge is not None else '—'),1227,252,17,SEA if not general or rr['q_C'] is not None else AMBER,'mono','right')
        rect(s,(617,281,369,41),BG,6)
        self.button('result_force','Velocidad–voltaje' if general else 'Fuerza–voltaje',620,284,172,35,'segment_on' if self.result_mode=='force' else 'segment')
        self.button('result_compare','Comparar métodos',800,284,183,35,'segment_on' if self.result_mode=='compare' else 'segment')
        if not self.live.active:self.button('reference','Referencia '+('visible' if self.ref else 'oculta'),991,284,236,35,'on' if self.ref else 'normal')
        if self.result_mode=='compare':
            matches=comparable_rows(l,rr,res,tracked)
            for label,x in [('Método',620),('r (µm)',870),('q (10⁻¹⁹ C)',1020)]:txt(s,label,x,335,13,MUTED,'mono')
            for j,r in enumerate(matches[:5]):
                y=363+28*j
                for value,x in [(r['method'],620),(f"{r['r_m']*1e6:.4f}" if r['r_m'] is not None else '—',870),(f"{r['q_C']*1e19:+.4f}" if r['q_C'] is not None else '—',1020)]:txt(s,value,x,y,14,TEXT,'mono')
            txt(s,'Mismo estado de carga; no necesariamente mismos intervalos.',620,514,13,MUTED)
            if len(matches)==1:txt(s,'No hay otro método comparable con identidad verificable.',620,537,13,DIM)
        else:
            ids=tuple(self.reading_selection.ids(l))
            key=(result_key(rr),rr['r_m'],rr['q_C'],ids,len(l.readings),len(l.events),len(l.tracks.rows),l.track_excluded(),l.gap)
            cached=self.result_detail_cache
            if cached is None or cached[0]!=key:
                cached=(key,force_details(l,rr,ids));self.result_detail_cache=cached
            data=cached[1]
            if data:self.book_force_plot_legacy(data)
            else:txt(s,rr.get('status','No hay datos suficientes para reconstruir la fuerza.'),620,410,15,MUTED)
        if self.ref and not self.live.active:
            ref=reference_values(l,rr)
            txt(s,f'Referencia: r = {ref[0]*1e6:.4f} µm · q = {ref[1]:+d} e' if ref else 'Referencia histórica no disponible para este resultado.',620,576 if general else 566,11 if general else 13,AMBER)
    if not self.live.active:
        if getattr(self,'guided_demo',None) is None and not estimator_view:self.button('export_figure','Exportar figura',809,590,180,34)
        self.button('export','Exportar CSV',997,590,230,34,'primary')

def book_measurement_compare(self,selected,matches, *, AMBER, BG, DIM, LINE, MUTED, SEA, TEXT, rect, rule, txt):
    from result_math import formula, comparison_number
    from result_inspector import result_method,result_state,result_value,result_key
    s=self.s
    x0=505;width=722;left=218;cw=126
    centers=[x0+left+cw*j+cw//2 for j in range(4)]
    # A single quiet header and compact rows; uncertainty is secondary.
    rect(s,(x0,294,width,34),BG,5)
    txt(s,'Método',x0+9,303,13,MUTED)
    for key,x in zip(('header_r','header_ur','header_q','header_uq'),centers):
        formula(s,key,x,300,13,MUTED,'center')
    for j,r in enumerate(matches[:5]):
        y=330+j*42;active=result_key(r)==result_key(selected);state=result_state(r)
        rect(s,(x0,y,width,40),(21,34,38) if j%2==0 else BG,4)
        if active:
            rect(s,(x0+2,y+1,left-4,38),(41,67,64),4)
            rect(s,(x0+3,y+6,2,28),SEA,1)
        txt(s,result_method(r['method'])+(' · seleccionado' if active else ''),x0+10,y+4,13,SEA if active else TEXT)
        txt(s,{'resolved':'Resuelta','provisional':'Provisional *','incomplete':'Incompleta'}[state],x0+10,y+22,11,SEA if state=='resolved' else AMBER if state=='provisional' else MUTED)
        values=(result_value(r,'r'),r.get('u_r_m'),result_value(r,'q'),r.get('u_q_C'))
        for k,(v,scale,x) in enumerate(zip(values,(1e6,1e6,1e19,1e19),centers)):
            value=comparison_number(v,scale,signed=k==2,uncertainty=k in (1,3))
            provisional=v is not None and k in (0,2) and state=='provisional' and r.get('r_m' if k==0 else 'q_C') is None
            if provisional:value+='*'
            if active:rect(s,(x-cw//2+3,y+3,cw-6,34),(28,48,47),4)
            color=AMBER if provisional else MUTED if v is None or k in (1,3) else SEA if active else TEXT
            txt(s,value,x,y+(12 if k in (0,2) else 14),14 if k in (0,2) else 12,color,'mono','center')
    note_y=max(415,337+42*min(5,len(matches)))
    rule(s,(x0,note_y-6),(1227,note_y-6),LINE)
    if len(matches)>5:txt(s,f'Se muestran 5 de {len(matches)} registros.',x0,note_y,11,MUTED);note_y+=15
    if len(matches)<=1:txt(s,'No hay otra medición con identidad verificable.',x0,note_y,12,MUTED);note_y+=17
    txt(s,'Misma época; no necesariamente los mismos intervalos.',x0,note_y,12,MUTED)
    txt(s,'— No disponible · * Provisional, fuera de Cuantización.',x0,note_y+17,11,MUTED)
    txt(s,'Incertidumbres según el modelo; la comparación no modifica la sesión.',x0,note_y+34,11,DIM)
    if self.ref:
        ref=reference_values(self.lab,selected)
        txt(s,f'Ref. simulada del registro seleccionado: r={ref[0]*1e6:.4f} µm · q={ref[1]:+d} e' if ref else 'Referencia histórica no disponible.',x0,617,11,AMBER)

def book_estimator_matrix(self,comparison, *, AMBER, BG, DIM, LINE, MUTED, SEA, TEXT, rect, rule, txt):
    from result_math import formula, comparison_number
    from result_inspector import result_method
    from textwrap import wrap
    s=self.s;a=comparison['anchor'];models=comparison['models'];x0=505;left=170;cw=(722-left)//len(models)
    state=a['epoch']+1 if a['epoch'] is not None else '—'
    txt(s,f"ID {a['id']} · Época {state} · {result_method(a['method'])}",x0,221,14,TEXT,'mono')
    txt(s,'Misma selección; cada modelo puede usar otros tramos para el radio.',x0,248,13,MUTED)
    rect(s,(x0,277,722,260),BG,5)
    for j,m in enumerate(models):
        x=x0+left+j*cw;cx=x+cw//2
        if m['principal']:rect(s,(x+3,280,cw-6,39),(41,67,64),4)
        title,subtitle={'legacy':('Anterior','0 V'),'general':('General','Por época'),'general_shared':('General','Radio común'),'general_weighted':('General','Ponderado')}[m['estimator']]
        txt(s,title,cx,282,14,SEA if m['principal'] else TEXT,'sans','center')
        txt(s,subtitle+(' · activo' if m['principal'] else ''),cx,300,11,SEA if m['principal'] else MUTED,'sans','center')
    txt(s,'Magnitud',x0+9,290,13,MUTED)
    entries=(('header_r','r_m',1e6,322),('header_ur','u_r_m',1e6,348),('header_q','q_C',1e19,374),('header_uq','u_q_C',1e19,400))
    for i,(token,key,scale,y) in enumerate(entries):
        if i%2==0:rect(s,(x0+3,y,716,25),(21,34,38),3)
        unc=key in ('u_r_m','u_q_C')
        formula(s,token,x0+9,y+3,12 if unc else 14,MUTED)
        for j,m in enumerate(models):
            x=x0+left+j*cw;v=m[key]
            value=comparison_number(v,scale,signed=key=='q_C',uncertainty=unc)
            provisional=key in ('r_m','q_C') and v is not None and not m['resolved']
            if provisional:value+='*'
            if m['principal']:rect(s,(x+3,y+1,cw-6,23),(28,48,47),3)
            color=AMBER if provisional else MUTED if v is None or unc else SEA if m['principal'] else TEXT
            txt(s,value,x+cw//2,y+(6 if unc else 4),12 if unc else 14,color,'mono','center')
    rule(s,(x0+9,430),(1218,430),LINE)
    for label,key,y in (('Tramos de la época','epoch_segments',437),('Tramos para el radio','radius_segments',459)):
        txt(s,label,x0+9,y,12,MUTED)
        for j,m in enumerate(models):txt(s,str(len(m[key])),x0+left+j*cw+cw//2,y,13,TEXT,'mono','center')
    rule(s,(x0+9,481),(1218,481),LINE)
    txt(s,'Reconstrucción',x0+9,489,12,MUTED)
    for j,m in enumerate(models):
        cx=x0+left+j*cw+cw//2
        for k,line in enumerate(wrap(m['status'],width=23,break_long_words=True)[:3]):
            txt(s,line,cx,489+k*14,11,SEA if m['resolved'] else AMBER if m['r_m'] is not None or m['q_C'] is not None else MUTED,'sans','center')
    shared=next((m['shared_epoch_segments'] for m in models if m['estimator']=='general_shared'),None)
    txt(s,f'Radio común: ajuste conjunto de {len(shared)} épocas.' if shared else 'Radio común: ajuste independiente en este registro.',x0,546,12,MUTED)
    txt(s,'— No disponible; incertidumbre histórica no calculada aquí · * Provisional.',x0,564,11,MUTED)
    txt(s,'Comparación descriptiva de datos correlacionados; no modifica la sesión.',x0,581,11,MUTED)
    txt(s,'CSV: diagnósticos y procedencia de todos los tramos.',x0,598,11,DIM)

def book_estimator_compare(self,comparison, *, AMBER, DIM, MUTED, SEA, TEXT, rect, txt):
    s=self.s;a=comparison['anchor']
    wide=self.book_tab in ('results','charges')
    if wide:return self.book_estimator_matrix(comparison)
    x0=620;rx=864;qx=1050
    state=a['epoch']+1 if a['epoch'] is not None else '—'
    from result_inspector import result_method
    txt(s,f"ID {a['id']} · Época {state} · {result_method(a['method'])}",x0,221,14,TEXT,'mono')
    txt(s,'Misma selección; cada estimador puede usar otros tramos para r.',x0,248,13,MUTED)
    for label,x in [('Modelo',x0),('r (µm)',rx),('q (10⁻¹⁹ C)',qx)]:txt(s,label,x,278,12,MUTED,'mono')
    def value(v,scale):return '—' if v is None else f'{v*scale:.4g}'
    for j,m in enumerate(comparison['models']):
        y=303+j*(55 if len(comparison['models'])==4 else 75)
        if m['principal']:rect(s,(x0-7,y-4,1237-(x0-7),51 if len(comparison['models'])==4 else 69),(45,67,66),4)
        label=ESTIMATOR_LABELS[m['estimator']]+(' · principal' if m['principal'] else '')
        txt(s,label,x0,y,13,SEA if m['principal'] else TEXT)
        for k,u,x,scale in [('r_m','u_r_m',rx,1e6),('q_C','u_q_C',qx,1e19)]:
            txt(s,value(m[k],scale)+('*' if m[k] is not None and not m['resolved'] else ''),x,y,15,TEXT,'mono')
            txt(s,'u: '+value(m[u],scale),x,y+20,12,MUTED,'mono')
        txt(s,m['status'],x0,y+20,12,SEA if m['resolved'] else AMBER)
        detail=f"Época: {len(m['epoch_segments'])} tramos · Radio: {len(m['radius_segments'])} tramos"
        if m['shared_epoch_segments']:detail+=f" / {len(m['shared_epoch_segments'])} épocas"
        elif m['estimator']=='general_shared':detail+=' · ajuste independiente'
        txt(s,detail,x0,y+40,12,MUTED)
    txt(s,'* Provisional. u histórica no calculada aquí; no equivale a u residual.',x0,534,12,MUTED)
    txt(s,'Comparación descriptiva: datos correlacionados; no modifica la sesión.',x0,553,12,MUTED)
    txt(s,'CSV: diagnósticos y procedencia de todos los tramos.',x0,572,12,DIM)

def book_force_plot(self,data, *, AMBER, BG, LINE, MUTED, SEA, TEXT, draw, rect, rule, txt):
    from result_math import formula, quantity
    from result_inspector import fit_parameters
    s=self.s;x,y,w,h=570,306,640,166
    a,b,c,d=plot_bounds(data['points'],data['line'],False)
    if len(data['means'])==1 and not (data.get('kind')=='velocity' and data.get('result',{}).get('shared_epoch_tramos') and data['line'] and data['line'][0][0]!=data['line'][-1][0]):a-=.5;b=a+1
    # Give points on the outermost voltages room inside the plot.
    pad=(b-a)*.025;a-=pad;b+=pad
    def xy(v,f):return round(x+(v-a)/(b-a)*w),round(y+h-(f-c)/(d-c)*h)
    rect(s,(x,y,w,h),BG,3)
    from book_interaction import ticks
    for v in ticks(a,b):
        xx=xy(v,c)[0];rule(s,(xx,y),(xx,y+h),(42,61,64) if v else LINE);txt(s,f'{v:.4g}',xx,y+h+4,11,MUTED,'mono','center')
    for f in ticks(c,d):
        yy=xy(a,f)[1];rule(s,(x,yy),(x+w,yy),(42,61,64) if f else LINE);txt(s,f'{f:.4g}',x-8,yy-6,11,MUTED,'mono','right')
    isv=data.get('kind')=='velocity'
    formula(s,'vy_axis' if isv else 'force_axis',x,y-19,13,MUTED)
    formula(s,'voltage_axis',x+w//2,y+h+17,12,MUTED,'center')
    if data['line']:
        if s is None:rule(s,xy(*data['line'][0]),xy(*data['line'][-1]),AMBER)
        else:draw.line(s,AMBER,xy(*data['line'][0]),xy(*data['line'][-1]),2)
    for point in display_points(data['points']):draw.circle(s,SEA,xy(*point),3)
    for point in data['means']:draw.circle(s,TEXT,xy(*point),4,1)
    fit=data.get('fit') or {};shared=data.get('result',{}).get('shared_epoch_tramos');params=fit_parameters(data)
    if params is not None:
        formula(s,'fit',1210,y-21,15,SEA,'right')
        slope,intercept=params
        # Mark the fitted intercept only when inside the plotted interval.
        if a<=0<=b and c<=intercept<=d and s is not None:
            xx,yy=xy(0,intercept);draw.circle(s,AMBER,(xx,yy),5,1)
            formula(s,'legend_b',xx+9 if xx<x+w-18 else xx-9,yy+5 if yy<y+h-20 else yy-19,12,AMBER,'left' if xx<x+w-18 else 'right')
    elif data['line'] and not isv:formula(s,'force_fit',1210,y-21,15,SEA,'right')
    txt(s,f"{data['count']} tramos · {len(data['means'])} voltajes"+(f" · {len(shared)} épocas" if shared else ''),505,502,11,MUTED)
    if s is not None:
        draw.circle(s,SEA,(935,508),3);txt(s,'Datos',944,501,11,MUTED)
        if data['line']:draw.line(s,AMBER,(995,508),(1013,508),2);txt(s,'Ajuste',1020,501,11,MUTED)
        draw.circle(s,TEXT,(1091,508),4,1);txt(s,'Media por voltaje',1101,501,11,MUTED)
    if params is not None:
        slope,intercept=params
        quantity(s,'b',f'{intercept:+.5g}','unit_v',505,517,14,SEA)
        formula(s,'rel_b',850,518,13,MUTED,'right')
        quantity(s,'a',f'{slope:+.5g}','unit_a',875,517,14,SEA)
        formula(s,'rel_q',1227,518,13,MUTED,'right')
    elif isv:
        intercept=fit.get('intercept_m_s')
        txt(s,'Pendiente no identificada' if intercept is not None else 'Sin ajuste identificable',875,519,12,MUTED)
        if intercept is not None:quantity(s,'b',f'{intercept*1e6:+.5g}','unit_v',505,517,14,SEA)
    elif fit:
        txt(s,f"Intercepto {fit['intercept_N']*1e15:+.3f} fN · RMS {fit['rms_N']*1e15:.3f} fN",505,519,12,SEA,'mono')

def book_force_plot_legacy(self,data, *, AMBER, BG, LINE, MUTED, SEA, TEXT, draw, rect, rule, txt):
    s=self.s;x,y,w,h=695,350,520,137
    a,b,c,d=plot_bounds(data['points'],data['line'],False)
    # For a single voltage center the observed points in the graph.
    if len(data['means'])==1 and not (data.get('kind')=='velocity' and data.get('result',{}).get('shared_epoch_tramos') and data['line'] and data['line'][0][0]!=data['line'][-1][0]):a-=.5;b=a+1
    def xy(v,f):return round(x+(v-a)/(b-a)*w),round(y+h-(f-c)/(d-c)*h)
    rect(s,(x,y,w,h),BG,3)
    from book_interaction import ticks
    for v in ticks(a,b):
        xx=xy(v,c)[0];rule(s,(xx,y),(xx,y+h),LINE);txt(s,f'{v:.4g}',xx,y+h+5,11,MUTED,'mono','center')
    for f in ticks(c,d):
        yy=xy(a,f)[1];rule(s,(x,yy),(x+w,yy),LINE);txt(s,f'{f:.4g}',x-8,yy-6,11,MUTED,'mono','right')
    txt(s,'Velocidad (µm/s)' if data.get('kind')=='velocity' else 'F reconstruida (fN)',x,y-17,11,MUTED)
    txt(s,'Voltaje aplicado (V)',x+w//2,y+h+20,11,MUTED,'sans','center')
    if data['line']:rule(s,xy(*data['line'][0]),xy(*data['line'][-1]),AMBER)
    for p in display_points(data['points']):draw.circle(s,SEA,xy(*p),2)
    for p in data['means']:draw.circle(s,TEXT,xy(*p),4,1)
    fit=data['fit']
    shared=data.get('result',{}).get('shared_epoch_tramos')
    info=f"{data['count']} tramos de esta época · {len(shared)} épocas en ajuste común" if shared else f"{data['count']} tramos · {len(data['means'])} voltajes · turquesa: datos · aro: media"
    txt(s,info,620,520,12,MUTED)
    if data.get('kind')=='velocity':
        from session_reconstruction import ORIGIN
        rr=data['result'];ur=rr['u_r_m'];uq=rr['u_q_C']
        status=rr['status']+(' · radio común' if shared else '')+' · '+ORIGIN.get(fit.get('origin'),'Sin ajuste')
        if 'incompatible_intercepts_screen' in fit.get('flags',[]):status='Revisar · interceptos discordantes'
        elif rr['diagnostic'].startswith('Radio independiente:'):status=rr['diagnostic']
        txt(s,status+(' · provisional' if rr['q_C'] is None and fit else ''),620,542,13,SEA if rr['q_C'] is not None else AMBER)
        if ur is not None and uq is not None:
            txt(s,f'u(r)={ur*1e6:.3g} µm · u(q)={uq*1e19:.3g} × 10⁻¹⁹ C · condicional',620,562,12,MUTED)
        else:txt(s,rr['diagnostic'] or 'Sin incertidumbre estimable; no entra en Cuantización.',620,562,12,MUTED)
    else:txt(s,f"Intercepto {fit['intercept_N']*1e15:+.3f} fN · RMS {fit['rms_N']*1e15:.3f} fN" if fit else 'Faltan voltajes distintos para ajustar la carga.',620,542,13,SEA)

def book_quantization(self,res,tracked, *, AMBER, BG, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, rule, txt):
    s=self.s;l=self.lab;x=900
    pool=self.fit_measurements(res)
    counts=result_counts(l.readings,res,tracked,pool)
    # Cache the costly uncertainty reconstruction; moving the proposal slider
    # must not reprocess the original trajectories or change the fit pool.
    ids=tuple(self.reading_selection.ids(l))
    key=(l,ids,l.track_excluded(),len(l.readings),len(l.tracks.rows),len(l.events),l.gap,l.reconstruction_mode,getattr(l.tracks,'by_observation',False),
         tuple((r['id'],r['epoch'],r['method'],r['q_C'],r.get('r_m'),r.get('u_q_C'),r.get('reconstruction_status')) for r in pool))
    cached=getattr(self,'quant_cache',None)
    if cached is None or cached[0]!=key:
        measured=[r for r in pool if r['q_C'] is not None and r['q_C']!=0]
        observed=observations(l,measured,reading_ids=ids)
        from fourier_validation import grouped_input
        cached=(key,charge_pool(pool),resolved_charges(observed),grouped_input(observed,getattr(l.tracks,'by_observation',False)),grouped_input(observed,getattr(l.tracks,'by_observation',False),True))
        self.quant_cache=cached
    _,charges,resolved,eligible,all_rows=cached
    self.fourier_input=all_rows if getattr(self,'fourier_all',False) else eligible
    candidate=l.candidate
    diag=quant_diagnostics(resolved,candidate)
    mode=getattr(self,'quant_mode','distribution')
    from result_math import formula, quantity
    from quantization_layout import panel_values, format_charge_number
    import math
    # 68/32, with the same logical 1280x720 canvas and native render scaling.
    x=878; right=1228; width=right-x
    rect(s,(27,170,822,470),PANEL,9);rect(s,(866,170,384,470),PANEL,9)
    txt(s,'Cuantización de la carga',46,184,23,TEXT,'serif')
    count_label=f'{len(charges)} cargas · {len(resolved)} aptas'
    if l.reconstruction_mode=='general_shared':count_label+=' · Una por gota'
    txt(s,count_label,46,219,14,SEA,'mono')
    # Keep the approved guided/exposition layout unchanged.
    fourier_enabled=not self.live.active and getattr(self,'guided_demo',None) is None and getattr(self,'action_clock',None) is None
    tabs=(('distribution','Distribución'),('histogram','Histograma'),('residuals','Residuos'))
    if fourier_enabled:tabs+=(('fourier','Fourier'),)
    elif mode in ('fourier','differences','absolute'):mode='distribution'
    stride=197 if fourier_enabled else 154
    rect(s,(43,246,stride*len(tabs)+6,36),BG,5)
    for j,(v,label) in enumerate(tabs):
        self.button('quant_'+v,label,46+j*stride,249,stride-4,30,'segment_on' if mode==v or (v=='fourier' and mode in ('differences','absolute')) else 'segment')
    if mode=='histogram':
        n=getattr(self,'quant_bins',None)
        self.button('quant_bins','Intervalos: '+(str(n) if n else 'Auto'),525,216 if fourier_enabled else 249,300,26 if fourier_enabled else 30)
    if mode in ('fourier','differences','absolute'):
        self.book_fourier(self.fourier_input[0] if getattr(self,'fourier_all',False) else resolved,candidate,mode)
        return
    if mode=='uncertainties' and self.live.active:
        self.book_uncertainties_plot(resolved)
    else:self.book_quant_plot(charges,diag,candidate,mode)
    txt(s,'Separación de carga',x,184,22,TEXT,'serif')
    txt(s,'Propuesta manual' if self.fit=='Propuesta manual' else 'Estimación experimental',x,220,13,MUTED)
    if candidate is not None and candidate>0 and math.isfinite(candidate):
        quantity(s,'quant_delta',format_charge_number(candidate*1e19),'unit_q',x,241,22,SEA)
    else:txt(s,'Sin estimación',x,241,21,AMBER,'serif')
    rule(s,(x,278),(right,278),LINE)
    txt(s,'Ajuste de cuantización',x,289,15,TEXT)
    formula(s,'quant_relation',x,310,17,MUTED)
    self.spacing_limit=max(charges,default=0.)*1e-19
    if self.spacing_limit:
        self.slider('candidate','Propuesta manual',min(1.,(candidate or 0.)/self.spacing_limit),x,338,width,'')
    self.button('fit','Ajustar separación',x,382,width,36,'primary',center_label=True)
    txt(s,'Diagnóstico del ajuste',x,433,15,TEXT)
    used,levels,chi,gcd,floor=panel_values(resolved,diag)
    for j,(label,value) in enumerate((('Cargas',str(used)),('Niveles',levels),('chi',chi))):
        cx=x+j*116
        if label=='chi':formula(s,'quant_chi',cx,458,12,MUTED)
        else:txt(s,label,cx,458,12,MUTED)
        txt(s,value,cx,476,20,TEXT,'serif')
    # Both items share the same physical scale, made explicit on this line.
    txt(s,'MCD '+gcd+' · Resolución',x,510,12,MUTED)
    if floor=='—':txt(s,floor,right,510,12,MUTED,'mono','right')
    else:
        from result_math import math_line
        math_line(s,[('n',floor),('m','unit_q')],right,507,12,MUTED,'right')
    floor_value=diag['floor']
    if candidate and floor_value is not None and candidate*1e19<floor_value:
        txt(s,'Propuesta por debajo del piso de resolución.',x,533,12,AMBER)
    elif diag['half'] is True:
        txt(s,'Ambigüedad de submúltiplos',x,530,13,AMBER)
        formula(s,'quant_half',x,548,11,MUTED)
    elif diag['half'] is False:
        txt(s,'Δ/2 bajo el piso de resolución.',x,533,12,MUTED)
    elif not candidate and self.fit:
        # Preserve a useful failure diagnostic without running into export buttons.
        import textwrap
        for j,line in enumerate(textwrap.wrap(str(self.fit),44)[:2]):
            txt(s,line,x,530+j*15,11,AMBER)
    else:txt(s,'Ajusta una separación para el diagnóstico.',x,533,12,MUTED)
    txt(s,'Compatibilidad discreta; no demuestra el valor de e.',x,568,11,DIM)
    runner=getattr(self,'action_runner',None);current=getattr(runner,'current',None)
    if self.live.active and (mode=='uncertainties' or (current is not None and current.spec.id=='A27')):
        self.button('quant_uncertainties','Incertidumbres',x,590,width,34,'on' if mode=='uncertainties' else 'normal')
    else:
        self.button('export_figure','Exportar figura',x,590,171,34,center_label=True,disabled=self.live.active)
        self.button('export','Exportar CSV',x+179,590,171,34,'primary',center_label=True,disabled=self.live.active)

def fourier_result(self,resolved):
    from fourier_spacing import spectrum, view_options
    rows=tuple(resolved);window=getattr(self,'fourier_window',(0,10))
    opts=view_options(getattr(self,'quant_mode','fourier'),window,getattr(self,'fourier_bounds',None),getattr(self,'fourier_all',False))
    key=(rows,window,tuple(opts.items()))
    cached=getattr(self,'fourier_cache',None)
    if cached is None or cached[0]!=key:
        cached=(key,spectrum(rows,**opts) if window==(0,10) else spectrum(rows,window,**opts));self.fourier_cache=cached
    return cached[1]

def fourier_validation_key(self,grouped):
    from fourier_spacing import view_options
    window=getattr(self,'fourier_window',(0,10))
    return (self.lab,grouped,window,tuple(view_options(getattr(self,'quant_mode','fourier'),window,getattr(self,'fourier_bounds',None),getattr(self,'fourier_all',False)).items()))

def fourier_control(self,key):
    if (self.page!='book' or self.book_tab!='quantization' or self.modal or self.live.active
            or getattr(self,'guided_demo',None) is not None or getattr(self,'action_clock',None) is not None
            or getattr(self,'quant_mode','distribution') not in ('fourier','differences','absolute')):return
    from fourier_validation import ValidationJob
    from fourier_spacing import view_options
    job=getattr(self,'fourier_job',None)
    a,b=getattr(self,'fourier_window',(0,10))
    if key.startswith('fourier_anim_'):
        from fourier_sweep import current
        state=current(self);action=key[13:]
        if state is not None:state.action(action)
        return
    if key.startswith('fourier_build_'):
        from fourier_construction import visible
        state=getattr(self,'fourier_build',None)
        if state is not None and visible(self):state.action(key[14:])
        return
    if key in ('fourier_method_direct','fourier_method_sym','fourier_method_abs'):
        new={'fourier_method_direct':'fourier','fourier_method_sym':'differences','fourier_method_abs':'absolute'}[key]
        if new==self.quant_mode:return
        if (new=='absolute')!=(self.quant_mode=='absolute'):
            if job is not None:job.cancel()
            self.fourier_detail=False
            # The visualization is independent of the mathematical method.
            self.fourier_detail=getattr(self,'fourier_view','spectrum')=='validation'
        self.quant_mode=new;self.fourier_cursor=None;self.fourier_components=False;self.fourier_visible_components=('mod',)
        return
    if key in ('fourier_view_spectrum','fourier_view_compare','fourier_view_plane','fourier_view_construction','fourier_view_validation','fourier_view_sweep','fourier_view_pair'):
        self.fourier_view=key.rsplit('_',1)[1];self.fourier_detail=self.fourier_view=='validation';return
    if key in ('fourier_axis','fourier_axis_f','fourier_axis_delta'):
        self.fourier_delta_axis=(not getattr(self,'fourier_delta_axis',False) if key=='fourier_axis' else key=='fourier_axis_delta');return
    if key.startswith('fourier_peak_'):
        from fourier_sweep import current,Sweep,PeakPair
        state=current(self)
        cached=getattr(self,'fourier_cache',None)
        if cached:
            peaks=cached[1]['peaks'];i=int(key.rsplit('_',1)[1])
            if 0<=i<len(peaks):
                f=peaks[i]['f'];self.fourier_cursor=f
                if isinstance(state,Sweep):state.seek_frequency(f)
                elif isinstance(state,PeakPair):state.select(state.target,f)
        return
    if key=='fourier_edit':
        bounds=getattr(self,'fourier_bounds',None)
        cached=getattr(self,'fourier_cache',None)
        if bounds is None and cached:bounds=cached[1].get('bounds')
        self.fourier_draft=' '.join(format(v,'.8g') for v in bounds) if bounds else ''
        return
    if key=='fourier_filter':
        if job is not None:job.cancel()
        self.fourier_all=not getattr(self,'fourier_all',False);self.fourier_detail=False;self.fourier_view='spectrum'
        return
    if key.startswith('fourier_component_') or key=='fourier_components':
        from fourier_display import visible_components,toggle_component
        if self.quant_mode!='absolute' or getattr(self,'fourier_view','spectrum')!='spectrum':return
        current=visible_components(self)
        selected=toggle_component(current,key.rsplit('_',1)[1]) if key!='fourier_components' else (('mod',) if current!=('mod',) else ('re','im'))
        self.fourier_visible_components=selected
        self.fourier_components=selected!=('mod',)
        return
    if key=='fourier_detail':self.fourier_detail=not getattr(self,'fourier_detail',False);self.fourier_view='validation' if self.fourier_detail else 'spectrum';return
    if key=='fourier_validate':
        if job is not None and not job.done.is_set():job.cancel();return
        grouped=getattr(self,'fourier_input',None)
        if grouped is None:return
        rows,labels,unknown=grouped
        if self.fourier_result(rows).get('estimate') is None:return
        self.fourier_job=ValidationJob(self.fourier_validation_key(grouped),rows,labels,unknown,(a,b),**view_options(getattr(self,'quant_mode','fourier'),(a,b),getattr(self,'fourier_bounds',None),getattr(self,'fourier_all',False)))
        self.fourier_detail=True;self.fourier_view='validation'
        return
    windows={'fourier_lo_down':(max(0,a-1),b),'fourier_lo_up':(min(b-1,a+1),b),
             'fourier_hi_down':(a,max(a+1,b-1)),'fourier_hi_up':(a,min(10,b+1)),
             'fourier_auto':(0,10)}
    if key in windows and (windows[key]!=(a,b) or (key=='fourier_auto' and getattr(self,'fourier_bounds',None) is not None)):
        if job is not None:job.cancel()
        if key=='fourier_auto':self.fourier_bounds=None
        self.fourier_window=windows[key];self.fourier_detail=False;self.fourier_view='spectrum'

def book_fourier(self,resolved,candidate,mode, *, AMBER, BG, DIM, LINE, MUTED, SEA, TEXT, draw, rect, rule, txt):
    from fourier_explorer import (axis_interval,axis_value,selected_frequency,complex_at,comparison,pixel_buckets)
    from book_interaction import ticks
    import textwrap
    data=self.fourier_result(resolved);s=self.s
    absolute=mode=='absolute';diff=mode=='differences';rows=data['rows'];peaks=data['peaks'];estimate=data.get('estimate')
    grouped=getattr(self,'fourier_input',None);job=getattr(self,'fourier_job',None)
    include_all=getattr(self,'fourier_all',False);delta_axis=getattr(self,'fourier_delta_axis',False)
    view=getattr(self,'fourier_view','validation' if getattr(self,'fourier_detail',False) else 'spectrum')
    from fourier_display import visible_components, axis_buttons
    detail=view=='validation';show_components=absolute and view=='spectrum'
    selected=visible_components(self) if show_components else ('mod',)
    components=show_components and any(k in selected for k in ('re','im'))
    valid=None;busy=False;job_error=None
    if grouped is not None and job is not None:
        busy=not job.done.is_set() and not job.stop.is_set()
        if job.key!=self.fourier_validation_key(grouped):
            if busy:job.cancel()
            busy=False
        elif job.done.is_set() and not job.stop.is_set():valid=job.result;job_error=job.error
    # A cursor belongs to this data/method/session, not to an old selection.
    owner=getattr(self,'fourier_cursor_owner',None)
    if owner is None or owner[0] is not data or owner[1]!=mode or owner[2] is not getattr(self,'lab',None):
        self.fourier_cursor=None;self.fourier_cursor_owner=(data,mode,getattr(self,'lab',None))
    f=selected_frequency(data,getattr(self,'fourier_cursor',None));self.fourier_cursor=f
    if view in ('sweep','pair') and f is not None:
        from fourier_sweep import Sweep,PeakPair
        owner=getattr(self,'fourier_anim_owner',None)
        if owner is None or owner[0] is not self.lab or owner[1] is not data or owner[2:]!=(mode,include_all,view):
            old=getattr(self,'fourier_anim',None)
            if old is not None:old.playing=False
            labels=grouped[1] if grouped and tuple(resolved)==tuple(grouped[0]) and not grouped[2] else None
            self.fourier_anim=(Sweep if view=='sweep' else PeakPair)(resolved,data,mode,include_all,labels)
            self.fourier_anim_owner=(self.lab,data,mode,include_all,view)
        if view=='sweep':f=self.fourier_anim.frequency;self.fourier_cursor=f
    z=(self.fourier_anim.vector() if view=='sweep' else complex_at(resolved,f,mode,include_all)) if f is not None else None
    self.fourier_plot_bounds=data.get('bounds') if rows else None
    violet=(189,168,229);blue=(136,192,215)
    for j,(k,label) in enumerate((('spectrum','Espectro'),('compare','Comparación'),('plane','Plano complejo'),('construction','Construcción'),('sweep','Barrido'),('pair','Picos A/B'),('validation','Validación'))):
        self.button('fourier_view_'+k,label,46+j*112,286,108,28,'segment_on' if view==k else 'segment',center_label=True)
    # Larger plot, with true data scales and a shared cursor.
    x,y,w,h=84,347,738,216
    if view in ('sweep','pair'):
        self.book_fourier_animation(data,f,delta_axis,view)
    elif view=='construction':
        self.book_fourier_construction(resolved,mode,include_all,grouped,data,f,delta_axis)
    elif view=='plane':
        rect(s,(46,323,786,249),BG,5)
        txt(s,'Vector complejo a frecuencia fija',60,329,14,TEXT)
        axis_buttons(self,delta_axis,603,319,219,24)
        if z is not None:
            # Isotropic auto magnification of the resultant (not unit phasors).
            limit=min(1.,max(.01,abs(z)*1.25));cx,cy,r=280,455,99
            def point(a,b):return round(cx+r*a/limit),round(cy-r*b/limit)
            for t in (-1.,-.5,0,.5,1.):
                xx=round(cx+r*t);yy=round(cy-r*t)
                rule(s,(xx,cy-r),(xx,cy+r),LINE);rule(s,(cx-r,yy),(cx+r,yy),LINE)
                if t!=0:txt(s,f'{limit*t:.3g}',xx,cy+r+4,10,MUTED,'mono','center');txt(s,f'{limit*t:.3g}',cx-r-7,yy-5,10,MUTED,'mono','right')
            rule(s,(cx-r,cy),(cx+r,cy),MUTED);rule(s,(cx,cy-r),(cx,cy+r),MUTED)
            txt(s,'Re',cx+r+8,cy-6,12,SEA);txt(s,'Im',cx+6,cy-r-13,12,violet)
            px,py=point(z.real,z.imag)
            rule(s,(cx,cy),(px,cy),SEA);rule(s,(px,cy),(px,py),violet)
            rule(s,(cx,cy),(px,py),AMBER);draw.circle(s,AMBER,(px,py),5);draw.circle(s,MUTED,(cx,cy),3)
            txt(s,'Escala de ejes: ±'+f'{limit:.4g}',475,351,13,MUTED)
            txt(s,'Re',475,382,13,SEA);txt(s,f'{z.real:+.7f}',565,377,20,SEA,'mono')
            txt(s,'Im',475,418,13,violet);txt(s,f'{z.imag:+.7f}',565,413,20,violet,'mono')
            txt(s,'Módulo',475,454,13,AMBER);txt(s,f'{abs(z):.7f}',565,449,20,AMBER,'mono')
            phase=math.degrees(math.atan2(z.imag,z.real)) if abs(z)>1e-15 else None
            txt(s,'Fase: '+(f'{phase:+.3f}°' if phase is not None else 'indefinida'),475,490,14,TEXT)
            txt(s,'Simétrico: Im = 0 por conjugación.' if diff else 'H: exponente positivo.' if absolute else 'F: exponente negativo.',475,518,12,MUTED)
            txt(s,'Turquesa Re · violeta Im · dorado módulo',475,541,11,MUTED)
        else:txt(s,'No hay un espectro disponible.',65,408,17,MUTED)
        if f is not None and hasattr(self,'slider'):
            lo,hi=axis_interval(data['bounds'],delta_axis);v=axis_value(f,delta_axis)
            self.slider('fourier_cursor','Cursor Δ' if delta_axis else 'Cursor f',(v-lo)/(hi-lo),60,575,760,f'{v:.6g}')
    else:
        plot_diff=diff and not detail and view!='compare'
        title='Comparación · misma banda y cargas' if view=='compare' else ('Controles: |H|' if absolute else 'Controles: |F|') if detail else 'Diferencias absolutas H(f)' if show_components else 'Diferencias absolutas |H(f)|' if absolute else 'Coherencia simétrica D(f)' if diff else 'Amplitud directa |F(f)|'
        txt(s,title,46,323,14,TEXT)
        if show_components:
            for j,(k,label,col) in enumerate((('mod','|H|',AMBER),('re','Re',SEA),('im','Im',violet))):
                bx=609+j*72
                self.button('fourier_component_'+k,label,bx,319,68,24,'on' if k in selected else 'normal',center_label=True)
                if k in selected:rule(s,(bx+6,338),(bx+62,338),col)
        rect(s,(x,y,w,h),BG,5)
        if rows:
            if view=='compare':
                c=getattr(self,'fourier_comparison_cache',None)
                if c is None or c[0] is not data or c[1]!=mode:
                    c=(data,mode,comparison(data,resolved,mode,include_all));self.fourier_comparison_cache=c
                curves=[(label,series,col) for (label,series),col in zip(c[2],(SEA,blue,violet))]
            elif show_components:
                all_curves={'mod':('|H|',tuple((r[0],r[1]) for r in rows),AMBER),'re':('Re H',tuple((r[0],r[2]) for r in rows),SEA),'im':('Im H',data['imaginary_rows'],violet)}
                curves=[all_curves[k] for k in selected]
            else:curves=[('Observado',tuple((r[0],r[2 if plot_diff else 1]) for r in rows),SEA)]
            if detail and valid:
                for name,label,col in (('continuous','Continuo',MUTED),('discrete','Discreto',violet)):
                    curves.append((label,tuple((a,b) for a,b,_ in valid['controls'][name]['example']['rows']),col))
            low,high=axis_interval(data['bounds'],delta_axis)
            values=[a for _,series,_ in curves for fr,a in series if data['bounds'][0]<=fr<=data['bounds'][1]]
            top=max(.05,min(1.,max(values,default=1.)*1.10));bottom=0.
            if components:
                top=max(.05,min(1.,max((abs(a) for a in values),default=1.)*1.1));bottom=-top
            elif plot_diff or view=='compare':bottom=min(0.,min(values,default=0.)*1.10)
            def xx(fr):return round(x+w*(axis_value(fr,delta_axis)-low)/(high-low))
            def yy(a):return round(y+h*(top-max(bottom,min(top,a)))/(top-bottom))
            for val in ticks(low,high):
                if low<=val<=high:
                    xp=round(x+w*(val-low)/(high-low));rule(s,(xp,y),(xp,y+h),LINE);txt(s,f'{val:.4g}',xp,y+h+4,10,MUTED,'mono','center')
            for i in range(5):
                a=bottom+(top-bottom)*i/4;yp=yy(a);rule(s,(x,yp),(x+w,yp),LINE);txt(s,f'{a:.3g}',x-8,yp-6,10,MUTED,'mono','right')
            if bottom<0:rule(s,(x,yy(0)),(x+w,yy(0)),MUTED)
            for label,series,col in curves:
                points=pixel_buckets((xx(fr),yy(a)) for fr,a in series if data['bounds'][0]<=fr<=data['bounds'][1]);last=None
                for xp,a,b,end in points:
                    if last is not None:rule(s,last,(xp,end),col)
                    if a!=b:rule(s,(xp,a),(xp,b),col)
                    last=(xp,end)
            for i,p in enumerate(peaks[:4]):
                xp=xx(p['f'])
                if show_components:
                    for k in selected:
                        pv={'mod':p['amplitude'],'re':p['difference'],'im':p.get('imaginary',0.)}[k]
                        draw.circle(s,MUTED,(xp,yy(pv)),3)
                else:draw.circle(s,MUTED,(xp,yy(p['difference'] if plot_diff else p['amplitude'])),3)
            if z is not None and not detail:
                xp=xx(f);rule(s,(xp,y),(xp,y+h),AMBER)
                if show_components:
                    for k,val,col in (('mod',abs(z),AMBER),('re',z.real,SEA),('im',z.imag,violet)):
                        if k in selected:draw.circle(s,col,(xp,yy(val)),4)
                else:draw.circle(s,AMBER,(xp,yy(z.real if diff else abs(z))),4)
                if hasattr(self,'zone'):self.zone(('slider','fourier_cursor',x,w),(x,y,w,h))
            if view=='compare' or detail:
                for i,(label,_,col) in enumerate(curves):txt(s,label,414+i*131,329,11,col)
        else:txt(s,'Espectro no disponible.',x+20,y+80,16,MUTED)
        txt(s,'Separación Δ · 10⁻¹⁹ C' if delta_axis else 'Frecuencia f · 10¹⁹ C⁻¹',x+w//2,582,12,MUTED,'sans','center')
        if rows:
            txt(s,f'Mín: {low:.5g}',x,582,11,MUTED,'mono');txt(s,f'Máx: {high:.5g}',x+w,582,11,MUTED,'mono','right')
        if grouped is not None:
            a,b=getattr(self,'fourier_window',(0,10));free=getattr(self,'fourier_bounds',None)
            for cx,label,lower,upper,disable_lower,disable_upper in ((46,'f mínima','lo_down','lo_up',a==0,a>=b-1),(261,'f máxima','hi_down','hi_up',b<=a+1,b==10)):
                rect(s,(cx,605,205,25),BG,4)
                txt(s,label,cx+8,611,12,MUTED)
                for j,(key,sign,disabled) in enumerate(((lower,'−',disable_lower),(upper,'+',disable_upper))):
                    self.button('fourier_'+key,sign,cx+112+j*45,605,42,25,disabled=disabled or not (data.get('auto_bounds') or free),center_label=True)
            self.button('fourier_auto','Rango auto',476,605,124,25,disabled=(a,b)==(0,10) and free is None,center_label=True)
            axis_buttons(self,delta_axis,609,605,213,25)
    # The right side always distinguishes the original estimate from the cursor.
    x=884;right=1232
    txt(s,'Explorador espectral',x,184,22,TEXT,'serif')
    for j,(k,label,m) in enumerate((('direct','Directo','fourier'),('sym','Dif. simétricas','differences'),('abs','Dif. absolutas','absolute'))):
        self.button('fourier_method_'+k,label,x+j*118,214,112,27,'on' if mode==m else 'normal',center_label=True)
    txt(s,'Pico principal · 10⁻¹⁹ C',x,246,12,MUTED)
    txt(s,f'{estimate:.6g}' if estimate is not None else 'Sin estimación',x,263,23,SEA if estimate is not None else AMBER,'serif')
    txt(s,'Compatible: '+(f'{candidate*1e19:.6g}' if candidate and math.isfinite(candidate) else '—'),right,272,11,MUTED,'mono','right')
    rule(s,(x,295),(right,295),LINE)
    if detail:
        self.button('fourier_validate','Cancelar' if busy else 'Validar · 100 réplicas',x,303,348,28,'primary',center_label=True,disabled=not busy and estimate is None)
        if busy:txt(s,f'Progreso: {job.progress[0]}/{job.progress[1]}',x,342,14,SEA)
        elif valid:
            boot=valid['bootstrap'];txt(s,f"{valid['groups']} grupos · semilla {valid['seed']} · {valid['replicates']} réplicas",x,341,12,MUTED)
            if boot:
                c=boot['counts'];txt(s,f"Mismo pico ±10%: {c['near']}/{boot['attempts']}",x,360,13,SEA)
                txt(s,f"Mitad {c['half']} · doble {c['double']} · otros {c['other']} · sin {c['unresolved']}",x,376,11,MUTED)
                u=boot['near_sigma'];txt(s,'u condicional: '+(f'{u:.4g}' if u is not None else '—'),x,392,13,TEXT)
                if boot['near_p025'] is not None:txt(s,f"P2.5–P97.5: {boot['near_p025']:.4g} – {boot['near_p975']:.4g}",x,409,12,MUTED)
            else:txt(s,'Bootstrap no disponible: identidad insuficiente.',x,363,12,AMBER)
            for j,(name,label) in enumerate((('continuous','Continuo'),('discrete','Discreto'))):
                c=valid['controls'][name];amp=c['median_amplitude'];a='—' if amp is None else f'{amp:.3f}'
                txt(s,f"{label}: A med. {a} · ≥ obs. {c['at_least_observed']}/{valid['replicates']}",x,432+j*20,12,MUTED)
            txt(s,'Controles ilustrativos, no prueba ni p-valor.',x,473,11,AMBER)
            txt(s,'Gráfica: primera réplica de cada control.',x,489,11,DIM)
            txt(s,f"Resueltos: {valid['controls']['continuous']['summary']['successes']} continuo · {valid['controls']['discrete']['summary']['successes']} discreto",x,506,11,MUTED)
        elif job_error:
            for i,line in enumerate(textwrap.wrap(job_error,43)[:5]):txt(s,line,x,342+i*17,12,AMBER)
        else:txt(s,'Ejecuta la validación del pico principal.',x,342,12,MUTED)
    elif view=='pair' and f is not None:
        state=self.fourier_anim;target=state.target
        self.button('fourier_anim_target','Asignar a '+('A' if target==0 else 'B')+' · cambiar',x,303,348,24,'on',center_label=True)
        for i,p in enumerate(peaks[:4]):
            a=p['difference' if diff else 'amplitude'];label=f"{i+1}   Δ {p['delta']:.6g}    {a:.4f}"
            self.button(f'fourier_peak_{i}',label,x,331+i*23,348,21,'on' if state.frequencies[target]==p['f'] else 'normal',center_label=True)
        if not peaks:txt(s,'Sin máximos interiores; extremos de banda.',x,331,12,MUTED)
        elif len(peaks)==1:txt(s,'Un pico; B inicial en extremo de banda.',x,355,12,MUTED)
        for j,fr in enumerate(state.frequencies):
            txt(s,f"{'AB'[j]}: Δ={1/fr:.6g} · f={fr:.6g}",x,429+j*22,13,AMBER if j==target else TEXT,'mono')
        txt(s,'Misma muestra, mismo orden, mismos términos.',x,478,11,MUTED)
        if data['floor'] and any(1/fr<data['floor'] for fr in state.frequencies):txt(s,'Candidato bajo el piso · exploratorio.',x,497,11,AMBER)
    else:
        txt(s,'Picos · Δ / f / '+('D' if diff else '|H|' if absolute else '|F|'),x,303,12,MUTED)
        for i,p in enumerate(peaks[:4]):
            a=p['difference' if diff else 'amplitude'];label=f"{i+1}   {p['delta']:.5g}    {p['f']:.5g}    {a:.4f}"
            self.button(f'fourier_peak_{i}',label,x,319+i*23,348,21,'on' if f==p['f'] else 'normal',center_label=True)
        if not peaks:txt(s,'Sin máximos interiores.',x,325,13,MUTED)
        if z is not None:
            txt(s,f'Cursor Δ={1/f:.6g} · f={f:.6g}',x,416,13,AMBER,'mono')
            txt(s,f'Re {z.real:+.5f}  Im {z.imag:+.5f}',x,437,13,TEXT,'mono')
            txt(s,f'|z| {abs(z):.5f}  ·  {data["count"]} cargas',x,458,12,MUTED,'mono')
        txt(s,f"Piso Δ: {data['floor']:.4g} · {data['pairs']} pares" if data['floor'] is not None else 'Piso Δ: —',x,479,12,MUTED)
        status='Cursor bajo el piso; solo exploratorio.' if z is not None and data['floor'] and 1/f<data['floor'] else data['status']
        for i,line in enumerate(textwrap.wrap(status,49)[:1 if getattr(self,'fourier_draft',None) is not None else 2]):txt(s,line,x,497+i*13,11,AMBER)
    if getattr(self,'fourier_draft',None) is not None:
        txt(s,'Dos frecuencias · Enter aplica · Esc cancela',x,518,10,SEA)
    if grouped is not None:
        self.button('fourier_filter','Todas con u' if include_all else 'Solo |q| > 2u',x,531,348,24,center_label=True)
        draft=getattr(self,'fourier_draft',None)
        self.button('fourier_edit',('f: '+draft+' |') if draft is not None else 'Banda libre · f mín / f máx',x,560,348,25,'on' if draft is not None else 'normal',center_label=True)
    self.button('export_figure','Exportar vista / informe',x,596,348,32,'primary',center_label=True,disabled=not bool(rows))

def book_fourier_construction(self,resolved,mode,include_all,grouped,data,f,delta_axis, *, AMBER, BG, LINE, MUTED, SEA, TEXT, draw, rect, rule, txt):
    from fourier_construction import Construction
    from fourier_explorer import axis_interval,axis_value
    s=self.s;violet=(189,168,229)
    rect(s,(46,323,786,201),BG,5)
    if f is None:
        txt(s,'No hay espectro disponible para construir.',60,403,16,MUTED);return
    owner=getattr(self,'fourier_build_owner',None)
    if owner is None or owner[0] is not self.lab or owner[1] is not data or owner[2:]!=(mode,f,include_all):
        labels=grouped[1] if grouped and tuple(resolved)==tuple(grouped[0]) and not grouped[2] else None
        state=Construction(resolved,f,mode,include_all,labels)
        self.fourier_build=state;self.fourier_build_owner=(self.lab,data,mode,f,include_all)
    else:state=self.fourier_build
    k=state.k;n=state.total;z=state.partial(k);final=state.partial(n);trace=state.trace(k)
    # Fixed isotropic axes for this cursor (including all sampled final path).
    # Expand if a previously unsampled endpoint is larger; no clipped vector.
    maximum=max([abs(v) for _,v in state.trace(n)]+[abs(v) for _,v in trace]+[abs(state.partial(max(0,k-1))),.005])
    limit=min(1.,max(.01,maximum*1.12));cx,cy,r=223,428,72
    def point(v):return round(cx+r*v.real/limit),round(cy-r*v.imag/limit)
    txt(s,'Suma de fasores · escala ±'+f'{limit:.3g}',60,329,12,MUTED)
    from fourier_display import axis_buttons
    axis_buttons(self,delta_axis,603,323,219,24)
    for t in (-1.,-.5,0.,.5,1.):
        a=round(cx+r*t);b=round(cy-r*t);rule(s,(a,cy-r),(a,cy+r),LINE);rule(s,(cx-r,b),(cx+r,b),LINE)
    rule(s,(cx-r,cy),(cx+r,cy),MUTED);rule(s,(cx,cy-r),(cx,cy+r),MUTED)
    txt(s,'Re',cx+r+8,cy-7,12,SEA);txt(s,'Im',cx+6,cy-r-10,12,violet)
    for (_,a),(_,b) in zip(trace,trace[1:]):rule(s,point(a),point(b),SEA)
    px,py=point(z);rule(s,(cx,cy),(px,cy),SEA);rule(s,(px,cy),(px,py),violet);rule(s,(cx,cy),(px,py),AMBER)
    if k:
        prev=state.partial(k-1);a,b=point(prev),point(z);rule(s,a,b,(224,239,229));draw.circle(s,AMBER,b,4)
    draw.circle(s,MUTED,(cx,cy),2)
    txt(s,'Trayectoria por bloques' if k>180 else 'Trayectoria término a término',60,505,11,MUTED)
    # An unscaled unit phasor stays visible even for thousands of terms.
    ux,uy,ur=353,428,29
    for t in range(32):
        a=math.tau*t/32;b=math.tau*(t+1)/32
        rule(s,(round(ux+ur*math.cos(a)),round(uy+ur*math.sin(a))),(round(ux+ur*math.cos(b)),round(uy+ur*math.sin(b))),LINE)
    rule(s,(ux-ur,uy),(ux+ur,uy),LINE);rule(s,(ux,uy-ur),(ux,uy+ur),LINE)
    txt(s,'Fasor unitario',ux,uy+ur+6,10,MUTED,'sans','center')
    txt(s,'Contribución actual',403,330,15,TEXT)
    term=state.term(k)
    if term:
        src,d,v=term
        tip=(round(ux+ur*v.real*n),round(uy-ur*v.imag*n))
        rule(s,(ux,uy),tip,SEA);draw.circle(s,SEA,tip,3)
        def label(item):return 'Gota '+str(item[3]) if item[3] is not None else 'Fila '+str(item[2]+1)
        txt(s,' / '.join(label(a) for a in src),403,351,13,MUTED)
        txt(s,' · '.join(f'Q={a[0]:.5g}' for a in src),403,370,13,SEA,'mono')
        txt(s,('Q' if mode=='fourier' else 'd')+f' = {d:+.6g} · 10⁻¹⁹ C',403,390,13,TEXT,'mono')
        txt(s,f'θ = {math.degrees(math.atan2(v.imag,v.real)):+.2f}° (mod 360°)',403,409,12,MUTED,'mono')
    else:txt(s,'Inicia la suma o avanza un término.',403,353,13,MUTED)
    txt(s,f'Re {z.real:+.6f}',403,434,16,SEA,'mono');txt(s,f'Im {z.imag:+.6f}',610,434,16,violet,'mono')
    txt(s,f'|Sₖ/M| {abs(z):.6f}',403,459,16,AMBER,'mono')
    txt(s,f'Final {final.real:+.5f}' if mode=='differences' else f'Módulo final {abs(final):.5f}',610,460,12,MUTED,'mono')
    txt(s,'Normalización fija: número total de términos M.',403,486,11,MUTED)
    txt(s,'Orden por |q|; conjugados alternos.' if mode=='differences' else 'Orden por |q|; pares por segundo índice.' if mode=='absolute' else 'Orden por |q|; exponente negativo.',403,503,11,MUTED)
    self.slider('fourier_build_progress','Términos acumulados',k/n,60,525,760,f'{k}/{n}')
    for j,(key,label,disabled) in enumerate((('reset','Reiniciar',k==0 and not state.playing),('prev','Anterior',k==0),('play','Pausa' if state.playing else 'Reproducir',False),('next','Siguiente',k==n),('end','Completar',k==n),('speed',f'×{state.speed:g}',False))):
        self.button('fourier_build_'+key,label,46+j*131,570,127,25,'primary' if key=='play' else 'normal',center_label=True,disabled=disabled)
    lo,hi=axis_interval(data['bounds'],delta_axis);v=axis_value(f,delta_axis)
    self.slider('fourier_cursor','Cursor Δ' if delta_axis else 'Cursor f',(v-lo)/(hi-lo),60,599,760,f'{v:.6g}')

def book_fourier_animation(self,data,f,delta_axis,view, *, AMBER, BG, LINE, MUTED, SEA, TEXT, draw, rect, rule, txt):
    from fourier_explorer import axis_interval,axis_value,pixel_buckets
    from book_interaction import ticks
    s=self.s;violet=(189,168,229);blue=(136,192,215)
    rect(s,(46,323,786,239),BG,5)
    if f is None:
        txt(s,'No hay espectro disponible.',60,408,16,MUTED);return
    state=self.fourier_anim
    def plane(cx,cy,r,limit,trace,z,col):
        def point(v):return round(cx+r*v.real/limit),round(cy-r*v.imag/limit)
        for t in (-1.,-.5,0.,.5,1.):
            a=round(cx+t*r);b=round(cy-t*r)
            rule(s,(a,cy-r),(a,cy+r),LINE if t else MUTED);rule(s,(cx-r,b),(cx+r,b),LINE if t else MUTED)
        txt(s,'Re',cx+r+5,cy-6,10,SEA);txt(s,'Im',cx+5,cy-r+3,10,violet)
        for (_,a),(_,b) in zip(trace,trace[1:]):rule(s,point(a),point(b),col)
        px,py=point(z);rule(s,(cx,cy),(px,cy),SEA);rule(s,(px,cy),(px,py),violet)
        rule(s,(cx,cy),(px,py),AMBER);draw.circle(s,AMBER,(px,py),4)
    if view=='sweep':
        z=state.vector();build=state.construction();trace=build.trace(build.total,100)
        txt(s,'Barrido de f creciente · fasores y suma',60,329,13,TEXT)
        # Unit phases: direct charges, or a bounded, deterministic set of pair terms.
        cx,cy,r=132,430,58
        draw.circle(s,LINE,(cx,cy),r,1);rule(s,(cx-r,cy),(cx+r,cy),LINE);rule(s,(cx,cy-r),(cx,cy+r),LINE)
        n=build.total;count=min(n,36)
        for j in range(count):
            k=1+j*(n-1)//max(1,count-1);v=build.term(k)[2]*n
            tip=(round(cx+r*v.real),round(cy-r*v.imag));rule(s,(cx,cy),tip,SEA);draw.circle(s,SEA,tip,2)
        txt(s,f'{count}/{n} fasores visibles',cx,499,10,MUTED,'mono','center')
        limit=max(.01,max(abs(v) for _,v in trace)*1.15,abs(z)*1.15)
        plane(302,430,58,limit,trace,z,blue)
        txt(s,f'Suma · escala ±{limit:.3g}',302,499,10,MUTED,'mono','center')
        # Whole precomputed spectrum in dim grey; reveal only crossed grid samples.
        x,y,w,h=430,355,384,140;lo,hi=axis_interval(state.bounds,delta_axis)
        vals=[v for _,v in state.series];bottom=min(0.,min(vals)*1.08);top=max(.05,max(vals)*1.08)
        def xx(fr):return round(x+w*(axis_value(fr,delta_axis)-lo)/(hi-lo))
        def yy(v):return round(y+h*(top-max(bottom,min(top,v)))/(top-bottom))
        for val in ticks(lo,hi):
            if lo<=val<=hi:
                xp=round(x+w*(val-lo)/(hi-lo));rule(s,(xp,y),(xp,y+h),LINE);txt(s,f'{val:.3g}',xp,y+h+3,9,MUTED,'mono','center')
        for j in range(3):
            v=bottom+(top-bottom)*j/2;yp=yy(v);rule(s,(x,yp),(x+w,yp),LINE);txt(s,f'{v:.2g}',x-5,yp-4,9,MUTED,'mono','right')
        value=z.real if state.mode=='differences' else abs(z)
        for series,col in ((state.series,LINE),(state.revealed()+((state.frequency,value),),SEA)):
            last=None
            for xp,a,b,end in pixel_buckets((xx(fr),yy(v)) for fr,v in series):
                if last is not None:rule(s,last,(xp,end),col)
                if a!=b:rule(s,(xp,a),(xp,b),col)
                last=(xp,end)
        xp=xx(state.frequency);rule(s,(xp,y),(xp,y+h),AMBER);draw.circle(s,AMBER,(xp,yy(value)),4)
        txt(s,'Δ · 10⁻¹⁹ C' if delta_axis else 'f · 10¹⁹ C⁻¹',622,513,10,MUTED,'sans','center')
        txt(s,f'Re {z.real:+.4f} · Im {z.imag:+.4f} · '+('D ' if state.mode=='differences' else '|z| ')+f'{value:.4f}',60,535,13,AMBER,'mono')
        self.slider('fourier_anim_progress','Barrido',state.progress,60,568,760,f'{state.progress*100:.1f}%')
    else:
        k=state.index();n=state.states[0].total;traces=state.traces();zs=state.vectors()
        limit=max(.01,1.12*max(abs(v) for a,tr in zip(state.states,traces) for _,v in (*tr,*a.trace(n,100), (k,a.partial(max(0,k-1))))))
        txt(s,f'Misma escala ±{limit:.4g} · {k}/{n} términos',60,329,13,MUTED)
        term=state.states[0].term(k)
        if term:
            src,d,_=term
            label=' / '.join('Gota '+str(item[3]) if item[3] is not None else 'Fila '+str(item[2]+1) for item in src)
            txt(s,f'{label} · '+('Q' if state.mode=='fourier' else 'd')+f'={d:+.5g}',820,329,11,MUTED,'mono','right')
        for j,(cx,z,tr,fr,col) in enumerate(zip((211,608),zs,traces,state.frequencies,(SEA,blue))):
            txt(s,f"{'AB'[j]} · "+(f"Δ={1/fr:.6g}" if delta_axis else f"f={fr:.6g}"),cx,349,14,AMBER,'mono','center')
            plane(cx,438,72,limit,tr,z,col)
            txt(s,f'Re {z.real:+.4f} · Im {z.imag:+.4f}',cx,519,11,TEXT,'mono','center')
            val=z.real if state.mode=='differences' else abs(z)
            txt(s,(('D final: ' if k==n else 'D parcial: ') if state.mode=='differences' else ('|z| final: ' if k==n else '|z| parcial: '))+f'{val:.5f}',cx,539,12,AMBER,'mono','center')
        self.slider('fourier_anim_progress','Términos sincronizados',state.progress,60,568,760,f'{k}/{n}')
    # Controls avoid slider hitbox (y=586..610), and stay above panel footer.
    controls=[('reset','Reiniciar'),('play','Pausar' if state.playing else 'Reproducir'),('end','Completar'),('speed',f'×{state.speed:g}')]
    if view=='pair':controls[1:1]=[('prev','Anterior')];controls.insert(3,('next','Siguiente'))
    stride=567//len(controls)
    for j,(key,label) in enumerate(controls):
        self.button('fourier_anim_'+key,label,46+j*stride,612,stride-4,22,'primary' if key=='play' else 'normal',center_label=True)
    from fourier_display import axis_buttons
    axis_buttons(self,delta_axis,619,612,213,22)

def book_uncertainties_plot(self, resolved, *, BG, LINE, MUTED, SEA, draw, rect, rule, txt):
    # Use the same accepted measurements and uncertainties as the separation fit.
    # Coordinates are |q| and u(q), not a confidence interval for e.
    s=self.s;x,y,w,h=105,326,725,226
    rect(s,(x,y,w,h),BG,4)
    if not resolved:
        txt(s,'No hay incertidumbres aptas para el ajuste.',x+20,y+95,16,MUTED);return
    from book_interaction import ticks
    xmax=max(q for q,u in resolved)*1.08;ymax=max(u for q,u in resolved)*1.12
    for q in ticks(0,xmax):
        xp=round(x+w*q/xmax);rule(s,(xp,y),(xp,y+h),LINE)
        txt(s,f'{q:.3g}',xp,y+h+5,11,MUTED,'mono','center')
    for u in ticks(0,ymax):
        yp=round(y+h-h*u/ymax);rule(s,(x,yp),(x+w,yp),LINE)
        txt(s,f'{u:.3g}',x-8,yp-6,11,MUTED,'mono','right')
    for q,u in resolved:
        draw.circle(s,SEA,(round(x+w*q/xmax),round(y+h-h*u/ymax)),4)
    txt(s,'u(q) · 10⁻¹⁹ C',x,y-21,13,MUTED,'mono')
    txt(s,'|q| · 10⁻¹⁹ C',x+w,y+h+25,13,MUTED,'mono','right')
    txt(s,'Incertidumbres de las cargas aptas (|q| > 2u). No es u(e).',x,605,13,MUTED)

def book_quant_plot(self,charges,diag,candidate,mode, *, BG, DIM, LINE, MUTED, SEA, draw, rect, rule, txt):
    from result_math import formula
    from quantization_layout import stacked_points
    from book_interaction import ticks
    s=self.s;x,y,w,h=75,300,744,266
    rect(s,(x,y,w,h),BG,5)
    if not charges:
        txt(s,'No hay cargas reconstruidas.',x+20,y+105,17,MUTED);return
    bins,top=histogram(charges,getattr(self,'quant_bins',None))
    if mode=='residuals' and not diag['points']:
        txt(s,'Ajusta una separación para examinar los residuos.',x+20,y+105,16,MUTED);return
    # The range depends only on observations, never on the proposed spacing.
    def xx(q):return round(x+w*q/top)
    points=diag['points']
    if mode=='histogram':
        step=max(1,math.ceil(max(bins)/4));ymax=4*step
    elif mode=='residuals':ymax=max(.5,max(abs(r) for _,r in points))*1.08
    else:ymax=1
    def yy(v):return round(y+h-(v+ymax)/(2*ymax)*h) if mode=='residuals' else round(y+h-v/ymax*(h-22))
    for q in ticks(0,top):
        xp=xx(q)
        if mode!='distribution':rule(s,(xp,y),(xp,y+h),LINE)
        else:rule(s,(xp,y+h),(xp,y+h+4),LINE)
        txt(s,f'{q:.4g}',xp,y+h+6,11,MUTED,'mono','center')
    if mode in ('histogram','residuals'):
        for k in range(5):
            v=(-ymax+2*ymax*k/4) if mode=='residuals' else ymax*k/4
            yp=yy(v);rule(s,(x,yp),(x+w,yp),LINE)
            txt(s,f'{v:.0f}' if mode=='histogram' else f'{v:.2g}',x-9,yp-6,11,MUTED,'mono','right')
    levels,dense=grid_levels(top,candidate)
    if mode=='histogram':
        for i,n in enumerate(bins):
            if n:rect(s,(xx(top*i/len(bins))+1,yy(n),max(1,w//len(bins)-2),max(1,y+h-yy(n))),SEA,1)
        txt(s,'Frecuencia',x,y-16,12,MUTED)
    if mode!='residuals':
        # Muted amber references; the points/bars retain visual priority.
        for n,q in levels:
            xp=xx(q);rule(s,(xp,y+22),(xp,y+h),(116,99,68))
            if len(levels)<=18 and x+12<=xp<=x+w-12:
                txt(s,f'{n}Δ',xp,y+4,11,(193,151,95),'sans','center')
    if mode=='residuals':
        rule(s,(x,yy(0)),(x+w,yy(0)),(165,128,79))
        for q,r in points:draw.circle(s,SEA,(xx(q),yy(r)),4)
        formula(s,'quant_residual',x,y-17,12,MUTED)
    elif mode=='distribution':
        for xp,yp,radius in stacked_points([xx(q) for q in charges],y+24,y+h-6):
            draw.circle(s,SEA,(xp,yp),radius)
    formula(s,'quant_axis',x+w//2,y+h+25,13,MUTED,'center')
    if mode=='residuals':hint='Residuos adimensionales · Cargas aptas · Entero positivo más próximo.'
    elif dense:hint='Demasiados múltiplos para dibujarlos; aumenta la propuesta.'
    elif mode=='distribution':hint='Turquesa: cargas · Dorado: múltiplos · Altura solo visual.'
    else:hint='Turquesa: frecuencia · Dorado: múltiplos de la propuesta.'
    txt(s,hint,46,618,12,DIM)

def book_spacing(self,res,motion,legacy=False, *, AMBER, DIM, LINE, MUTED, PANEL, SEA, draw, rule, txt):
    s=self.s;l=self.lab;x=796
    measured=self.fit_measurements(res)
    charges=[abs(r['q_C']) for r in measured]
    self.spacing_limit=max(charges,default=0.)
    candidate=l.candidate
    display='Sin estimación' if candidate is None else f'{candidate/1e-19:.3f} × 10⁻¹⁹ C'
    if self.spacing_limit:
        self.slider('candidate','Separación propuesta',min(1.,(candidate or 0.)/self.spacing_limit),x,389,430,display)
    else:
        txt(s,display,x,389,15,AMBER,'mono')
    top=max([6*(candidate or 0.),self.spacing_limit,1e-300])*1.05
    grid=min(1.,motion.fit_age/motion.GRID_TIME)
    for j in range(1,min(26,int(top/candidate)+1) if candidate else 1):
        xx=x+int(j*l.candidate/top*425);rule(s,(xx,485-round(41*grid)),(xx,485),LINE)
    for k,(q,result) in enumerate(zip(charges,measured)):
        p=motion.point_progress((result['id'],result['epoch'],result['method']))
        xy=(int(x+425*q/top),453+8*(k%4))
        if p<1:
            color=tuple(round(a+(b-a)*p) for a,b in zip(SEA,PANEL))
            draw.circle(s,color,xy,round(5+5*p),1)
        draw.circle(s,SEA,xy,max(1,round(4*min(1,p*2))))
    rule(s,(x,485),(x+425,485))
    txt(s,'0',x,490,11,DIM,'mono');txt(s,'|q| (C)',x+425,490,11,DIM,'mono','right')
    self.button('fit','Ajustar separación',x,521,194,34,'primary')
    if motion.compatible and motion.fit_age<motion.BADGE_TIME:
        alpha=min(1.,motion.fit_age/.12,(motion.BADGE_TIME-motion.fit_age)/.35)
        color=tuple(round(a+(b-a)*alpha) for a,b in zip(PANEL,SEA))
        txt(s,'✓ Múltiplos compatibles',x+210,530,14,color)
    if self.fit:txt(s,self.fit,x,565,13,AMBER)
    if not self.live.active:
        if legacy:self.button('tracker','Importar Tracker',x,589,195,35)
        self.button('export','Exportar CSV',x+210,589,218,35)
    else:txt(s,'Lecturas temporales · no se guardan',x,594,15,MUTED)

def statistics_key(self,pool):
    l=self.lab
    return (l,tuple(self.reading_selection.ids(l)),l.track_excluded(),len(l.readings),len(l.tracks.rows),
            len(l.events),l.gap,l.tracks.by_observation,
            tuple((r['id'],r['epoch'],r['method'],r.get('drop_id'),r['q_C'],r.get('r_m')) for r in pool),
            getattr(self,'stat_replicates',300),getattr(self,'stat_seed',53))

def start_statistics(self):
    if self.guided_demo is not None:return
    job=getattr(self,'stat_job',None)
    if job is not None and not job.done.is_set():return
    l=self.lab;pool=self.fit_measurements(self.reading_selection.results(l));key=self.statistics_key(pool)
    measured=[r for r in pool if r['q_C'] not in (None,0)]
    if len(measured)>MAX_STAT_ROWS:raise UserError('El análisis admite hasta 2000 cargas no nulas.')
    rows,labels,unknown=stat_dataset(observations(l,measured,reading_ids=self.reading_selection.ids(l)),l.tracks.by_observation)
    if not 2<=len(rows)<=MAX_STAT_ROWS:raise UserError('Se requieren 2–2000 cargas aptas para el análisis.')
    self.stat_omission_page=0
    self.stat_job=AnalysisJob(key,rows,labels,key[-2],key[-1],unknown)

def book_statistics(self,res,tracked, *, AMBER, BG, DIM, LINE, MUTED, PANEL, SEA, TEXT, rect, rule, txt):
    from result_math import formula, quantity
    from statistics_layout import number, omission_rows
    from statistics_view import REPLICATES
    s=self.s;l=self.lab;pool=self.fit_measurements(res)
    mode=getattr(self,'stat_mode','summary');key=self.statistics_key(pool)
    for control,label,(x,y,w,h) in subtab_layout('statistics'):
        self.button(control,label,x,y,w,h,'subtab_on' if control=='stat_'+mode else 'subtab')
    job=getattr(self,'stat_job',None);busy=job is not None and not job.done.is_set()
    current=job is not None and job.key==key
    if busy and not current:job.cancel()
    result=job.result if current and not busy and not job.stop.is_set() else None
    rect(s,(27,170,822,470),PANEL,9);rect(s,(866,170,384,470),PANEL,9)
    x=878;right=1228;w=350
    titles={'summary':'Resumen experimental','convergence':'Convergencia','bootstrap':'Bootstrap','sensitivity':'Sensibilidad'}
    questions={'summary':'¿Qué separación hemos obtenido?','convergence':'¿Cómo cambia la estimación al aumentar el número de gotas?',
               'bootstrap':'¿Es estable la separación frente al remuestreo?','sensitivity':'¿Es robusta frente al ruido y a la omisión de gotas?'}
    txt(s,titles[mode],46,184,23,TEXT,'serif')
    txt(s,questions[mode],46,219,14,MUTED)
    txt(s,'Configuración del análisis',x,184,21,TEXT,'serif')
    txt(s,f'{len(pool)} cargas reconstruidas · selección actual',x,216,12,SEA)
    rule(s,(x,239),(right,239),LINE)
    editable=not busy
    txt(s,'Réplicas por método',x,250,14,TEXT)
    txt(s,'Repeticiones de Bootstrap y Monte Carlo.',x,271,12,MUTED)
    rect(s,(x,291,w,32),BG,5)
    for j,n in enumerate(REPLICATES):
        self.button(('stat_replicates',n),str(n),x+2+j*69,293,68,28,'segment_on' if n==key[-2] else 'segment',disabled=not editable,center_label=True)
    txt(s,'Semilla aleatoria',x,338,14,TEXT)
    draft=getattr(self,'stat_seed_draft',None)
    txt(s,'Enter: aplicar · Esc: cancelar (0–999999)' if draft is not None else 'Misma semilla, mismos datos: mismo análisis.',x,359,12,MUTED)
    self.button('stat_seed_edit',(str(key[-1]) if draft is None else draft+' |'),x,379,232,32,'on' if draft is not None else 'normal',disabled=not editable)
    self.button('stat_seed','+1',x+240,379,110,32,disabled=not editable,center_label=True)
    self.button('stat_reset','Restablecer',x,418,w,27,'plain',disabled=not editable,center_label=True)
    if busy:
        self.button('stat_cancel','Cancelar análisis',x,457,w,36,center_label=True)
        n,t=job.progress
        rect(s,(x,504,w,6),BG,3);rect(s,(x,504,max(1,round(w*n/max(t,1))),6),SEA,3)
        txt(s,f'{n}/{t} ajustes',x,516,12,SEA,'mono')
    else:
        self.button('stat_run','Ejecutar análisis',x,457,w,36,'primary',disabled=not editable or len(pool)<2,center_label=True)
        txt(s,'Sin reemplazo · Convergencia',x,504,12,MUTED)
        txt(s,'Con reemplazo · Bootstrap',x,520,12,MUTED)
        txt(s,'Perturbación y omisión · Sensibilidad',x,536,12,MUTED)
    txt(s,'Radio común: una carga por gota.' if l.reconstruction_mode=='general_shared' else 'u condicional browniana y de píxel.' if l.reconstruction_mode=='general_weighted' else 'u condicional del ajuste v(V).' if l.reconstruction_mode=='general' else 'Incertidumbres heurísticas del modelo anterior.',x,550,10,DIM)
    txt(s,'No modifica los datos ni Cuantización.',x,562,11,DIM)
    txt(s,'No es un presupuesto metrológico.',x,576,10,DIM)
    self.button('export_figure','Exportar análisis',x,590,171,34,disabled=result is None or self.live.active,center_label=True)
    self.button('export','Exportar CSV',x+179,590,171,34,'primary',disabled=result is None or self.live.active,center_label=True)
    if result is None:
        msg='Ejecuta el análisis para obtener resultados.'
        if busy:msg='Calculando…' if current else 'Cancelando análisis de datos anteriores…'
        elif current and job.error:msg=job.error
        elif job is not None:msg='Datos o configuración cambiados; vuelve a ejecutar.'
        import textwrap
        for j,line in enumerate(textwrap.wrap(str(msg),80)[:4]):txt(s,line,46,300+j*23,16,AMBER if current and job.error else MUTED)
        txt(s,'Los intentos sin solución se conservan, sin sustituirlos por ceros.',46,410,13,DIM)
        return
    f=result['fit'];delta=f['spacing_C'];u=f['conditional_sigma_C'];num=number
    if mode=='summary':
        txt(s,'Separación automática compatible',46,264,14,MUTED)
        quantity(s,'quant_delta',f'({num(delta)} ± {num(u)})','unit_q',46,288,28,SEA)
        txt(s,'Incertidumbre estándar condicional: enteros fijos y errores independientes.',46,332,13,MUTED)
        rule(s,(46,361),(829,361),LINE)
        items=(('Cargas aptas',str(f['count'])),('Grupos verificables','No resueltos' if result['unknown'] else str(result['groups'])),('Niveles ocupados',str(f['levels'])),('stat_chi',f"{f['chi2']/f['dof']:.4f}"),('stat_relative',f'{100*u/delta:.3f}%'),('Piso de resolución',num(f['resolution_floor_C'])))
        for j,(label,value) in enumerate(items):
            cx=46+(j%3)*263;cy=377+(j//3)*68
            if label.startswith('stat_'):formula(s,label,cx,cy,14,MUTED)
            else:txt(s,label,cx,cy,13,MUTED)
            if j==5:
                from result_math import math_line
                math_line(s,[('n',value),('m','unit_q')],cx,cy+22,19,TEXT)
            else:txt(s,value,cx,cy+22,22,TEXT,'serif')
        rule(s,(46,512),(829,512),LINE)
        txt(s,'Interpretación',46,525,15,TEXT)
        txt(s,'El ajuste mide compatibilidad; no demuestra una separación única.',46,549,13,MUTED)
        note='Identidad óptica no verificable: sin remuestreo por gota.' if result['unknown'] else 'Cargas posiblemente correlacionadas; u condicional no las incluye.' if result['groups']<result['rows'] else 'Agrupar por gota no demuestra independencia entre gotas.'
        txt(s,note,46,571,12,AMBER)
        if result['u_group_scenario_C'] is not None:
            txt(s,f"u condicional, escenario compartido por gota: {num(result['u_group_scenario_C'])} × 10⁻¹⁹ C",46,592,12,MUTED)
        txt(s,'χ² reducido descriptivo; no es una prueba exacta de significancia.',46,612,11,DIM)
    elif mode=='convergence':
        conv=result['convergence']
        if not conv:txt(s,'Se necesitan al menos dos grupos verificables.',46,300,16,MUTED);return
        txt(s,f"{conv[0]['attempts']} selecciones sin reemplazo por tamaño",46,248,13,SEA)
        self.book_stat_plot(conv,delta,'convergence')
        txt(s,'Turquesa: mediana y P2.5–P97.5 · Dorado: ajuste completo',46,552,12,MUTED)
        txt(s,'Éxitos por tamaño: '+ ' · '.join(f"{r['size']}: {r['successes']}/{r['attempts']}" for r in conv),46,572,11,DIM)
        txt(s,'Menor dispersión indica menor sensibilidad a la selección de grupos.',46,596,13,MUTED)
        txt(s,'Con todos los grupos la dispersión desaparece por construcción.',46,614,11,DIM)
    elif mode=='bootstrap':
        b=result['bootstrap']
        if b is None:txt(s,'Bootstrap no disponible sin dos grupos verificables.',46,300,16,MUTED);return
        # Small static teaching diagram, distinct from the actual analysis.
        txt(s,'Ejemplo ilustrativo · muestra',46,247,11,MUTED)
        txt(s,'Réplica con reemplazo',400,247,11,MUTED)
        colors=((65,135,125),(85,125,155),(153,123,67),(127,105,155),(104,138,82))
        for offset,labels in ((46,(0,1,2,3,4)),(400,(0,0,2,3,4))):
            for j,i in enumerate(labels):
                rect(s,(offset+j*36,266,29,25),colors[i],7)
                txt(s,'ABCDE'[i],offset+j*36+14,270,12,TEXT,'sans','center')
        txt(s,'→',350,266,19,MUTED)
        self.book_stat_plot(b,delta,'histogram')
        for j,(label,value) in enumerate((('Réplicas exitosas',f"{b['successes']}/{b['attempts']}"),('Mediana (10⁻¹⁹ C)',num(b['median_C'])),('Desv. estándar (10⁻¹⁹ C)',num(b['sample_sd_C'])))):
            cx=46+j*263;txt(s,label,cx,543,12,MUTED);txt(s,value,cx,560,19,TEXT,'serif')
        txt(s,f"P2.5–P97.5: {num(b['p025_C'])} – {num(b['p975_C'])} (10⁻¹⁹ C) · Fallos: {b['failures']}",46,588,12,MUTED,'mono')
        txt(s,'Distribución estrecha: mayor estabilidad. No es un IC exacto.',46,612,11,DIM)
    else:
        m=result['monte_carlo'];o=result['omission']
        txt(s,'Perturbaciones gaussianas',46,248,16,TEXT,'serif')
        txt(s,'Ruido adicional compartido por gota' if result['group_model'] else 'Ruido adicional independiente (1σ)',46,269,12,MUTED)
        counts=(m['near_baseline'],m['successes']-m['near_baseline'],m['failures'])
        colors=(SEA,MUTED,AMBER);total=m['attempts'];start=46
        txt(s,f'{100*counts[0]/total:.1f} % dentro de ±10 % del ajuste completo',46,290,16,SEA,'serif')
        for j,n in enumerate(counts):
            end=46+round(783*sum(counts[:j+1])/total)
            if end>start:rect(s,(start,319,end-start,11),colors[j],2)
            start=end
        for j,(label,n) in enumerate(zip(('Próximas','Alejadas','Sin solución'),counts)):
            cx=46+j*263;rect(s,(cx,343,8,8),colors[j],2);txt(s,f'{label} {n}/{total}',cx+14,339,12,MUTED)
        txt(s,f"P2.5–P97.5 de éxitos: {num(m['p025_C'])} – {num(m['p975_C'])} (10⁻¹⁹ C)",46,363,12,MUTED,'mono')
        rule(s,(46,387),(829,387),LINE)
        txt(s,'Influencia de las gotas',46,398,17,TEXT,'serif')
        txt(s,'Cambio relativo al omitir un grupo, sin eliminar datos.',46,420,12,MUTED)
        if o:
            rows=omission_rows(o,delta);page=max(0,min(getattr(self,'stat_omission_page',0),(len(rows)-1)//6))
            self.stat_omission_page=page
            visible=rows[page*6:page*6+6];scale=max(.01,max((abs(v) for _,v in rows if v is not None),default=0))
            px,py,pw,ph=150,445,570,112;cx=px+pw//2
            rect(s,(px,py,pw,ph),BG,4);rule(s,(cx,py),(cx,py+ph),MUTED)
            worst=next(((g,v) for g,v in rows if v is not None),None)
            for i,(g,v) in enumerate(visible):
                yy=py+3+i*18;txt(s,'ID '+str(g),px-10,yy,11,MUTED,'mono','right')
                if v is None:txt(s,'Sin solución',cx,yy,11,AMBER,'sans','center')
                else:
                    end=cx+round(v/scale*(pw//2-12));co=AMBER if worst and g==worst[0] else SEA
                    if end!=cx:rect(s,(min(cx,end),yy+2,abs(end-cx),10),co,2)
                    else:rect(s,(cx-1,yy+2,2,10),co,1)
                    txt(s,f'{v:+.3g} %',829,yy,11,co,'mono','right')
            for sign,pos in ((-1,px),(0,cx),(1,px+pw)):
                txt(s,f'{sign*scale:+.3g}%' if sign else '0%',pos,562,10,MUTED,'mono','center')
            self.button('stat_omit_prev','‹',46,580,32,25,disabled=page==0,center_label=True)
            self.button('stat_omit_next','›',84,580,32,25,disabled=(page+1)*6>=len(rows),center_label=True)
            txt(s,f'{page+1}/{max(1,(len(rows)+5)//6)} · {o["successes"]}/{o["attempts"]} éxitos',128,584,12,MUTED)
            if worst:txt(s,f'Mayor cambio: ID {worst[0]} · {worst[1]:+.3g} %',829,584,12,AMBER,'sans','right')
            if result['groups']>o['attempts']:txt(s,'Se evaluaron hasta 200 grupos.',46,614,11,DIM)
            else:txt(s,'Un cambio grande invita a revisar las mediciones de esa gota.',46,614,11,DIM)
        else:txt(s,'Omisión no disponible sin dos grupos verificables.',46,478,14,MUTED)

def book_stat_plot(self,data,delta,mode, *, AMBER, BG, LINE, MUTED, SEA, draw, rect, rule, txt):
    import math
    from result_math import formula
    from statistics_layout import axis_number
    s=self.s;x,y,w,h=(112,294,714,218) if mode=='convergence' else (112,316,714,187)
    rect(s,(x,y,w,h),BG,4)
    if mode=='convergence':
        rows=[r for r in data if r['median_C'] is not None]
        if not rows:txt(s,'Ningún ajuste exitoso.',x+20,y+90,16,MUTED);return
        values=[delta]+[r[k] for r in rows for k in ('p025_C','p975_C')];lo,hi=min(values),max(values)
        pad=max((hi-lo)*.08,abs(delta)*.005);lo-=pad;hi+=pad
        nmax=max(r['size'] for r in data);nmin=min(r['size'] for r in data)
        def xx(n):return x+w//2 if nmax==nmin else round(x+12+(w-24)*(n-nmin)/(nmax-nmin))
        def yy(v):return round(y+h-(v-lo)/(hi-lo)*h)
        for j in range(5):
            v=lo+(hi-lo)*j/4;yp=yy(v);rule(s,(x,yp),(x+w,yp),LINE);txt(s,axis_number(v*1e19,(hi-lo)*1e19/4),x-8,yp-6,11,MUTED,'mono','right')
        rule(s,(x,yy(delta)),(x+w,yy(delta)),AMBER)
        prev=None
        for r in data:
            xp=xx(r['size']);txt(s,str(r['size']),xp,y+h+5,11,MUTED,'mono','center')
            if r['median_C'] is None:prev=None;continue
            p=(xp,yy(r['median_C']));a,b=yy(r['p025_C']),yy(r['p975_C'])
            rule(s,(xp,a),(xp,b),SEA);rule(s,(xp-5,a),(xp+5,a),SEA);rule(s,(xp-5,b),(xp+5,b),SEA)
            if prev:rule(s,prev,p,SEA)
            draw.circle(s,SEA,p,4);prev=p
        formula(s,'stat_axis',x,y-20,12,MUTED)
        txt(s,'Número de grupos por selección',x+w//2,y+h+21,12,MUTED,'sans','center')
    else:
        vals=[v*1e19 for v in data['estimates_C'] if v is not None]
        if not vals:txt(s,'Ningún ajuste exitoso.',x+20,y+90,16,MUTED);return
        lo=min(vals+[delta*1e19]);hi=max(vals+[delta*1e19]);pad=max((hi-lo)*.04,abs(delta*1e19)*.002);lo-=pad;hi+=pad
        bins=max(8,min(32,math.ceil(math.sqrt(len(vals)))));counts=[0]*bins
        for v in vals:counts[min(bins-1,int((v-lo)/(hi-lo)*bins))]+=1
        ymax=4*max(1,math.ceil(max(counts)/4))
        for j in range(5):
            yp=round(y+h-h*j/4);rule(s,(x,yp),(x+w,yp),LINE);txt(s,str(ymax*j//4),x-8,yp-6,11,MUTED,'mono','right')
            xp=round(x+w*j/4);txt(s,axis_number(lo+(hi-lo)*j/4,(hi-lo)/4),xp,y+h+5,11,MUTED,'mono','center')
        for j,n in enumerate(counts):
            if n:
                bh=max(1,round(h*n/ymax));rect(s,(x+round(w*j/bins)+1,y+h-bh,max(1,w//bins-2),bh),SEA,1)
        def xx(v):return round(x+w*(v*1e19-lo)/(hi-lo))
        # Percentile limits and baseline are distinct; all refer to actual fits.
        for v in (data.get('p025_C'),data.get('p975_C')):
            if v is not None:
                xp=xx(v)
                for py in range(y,y+h,8):rule(s,(xp,py),(xp,min(y+h,py+4)),MUTED)
        xp=xx(delta);rule(s,(xp,y),(xp,y+h),AMBER)
        txt(s,'Frecuencia de éxitos',x,y-19,11,MUTED)
        txt(s,'Dorado: ajuste completo · Discontinuas: percentiles',x+w,y-19,11,MUTED,'sans','right')
        formula(s,'stat_axis',x+w//2,y+h+20,12,MUTED,'center')

def book_legacy_summary(self,res,sel,motion, *, AMBER, DIM, MUTED, PANEL, SEA, TEXT, rect, txt):
    s=self.s;l=self.lab
    rect(s,(777,170,473,470),PANEL,9);x=796
    txt(s,'Carga elemental',x,185,22,TEXT,'serif')
    rr=next((r for r in res if sel and (r['id'],r['epoch'],r['method'])==(sel['id'],sel['epoch'],sel['method'])),None)
    if rr and rr['r_m'] is not None:
        txt(s,f"Radio     {rr['r_m']*1e6:.3f} µm",x,226,16,TEXT,'mono')
        q=rr['q_C'];txt(s,'Carga     '+(f'{q/1e-19:+.3f} × 10⁻¹⁹ C' if q is not None else 'requiere otro campo'),x,251,15,SEA,'mono')
    else:
        txt(s,'Registra caída libre y un tramo con campo',x,229,15,MUTED);txt(s,'en la misma gota con el mismo método.',x,252,15,MUTED)
    if not self.live.active:self.button('reference','Referencia '+('visible' if self.ref else 'oculta'),x,286,204,33,'on' if self.ref else 'normal')
    self.button('compare','Comparar métodos',x+215,286,213,33)
    if l.captures:self.button('review','Revisar capturas',1024,139,225,27)
    if self.ref and sel and sel['id'] in l.drops:
        d=l.drops[sel['id']]
        txt(s,f"r = {d.r*1e6:.3f} µm   q = {sel['n_ref']:+d} e",x,331,14,AMBER,'mono')
        txt(s,f"v terminal = {velocity(d.r,d.oil,sel['n_ref'],sel['V'],recorded_air(sel),l.gap)*1e6:+.2f} µm/s",x,353,13,MUTED,'mono')
    else:txt(s,'El valor asignado se revela a petición.',x,338,14,DIM)
    self.book_spacing(res,motion,legacy=True)

def prepare_figure_export(self):
    l=self.lab;ids=tuple(self.reading_selection.ids(l));res=self.reading_selection.results(l);tracked=l.track_results()
    pool=self.fit_measurements(res);measured=[r for r in pool if r['q_C'] not in (None,0)]
    observed=observations(l,measured,reading_ids=ids)
    figures=[];current=None
    visible=self.reading_selection.visible(l)
    if visible:
        r=l.readings[self.index if self.index in visible else visible[0]]
        fs=trajectory_figures(trajectory(l,r),'lectura',f"Gota {r['id']} · Tramo {r['rid']} · {r['method']} · {r['V']} V",r['rid'] in ids)
        figures.extend(fs)
        if self.book_tab=='readings':current=next((f.name for f in fs if f.name.endswith('residuos' if self.reading_selection.mode=='residuals' else 'posicion')),None)
    self.track_book.refresh(l.tracks)
    b=self.track_book
    if b.selected is not None and b.selected in b.groups:
        seg=b.selected;rows=b.groups[seg];r=rows[0]
        fs=trajectory_figures(segment_trajectory(rows,b.fits.get(seg)),'rastreo',f'ID {r[1]} · Segmento {seg} · {r[4]} V',seg not in l.track_excluded())
        figures.extend(fs)
        if self.book_tab=='tracking':current=next((f.name for f in fs if f.name.endswith('residuos' if b.mode=='residuals' else 'posicion') and b.mode!='data'),None)
    source=getattr(self,'result_source','tracking' if tracked else 'individual')
    rows=result_rows(source,res,tracked,self.fit_measurements(res,all_epochs=True))
    picker=getattr(self,'result_picker',None)
    if picker is not None and getattr(self,'result_owner',None) is l and not getattr(getattr(self,'live',None),'active',False) and getattr(self,'guided_demo',None) is None:
        rows=[rows[i] for i in picker.indices(rows)]
    if rows:
        r=rows[max(0,min(getattr(self,'result_index',0),len(rows)-1))]
        f=force_figure(force_details(l,r,ids),f"ID {r['id']} · {r['method']} · Estado {r['epoch']+1 if r['epoch'] is not None else '—'}")
        if f:
            figures.append(f)
            if self.book_tab in ('results','charges') and getattr(self,'result_mode','force') in ('force','compare'):current=f.name
    fs=quant_figures(charge_pool(pool),resolved_charges(observed),l.candidate,getattr(self,'quant_bins',None));figures.extend(fs)
    fourier=None
    if self.book_tab=='quantization':
        mode=getattr(self,'quant_mode','distribution')
        current={'distribution':'distribucion','histogram':'histograma','residuals':'residuos_cuantizacion'}.get(mode)
        if mode in ('fourier','differences','absolute'):
            from figure_export import fourier_figures, fourier_validation_figures
            from fourier_validation import grouped_input
            grouped=grouped_input(observed,l.tracks.by_observation,getattr(self,'fourier_all',False))
            spectral_rows=grouped[0] if getattr(self,'fourier_all',False) else resolved_charges(observed)
            fourier=self.fourier_result(spectral_rows)
            figures.extend(fourier_figures(fourier))
            from fourier_export_view import snapshot, explorer_figures
            explorer=snapshot(self,spectral_rows,grouped,fourier,mode)
            spectral_job=getattr(self,'fourier_job',None)
            if spectral_job is not None and spectral_job.done.is_set() and not spectral_job.stop.is_set() and spectral_job.key==self.fourier_validation_key(grouped) and spectral_job.result:
                fourier=dict(fourier,validation=spectral_job.result)
                figures.extend(fourier_validation_figures(spectral_job.result))
            extra,chosen=explorer_figures(explorer,fourier,spectral_rows)
            figures.extend(extra)
            current=chosen or {'fourier':'fourier_directo','differences':'fourier_diferencias','absolute':'fourier_absolutas'}[mode]
    job=getattr(self,'stat_job',None)
    result=job.result if job is not None and job.done.is_set() and not job.stop.is_set() and job.key==self.statistics_key(pool) else None
    figures.extend(statistics_figures(result))
    if self.book_tab=='statistics':current={'summary':None,'convergence':'convergencia','bootstrap':'bootstrap','sensitivity':'sensibilidad'}[getattr(self,'stat_mode','summary')]
    stat_rows,groups,unknown=stat_dataset(observed,l.tracks.by_observation)
    meta=dict(session=self.path.name if self.path else 'Sin nombre',time_s=l.time,gap_m=l.gap,reconstruction_mode=l.reconstruction_mode,
        temperature_K=l.air.temperature_K,pressure_Pa=l.air.pressure_Pa,reading_ids=ids,
        excluded_segments=sorted(l.track_excluded()),candidate_C=l.candidate,
        charges=[dict(id=r['id'],epoch=r['epoch'],method=r['method'],r_m=r['r_m'],q_C=r['q_C']) for r in pool],
        statistical_input=[dict(q_C=q,sigma_C=s,group=g) for (q,s),g in zip(stat_rows,groups)],group_identity_unknown=unknown,
        result_source=source,selection_policy='Radio común: una carga por gota; incertidumbres condicionales' if l.reconstruction_mode=='general_shared' else 'Mismo conjunto que Cuantización; incertidumbres condicionales brownianas y de píxel' if l.reconstruction_mode=='general_weighted' else 'Mismo conjunto que Cuantización; incertidumbres condicionales de v(V)' if l.reconstruction_mode=='general' else 'Mismo conjunto que Cuantización; incertidumbres heurísticas del 53X',
        histogram_bins=getattr(self,'quant_bins',None),simulation=True)
    if fourier is not None:
        meta['fourier']={k:v for k,v in fourier.items() if k not in ('rows','imaginary_rows')}
        meta['fourier'].update(explorer=explorer,view=mode,manual_bounds=getattr(self,'fourier_bounds',None),window_steps=getattr(self,'fourier_window',(0,10)),include_all=getattr(self,'fourier_all',False))
        meta['fourier_units']='q: 10^-19 C; f: 10^19 C^-1; equal weights; no self-pairs; '+('absolute magnitude differences, positive exponential' if mode=='absolute' else 'symmetric differences')
    self.figure_snapshot=(l,ids,figures,current,meta,result)
    self.figure_revision=(self.statistics_key(pool),l.candidate,l.tick)
    self.figure_preview_cache=None
    self.figure_picker=None
    self.figure_options=getattr(self,'figure_options',FigureOptions())
    self.modal='figure_export'

def draw_export_options(self, *, MUTED, SEA, TEXT, draw, rect, txt):
    s=self.s;opt=self.figure_options;_,_,figures,current,_,result=self.figure_snapshot
    txt(s,'Configuración',310,181,19,TEXT,'serif')
    from figure_export import OPTION_VALUES
    entries=(('style','Estilo',opt.style),('format','Formato',opt.format),('width','Ancho',f'{opt.width} cm'),('dpi','Resolución PNG',f'{opt.dpi} DPI'),('line_scale','Grosor de línea',f'{opt.line_scale:g}×'),('point_scale','Puntos',f'{opt.point_scale:g}×'),('font_scale','Texto',f'{opt.font_scale:g}×'))
    picker=getattr(self,'figure_picker',None)
    for i,(key,label,value) in enumerate(entries):
        y=216+i*35
        txt(s,label,310,y+7,13,MUTED)
        if key=='dpi' and opt.format!='PNG':txt(s,'Vectorial',565,y+7,13,MUTED,'mono','right')
        else:self.button('figure_'+key,value+' ▾',435,y,138,30,'on' if picker==key else 'normal')
    for i,(key,label) in enumerate((('title','Título'),('legend','Leyenda'),('grid','Cuadrícula'))):
        self.button('figure_'+key,('✓ ' if getattr(opt,key) else '○ ')+label,310+i*89,465,84,32,'on' if getattr(opt,key) else 'normal')
    fig=next((f for f in figures if f.name==current),None)
    preview=fig or (figures[0] if figures else None)
    if picker in OPTION_VALUES:
        txt(s,'Elegir '+next(label.lower() for key,label,value in entries if key==picker),596,181,18,TEXT,'serif')
        for i,value in enumerate(OPTION_VALUES[picker]):
            label=str(value)+(' cm' if picker=='width' else ' DPI' if picker=='dpi' else '×' if picker.endswith('_scale') else '')
            self.button(('figure_choice',picker,value),label,596+(i%2)*182,230+(i//2)*48,174,39,'on' if getattr(opt,picker)==value else 'normal')
        self.button('figure_picker_close','Volver a vista previa',596,435,360,35)
    else:txt(s,'Vista previa',596,181,18,TEXT,'serif')
    if preview and picker is None:
        # Draw logical coordinates through the same HiDPI helpers as the notebook.
        from figure_export import _rgb, W as fw, H as fh
        from dataclasses import replace
        key=(preview.name,opt)
        cached=self.figure_preview_cache
        if cached is None or cached[0]!=key:
            reduced=replace(preview,points=tuple(display_points(preview.points,limit=900))) if len(preview.points)>900 else preview
            cached=(key,export_scene(reduced,opt));self.figure_preview_cache=cached
        k=360/fw
        def at(x,y):return (round(596+x*k),round(215+y*k))
        for kind,*v in cached[1]:
            if kind=='rect':
                x,y,w,h,c=v;rect(s,(*at(x,y),max(1,round(w*k)),max(1,round(h*k))),_rgb(c))
            elif kind=='line':
                x,y,u,t,c,sw=v;draw.line(s,_rgb(c),at(x,y),at(u,t),max(1,round(sw*k)))
            elif kind=='circle':
                x,y,r,c,fill=v;draw.circle(s,_rgb(c),at(x,y),max(1,round(r*k)),0 if fill else 1)
            else:
                x,y,t,size,anchor,c=v;n=max(5,round(size*k));xx,yy=at(x,y)
                txt(s,t,xx,yy-n,n,_rgb(c),'sans',{'start':'left','middle':'center','end':'right'}[anchor])
        txt(s,'Figura actual' if fig else 'Primera figura disponible del informe',596,455,12,MUTED)
    elif picker is None:txt(s,'No hay gráficas disponibles.',596,290,14,MUTED)
    txt(s,f'{opt.pixels[0]} × {opt.pixels[1]} px' if opt.format=='PNG' else f'{opt.format} vectorial · {opt.width} cm',596,477,13,SEA,'mono')
    txt(s,f'{len(figures)} figuras disponibles · '+('estadística vigente' if result else 'sin estadística vigente'),310,513,13,MUTED)
    txt(s,'Informe: datos completos y figuras de los registros seleccionados.',310,538,13,MUTED)
    if fig:self.button('figure_save','Exportar figura actual',310,581,300,40,'primary')
    self.button('figure_bundle','Exportar informe',623,581,340,40,'primary' if not fig else 'normal')

def draw_session_details(self, *, AMBER, LINE, MUTED, PANEL, SEA, TEXT, font, rect, rule, txt):
    """57N: ficha compacta, exclusivamente presentación de la cabecera guardada."""
    s=self.s;info=self.library_selected
    x,y,w,h=274,105,732,510
    left,right=x+32,x+w-32
    rect(s,(x,y,w,h),PANEL,12);rect(s,(x,y,w,h),LINE,12,1)
    if self.keyboard_menu():
        txt(s,'Tab / ↑↓: navegar · Enter: seleccionar · Esc: cerrar',right,y+11,11,MUTED,'mono','right')
    txt(s,'Detalles de la sesión',left,y+38,31,TEXT,'serif')
    self.button('close','×',right-34,y+39,34,34,center_label=True)
    rule(s,(left,y+91),(right,y+91))
    if info is None:
        txt(s,'No hay ninguna sesión seleccionada.',left,y+125,18,MUTED)
        self.button('library_back','Volver a sesiones',left,y+434,318,44,center_label=True)
        return
    # El nombre puede ser largo; nunca invade el botón de renombrado.
    measure=lambda t,z,f:font(z,f).size(t)
    label,sz,_,_=control_fit(info.path.stem,505,31,21,'sans',measure,minimum=12)
    txt(s,label,left,y+112,sz,TEXT)
    txt(s,'Sesión experimental guardada',left,y+145,15,MUTED)
    self.button('library_rename','✎  Renombrar',right-140,y+112,140,38,center_label=True)
    txt(s,'Registro experimental',left,y+186,21,TEXT,'serif')
    rule(s,(left+252,y+201),(right,y+201))
    table=(left,y+226,right-left,135)
    rect(s,table,(21,35,39),8);rect(s,table,LINE,8,1)
    if info.error:
        txt(s,'Cabecera de sesión no disponible',left+16,y+241,18,AMBER)
        msg,sz,_,_=control_fit(info.summary,right-left-32,25,15,'sans',measure)
        txt(s,msg,left+16,y+279,sz,MUTED)
        txt(s,'No se muestran contadores sin verificar.',left+16,y+311,14,MUTED)
    else:
        mid=x+w//2
        rule(s,(mid,y+237),(mid,y+350))
        for j in (1,2):rule(s,(left+16,y+226+j*45),(right-16,y+226+j*45))
        rows=((('Lecturas experimentales',str(info.readings)),('Muestras de rastreo',str(info.tracking))),
              (('Cuadros REC',str(info.frames)),('Observaciones pasivas',str(info.samples))),
              (('Tiempo experimental',f'{info.tick/HZ:.2f} s'),('Estado','Lectura en curso' if info.pending else 'Sin lectura en curso')))
        for j,row in enumerate(rows):
            for col,(name,value) in enumerate(row):
                a,b=(left+16,mid-16) if col==0 else (mid+20,right-16)
                yy=y+239+j*45
                txt(s,name,a,yy,15,MUTED)
                available=b-a-measure(name,15,'sans')[0]-12
                face='sans' if name=='Estado' else 'mono'
                val,n,_,_=control_fit(value,available,25,17,face,measure,minimum=11)
                txt(s,val,b,yy-1,n,AMBER if name=='Estado' and info.pending else SEA,face,'right')
    txt(s,'Renombrar la sesión no modifica sus datos experimentales.',left,y+383,13,MUTED)
    if not info.error and not info.has_data:
        self.button('library_archive_ask','Archivar sin mediciones',right-194,y+372,194,32,center_label=True)
    self.button('library_back','Volver a sesiones',left,y+434,318,44,center_label=True)
    self.button(('load',info.path),'Abrir sesión',right-318,y+434,318,44,'primary',center_label=True)

