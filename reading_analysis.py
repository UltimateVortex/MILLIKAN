"""Non-destructive reading selection and measured trajectory display (SI input)."""
import math
from statistics import fmean
from physics import HZ, regress
from errors import UserError

METHOD_LABELS = {'Manual':'Extremos', 'Asistido':'Ajuste lineal', 'Tracker':'Tracker'}
PICKER_FIELDS = ('id','method','V')
PICKER_LIMIT = 7
PICKER_ROW = 27
PICKER_Y = 284

def picker_rect(field):
    return (46+173*PICKER_FIELDS.index(field),252,165,30)

def picker_bounds(field, count):
    x,_,w,_=picker_rect(field)
    return x,PICKER_Y,w,8+PICKER_ROW*min(PICKER_LIMIT,count)

SORT_FIELDS = ('use','rid','id','method','V','duration','v_m_s')

def method_label(method):
    return METHOD_LABELS.get(method, method)

def filter_label(field,value):
    if value is None:return 'Todas' if field=='id' else 'Todos'
    if field=='id':return f'Gota {value}'
    if field=='method':return method_label(value)
    if value=='negative':return 'Negativo'
    if value=='positive':return 'Positivo'
    if value==0:return 'Sin campo (0 V)'
    return f'{value:+g} V'

class ReadingSelection:
    def __init__(self, excluded=()):
        self.excluded={i for i in excluded if type(i) is int and i>0} if isinstance(excluded,(list,tuple,set)) else set()
        self.cache=None
        self.mode='position'
        self.filters={}
        self.sort_field='rid';self.sort_ascending=True
        self.picker=None;self.picker_page=0;self.picker_index=0

    def ids(self,lab):
        return [r['rid'] for r in lab.readings if r['rid'] not in self.excluded]

    def toggle(self,rid):
        if rid in self.excluded:self.excluded.remove(rid)
        else:self.excluded.add(rid)
        self.cache=None

    def set_all(self,lab,include=True):
        self.excluded=set() if include else {r['rid'] for r in lab.readings}
        self.cache=None

    def visible(self,lab):
        def matches(r):
            for key,value in self.filters.items():
                actual=r.get(key)
                if key=='V' and value in ('negative','positive'):
                    if actual is None or not (actual<0 if value=='negative' else actual>0):return False
                elif actual!=value:return False
            return True
        def value(i):
            r=lab.readings[i];key=self.sort_field
            if key=='use':return r['rid'] not in self.excluded
            if key=='duration':return r['t1_s']-r['t0_s']
            if key=='method':return method_label(r['method']).casefold()
            return r[key]
        indices=[i for i,r in enumerate(lab.readings) if matches(r)]
        # Stable, numeric ordering with ID tie breaker; never reorder lab.readings.
        indices.sort(key=lambda i:lab.readings[i]['rid'])
        indices.sort(key=value,reverse=not self.sort_ascending)
        return indices

    def sort_by(self,field):
        if field not in SORT_FIELDS:return
        self.sort_ascending=not self.sort_ascending if field==self.sort_field else True
        self.sort_field=field

    def choices(self,lab,field):
        if field=='id':values=sorted({r['id'] for r in lab.readings})
        elif field=='method':values=list(METHOD_LABELS)
        elif field=='V':values=['negative',0,'positive']+sorted({r['V'] for r in lab.readings if r['V']!=0})
        else:return []
        return [(None,filter_label(field,None))]+[(v,filter_label(field,v)) for v in values]

    def open_picker(self,lab,field):
        if self.picker==field:
            self.close_picker();return
        self.picker=field
        options=self.choices(lab,field)
        self.picker_index=next((i for i,(v,_) in enumerate(options) if v==self.filters.get(field)),0)
        self.picker_page=max(0,self.picker_index-PICKER_LIMIT+1)

    def close_picker(self):
        self.picker=None;self.picker_page=0;self.picker_index=0

    def picker_window(self,lab):
        options=self.choices(lab,self.picker)
        self.picker_page=max(0,min(self.picker_page,max(0,len(options)-PICKER_LIMIT)))
        return options[self.picker_page:self.picker_page+PICKER_LIMIT]

    def picker_scroll(self,lab,delta):
        self.picker_page+=delta
        window=self.picker_window(lab)
        if window:self.picker_index=max(self.picker_page,min(self.picker_index,self.picker_page+len(window)-1))

    def picker_move(self,lab,delta):
        options=self.choices(lab,self.picker)
        if not options:return
        self.picker_index=max(0,min(len(options)-1,self.picker_index+delta))
        if self.picker_index<self.picker_page:self.picker_page=self.picker_index
        elif self.picker_index>=self.picker_page+PICKER_LIMIT:self.picker_page=self.picker_index-PICKER_LIMIT+1
        self.picker_window(lab)

    def picker_hit(self,lab,pos):
        if self.picker is None:return None
        x,y,w,h=picker_bounds(self.picker,len(self.choices(lab,self.picker)))
        px,py=pos
        if not (x+4<=px<x+w-4-(9 if len(self.choices(lab,self.picker))>PICKER_LIMIT else 0) and y+4<=py<y+h-4):return None
        window=self.picker_window(lab)
        j=int((py-y-4)//PICKER_ROW)
        return ('read_choice',self.picker,window[j][0]) if 0<=j<len(window) else None

    def set_filter(self,lab,field,value):
        if value not in {v for v,_ in self.choices(lab,field)}:return
        if value is None:self.filters.pop(field,None)
        else:self.filters[field]=value
        self.picker=None;self.picker_page=0;self.picker_index=0

    def page_target(self,lab,index,delta):
        visible=self.visible(lab)
        if not visible:return index
        pos=visible.index(index) if index in visible else 0
        target=max(0,min((len(visible)-1)//8,pos//8+delta))
        return visible[target*8] if target!=pos//8 else visible[pos]

    def set_scope(self,lab,include=True):
        scope={lab.readings[i]['rid'] for i in self.visible(lab)}
        self.excluded.difference_update(scope) if include else self.excluded.update(scope)
        self.cache=None

    def results(self,lab,all_results=None):
        if not self.excluded:
            return lab.results() if all_results is None else all_results
        key=(len(lab.readings),len(lab.events),tuple(sorted(self.excluded)))
        if self.cache is None or self.cache[0] is not lab or self.cache[1]!=key:
            self.cache=(lab,key,lab.results(reading_ids=self.ids(lab)))
        return self.cache[2]


def trajectory(lab,row):
    """Real stored points, never generated points. Display local t, y in s, µm."""
    source='Tracker' if 'external' in row else 'Observaciones del tramo'
    points=row.get('external',row.get('observed'))
    if points is None:
        # Legacy passive samples lack exact reading provenance. Do not invent
        # an OLS intercept or use passive samples as if they were the fit input.
        if row['method']=='Manual':
            points=[(row['t0_s'],row['y0_m']),(row['t1_s'],row['y1_m'])]
            source='Extremos registrados'
        else:return None
    if len(points)<2:return None
    try:v,rms=regress(points,row['method']=='Manual')
    except (UserError,ValueError,TypeError,OverflowError):return None
    # The archived slope must agree with the reconstructed fit before showing it.
    if not math.isclose(v,row['v_m_s'],rel_tol=1e-8,abs_tol=1e-12):return None
    t0,y0=points[0]
    local=[(t-t0,(y-y0)*1e6) for t,y in points]
    v*=1e6
    manual=row['method']=='Manual'
    intercept=0. if manual else fmean(y for t,y in local)-v*fmean(t for t,y in local)
    fit=[(0.,intercept),(local[-1][0],intercept+v*local[-1][0])]
    residuals=None if manual else [(t,y-intercept-v*t) for t,y in local]
    return dict(points=local,fit=fit,residuals=residuals,source=source,manual=manual,
                rms_um=None if rms is None else rms*1e6, count=len(local))


def plot_bounds(points,fit=(),zero=False):
    all_points=list(points)+list(fit)
    if not all_points:return (0.,1.,-1.,1.)
    x0,x1=min(t for t,y in all_points),max(t for t,y in all_points)
    lo,hi=min(y for t,y in all_points),max(y for t,y in all_points)
    if zero:lo=min(lo,0.);hi=max(hi,0.)
    pad=max((hi-lo)*.07,1e-6) if hi!=lo else max(abs(lo)*.05,1.)
    return x0,x1 if x1>x0 else x0+1,lo-pad,hi+pad


def display_points(points,limit=1200):
    """Bound draw work, retaining chronological min/max in each bucket."""
    if len(points)<=limit:return points
    buckets=max(1,(limit-2)//2)
    out=[points[0]]
    for i in range(buckets):
        a=1+(len(points)-2)*i//buckets;b=1+(len(points)-2)*(i+1)//buckets
        part=points[a:b]
        if part:
            low=min(range(len(part)),key=lambda j:part[j][1]);high=max(range(len(part)),key=lambda j:part[j][1])
            out.extend(part[j] for j in sorted({low,high}))
    return out+[points[-1]]
