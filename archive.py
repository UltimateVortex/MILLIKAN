"""Local SQLite sessions, SI-unit CSV exports and external tracking."""
import csv
import hashlib
import io
import json
import math
import os
import re
import sqlite3
import zlib
from pathlib import Path
from datetime import datetime
from errors import UserError
from tracking import segment_slopes
from physics import Lab, E, GAP, recorded_air, take_air, PX, HZ, OILS, GAP_MIN

HOME = Path(os.environ.get('MILLIKAN_DATA', Path.home()/('MillikanLabScientific' if any((Path(__file__).resolve().parent/name).exists() for name in ('edition.json','PUBLIC_EDITION_REQUIRED')) else 'MillikanLab')))
def stamp():
    return datetime.now().strftime('%Y%m%d-%H%M%S-%f')
def new_path():
    return HOME/'Sesiones'/('MILLIKAN-'+stamp()+'.millikan')
BIG = ('samples', 'reference_track', 'events')  # historiales que solo crecen: se guardan por bloques


def _dump(o):
    return json.dumps(o, separators=(',', ':'), allow_nan=False).encode()


def _signature(snap, ui):
    """Fingerprint the persisted state, not the SQLite revision or file date."""
    digest=hashlib.sha256()
    for key in sorted(snap):
        digest.update(_dump([key,snap[key]]))
    digest.update(_dump(ui))
    return digest.hexdigest()


def session_signature(lab, ui):
    return _signature(lab.snapshot(), dict(ui,excluded_track_segments=sorted(lab.track_excluded())))


SERIES = (*BIG, 'frames', 'readings', 'track_rows')
TAKE_SERIES = ('frames','air_changes','event_offsets')

def append_series(db, name, items):
    # Index seek on the compound primary key; no SUM over preceding blocks.
    last=db.execute('SELECT start+count FROM history WHERE name=? ORDER BY start DESC LIMIT 1',(name,)).fetchone()
    offset=last[0] if last else 0
    if offset>len(items):
        raise UserError('El historial guardado es más largo que el historial en memoria.')
    for start in range(offset,len(items),1024):
        block=items[start:start+1024]
        db.execute('INSERT INTO history VALUES (?,?,?,?)',(name,start,len(block),zlib.compress(_dump(block),3)))

def save(path, lab, ui):
    path=Path(path).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    ui=dict(ui,excluded_track_segments=sorted(lab.track_excluded()))
    snap=lab.snapshot()
    signature=_signature(snap,ui)
    series={name:snap.pop(name) for name in SERIES}
    snap['readings']=[]  # reserves the legacy field
    takes=snap.pop('captures')
    record=snap['record']
    if record:
        record=dict(record);snap['record']=record
        points=record.pop('points')
        pending_key=f"pending/{record['id']}/{record['method']}/{points[0][0]}/{len(lab.readings)}"
    else:pending_key=None
    owner=getattr(lab,'_archive_revisions',{}).get(str(path))
    db=sqlite3.connect(path)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS session (id INTEGER PRIMARY KEY, payload BLOB)')
            db.execute('CREATE TABLE IF NOT EXISTS history (name TEXT,start INTEGER,count INTEGER,payload BLOB,PRIMARY KEY(name,start))')
            db.execute('CREATE TABLE IF NOT EXISTS takes (id INTEGER PRIMARY KEY, payload BLOB)')
            old=db.execute('SELECT payload FROM session WHERE id=1').fetchone()
            previous=json.loads(zlib.decompress(old[0])) if old else {}
            rev=previous.get('revision')
            if old and owner != rev:
                raise UserError('Otra copia actualizó esta sesión. Vuelve a abrirla antes de guardar.')
            if previous.get('version')!=3:
                db.execute('DELETE FROM history')
                db.execute('DELETE FROM takes')
            for name,items in series.items():append_series(db,name,items)
            last=db.execute('SELECT MAX(id) FROM takes').fetchone()[0]
            first=max(0,last if last is not None else 0)
            for idx in range(first,len(takes)):
                take=takes[idx]
                head={k:v for k,v in take.items() if k not in TAKE_SERIES}
                head['series_lengths']={k:len(take.get(k,[])) for k in TAKE_SERIES}
                db.execute('INSERT OR REPLACE INTO takes VALUES (?,?)',(idx,_dump(head)))
                for k in TAKE_SERIES:
                    append_series(db,f'take/{idx}/{k}',take.get(k,[]))
            old_key=previous.get('pending_key')
            if old_key and old_key!=pending_key:
                db.execute('DELETE FROM history WHERE name=?',(old_key,))
            if pending_key:append_series(db,pending_key,points)
            next_revision=(rev or 0)+1
            core=dict(version=3,lab=snap,ui=ui,pending_key=pending_key,revision=next_revision,
                      lengths={name:len(items) for name,items in series.items()},take_count=len(takes),
                      pending_length=len(points) if pending_key else 0)
            db.execute('INSERT OR REPLACE INTO session VALUES (1,?)',(zlib.compress(_dump(core),3),))
        lab.__dict__.setdefault('_archive_revisions',{})[str(path)]=next_revision
        lab._exit_saved_signature=signature
    finally:db.close()


def load(path):
    """Read a consistent SQLite snapshot and report malformed session data to the player."""
    try:
        return _load(path)
    except UserError:
        raise
    except (zlib.error, UnicodeError, ValueError, KeyError, TypeError, IndexError,
            AttributeError, OverflowError, sqlite3.DatabaseError) as err:
        raise UserError('Archivo de sesión ilegible, incompleto o dañado.') from err

def _load(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        db.execute('BEGIN')
        r = db.execute('SELECT payload FROM session WHERE id=1').fetchone()
        if not r: raise UserError('El archivo no contiene una sesión.')
        try: data = json.loads(zlib.decompress(r[0]))
        except (json.JSONDecodeError, UnicodeDecodeError) as err:
            raise UserError('Formato de sesión no válido: el contenido no es legible.') from err
        if not isinstance(data, dict): raise UserError('Formato de sesión no válido: se esperaba un objeto.')
        version = data.get('version')
        if version not in (1, 2, 3): raise UserError('Versión de sesión incompatible.')
        lab, ui = data.get('lab'), data.get('ui')
        if not isinstance(lab, dict) or not isinstance(ui, dict):
            raise UserError('Formato de sesión no válido: faltan los campos lab o ui.')
        if version in (2,3):
            lab=dict(lab)
            try:
                if version==3:
                    takes=[]
                    for idx,header in db.execute('SELECT id,payload FROM takes ORDER BY id'):
                        if idx!=len(takes):raise UserError('Numeración de tomas dañada.')
                        take=json.loads(header)
                        if not isinstance(take,dict):raise UserError('Cabecera de toma dañada.')
                        takes.append(dict(take,frames=[],air_changes=[],event_offsets=[]))
                    lab['captures']=takes
                columns=SERIES if version==3 else BIG
                streams={k:[] for k in columns}
                for k,values in streams.items():lab[k]=values
                if version==3:
                    for idx,take in enumerate(takes):
                        for k in TAKE_SERIES:streams[f'take/{idx}/{k}']=take[k]
                    key=data.get('pending_key')
                    if key:
                        if not isinstance(lab.get('record'),dict):raise UserError('Lectura pendiente dañada.')
                        lab['record']['points']=streams[key]=[]
                for name,start,count,payload in db.execute('SELECT name,start,count,payload FROM history ORDER BY name,start'):
                    items=streams.get(name)
                    if items is None or start!=len(items):raise UserError('El historial de la sesión está incompleto.')
                    block=json.loads(zlib.decompress(payload))
                    if not isinstance(block,list) or len(block)!=count:raise UserError('Longitud de bloque inválida.')
                    items.extend(block)
                if version==3:
                    # Schema v3 writes every stream length, including empty
                    # streams. Missing metadata must not turn a truncated file
                    # into an apparently valid session.
                    expected=data.get('lengths')
                    if not isinstance(expected,dict) or set(expected)!=set(SERIES):
                        raise UserError('Faltan metadatos del historial guardado.')
                    expected=dict(expected)
                    if type(data.get('take_count')) is not int or data['take_count']!=len(takes):
                        raise UserError('Faltan tomas de la sesión.')
                    for idx,take in enumerate(takes):
                        sizes=take.pop('series_lengths',None)
                        if not isinstance(sizes,dict) or set(sizes)!=set(TAKE_SERIES):
                            raise UserError('Faltan metadatos de una toma guardada.')
                        for k,n in sizes.items():expected[f'take/{idx}/{k}']=n
                    pending=data.get('pending_length')
                    if type(pending) is not int or pending<0 or (not key and (pending or lab.get('record'))):
                        raise UserError('Metadatos de lectura pendiente inválidos.')
                    if key:expected[key]=pending
                    if set(expected)!=set(streams) or any(type(n) is not int or n<0 or len(streams[name])!=n for name,n in expected.items()):
                        raise UserError('Faltan muestras de un historial guardado.')
            except (json.JSONDecodeError,UnicodeDecodeError) as err:
                raise UserError('Formato de sesión no válido: historial ilegible.') from err
    finally:
        db.close()
    try:
        restored=Lab.restore(lab)
        if version==3:restored._archive_revisions={str(Path(path).resolve()):data['revision']}
        excluded=ui.get('excluded_track_segments',[])
        if isinstance(excluded,(list,tuple)):
            # Restore selection without invalidating a candidate saved for that selection.
            known={r[6] for r in restored.tracks.rows}
            restored._excluded_track_segments=frozenset(i for i in excluded if type(i) is int and i in known)
        return restored,ui
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as err:
        raise UserError('Formato de sesión no válido: datos de laboratorio dañados.') from err

def capture_calibration(take, fallback_gap=GAP):
    """Immutable per-take SI calibration; historical captures used PX."""
    try:
        center=float(take['center']); scale=float(take.get('px_m',PX))
        gap=float(take.get('placas_m',fallback_gap))
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        raise UserError('Calibración REC inválida.') from exc
    if not (math.isfinite(center) and math.isfinite(scale) and scale>0
            and GAP_MIN<=gap<=GAP and 0<=center<=gap):
        raise UserError('Calibración REC inválida.')
    return center,scale,gap


def read_capture(lab,take,first,last,drop_id):
    """Fit one continuously observed drop in an ordered REC interval."""
    frames=take['frames']
    if drop_id not in lab.drops or not 0<=first<last<len(frames):
        raise UserError('Selecciona una gota y marca inicio y final en orden.')
    selected=frames[first:last+1]
    center,scale,gap=capture_calibration(take,lab.gap)
    ticks=[fr[0] for fr in selected]
    if any(type(t) is not int or t<0 for t in ticks) or any(b<=a for a,b in zip(ticks,ticks[1:])):
        raise UserError('Los cuadros REC deben tener tiempos crecientes.')
    t0,t1=ticks[0],ticks[-1]
    offsets=take.get('event_offsets',[])
    if offsets:
        if len(offsets)!=len(frames):raise UserError('Índice de eventos REC incompleto.')
        ix=offsets[first:last+1]
        if any(type(i) is not int or not 0<=i<=len(lab.events) for i in ix) or any(b<a for a,b in zip(ix,ix[1:])):
            raise UserError('Índice de eventos REC inválido.')
        events=lab.events[ix[0]:ix[-1]]
    else:
        # Without offsets the ordering of changes at an endpoint is unknown.
        events=[e for e in lab.events if t0<=e['tick']<=t1]
    if any(t0<start<=t1 for start,_ in take.get('air_changes',[])) or any(e['event']=='atmosfera' for e in events):
        raise UserError('Elige un tramo con temperatura y presión constantes.')
    if any(e['event'] in ('sign','volts','field','brown','light','focus','center','montaje') or
           (e['event']=='ionizacion' and e.get('id')==drop_id) for e in events):
        raise UserError('Elige un intervalo con condiciones y carga constantes.')
    points=[];states=set()
    for tick,V,dots in selected:
        matches=[(y,epoch,n) for i,x,y,epoch,n in dots if i==drop_id]
        if len(matches)!=1:
            raise UserError('La gota debe ser visible una sola vez en cada cuadro del tramo.')
        y,epoch,n=matches[0]
        points.append((tick/HZ,center-y/scale));states.add((V,epoch,n))
    if len(states)!=1:raise UserError('Elige un tramo visible de campo y carga constantes.')
    V,epoch,n=states.pop()
    meta=dict(id=drop_id,method='Asistido',oil=lab.drops[drop_id].oil,
        epoch=epoch,n_ref=n,V=V,air=take_air(take,t0).data(),placas_m=gap)
    start=take.get('event_start')
    if offsets and type(start) is int and 0<=start<=ix[0] and type(take.get('brown_at_start')) is bool:
        brown=take['brown_at_start']
        for ev in lab.events[start:ix[0]]:
            if ev['event']=='brown':brown=ev['value']
        meta['noise_model']=dict(brown=brown,pixel_m=1/scale)
    return lab.add_reading(meta,points)


def write_csv(folder,name,cols,rows):
    with (folder/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f);w.writerow(cols);w.writerows(rows)
def export(lab,reference=False, *, reading_ids=None, dest=None):
    if reading_ids is not None:reading_ids=list(reading_ids)
    dest=HOME/'Exportaciones'/stamp() if dest is None else Path(dest)
    dest.mkdir(parents=True)
    write_csv(dest,'rastreo_multiple.csv',['t_s','id','x_m','y_m','V','campo','segmento','V_ajustado','polaridad','placas_m','tipo_id'],
              ([tick/HZ,i,x,y,V,int(field),seg,setpoint,sign,lab.gap,
                "observacion" if lab.tracks.by_observation else "asistido"]
               for tick,i,x,y,V,field,seg,setpoint,sign in lab.tracks.rows))
    excluded=lab.track_excluded()
    write_csv(dest,'seleccion_segmentos.csv',['segmento','incluido'],
              ((seg,int(seg not in excluded)) for seg in sorted({r[6] for r in lab.tracks.rows})))
    if lab.tracks.show_speeds:
        write_csv(dest,'velocidades_segmentos.csv',['id','segmento','muestras','vx_m_s','vy_m_s'],
                  segment_slopes(lab.tracks.rows))
    write_csv(dest,'trayectorias.csv',['tick','t_s','gota','x_m','y_m','visible'],
              ((tick,tick/HZ,i,x,y,int(y is not None)) for tick,i,x,y in lab.samples))
    cols=['rid','id','epoch','method','oil','V','t0_s','t1_s','y0_m','y1_m','count','v_m_s','rms_m']
    def reading_values(row):
        air=recorded_air(row)
        return [row[k] for k in cols]+[air.temperature_K,air.pressure_Pa,air.density,air.eta,row.get('placas_m',GAP),air.slip_model]
    write_csv(dest,'lecturas.csv',cols+['temperatura_K','presion_Pa','rho_aire_kg_m3','eta_Pa_s','placas_m','modelo_cunningham'],
              (reading_values(r) for r in lab.readings))
    cols=['id','epoch','method','r_m','q_C']
    tracked=lab.track_results()
    results=lab.results(reading_ids=reading_ids)+[r for r in tracked if r['r_m'] is not None]
    if reading_ids is not None:
        chosen=set(reading_ids)
        write_csv(dest,'seleccion_lecturas.csv',['rid','incluida'],((r['rid'],int(r['rid'] in chosen)) for r in lab.readings))
    write_csv(dest,'resultados.csv',cols,([r[k] for k in cols] for r in results))
    if lab.reconstruction_mode!='legacy':
        diagnostics=lab.results(reading_ids=reading_ids)+tracked
        fields=['id','epoch','method','estimator','reconstruction_status','status','point_r_m','point_q_C','u_r_m','u_q_C','r_m','q_C','reading_count','voltage_count','diagnostic']
        write_csv(dest,'reconstruccion_general.csv',fields+['origen','base_incertidumbre','cov_rq','corr_rq','tramos','radio_comun_tramos_json','orden_covarianza_cargas_json','covarianza_conjunta_json','presupuesto_velocidades_json'],
                  ([r.get(k) for k in fields]+[r.get('fit',{}).get(k) for k in ('origin','uncertainty_basis','cov_rq','corr_rq')]+[' '.join(map(str,r.get('reading_ids',r.get('used',[])))),json.dumps(r.get('shared_epoch_tramos')) if r.get('shared_epoch_tramos') else None,json.dumps(r.get('fit',{}).get('charge_epochs')) if r.get('shared_epoch_tramos') else None,json.dumps(r.get('fit',{}).get('joint_covariance')) if r.get('shared_epoch_tramos') else None,json.dumps(r.get('fit',{}).get('velocity_budgets')) if r.get('fit',{}).get('velocity_budgets') else None] for r in diagnostics))
    from estimator_comparison import compare_estimators, csv_rows, CSV_COLUMNS
    write_csv(dest,'comparacion_estimadores.csv',CSV_COLUMNS,csv_rows(compare_estimators(lab,reading_ids=reading_ids)))
    # Exact primary combined analysis inputs, including the reason a row does
    # not enter the spacing fit. Keep descriptive result exports unchanged.
    from session_reconstruction import measurement_pool
    from spacing import observations
    pool=measurement_pool(lab,lab.results(reading_ids=reading_ids))
    measured=[r for r in pool if r['q_C'] not in (None,0)]
    sigmas={id(r):u for r,u in observations(lab,measured,reading_ids=reading_ids)}
    def quant_rows():
        for r in pool:
            q=r['q_C'];u=sigmas.get(id(r))
            apt=u is not None and math.isfinite(q) and math.isfinite(u) and u>0 and abs(q)>2*u
            reason='Apta' if apt else 'Carga nula' if q==0 else 'Sin incertidumbre utilizable' if u is None else 'No supera 2u'
            yield [r['id'],r['epoch'],r['method'],lab.reconstruction_mode,q,u,int(apt),reason,
                   ' '.join(map(str,r.get('reading_ids',r.get('used',[])))),
                   json.dumps(r.get('shared_epoch_tramos')) if r.get('shared_epoch_tramos') else None]
    write_csv(dest,'entrada_cuantizacion.csv',['id','epoch','method','estimador_principal','q_C','u_q_C','apta_ajuste','diagnostico','tramos','radio_comun_tramos_json'],quant_rows())
    write_csv(dest,'cargas_rastreo.csv',
              ['id','tipo_id','epoch','method','segmentos_medidos','tramos_0V','tramos_con_campo','r_m','q_C','estado'],
              ((r['id'],'observacion' if lab.tracks.by_observation else 'asistido',r['epoch'],r['method'],
                ' '.join(map(str,r['used'])),r['zero'],r['on'],r['r_m'],r['q_C'],r['status']) for r in tracked))
    def scrub(ev):
        return {k:v for k,v in ev.items() if k not in ('tick','event') and (reference or k not in ('r_m','n','dn','center_y_m','volume_m3'))}
    write_csv(dest,'eventos.csv',['tick','t_s','evento','datos_json'],
              ([ev['tick'],ev['tick']/HZ,ev['event'],json.dumps(scrub(ev),ensure_ascii=False)] for ev in lab.events))
    write_csv(dest,'captura.csv',['tick','t_s','centro_y_m','V','px_logicos_por_m','ancho_ventana_px','alto_ventana_px'],lab.frames)
    # Noise metadata belongs to the acquisition, not the current lab settings.
    def uncertainty_provenance():
        for r in lab.readings:
            n=r.get('noise_model') or {}
            yield ['lectura',r['rid'],r['method'],n.get('brown'),n.get('pixel_m')]
        for seg in sorted({r[6] for r in lab.tracks.rows}):
            n=lab.tracks.noise_context.get(seg) or {}
            yield ['rastreo',seg,'Rastreo múltiple',n.get('brown'),n.get('pixel_m')]
    write_csv(dest,'procedencia_incertidumbre.csv',['tipo','tramo','metodo','browniano','pixel_m'],uncertainty_provenance())
    write_csv(dest,'muestras_por_tramo.csv',['lectura','t_s','y_m'],
              ((r['rid'],t,y) for r in lab.readings for t,y in r.get('observed',r.get('external',[]))))
    write_csv(dest,'tracker_importado.csv',['lectura','t_s','y_m'],
              ((r['rid'],t,y) for r in lab.readings for t,y in r.get('external',[])))
    provenance_cols=['archivo','sha256','lectura_origen','unidad_vertical','eje','tiempo_relativo',
                     't_externo_inicial_s','t_referencia_inicial_s','t_referencia_final_s',
                     'muestras_archivo','muestras_usadas','muestras_fuera']
    write_csv(dest,'tracker_importaciones.csv',['lectura']+provenance_cols,
              ([r['rid']]+[r['tracker_import'].get(k) for k in provenance_cols]
               for r in lab.readings if 'tracker_import' in r))
    def changes():
        for number,take in enumerate(lab.captures,1):
            if 'event_start' not in take:continue
            for ev in lab.events[take['event_start']:take.get('event_end',len(lab.events))]:
                if ev['event'] in ('inicio_captura','fin_captura','volts','field','sign','source','source_kind','ionizacion','corona_preparada','corona_cancelada','corona_carga','corona_descarga','ultima_disparo','ultima_fin','oblivion_inicio','oblivion_purga','cinematica_inicio','cinematica_aplicada','purga_camara','atmosfera','brown','light','focus','center','montaje','contacto'):
                    yield number,ev['tick'],ev['tick']/HZ,ev['event'],json.dumps(scrub(ev),ensure_ascii=False)
    write_csv(dest,'eventos_captura.csv',['toma','tick','t_s','evento','datos_json'],changes())
    def capture_rows(positions=False):
        for k,take in enumerate(lab.captures,1):
            center,scale,gap=capture_calibration(take,lab.gap)
            for number,fr in enumerate(take['frames'],1):
                tick,V,dots=fr
                if positions:
                    for i,x,y,epoch,n in dots:
                        yield k,tick,tick/HZ,i,x/scale,center-y/scale,V
                else:
                    yield k,number,tick,tick/HZ,center,V,scale,gap,len(dots)
    write_csv(dest,'cuadros_rec.csv',['toma','cuadro','tick','t_s','centro_y_m','V','px_logicos_por_m','placas_m','gotas_visibles'],capture_rows())
    write_csv(dest,'posiciones_capturadas.csv',['toma','tick','t_s','gota','x_m','y_m','V'],capture_rows(True))
    if reference:
        write_csv(dest,'trayectoria_referencia.csv',['tick','gota','x_m','y_m','r_m','q_C'],lab.reference_track)
        cols=['id','epoch','method','r_m','q_C','r_ref_m','q_ref_C']
        write_csv(dest,'referencia.csv',cols,([r[k] for k in cols[:5]]+[lab.drops[r['id']].r,r['n_ref']*E] for r in lab.results(reading_ids=reading_ids)))
    (dest/'sesion.json').write_text(json.dumps(dict(semilla=lab.seed,modo_reconstruccion=lab.reconstruction_mode,placas_m=lab.gap,temperatura_K=lab.air.temperature_K,presion_Pa=lab.air.pressure_Pa,
        rho_aire_kg_m3=lab.air.density,eta_Pa_s=lab.air.eta,modelo_cunningham=lab.air.slip_model,
        aceites_kg_m3=OILS,Hz=HZ,px_logicos_m=PX,candidato_e_C=lab.candidate,referencia=reference,lecturas_incluidas=reading_ids,segmentos_excluidos=sorted(excluded),
        estado_electrico_final=lab.electrical_state(),
        fuente_continua=lab.source_kind if lab.source_kind in ('xray','uv') else None,fuente_seleccionada=lab.source_kind,corona=dict(descargas=lab.corona_count,media_e=lab.corona_mean,dispersion_e=lab.corona_spread,probabilidad_pct=lab.corona_probability,signo=lab.corona_sign,escala=lab.corona_size),pulso_estilo=lab.pulse_style,ultima_modo=lab.ultima_mode,ultima_tamano=lab.ultima_size,
        carga_inicial=lab.birth_charge_options(),ionizacion_frecuencia=lab.ion_scaling,fuentes_continuas={k:lab.ion_parameters(k) for k in ('xray','uv')},modelo_ionizacion_vigente='poisson_v1',pulsos_lanzados=lab.ultima_count),indent=2),encoding='utf-8')
    return dest

def _track_column(value):
    """Return a normalized column name and an optional declared unit."""
    value=value.strip().lower().replace('μ','µ')
    match=re.fullmatch(r'([^_(\[]+?)\s*(?:_([^_]+)|\(([^)]+)\)|\[([^\]]+)\])?',value)
    if not match:return value,None
    name=match.group(1).strip()
    unit=next((part.strip() for part in match.groups()[1:] if part is not None),None)
    return name,('µm' if unit=='um' else unit)


def import_track(path,lab,ref,unit='m',axis=1,relative=True):
    """Import one calibrated track; never silently skip malformed samples."""
    path=Path(path)
    data=path.read_bytes()
    try:
        raw=data.decode('utf-8-sig').splitlines()
    except UnicodeError as exc:
        raise UserError('Tracker: guarda el archivo de texto en UTF-8.') from exc
    factors={'m':1.,'mm':.001,'µm':1e-6}
    if unit not in factors or type(axis) is not int or axis not in (-1,1) or type(relative) is not bool:
        raise UserError('Unidad vertical, orientación o base temporal no válida.')
    try:
        start,end=float(ref['t0_s']),float(ref['t1_s'])
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        raise UserError('Tramo de referencia inválido.') from exc
    if not (math.isfinite(start) and math.isfinite(end) and 0<=start<end):
        raise UserError('Tramo de referencia inválido.')
    if lab.crosses_charge(lab.charge_history().get(ref['id'],()),start,end,epoch=ref.get('epoch')):
        raise UserError('Tracker: el tramo de referencia contiene un cambio de carga.')
    factor=factors[unit]
    header=None
    for j,line in enumerate(raw[:25]):
        for delim in ['\t',';',',']:
            try:keys=[_track_column(v) for v in next(csv.reader([line],delimiter=delim,strict=True))]
            except (csv.Error,StopIteration):continue
            times=[k for k,(name,_) in enumerate(keys) if name in ('t','time','tiempo')]
            heights=[k for k,(name,_) in enumerate(keys) if name=='y']
            if times and heights:
                if len(times)!=1 or len(heights)!=1:
                    raise UserError('Tracker: exporta una sola trayectoria con una columna t y una y.')
                ti,yi=times[0],heights[0]
                time_unit,vertical_unit=keys[ti][1],keys[yi][1]
                if time_unit is not None and time_unit not in ('s','sec','seg'):
                    raise UserError('Tracker: el tiempo debe estar en segundos (s).')
                if vertical_unit is not None and vertical_unit not in factors:
                    raise UserError('Tracker: unidad vertical no admitida (m, mm, µm).')
                if vertical_unit is not None and vertical_unit!=unit:
                    raise UserError(f'Tracker: el archivo declara {vertical_unit}; selecciona esa unidad.')
                groups=[k for k,(name,_) in enumerate(keys) if name in ('id','gota','lectura','toma','segmento','track','epoch')]
                header=(j,delim,ti,yi,len(keys),groups);break
        if header:break
    if not header:raise UserError('Se requieren columnas t, y o t_s, y_m. Consulta la guía.')
    j,delim,ti,yi,width,groups=header
    pts=[];identity=None
    reader=csv.reader(raw[j+1:],delimiter=delim,strict=True)
    try:
        for row in reader:
            line=j+1+reader.line_num
            if not row or (len(row)==1 and not row[0].strip()):continue
            if len(row)!=width:
                raise UserError(f'Tracker: número de columnas incorrecto en la línea {line}.')
            group=tuple(row[k].strip() for k in groups)
            if any(not v for v in group) or (identity is not None and group!=identity):
                raise UserError('Tracker: exporta una sola gota, toma, época y tramo por archivo.')
            identity=group
            try:t,y=[float(row[k].strip().replace(',','.')) for k in (ti,yi)]
            except ValueError as exc:
                raise UserError(f'Tracker: posición o tiempo ausente/no numérico en la línea {line}.') from exc
            y*=factor*axis
            if not (math.isfinite(t) and math.isfinite(y)):
                raise UserError(f'Tracker: tiempo o posición no finitos en la línea {line}.')
            if pts and t<=pts[-1][0]:raise UserError('El tiempo externo debe ser estrictamente creciente, sin duplicados.')
            pts.append((t,y))
    except csv.Error as exc:
        raise UserError('Tracker: formato de texto delimitado inválido.') from exc
    if len(pts)<2:raise UserError('El archivo requiere dos o más posiciones válidas.')
    first=pts[0][0]; count=len(pts)
    aligned=[]
    for t,y in pts:
        mapped=(t-first)+start if relative else t
        if not math.isfinite(mapped):raise UserError('Tracker: tiempo alineado no finito.')
        if start-1e-7<=mapped<=end+1e-7:
            aligned.append((min(end,max(start,mapped)),y))
    if len(aligned)<2:raise UserError('Tracker: no hay suficientes posiciones dentro del tramo seleccionado.')
    provenance=dict(archivo=path.name,sha256=hashlib.sha256(data).hexdigest(),
        lectura_origen=ref.get('rid'),unidad_vertical=unit,eje=axis,
        tiempo_relativo=relative,t_externo_inicial_s=first,
        t_referencia_inicial_s=start,t_referencia_final_s=end,
        muestras_archivo=count,muestras_usadas=len(aligned),muestras_fuera=count-len(aligned))
    return lab.add_reading(dict(ref,method='Tracker',external=aligned,tracker_import=provenance),aligned)
