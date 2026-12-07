"""Logical-coordinate layout for Markdown, independent of SDL."""
import re
import hashlib
from .technical import rich_blocks,spans

WIDTH=780
HEIGHT=430

def math_key(value):return hashlib.sha256(value.encode()).hexdigest()[:24]

def runs(text,measure,width,size=17,face=None):
    """Wrap rich runs at words, then at characters for overlong tokens."""
    rows=[];row=[];x=0
    for f,part in spans(text):
        f=face or f
        for token in re.findall(r'\s+|\S+',part):
            if token.isspace():
                if row:
                    w=measure(' ',size,f)
                    if x+w<=width:row.append((x,' ',f));x+=w
                continue
            w=measure(token,size,f)
            if row and x+w>width:rows.append(tuple(row));row=[];x=0
            for ch in ([token] if w<=width else token):
                cw=measure(ch,size,f)
                if row and x+cw>width:rows.append(tuple(row));row=[];x=0
                row.append((x,ch,f));x+=cw
    if row:rows.append(tuple(row))
    return rows or [()]

def layout(body,measure,math_index):
    pages=[];items=[];y=0
    def add(kind,data,h):
        nonlocal y,items
        if y+h>HEIGHT and items:pages.append(tuple(items));items=[];y=0
        items.append((kind,data,y,h));y+=h
    for kind,value in rich_blocks(body):
        if kind=='space':
            if y:add('space',None,8)
        elif kind=='rule':add('rule',None,12)
        elif kind=='math' and math_key(value) in math_index:
            key=math_key(value);w,h=math_index[key];scale=min(1,WIDTH/max(w,1),(HEIGHT-14)/max(h,1));w=max(1,round(w*scale));h=max(1,round(h*scale));add('math',(key,w,h),h+14)
        elif kind=='table':
            n=len(value[0]);base=WIDTH//n; widths=[base]*(n-1)+[WIDTH-base*(n-1)]
            for i,row in enumerate(value):
                cells=[runs(c,measure,w-14,14,'bold' if i==0 else None) for c,w in zip(row,widths)]
                count=max(map(len,cells)); offset=0
                while offset<count:
                    cap=max(1,(HEIGHT-12)//19);part=min(cap,count-offset)
                    add('table',(widths,[c[offset:offset+part] for c in cells],i==0),part*19+12);offset+=part
        elif kind=='code' or kind=='math':
            # Preserve indentation; do not interpret Markdown in literal code.
            for line in value.splitlines() or ['']:
                part=''
                for c in line:
                    if part and measure(part+c,15,'mono')>WIDTH-16:add('code',part,21);part=''
                    part+=c
                add('code',part,21)
        else:
            size,step,face=(21,30,'bold') if kind=='heading' else ((14,21,None) if kind=='note' else (17,24,None))
            lines=runs(value,measure,WIDTH,size,face)
            # Avoid orphan headings at page bottom.
            if kind=='heading' and y+len(lines)*step+24>HEIGHT and items:pages.append(tuple(items));items=[];y=0
            for line in lines:add(kind,(size,line),step)
    if items or not pages:pages.append(tuple(items))
    return tuple(pages)
