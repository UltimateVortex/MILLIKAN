"""54E: inspect reconstructed results without using reference charges or changing estimates."""
from statistics import mean
import math
from physics import recorded_air, Air, OILS, drag, weight, force_voltage_fit
from tracking import segment_slopes


def result_key(row):
    return (row['method'], row['id'], row['epoch'], row.get('drop_id'))


def result_rows(source, individual, tracked, combined):
    return list({'individual': individual, 'tracking': tracked, 'combined': combined}[source])


def source_records(lab, row, reading_ids):
    """Use the same admissible rows as Lab.results/track_results (not passive samples)."""
    if row['method']=='Rastreo múltiple':
        used=set(row['used'])-lab.track_excluded()
        first={}
        for sample in lab.tracks.rows:
            if sample[6] in used: first.setdefault(sample[6],sample)
        fits={seg:(n,v) for _,seg,n,_,v in segment_slopes(lab.tracks.rows)}
        fields=[]
        for seg in row['used']:
            context=lab.tracks.context.get(seg)
            if seg not in used or seg not in first or context is None or seg not in fits or fits[seg][0]<4:continue
            fields.append((first[seg][4],Air.from_data(context[3]),fits[seg][1]))
        return row.get('oil'),fields
    ids=set(reading_ids); history=lab.charge_history(); fields=[];oil=None
    for r in lab.readings:
        if r['rid'] not in ids or (r['id'],r['epoch'],r['method'])!=(row['id'],row['epoch'],row['method']):continue
        if lab.crosses_charge(history.get(r['id'],()),r['t0_s'],r['t1_s'],epoch=r.get('epoch')):continue
        if oil is None:oil=r['oil']
        fields.append((r['V'],recorded_air(r),r['v_m_s']))
    return oil,fields


def force_details(lab, row, reading_ids):
    if row is not None and row.get('estimator')=='general':
        points=[(v,y*1e6) for v,y in row['velocity_points']]
        fit=row['fit']
        if not points:return None
        line=[]
        if fit and fit.get('charge_identified',True):
            lo,hi=min(v for v,y in points),max(v for v,y in points)
            if row.get('shared_epoch_tramos'):lo,hi=min(lo,0),max(hi,0)
            line=[(v,(fit['slope_m_s_V']*v+fit['intercept_m_s'])*1e6) for v in (lo,hi)]
        means=[(v,mean(y for x,y in points if x==v)) for v in sorted({v for v,y in points})]
        return dict(points=points,means=means,line=line,fit=fit,count=len(points),kind='velocity',result=row)
    if row is None or row['r_m'] is None:return None
    oil,fields=source_records(lab,row,reading_ids)
    if oil not in OILS or not fields:return None
    r=row['r_m']; groups={};points=[]
    for V,air,v in fields:
        f=drag(r,air)*v+weight(r,OILS[oil],air)
        points.append((V,f*1e15));groups.setdefault(V,[]).append(f)
    means=[(V,mean(fs)*1e15) for V,fs in sorted(groups.items())]
    fit=force_voltage_fit(oil,lab.gap,r,fields)
    q=row['q_C']
    if (q is None)!=(fit is None) or (fit and not math.isclose(q,fit['q_C'],rel_tol=1e-10,abs_tol=1e-30)):
        return None # do not show a regression inconsistent with the result
    line=[] if fit is None else [(v,(fit['intercept_N']+fit['q_C']/lab.gap*v)*1e15) for v in (means[0][0],means[-1][0])]
    return dict(points=points,means=means,line=line,fit=fit,oil=oil,count=len(fields))


def comparable_rows(lab,row,individual,tracked):
    """Compare matching physical identity and epoch; never infer observed-ID matches."""
    if row['epoch'] is None:return [row]
    if row['method']=='Rastreo múltiple' and lab.tracks.by_observation:return [row]
    ident=row.get('drop_id') if row['method']=='Rastreo múltiple' else row['id']
    if ident is None:return [row]
    return [r for r in individual if (r['id'],r['epoch'])==(ident,row['epoch'])]+[r for r in tracked if not lab.tracks.by_observation and (r.get('drop_id'),r['epoch'])==(ident,row['epoch'])]


def reference_values(lab,row):
    # No current charge substituted for an archived charge, no hidden identity reveal.
    if row['method']=='Rastreo múltiple' or row.get('n_ref') is None:return None
    drop=lab.drops.get(row['id'])
    return (drop.r,row['n_ref']) if drop is not None else None


# 57C: view-only selection. It never participates in reconstruction or quantization.
from reading_analysis import ReadingSelection, PICKER_LIMIT, PICKER_ROW, method_label

RESULT_FIELDS=('id','epoch','method','r','q')
RESULT_STATES={'resolved':'Resueltas','provisional':'Provisionales','incomplete':'Incompletas'}

def result_method(method):
    return 'Rastreo' if method=='Rastreo múltiple' else method_label(method)

def result_state(row):
    if row.get('q_C') is not None:return 'resolved'
    if row.get('estimator')=='general' and any(row.get(k) is not None for k in ('point_r_m','point_q_C')):return 'provisional'
    return 'incomplete'

def result_value(row,field):
    if field=='method':return result_method(row['method']).casefold()
    if field in ('r','q'):
        key='r_m' if field=='r' else 'q_C'
        value=row.get(key)
        if value is None and row.get('estimator')=='general':value=row.get('point_'+key)
        return value if value is not None and math.isfinite(value) else None
    return row.get(field)

class ResultPicker(ReadingSelection):
    fields=('id','method','state')
    prefix='result'
    def __init__(self):
        super().__init__();self.rows=[];self.sort_field='id';self.sort_ascending=True

    @staticmethod
    def picker_rect(field):
        return (46+138*ResultPicker.fields.index(field),264,132,30)

    @staticmethod
    def picker_bounds(field,count):
        x,y,w,h=ResultPicker.picker_rect(field)
        return x,y+h+2,w,8+PICKER_ROW*min(PICKER_LIMIT,count)

    def choices(self,lab,field):
        if field=='id':return [(None,'Todos')]+[(i,str(i)) for i in sorted({r['id'] for r in self.rows})]
        if field=='method':return [(None,'Todos')]+[(m,result_method(m)) for m in sorted({r['method'] for r in self.rows},key=result_method)]
        if field=='state':return [(None,'Todas')]+list(RESULT_STATES.items())
        return []

    def picker_hit(self,lab,pos):
        if self.picker is None:return None
        options=self.choices(lab,self.picker);x,y,w,h=self.picker_bounds(self.picker,len(options));px,py=pos
        if not (x+4<=px<x+w-4-(9 if len(options)>PICKER_LIMIT else 0) and y+4<=py<y+h-4):return None
        window=self.picker_window(lab);j=int((py-y-4)//PICKER_ROW)
        return ('result_choice',self.picker,window[j][0]) if 0<=j<len(window) else None

    def sort_by(self,field):
        if field not in RESULT_FIELDS:return
        self.sort_ascending=not self.sort_ascending if field==self.sort_field else True
        self.sort_field=field

    def indices(self,rows):
        def match(r):return all((result_state(r) if k=='state' else r.get(k))==v for k,v in self.filters.items())
        ix=[i for i,r in enumerate(rows) if match(r)]
        key=lambda i:result_value(rows[i],self.sort_field)
        present=[i for i in ix if key(i) is not None];missing=[i for i in ix if key(i) is None]
        return sorted(present,key=key,reverse=not self.sort_ascending)+missing

def fit_parameters(data):
    """Display coefficients of the stored fit, not of a second regression."""
    fit=data.get('fit') or {}
    if not data.get('line'):return None
    if data.get('kind')=='velocity':
        a,b=fit.get('slope_m_s_V'),fit.get('intercept_m_s')
        if a is not None and b is not None:return a*1e6,b*1e6
    return None
