"""Track visible, pixel-localized observations on the 10 Hz sampling grid."""
from collections import deque
from math import isfinite

class Tracks:
    def __init__(self):
        self.by_observation = False
        self.labels = {}
        self.next_label = 1
        self.enabled=False
        self.show_speeds=False
        self.hidden=set()
        self.pinned=set()
        self.chosen_only = False
        self.chosen = set()  # IDs físicos. En modo por observación caducan al perder visibilidad.
        self.active={}
        self.last_sample={}  # segment -> tick, only active segments
        self.next_segment=1
        self.context={}  # Segment -> physical ID, charge epoch, oil and air at exposure.
        self.noise_context={}  # Segment -> recorded Brownian state and logical pixel size.
        self.rows=[]
        self.recent=deque()
        self.known=set()

    def split(self,drop=None):
        if drop is None:
            self.active.clear()
            self.last_sample.clear()
        else:
            segment=self.active.pop(drop,None)
            self.last_sample.pop(segment,None)

    def visible_labels(self, physical_ids):
        if not self.by_observation:
            return {i:i for i in physical_ids}
        return {self.labels[i]:i for i in physical_ids if i in self.labels}

    def label_for(self, drop):
        if not self.by_observation:
            return drop
        if drop not in self.labels:
            self.labels[drop] = self.next_label
            self.next_label += 1
        return self.labels[drop]

    def toggle_drop(self, drop):
        if drop in self.chosen:
            self.chosen.remove(drop)
            self.split(drop)
        else:
            self.chosen.add(drop)
            self.label_for(drop)

    def interrupt(self):
        self.split()
        self.labels.clear()
        if self.by_observation:
            self.chosen.clear()

    def sample(self,lab,save=True):
        if not self.enabled:return
        for i in self.active.keys()-lab.visible.keys():self.split(i)
        for i in self.labels.keys()-lab.visible.keys():
            del self.labels[i]
            self.chosen.discard(i)
        if not save or lab.tick%12:return
        for i,(u,v) in lab.visible.items():
            if self.chosen_only and i not in self.chosen:
                continue
            if i not in self.active:
                drop=lab.drops[i]
                self.context[self.next_segment]=(i,drop.epoch,drop.oil,lab.air.data())
                self.noise_context[self.next_segment]=dict(brown=lab.brown,pixel_m=1/lab.pixels_per_m)
                self.active[i]=self.next_segment
                self.next_segment+=1
            segment=self.active[i]
            if self.last_sample.get(segment)==lab.tick:
                continue
            self.last_sample[segment]=lab.tick
            label = self.label_for(i)
            self.known.add(label)
            row=[lab.tick,label,u/lab.pixels_per_m,lab.center-v/lab.pixels_per_m,
                 lab.voltage,lab.field,self.active[i],lab.volts,lab.sign]
            self.rows.append(row);self.recent.append(row)
        while self.recent and self.recent[0][0]<lab.tick-1440:self.recent.popleft()

    def snapshot(self):
        return dict(**({"noise_context":list(self.noise_context.items())} if self.noise_context else {}),context=list(self.context.items()),chosen_only=self.chosen_only,chosen=sorted(self.chosen),
                    by_observation=self.by_observation,labels=list(self.labels.items()),next_label=self.next_label,
                    enabled=self.enabled,show_speeds=self.show_speeds,hidden=sorted(self.hidden),
                    pinned=sorted(self.pinned),active=list(self.active.items()),next_segment=self.next_segment)

    @classmethod
    def restore(cls,meta,rows,tick):
        obj=cls();obj.rows=rows
        obj.known={row[1] for row in rows}
        obj.recent.extend(r for r in rows if r[0]>=tick-1440)
        if meta:
            obj.context=dict(meta.get('context',[]))
            obj.noise_context=dict(meta.get('noise_context',[]))
            obj.by_observation=meta.get('by_observation',False)
            obj.labels=dict(meta.get('labels',[]))
            obj.next_label=meta.get('next_label',1)
            obj.chosen_only = meta.get('chosen_only', False)
            obj.chosen = set(meta.get('chosen', ()))
            obj.enabled=meta['enabled'];obj.show_speeds=meta['show_speeds']
            obj.hidden=set(meta['hidden']);obj.pinned=set(meta['pinned'])
            obj.active=dict(meta['active']);obj.next_segment=meta['next_segment']
        # Rebuild the active sample guard after a disk round trip.
        active=set(obj.active.values())
        for row in rows:
            if row[6] in active:obj.last_sample[row[6]]=row[0]
        obj.next_segment=max(obj.next_segment,max((row[6] for row in rows),default=0)+1,max(obj.context,default=0)+1,max(active,default=0)+1)
        if obj.by_observation:
            obj.next_label=max(obj.next_label,max(obj.known,default=0)+1,max(obj.labels.values(),default=0)+1)
        return obj

def segment_slopes(rows):
    """Least-squares slopes in m/s, with time centered at each segment's first tick."""
    states={}
    invalid=set()
    for tick,i,x,y,V,field,segment,*rest in rows:
        if segment in invalid:continue
        electrical=(V,field,*rest)
        if not all(isinstance(v,(int,float)) and isfinite(v) for v in (tick,x,y,V)):
            invalid.add(segment);continue
        # Segment IDs are unique. No fit may bridge missing observations,
        # duplicate times, another identity or a change of electrical state.
        state=states.get(segment)
        if state is None:
            state=[i,electrical,tick,tick-12,0,0.,0.,0.,0.,0.,0.]
            states[segment]=state
        if i!=state[0] or electrical!=state[1] or tick-state[3]!=12:
            invalid.add(segment);continue
        t=(tick-state[2])/120
        state[3]=tick
        state[4]+=1
        dt=t-state[5]
        state[5]+=dt/state[4]
        state[6]+=(x-state[6])/state[4]
        state[7]+=(y-state[7])/state[4]
        state[8]+=dt*(t-state[5])
        state[9]+=dt*(x-state[6])
        state[10]+=dt*(y-state[7])
    for segment,(i,_,_,_,n,_,_,_,variance,cov_x,cov_y) in states.items():
        if segment not in invalid and n>1 and variance>0:
            vx,vy=cov_x/variance,cov_y/variance
            if isfinite(vx) and isfinite(vy):yield i,segment,n,vx,vy
