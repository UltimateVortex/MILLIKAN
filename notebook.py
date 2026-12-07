"""Paged views of the recorded observations. Rebuild the index only after sampling."""
from physics import HZ
from tracking import segment_slopes
from visual import AMBER, BG, MUTED, PANEL, TEXT, SEA, DIM, LINE, graph, rect, txt
from track_analysis import segment_trajectory
from reading_analysis import display_points, ReadingSelection, filter_label, PICKER_LIMIT, PICKER_ROW

from picker_ui import trigger_style, draw_menu

PAGE_SIZE = 9

class TrackPicker(ReadingSelection):
    """Same dropdown navigation as Lecturas, with tracking-specific choices."""
    fields=('id','V')
    prefix='track'

    @staticmethod
    def picker_rect(field):
        return (46+258*TrackPicker.fields.index(field),252,251,30)

    @staticmethod
    def picker_bounds(field,count):
        x,y,w,h=TrackPicker.picker_rect(field)
        return x,y+h+2,w,8+PICKER_ROW*min(PICKER_LIMIT,count)

    def choices(self,lab,field):
        if field=='id':
            return [(None,'Todos')]+[(i,str(i)) for i in sorted({r[1] for r in lab.tracks.rows})]
        if field=='V':
            values=['negative',0,'positive']+sorted({r[4] for r in lab.tracks.rows if r[4]!=0})
            return [(None,'Todos')]+[(v,filter_label('V',v)) for v in values]
        return []

    def picker_hit(self,lab,pos):
        if self.picker is None:return None
        options=self.choices(lab,self.picker)
        x,y,w,h=self.picker_bounds(self.picker,len(options));px,py=pos
        if not (x+4<=px<x+w-4-(9 if len(options)>PICKER_LIMIT else 0) and y+4<=py<y+h-4):return None
        window=self.picker_window(lab);j=int((py-y-4)//PICKER_ROW)
        return ('track_choice',self.picker,window[j][0]) if 0<=j<len(window) else None


CHARGE_FIELDS=('id','epoch','zero','on','r','q','status')
CHARGE_PAGE_SIZE=8
CHARGE_STATES={'resolved':'Resueltas','provisional':'Provisionales','incomplete':'Incompletas'}

def charge_state(row):
    if row.get('q_C') is not None:return 'resolved'
    if row.get('point_r_m') is not None or row.get('point_q_C') is not None:return 'provisional'
    return 'incomplete'

def charge_value(row,field):
    if field in ('r','q'):
        key=field+'_m' if field=='r' else 'q_C'
        return row.get(key) if row.get(key) is not None else row.get('point_'+key)
    if field=='status':return row.get('status','').casefold()
    return row.get(field)

class ChargePicker(TrackPicker):
    fields=('id','state')
    prefix='charge'

    @staticmethod
    def picker_rect(field):
        return (52+300*ChargePicker.fields.index(field),263,286,30)

    @staticmethod
    def picker_bounds(field,count):
        x,y,w,h=ChargePicker.picker_rect(field)
        return x,y+h+2,w,8+PICKER_ROW*min(PICKER_LIMIT,count)

    def choices(self,lab,field):
        if field=='id':return [(None,'Todos')]+[(i,str(i)) for i in sorted({r['id'] for r in lab.track_results()})]
        if field=='state':return [(None,'Todas')]+list(CHARGE_STATES.items())
        return []

    def picker_hit(self,lab,pos):
        key=super().picker_hit(lab,pos)
        return ('charge_choice',*key[1:]) if key else None


class TrackNotebook:
    def __init__(self):
        self.owner = None
        self.count = -1
        self.segment_page = 0
        self.sample_page = 0
        self.selected = None
        self.speeds_on = None
        self.charge_page = 0
        self.charge_picker=ChargePicker()
        self.charge_sort_field='id';self.charge_sort_ascending=True
        self.samples_mode = False
        self.mode = "position"
        self.picker = TrackPicker()
        self.sort_field='segment'
        self.sort_ascending=False
        self.excluded=frozenset()
        self.plot = None

    def refresh(self, tracks):
        if tracks is self.owner and len(tracks.rows) == self.count and tracks.show_speeds == self.speeds_on:
            return
        if tracks is not self.owner:
            self.selected = None
            self.picker = TrackPicker()
            self.sort_field='segment';self.sort_ascending=False
            self.excluded=frozenset()
            self.samples_mode = False
            self.charge_page = 0
            self.charge_picker=ChargePicker()
            self.charge_sort_field='id';self.charge_sort_ascending=True
            self.segment_page = self.sample_page = 0
        self.owner, self.count = tracks, len(tracks.rows)
        self.speeds_on = tracks.show_speeds
        self.groups = {}
        for row in tracks.rows:
            self.groups.setdefault(row[6], []).append(row)
        self.all_ids = list(reversed(self.groups))
        self.fits = {fit[1]:fit for fit in segment_slopes(tracks.rows)}
        self.slopes = {seg:fit[-1] for seg,fit in self.fits.items()}
        self.ids = self.filtered_ids()
        self.segment_page=max(0,min(self.segment_page,max(0,(len(self.ids)-1)//8)))
        if self.selected not in self.groups:self.selected=None
        if self.selected is not None:
            page = self.sample_page
            self.open_segment(self.selected)
            page_size = 6 if self.mode=='data' and not self.samples_mode else PAGE_SIZE
            self.sample_page = min(page,(len(self.groups[self.selected])-1)//page_size)

    def open_segment(self, segment):
        self.selected = segment
        self.plot = None
        self.sample_page = 0
        if segment is not None:
            rows = self.groups[segment]
            self.plot = segment_trajectory(rows,self.fits.get(segment))
            stride = max(1, (len(rows)+599)//600)
            self.curve = [(r[0]/HZ,r[3]*1000) for r in rows[::stride]]
            last = rows[-1]
            if self.curve[-1][0] != last[0]/HZ:
                self.curve.append((last[0]/HZ,last[3]*1000))

    def turn(self, delta):
        if not self.samples_mode or self.selected is None:
            target=max(0,min(self.segment_page+delta,max(0,(len(self.ids)-1)//8)))
            if target!=self.segment_page:
                self.segment_page=target
                self.open_segment(self.ids[target*8] if self.ids else None)
        else:
            self.sample_page = max(0,min(self.sample_page+delta,(len(self.groups[self.selected])-1)//PAGE_SIZE))

    def seek(self, fraction):
        detail=self.samples_mode and self.selected is not None
        count = len(self.groups[self.selected]) if detail else len(self.ids)
        last_page = max(0,(count-1)//(PAGE_SIZE if detail else 8))
        target = round(fraction*last_page)
        if not detail:
            if target!=self.segment_page:
                self.segment_page=target
                self.open_segment(self.ids[target*8] if self.ids else None)
        else:
            self.sample_page = target

    def charge_rows(self,lab):
        filters=self.charge_picker.filters
        rows=[r for r in lab.track_results() if (filters.get('id') is None or r['id']==filters['id']) and (filters.get('state') is None or charge_state(r)==filters['state'])]
        field=self.charge_sort_field
        # Stable tie order and missing values at the end, in either direction.
        rows.sort(key=lambda r:(r['id'],r['epoch'] is None,r['epoch'] if r['epoch'] is not None else 0))
        known=[r for r in rows if charge_value(r,field) is not None]
        missing=[r for r in rows if charge_value(r,field) is None]
        return sorted(known,key=lambda r:charge_value(r,field),reverse=not self.charge_sort_ascending)+missing

    def charge_sort_by(self,field):
        if field not in CHARGE_FIELDS:return
        self.charge_sort_ascending=not self.charge_sort_ascending if field==self.charge_sort_field else True
        self.charge_sort_field=field;self.charge_page=0

    def charge_turn(self,lab,delta):
        last=max(0,(len(self.charge_rows(lab))-1)//CHARGE_PAGE_SIZE)
        self.charge_page=max(0,min(last,self.charge_page+delta))

    def charge_seek(self,lab,fraction):
        last=max(0,(len(self.charge_rows(lab))-1)//CHARGE_PAGE_SIZE)
        self.charge_page=round(max(0,min(1,fraction))*last)

    def draw_charges(self,app):
        l,s=app.lab,app.s;self.refresh(l.tracks)
        p=self.charge_picker;all_rows=l.track_results();rows=self.charge_rows(l)
        last=max(0,(len(rows)-1)//CHARGE_PAGE_SIZE);self.charge_page=max(0,min(self.charge_page,last))
        rect(s,(27,170,1223,471),PANEL,9)
        txt(s,'Resumen por gota',52,184,24,TEXT,'serif')
        counts={k:sum(charge_state(r)==k for r in all_rows) for k in CHARGE_STATES}
        txt(s,f"{len(rows)}/{len(all_rows)} registros visibles · {counts['resolved']} resueltos · {counts['provisional']} provisionales · {counts['incomplete']} incompletos",52,218,14,SEA,'mono')
        for field,label in (('id','ID de rastreo'),('state','Reconstrucción')):
            x,y,w,h=p.picker_rect(field);v=p.filters.get(field)
            txt(s,label,x,y-16,12,MUTED)
            val=('Todos' if v is None else str(v)) if field=='id' else CHARGE_STATES.get(v,'Todas')
            app.button('charge_filter_'+field,val,x,y,w,h,trigger_style(p,field))
        app.button('charge_clear','Limpiar filtros',664,263,140,30,'plain',disabled=not p.filters and p.picker is None)
        txt(s,'ID observado' if l.tracks.by_observation else 'ID asistido',1217,270,13,MUTED,'mono','right')
        cols=[('id','ID',52,105),('epoch','Época',159,130),('zero','0 V',291,135),('on','Con campo',428,145),('r','r (µm)',575,145),('q','q (10⁻¹⁹ C)',722,195),('status','Reconstrucción',919,298)]
        rect(s,(45,307,1180,229),BG,5);rect(s,(45,307,1180,24),(32,47,51),4)
        mx,my=getattr(app,'mouse',(-1,-1))
        for field,label,x,w in cols:
            active=self.charge_sort_field==field;hover=x<=mx<x+w and 307<=my<331
            if active or hover:rect(s,(x-2,307,w,24),(38,62,60),3)
            txt(s,label,x,311,13,SEA if active or hover else MUTED,'mono')
            if active:txt(s,'↑' if self.charge_sort_ascending else '↓',x+w-5,311,12,SEA,'mono','right')
            app.zone(('charge_sort',field),(x,307,w,24))
        start=self.charge_page*CHARGE_PAGE_SIZE
        for j,r in enumerate(rows[start:start+CHARGE_PAGE_SIZE]):
            y=332+j*25;state=charge_state(r)
            if j%2==0:rect(s,(46,y,1178,24),(21,34,38),2)
            for field,label,x,w in cols:
                v=charge_value(r,field);co=TEXT
                if field=='status':
                    v=r['status'];co=SEA if state=='resolved' else AMBER if state=='provisional' else MUTED
                elif v is None:v='—';co=DIM
                elif field=='epoch':v=str(v+1)
                elif field in ('r','q'):
                    v=(f'{v*1e6:.3f}' if field=='r' else f'{v*1e19:+.3f}')+('*' if r.get('r_m' if field=='r' else 'q_C') is None else '')
                txt(s,str(v),x+w-12 if field in ('zero','on','r','q') else x,y+4,13,co,'mono','right' if field in ('zero','on','r','q') else 'left')
        if not rows:txt(s,'No hay registros con estos filtros.' if all_rows else 'Observa las mismas gotas a voltajes distintos.',52,350,16,MUTED)
        app.button('charge_prev','Anterior',52,551,111,32,disabled=self.charge_page==0)
        app.button('charge_next','Siguiente',171,551,111,32,disabled=self.charge_page>=last)
        if last:app.slider('charge_page','Página',self.charge_page/last,298,544,225,'')
        txt(s,f'{start+1}–{min(start+CHARGE_PAGE_SIZE,len(rows))} / {len(rows)}' if rows else '0 / 0',640,559,14,MUTED,'mono','right')
        app.button('export','Exportar CSV',1047,548,170,36,'primary')
        txt(s,'Época: intervalo de carga constante · 0 V y Con campo: tramos útiles · * estimación provisional, no entra en Cuantización.',52,594,13,MUTED)
        txt(s,'Ordena por columna · Los filtros solo cambian la vista, no los resultados ni la exportación.',52,614,12,DIM)
        self.draw_picker(app,p)

    def draw_charges_legacy(self,app):
        s=app.s
        results=app.lab.track_results()
        last=max(0,(len(results)-1)//8)
        self.charge_page=max(0,min(self.charge_page,last))
        rect(s,(27,170,1223,471),PANEL,9)
        txt(s,'Rastreo múltiple · cargas por gota',52,188,24,TEXT,'serif')
        txt(s,'Cada fila reúne los tramos de un ID durante un mismo estado de carga.',52,229,16,MUTED)
        mode='ID observado' if app.lab.tracks.by_observation else 'ID asistido'
        columns=[(mode,52),('Estado¹',215),('A 0 V',325),('Con campo',425),
                 ('r (µm)',570),('q (10⁻¹⁹ C)',706),('Medición',925)]
        for label,x in columns:txt(s,label,x,269,15,MUTED,'mono')
        for j,r in enumerate(results[self.charge_page*8:self.charge_page*8+8]):
            y=305+27*j
            provisional=r.get('estimator')=='general' and r['q_C'] is None
            rp=r.get('point_r_m') if provisional else r['r_m'];qp=r.get('point_q_C') if provisional else r['q_C']
            vals=[r['id'],str(r['epoch']+1) if r['epoch'] is not None else '—',
                  r['zero'],r['on'],f'{rp*1e6:.3f}'+('*' if provisional else '') if rp is not None else '—',
                  f'{qp*1e19:+.3f}'+('*' if provisional else '') if qp is not None else '—',r['status']]
            for value,(_,x) in zip(vals,columns):
                txt(s,str(value),x,y,15,TEXT,'mono')
        if not results:txt(s,'Observa las mismas gotas a voltajes distintos.' if app.lab.reconstruction_mode!='legacy' else 'Activa el rastreo en el ocular y observa las mismas gotas sin campo y con campo.',52,330,17,MUTED)
        txt(s,'¹ Un cambio de carga abre otro estado. * Provisional; no entra en Cuantización.' if app.lab.reconstruction_mode!='legacy' else '¹ Un cambio de carga abre otro estado. Se cuentan tramos con al menos cuatro muestras.',52,532,14,MUTED)
        app.button('charge_prev','Anterior',52,565,100,33)
        app.button('charge_next','Siguiente',160,565,105,33)
        txt(s,f'{self.charge_page+1} / {last+1}',281,571,15,MUTED,'mono')
        if getattr(app,'book_tab','charges')=='charges':app.button('track_fit','Ajustar separación',420,561,205,38,'primary')
        value='Sin estimación' if app.lab.candidate is None else f"Separación propuesta  {app.lab.candidate/1e-19:.3f} × 10⁻¹⁹ C"
        if getattr(app,'book_tab','charges')=='charges':txt(s,value,650,568,16,AMBER,'mono')
        app.button('export','Exportar CSV',1060,561,158,38)
        if getattr(app,'book_tab','charges')=='charges' and app.fit:txt(s,app.fit,420,608,14,AMBER)

    @property
    def only_id(self):return self.picker.filters.get('id')
    @only_id.setter
    def only_id(self,value):
        if value is None:self.picker.filters.pop('id',None)
        else:self.picker.filters['id']=value

    @property
    def only_voltage(self):return self.picker.filters.get('V')
    @only_voltage.setter
    def only_voltage(self,value):
        if value is None:self.picker.filters.pop('V',None)
        else:self.picker.filters['V']=value

    def filtered_ids(self):
        def matches(seg):
            r=self.groups[seg][0];v=self.only_voltage
            return (self.only_id is None or r[1]==self.only_id) and (v is None or (r[4]<0 if v=='negative' else r[4]>0 if v=='positive' else r[4]==v))
        def value(seg):
            rows=self.groups[seg];r=rows[0]
            return {'use':seg not in self.excluded,'segment':seg,'id':r[1],'V':r[4],
                    'N':len(rows),'duration':rows[-1][0]-r[0],'vy':self.slopes.get(seg,0.)}[self.sort_field]
        ids=sorted(seg for seg in self.all_ids if matches(seg))
        if self.sort_field=='vy':
            valid=[i for i in ids if i in self.slopes and len(self.groups[i])>=4]
            missing=[i for i in ids if i not in self.slopes or len(self.groups[i])<4]
            return sorted(valid,key=value,reverse=not self.sort_ascending)+missing
        return sorted(ids,key=value,reverse=not self.sort_ascending)

    def apply_filters(self,reset=True):
        self.ids=self.filtered_ids()
        if reset:
            self.segment_page=0;self.open_segment(self.ids[0] if self.ids else None)
        elif self.selected in self.ids:
            self.segment_page=self.ids.index(self.selected)//8
        else:
            self.segment_page=0;self.open_segment(self.ids[0] if self.ids else None)

    def sync_excluded(self,excluded):
        excluded=frozenset(excluded)
        if excluded!=self.excluded:
            self.excluded=excluded
            if self.sort_field=='use':self.apply_filters(False)

    def sort_by(self,field):
        if field not in ('use','segment','id','V','N','duration','vy'):return
        self.sort_ascending=not self.sort_ascending if field==self.sort_field else True
        self.sort_field=field;self.apply_filters()

    def filter_id(self):
        # Compatibility for older guided actions.
        self.only_id=None if self.only_id is not None else self.groups[self.selected][0][1] if self.selected is not None else None
        self.apply_filters(False)

    def filter_voltage(self):
        self.only_voltage=None if self.only_voltage is not None else self.groups[self.selected][0][4] if self.selected is not None else None
        self.apply_filters(False)

    def draw_picker(self,app,p=None):
        draw_menu(app,self.picker if p is None else p,rect)

    def draw(self,app):
        l,s=app.lab,app.s
        self.refresh(l.tracks)
        if self.samples_mode and self.selected is not None:
            self.draw_legacy(app);return
        excluded=l.track_excluded();self.sync_excluded(excluded)
        if self.selected not in self.ids:self.open_segment(self.ids[self.segment_page*8] if self.ids else None)
        rect(s,(27,170,560,470),PANEL,9);rect(s,(600,170,650,470),PANEL,9)
        txt(s,'Tramos de rastreo',46,184,22,TEXT,'serif')
        txt(s,f'{len(self.all_ids)-len(excluded)}/{len(self.all_ids)} incluidos · {len(self.ids)} visibles',46,214,13,SEA,'mono')
        txt(s,f'{len(l.tracks.rows)} observaciones',562,214,12,MUTED,'mono','right')
        p=self.picker
        for field,label in (('id','ID de rastreo'),('V','Voltaje')):
            x,y,w,h=p.picker_rect(field);v=p.filters.get(field)
            txt(s,label,x,y-16,12,MUTED)
            val='Todos' if v is None else str(v) if field=='id' else filter_label('V',v)
            app.button('track_filter_'+field,val,x,y,w,h,trigger_style(p,field))
        app.button('track_include_all',f'Incluir ({len(self.ids)})',46,288,135,29,disabled=not self.ids)
        app.button('track_exclude_all',f'Excluir ({len(self.ids)})',189,288,135,29,disabled=not self.ids)
        app.button('track_clear','Limpiar filtros',450,288,107,29,'plain',disabled=not p.filters and p.picker is None)
        cols=[('use','Usar',46,44),('segment','Tramo',92,60),('id','ID',154,60),('V','V (V)',216,77),('N','N',295,58),('duration','Δt (s)',355,101),('vy','v_y (µm/s)',458,112)]
        rect(s,(40,323,532,224),BG,5);rect(s,(40,323,532,21),(32,47,51),4)
        mx,my=getattr(app,'mouse',(-1,-1))
        for field,label,x,w in cols:
            active=self.sort_field==field;hovered=x<=mx<x+w and 323<=my<344
            if active or hovered:rect(s,(x-2,323,w,21),(38,62,60),3)
            txt(s,label,x,326,11 if field in ('use','vy') else 12,SEA if active or hovered else MUTED,'mono')
            if active:txt(s,'↑' if self.sort_ascending else '↓',x+w-5,326,11,SEA,'mono','right')
            app.zone(('track_sort',field),(x,323,w,21))
        for j,seg in enumerate(self.ids[self.segment_page*8:self.segment_page*8+8]):
            rows=self.groups[seg];r=rows[0];yy=346+j*25;on=seg not in excluded
            if seg==self.selected:rect(s,(41,yy-2,530,24),(45,67,66),3)
            elif j%2==0:rect(s,(41,yy-2,530,24),(21,34,38),2)
            rect(s,(48,yy+2,17,17),SEA if on else LINE,3,0 if on else 1)
            if on:txt(s,'✓',50,yy,13,BG)
            app.zone(('track_include',seg),(40,yy-2,39,24));app.zone(('segment',seg),(80,yy-2,492,24))
            for val,x in [(seg,92),(r[1],154)]:txt(s,val,x,yy,12,TEXT if on else DIM,'mono')
            vals=[(f'{r[4]:+g}' if r[4] else '0',285),(len(rows),343),(f'{(rows[-1][0]-r[0])/HZ:.2f}',447),(f'{self.slopes[seg]*1e6:+.2f}' if seg in self.slopes and len(rows)>=4 else '—',563)]
            for val,x in vals:txt(s,val,x,yy,12,TEXT if on else DIM,'mono','right')
        if not self.ids:txt(s,'No hay tramos con estos filtros.' if self.all_ids else 'Todavía no hay tramos de rastreo.',46,348,15,MUTED)
        last=max(0,(len(self.ids)-1)//8)
        app.button('trackbook_prev','Anterior',46,560,111,30,disabled=self.segment_page==0)
        app.button('trackbook_next','Siguiente',164,560,112,30,disabled=self.segment_page>=last)
        txt(s,f'{self.segment_page+1}/{last+1}' if self.ids else '0/0',562,568,13,MUTED,'mono','right')
        if last:app.slider('tracking_page','Página',self.segment_page/last,285,550,180,'')
        txt(s,'Ordena por columna · Incluir/Excluir abarca todas las páginas del filtro.',46,605,12,DIM)
        self.draw_picker(app)
        txt(s,'Trayectoria del tramo',620,184,22,TEXT,'serif')
        rect(s,(617,217,438,41),BG,6)
        app.button('track_position','Posición',620,220,138,35,'segment_on' if self.mode=='position' else 'segment')
        app.button('track_residuals','Residuos',767,220,138,35,'segment_on' if self.mode=='residuals' else 'segment')
        app.button('track_data','Datos',914,220,138,35,'segment_on' if self.mode=='data' else 'segment')
        if self.selected is None:
            txt(s,'Selecciona un tramo para inspeccionar sus datos.',620,341,15,MUTED)
            if not self.all_ids:txt(s,'Activa Rastreo múltiple en el ocular para registrar observaciones.',620,373,13,MUTED)
            app.button('export','Exportar CSV',995,590,232,34,'primary');return
        seg=self.selected;rows=self.groups[seg];r=rows[0];data=self.plot
        txt(s,f'ID {r[1]} · Tramo {seg} · {r[4]} V · '+('observado' if l.tracks.by_observation else 'asistido'),620,265,14,TEXT,'mono')
        if self.mode=='data':
            self.draw_data_table(app,rows)
        elif data:
            residual=self.mode=='residuals';points=data['residuals'] if residual else data['points']
            if points and data['fit']:
                app.book_trajectory_plot(points,[] if residual else data['fit'],residual)
            else:txt(s,'Sin ajuste válido: mínimo 4 muestras continuas.' if not data['fit'] else 'Sin residuos disponibles.',620,341,15,MUTED)
        if data:
            if self.mode=='data':
                rect(s,(617,505,615,1),LINE)
                rect(s,(617,551,615,1),LINE)
                for x in (790,940,1083):rect(s,(x,511,1,34),LINE)
            metrics=[('Velocidad vertical',('—' if data['vy'] is None else f"{data['vy']:+.2f} µm/s"),620,SEA),
                     ('Duración',f"{(rows[-1][0]-r[0])/HZ:.2f} s",805,TEXT),
                     ('Observaciones',str(data['count']),955,TEXT),
                     ('RMS',('—' if data['rms_um'] is None else f"{data['rms_um']:.2f} µm"),1098,TEXT)]
            for label,value,x,color in metrics:
                txt(s,label,x,508,12,MUTED);txt(s,value,x,526,15,color,'mono')
        context=l.tracks.context.get(seg)
        # Distinguish an optical slope from eligibility for charge reconstruction.
        results=l.track_results()
        if getattr(self,'_status_owner',None) is not results:
            self._status_owner=results
            self._used={i for g in results for i in g['used']}
        status='Tramo excluido' if seg in excluded else 'Sin contexto histórico' if context is None else 'Incluido · apto para reconstrucción' if seg in self._used else 'Incluido · no apto para reconstrucción'
        txt(s,status,620,561,13,SEA if self.mode=='data' and status=='Incluido · apto para reconstrucción' else DIM)
        if context:
            air=context[3]
            txt(s,f"{air['temperature_K']:.2f} K · {air['pressure_Pa']/1000:.2f} kPa",1228,561,12,MUTED,'mono','right')
        if getattr(app,'guided_demo',None) is None:
            app.button('export_figure','Exportar figura',809,590,180,34)
        app.button('export','Exportar CSV',995,590,232,34,'primary')

    def draw_data_table(self,app,rows):
        """Read-only observation table, six records per page, in acquisition order."""
        s=app.s;count=len(rows);last=max(0,(count-1)//6)
        self.sample_page=max(0,min(self.sample_page,last))
        first=self.sample_page*6;stop=min(first+6,count)
        txt(s,'Observaciones experimentales',620,285,12,MUTED)
        txt(s,f'{count} registros',1228,285,12,SEA,'mono','right')
        # Match the shared notebook table palette; keep a single outer contour.
        rect(s,(617,301,615,156),BG,5)
        rect(s,(618,302,613,22),(32,47,51),4)
        columns=(('t (s)',720),('x (mm)',833),('y (mm)',946),
                 ('V aplicado (V)',1083),('V ajustado (V)',1220))
        for label,x in columns:txt(s,label,x,306,11,MUTED,'mono','right')
        for j,sample in enumerate(rows[first:stop]):
            tick,_,xx,yy,volts,field,_,setpoint,_=sample
            y=324+j*22
            if j%2:rect(s,(618,y,613,22),(21,34,38),2)
            values=(f'{tick/HZ:.3f}',f'{xx*1000:+.4f}',f'{yy*1000:.4f}',volts,setpoint)
            for i,(val,(_,x)) in enumerate(zip(values,columns)):
                txt(s,val,x,y+3,13,SEA if i==3 else TEXT,'mono','right')
        rect(s,(617,301,615,156),LINE,5,1)
        app.button('track_data_prev','Anterior',620,471,111,30,disabled=self.sample_page==0)
        app.button('track_data_next','Siguiente',739,471,112,30,disabled=self.sample_page>=last)
        txt(s,f'{first+1}–{stop} / {count}' if count else '0/0',1228,478,13,MUTED,'mono','right')

    def draw_legacy(self, app):
        tr, s = app.lab.tracks, app.s
        self.refresh(tr)
        rect(s,(27,170,1223,471),PANEL,9)
        if not self.ids:
            txt(s,'Aún no hay muestras de rastreo.',52,224,26,TEXT,'serif')
            hint = ('En el ocular, haz clic en las gotas que quieras seguir.'
                    if tr.enabled and tr.chosen_only else 'En el ocular, pulsa Rastreo múltiple para empezar a registrar a 10 Hz.')
            txt(s,hint,52,277,17,MUTED)
            app.button('eye','Ir al ocular',52,336,168,40,'primary')
            return
        detail = self.selected is not None
        if detail:
            rows = self.groups[self.selected]
            txt(s,f'ID {rows[0][1]}   ·   Segmento {self.selected}',52,193,23,TEXT,'serif')
            app.button('track_samples','Volver a segmentos',1003,185,220,36)
            columns = [('t (s)',54),('x (mm)',156),('y (mm)',263),('V aplicado',375),('V ajustado',505),('Campo',632)]
            txt(s,'Altura y (mm) frente al tiempo (s)',730,255,18,TEXT)
            if self.selected in self.fits:graph(s,self.curve,(750,328,435,130))
            else:txt(s,'Sin trayectoria continua verificable.',750,363,15,MUTED)
            low = min(y for _,y in self.curve)
            high = max(y for _,y in self.curve)
            txt(s,f'{high:.4f} mm',750,301,13,MUTED,'mono')
            txt(s,f'{low:.4f} mm',750,468,13,MUTED,'mono')
            txt(s,f'{rows[0][0]/HZ:.2f} s',750,505,14,MUTED,'mono')
            txt(s,f'{rows[-1][0]/HZ:.2f} s',1186,505,14,MUTED,'mono','right')
            page, count = self.sample_page,len(rows)
        else:
            mode = 'por observación' if tr.by_observation else 'asistido'
            txt(s,f'{len(self.ids)} segmentos   ·   ID {mode}',52,193,22,TEXT,'serif')
            app.button('track_speeds','Velocidades',1003,185,220,36,'on' if tr.show_speeds else 'normal')
            columns = [('ID',54),('Segmento',134),('Inicio (s)',272),('Fin (s)',419),('Muestras',548),
                       ('Campo',690),('V aplicado',804),('vy (µm/s)',984)]
            page, count = self.segment_page,len(self.ids)
        for label,x in columns:
            txt(s,label,x,251,15,MUTED,'mono')
        for j in range(page*PAGE_SIZE,min(count,(page+1)*PAGE_SIZE)):
            y = 285 + (j%PAGE_SIZE)*30
            if detail:
                tick,_,xpos,ypos,volt,field,_,setpoint,_ = rows[j]
                values = [f'{tick/HZ:.3f}',f'{xpos*1000:+.4f}',f'{ypos*1000:.4f}',f'{volt:+d}',str(setpoint),'ON' if field else 'OFF']
            else:
                seg = self.ids[j]
                group = self.groups[seg]
                tick,identity,_,_,volt,field,*_ = group[0]
                values = [identity,seg,f'{tick/HZ:.2f}',f'{group[-1][0]/HZ:.2f}',len(group),
                          'ON' if field else 'OFF',f'{volt:+d}',f'{self.slopes[seg]*1e6:+.2f}' if seg in self.slopes else '—']
                app.zone(('segment',seg),(44,y-4,1180,28))
                if (j%2)==0:rect(s,(43,y-4,1178,28),BG,3)
            for value,(_,x) in zip(values,columns):
                txt(s,str(value),x,y,15,AMBER if x==54 and not detail else TEXT,'mono')
        app.button('trackbook_prev','Anterior',51,577,120,35)
        app.button('trackbook_next','Siguiente',182,577,125,35)
        txt(s,f'{page+1} / {(count-1)//PAGE_SIZE+1}',330,585,15,MUTED,'mono')
        last_page = (count-1)//PAGE_SIZE
        if last_page:
            app.slider('tracking_page','Página',page/last_page,508,571,438,f'{page+1} de {last_page+1}')
        app.button('export','Exportar CSV',1010,574,212,39,'primary')


class ReadingMotion:
    """The book has its own viewing time while the experiment is paused."""
    ROW_TIME = .42
    POINT_TIME = .72
    GRID_TIME = .55
    BADGE_TIME = 1.55

    def reset(self, lab):
        self.owner = lab
        self.seen = len(lab.readings)
        self.measured_ids = {r['id'] for r in lab.readings}
        self.results = lab.results() if self.seen else []
        self.charges = self.charge_map(self.results)
        self.clear()

    def clear(self):
        self.new_rows = set()
        self.new_points = set()
        self.read_age = self.POINT_TIME
        self.fit_age = self.BADGE_TIME
        self.compatible = False

    @staticmethod
    def charge_map(results):
        return {(r['id'],r['epoch'],r['method']):r['q_C'] for r in results if r['q_C'] is not None}

    def observe(self, lab, enabled):
        if self.owner is not lab or len(lab.readings)<self.seen:
            self.reset(lab)
        count = len(lab.readings)
        if count != self.seen:
            self.measured_ids.update(r['id'] for r in lab.readings[self.seen:])
            self.results = lab.results()
            updated = self.charge_map(self.results)
            if enabled:
                # At most six rows are on screen. Queue the most recent pageful.
                self.new_rows = {r['rid'] for r in lab.readings[max(self.seen,count-6):]}
                self.new_points = {k for k,v in updated.items() if self.charges.get(k)!=v}
                self.read_age = 0.
            self.charges = updated
            self.seen = count
        if not enabled:
            self.clear()
        return self.results

    def advance(self, seconds):
        self.read_age = min(self.POINT_TIME,self.read_age+seconds)
        self.fit_age = min(self.BADGE_TIME,self.fit_age+seconds)

    def fit(self, charges, candidate, distinct_drops):
        self.fit_age = 0.
        multiples = [max(1,round(q/candidate)) for q in charges]
        residual = (sum((q/candidate-n)**2 for q,n in zip(charges,multiples))/len(charges))**.5
        self.compatible = distinct_drops>=3 and len(set(multiples))>=2 and residual<=.10

    def row_progress(self, rid):
        return min(1.,self.read_age/self.ROW_TIME) if rid in self.new_rows else 1.

    def point_progress(self, group):
        return min(1.,self.read_age/self.POINT_TIME) if group in self.new_points else 1.
