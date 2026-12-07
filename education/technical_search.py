"""Search visible layout, without SDL; coordinates stay tied to pagination."""
from dataclasses import dataclass
import re
from .technical import normalized

@dataclass(frozen=True)
class Hit:
    page:int
    item:int
    cell:int  # -1 for ordinary text
    row:int
    start:int
    end:int


def ranges(text,query):
    # Map normalized characters back to their original spelling, including accents.
    chars=[];positions=[]
    for i,c in enumerate(text):
        for v in normalized(c):chars.append(v);positions.append(i)
    if not positions:return ()
    value=''.join(chars)
    terms=sorted(set(normalized(query).split()),key=lambda t:(-len(t),t))
    if not terms:return ()
    return tuple((positions[m.start()],positions[m.end()-1]+1)
                 for m in re.finditer('|'.join(map(re.escape,terms)),value))


def line_text(runs):return ''.join(t for _,t,_ in runs)


def find_hits(pages,query):
    hits=[]
    def add(p,i,c,r,text):
        hits.extend(Hit(p,i,c,r,a,b) for a,b in ranges(text,query))
    for p,page in enumerate(pages):
        for i,(kind,data,y,h) in enumerate(page):
            if kind=='code':add(p,i,-1,0,data)
            elif kind=='table':
                _,cells,_=data
                for c,cell in enumerate(cells):
                    for r,line in enumerate(cell):add(p,i,c,r,line_text(line))
            elif kind in ('text','heading','note'):
                _,line=data;add(p,i,-1,0,line_text(line))
    return tuple(hits)
