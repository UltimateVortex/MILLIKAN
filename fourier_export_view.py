"""60Z: immutable explorer snapshot, derived only from accepted observations.
Export block endpoints, exact partial sums, the actual cursor and source rows.
No reference charge; no mutation of the scientific analysis or playback.
"""
import math,json,csv
from pathlib import Path
from fourier_construction import Construction
from fourier_explorer import selected_frequency,complex_at,comparison,axis_value
from figure_export import Figure
from fourier_display import visible_components


def _xy(z):return [z.real,z.imag]

def _trajectory(build,k,name):
    trace=build.trace(k,2000)
    full=build.partial(build.total);z=build.partial(k)
    term=build.term(k)
    return dict(name=name,frequency=build.frequency,delta=1/build.frequency,total=build.total,k=k,
        value=_xy(z),full=_xy(full),segments=[(j,v.real,v.imag) for j,v in trace],
        block_sampled=k>2000,active_term=None if term is None else dict(rows=[item[2]+1 for item in term[0]],argument=term[1],normalized=_xy(term[2])))


def snapshot(app,rows,grouped,data,mode):
    include=getattr(app,'fourier_all',False);view=getattr(app,'fourier_view','spectrum');delta=getattr(app,'fourier_delta_axis',False)
    owner=getattr(app,'fourier_cursor_owner',None)
    cursor=getattr(app,'fourier_cursor',None) if owner and owner[0] is data and owner[1]==mode and owner[2] is app.lab else None
    f=selected_frequency(data,cursor)
    if f is None:return None
    labels=grouped[1] if grouped and tuple(rows)==tuple(grouped[0]) and not grouped[2] else None
    build=Construction(rows,f,mode,include,labels);trajectories=[];progress=None;speed=None
    if view=='construction':
        o=getattr(app,'fourier_build_owner',None);state=getattr(app,'fourier_build',None)
        if o and o[0] is app.lab and o[1] is data and o[2:]==(mode,f,include) and state is not None:
            trajectories=[_trajectory(state,state.k,'construccion')];progress=state.k/state.total;speed=state.speed
    elif view in ('pair','sweep'):
        o=getattr(app,'fourier_anim_owner',None);state=getattr(app,'fourier_anim',None)
        if o and o[0] is app.lab and o[1] is data and o[2:]==(mode,include,view) and state is not None:
            progress=state.progress;speed=state.speed
            if view=='pair':trajectories=[_trajectory(a,state.index(),name) for a,name in zip(state.states,('pico_A','pico_B'))]
            else:
                f=state.frequency;trajectories=[_trajectory(state.construction(),state.construction().total,'barrido')]
    z=complex_at(rows,f,mode,include)
    selected=visible_components(app) if mode=='absolute' and view=='spectrum' else ('mod',)
    return dict(schema=1,view=view,method=mode,axis='delta' if delta else 'frequency',frequency=f,delta=1/f,
        bounds=data['bounds'],include_all=include,components=selected!=('mod',),visible_components=selected,value=_xy(z),phase_deg=math.degrees(math.atan2(z.imag,z.real)) if abs(z)>1e-15 else None,
        progress=progress,speed=speed,trajectories=trajectories,normalization='total de términos M; no se omiten términos',order='|q| ascendente; pares por segundo índice; conjugados consecutivos en simétrico',
        sources=[dict(row=i+1,group=g,q=q,u=u) for q,u,i,g in build.items],
        units={'q':'10^-19 C','f':'10^19 C^-1','delta':'10^-19 C','complex':'dimensionless'})


def explorer_figures(s,data,rows):
    if not s:return [],None
    mode=s['method'];view=s['view'];delta=s['axis']=='delta';axis='Separación (10^-19 C)' if delta else 'Frecuencia (10^19 C^-1)'
    def curve(series):return tuple(sorted((axis_value(f,delta),v) for f,v in series))
    out=[];chosen=None;freq=s['frequency'];marker=axis_value(freq,delta)
    series=tuple((r[0],r[2 if mode=='differences' else 1]) for r in data['rows'])
    z=complex(*s['value']);val=z.real if mode=='differences' else abs(z);ylabel='D' if mode=='differences' else '|H|' if mode=='absolute' else '|F|'
    out.append(Figure('fourier_cursor','Espectro y cursor',axis,ylabel,points=((marker,val),),line=curve(series),guides=(marker,),note=f'f={freq:.7g}; separación={1/freq:.7g}. Cursor, no nuevo ajuste.',line_label='Espectro',point_label='Cursor'))
    if view=='sweep' and s['progress'] is not None:
        revealed=tuple((f,v) for f,v in series if f<=freq)+((freq,val),)
        out.append(Figure('fourier_barrido','Barrido espectral',axis,ylabel,line=curve(series),extra_lines=(('Región recorrida',curve(revealed)),),points=((marker,val),),note=f'Barrido {100*s["progress"]:.2f}%; f creciente.',line_label='Espectro completo',point_label='Cursor'))
    if view=='compare':
        curves=comparison(data,rows,mode,s['include_all'])
        out.append(Figure('fourier_comparacion','Comparación de espectros',axis,'Amplitud / coherencia',line=curve(curves[0][1]),extra_lines=tuple((name,curve(seq)) for name,seq in curves[1:]),note='Misma muestra y banda. D es una transformación de la potencia de F.',line_label='Directo |F|'))
    if s['components']:
        selected=s.get('visible_components',('re','im'))
        sources={'mod':('|H|',curve(tuple((r[0],r[1]) for r in data['rows']))),'re':('Re H',curve(tuple((r[0],r[2]) for r in data['rows']))),'im':('Im H',curve(data['imaginary_rows']))}
        lines=[sources[k] for k in selected]
        marker_values={'mod':abs(z),'re':z.real,'im':z.imag}
        out.append(Figure('fourier_componentes','Componentes de las diferencias absolutas',axis,' / '.join(label for label,_ in lines),line=lines[0][1],extra_lines=tuple(lines[1:]),points=tuple((marker,marker_values[k]) for k in selected),point_label='Cursor',guides=(marker,),zero=True,note=f'f={freq:.7g}; Re={z.real:+.6g}; Im={z.imag:+.6g}',line_label=lines[0][0]))
    if view=='validation' and data.get('validation'):
        controls=data['validation']['controls'];obs=curve(tuple((r[0],r[1]) for r in data['rows']))
        extra=tuple((label,curve(tuple((r[0],r[1]) for r in controls[name]['example']['rows']))) for name,label in [('continuous','Continuo'),('discrete','Discreto')] if controls[name]['example']['rows'])
        out.append(Figure('fourier_validacion_vista','Espectro y controles sintéticos',axis,'|H|' if mode=='absolute' else '|F|',line=obs,extra_lines=extra,note='Primera réplica de cada control. Comparación ilustrativa, no prueba de hipótesis.',line_label='Observado'))
    traces=s['trajectories'];limit=max(.01,1.12*max([abs(z)]+[math.hypot(r,i) for t in traces for _,r,i in t['segments']]))
    out.append(Figure('fourier_plano','Plano complejo del cursor','Re','Im',points=(_xy(z),),line=((0,0),_xy(z)),complex_limit=max(.01,1.12*abs(z)),note=f'f={freq:.7g}; Δ={1/freq:.7g}; escala isotrópica.',line_label='Resultante',point_label='Cursor'))
    for t in traces:
        out.append(Figure('fourier_'+t['name']+'_trayectoria','Suma compleja · '+t['name'].replace('_',' '),'Re','Im',points=(tuple(t['value']),),line=tuple((r,i) for _,r,i in t['segments']),complex_limit=limit,note=f'f={t["frequency"]:.7g}; {t["k"]}/{t["total"]} términos; extremos exactos'+(' por bloques.' if t['block_sampled'] else '.'),line_label='Suma acumulada',point_label='Resultante'))
    if len(traces)==2:
        a,b=traces
        out.append(Figure('fourier_picos_AB','Comparación A/B · sumas complejas','Re','Im',points=(tuple(a['value']),tuple(b['value'])),line=tuple((r,i) for _,r,i in a['segments']),extra_lines=(('Pico B',tuple((r,i) for _,r,i in b['segments'])),),complex_limit=limit,note=f'A: Δ={a["delta"]:.6g}; B: Δ={b["delta"]:.6g}; {a["k"]}/{a["total"]} términos; escala común.',line_label='Pico A',point_label='Resultantes'))
    chosen={'spectrum':'fourier_componentes' if s['components'] else 'fourier_cursor','compare':'fourier_comparacion','plane':'fourier_plano','construction':'fourier_construccion_trayectoria','sweep':'fourier_barrido','pair':'fourier_picos_AB','validation':'fourier_validacion_vista'}.get(view)
    if chosen not in [f.name for f in out]:chosen=None
    return out,chosen


def write_snapshot(folder,s):
    folder=Path(folder)
    (folder/'fourier_explorador.json').write_text(json.dumps(s,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    def save(name,header,rows):
        with (folder/name).open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(header);w.writerows(rows)
    save('fourier_fuentes.csv',('fila','gota','Q_1e-19_C','u_1e-19_C'),((a['row'],a['group'],a['q'],a['u']) for a in s['sources']))
    for t in s['trajectories']:
        save('fourier_'+t['name']+'_suma.csv',('terminos_acumulados','Re','Im','modulo'),((j,r,i,math.hypot(r,i)) for j,r,i in t['segments']))
