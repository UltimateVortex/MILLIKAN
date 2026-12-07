"""Paginated Pygame viewer for the canonical technical documentation."""
from functools import lru_cache
from pathlib import Path
import json
import math
import pygame as pg
from native_render import NativeSurface, raster_scale
from .technical import GROUPS
from .technical_layout import layout,WIDTH
from .technical_search import find_hits
from .controller import wrap
from visual import BG,PANEL,LINE,TEXT,MUTED,AMBER,SEA,txt,rect,rule,font

MATH=Path(__file__).resolve().parent.parent/'assets'/'education'/'technical_math'
@lru_cache(maxsize=1)
def math_index():
    try:return json.loads((MATH/'index.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}

@lru_cache(maxsize=16000)
def _measure(t,size,face,k):
    return math.ceil(font(max(1,round(size*k)),face).size(t)[0]/k)

def measure(t,size,face,k=None):
    k=raster_scale() if k is None else k
    return _measure(t,size,face,k)

@lru_cache(maxsize=48)
def pages(body,k):return layout(body,lambda t,size,face:measure(t,size,face,k),math_index())

@lru_cache(maxsize=80)
def formula(key,w,h,k):
    image=pg.image.load(str(MATH/(key+'.png'))).convert_alpha()
    image=pg.transform.smoothscale(image,(max(1,round(w*k)),max(1,round(h*k))))
    return NativeSurface(image,pg,(w,h),k) if k!=1 else image

@lru_cache(maxsize=128)
def hits(body,k,query):return find_hits(pages(body,k),query)


def rich_draw(s,runs,x,y,size,color,marks=()):
    # Paint highlights on their original glyph positions, preserving rich typography.
    offset=0
    for dx,t,face in runs:
        local=[]
        for hit,active in marks:
            a=max(0,hit.start-offset);b=min(len(t),hit.end-offset)
            if a<b:local.append((a,b,active))
        co=AMBER if face=='mono' else color
        if not local:txt(s,t,x+dx,y,size,co,face)
        else:
            end=0
            for a,b,active in local:
                if a>end:txt(s,t[end:a],x+dx+measure(t[:end],size,face),y,size,co,face)
                left=measure(t[:a],size,face);right=measure(t[:b],size,face)
                rect(s,(x+dx+left,y+1,max(1,right-left),size+3),AMBER if active else (104,83,53),2)
                txt(s,t[a:b],x+dx+left,y,size,BG if active else TEXT,face)
                end=b
            if end<len(t):txt(s,t[end:],x+dx+measure(t[:end],size,face),y,size,co,face)
        offset+=len(t)

def draw(app):
    r=app.technical_reader;s=app.s
    txt(s,'MILLIKAN',45,20,27,TEXT,'serif')
    txt(s,'RECURSOS / DOCUMENTACIÓN TÉCNICA',225,29,14,MUTED,'mono')
    app.button('reference_close','Volver a Recursos',1030,18,205,37,'plain','Esc')
    rule(s,(45,70),(1235,70))
    rect(s,(45,85,340,580),PANEL,8);rect(s,(400,85,835,580),PANEL,8)
    if r.error:
        txt(s,'Documentación no disponible',420,110,24,AMBER,'bold')
        for i,line in enumerate(wrap(r.error,17,790)):txt(s,line,420,155+i*24,17,TEXT)
        return
    txt(s,'ÍNDICE · '+str(len(r.articles))+' FICHAS',60,99,14,AMBER,'mono')
    for i,(key,name) in enumerate(GROUPS.items()):
        app.button(('tech_group',key),name,60+(i%2)*155,124+(i//2)*33,150,29,'on' if r.group==key and not r.query else 'normal')
    field=(60,228,272,33)
    hot=pg.Rect(field).collidepoint(app.mouse)
    rect(s,field,BG,5);rect(s,field,SEA if r.search_focused else (MUTED if hot else LINE),5,2 if r.search_focused else 1)
    app.control_keys.add('tech_search');app.buttons.append((pg.Rect(field),'tech_search'))
    q=r.query;start=0
    if r.search_focused:
        while start<r.caret and measure(q[start:r.caret],16,'sans')>250:start+=1
    end=len(q)
    while end>start and measure(q[start:end],16,'sans')>250:end-=1
    if q:txt(s,q[start:end],70,235,16,TEXT)
    elif not r.search_focused:txt(s,'Buscar fichas…  (Ctrl+F)',70,235,14,MUTED)
    if r.search_focused and pg.time.get_ticks()%1000<650:
        cx=70+measure(q[start:r.caret],16,'sans');rule(s,(cx,234),(cx,255),SEA)
    app.button('tech_clear','×',337,228,33,33,'plain')
    txt(s,'Escribe · Enter: buscar · Esc: terminar' if r.search_focused else 'Clic o Ctrl+F para escribir',60,263,11,SEA if r.search_focused else MUTED)
    rows=r.results();query=r.query.strip();k=raster_scale()
    txt(s,f'{len(rows)} fichas encontradas' if query else f'{len(rows)} fichas del capítulo',60,277,12,MUTED,'mono')
    for j,a in enumerate(rows[r.index_page*7:r.index_page*7+7]):
        y=297+44*j;count=len(hits(a.body,k,query)) if query else 0
        app.button(('tech_select',a.id),a.id+' · '+a.title,60,y,270 if query else 310,40,'on' if a==r.selected else 'normal')
        if query:txt(s,str(count),350,y+12,12,AMBER,'mono','center')
    app.button(('tech_index',-1),'←',60,617,58,34,disabled=r.index_page==0)
    txt(s,f'{r.index_page+1}/{max(1,(len(rows)+6)//7)}',215,625,14,MUTED,'mono','center')
    app.button(('tech_index',1),'→',312,617,58,34,disabled=(r.index_page+1)*7>=len(rows))
    a=r.selected
    if a is None:
        txt(s,'Sin coincidencias',420,112,25,AMBER,'bold');txt(s,'Prueba otro término o selecciona un capítulo.',420,155,18,MUTED);return
    txt(s,a.id+' · '+a.status,416,98,13,AMBER,'mono')
    for i,line in enumerate(wrap(a.title,23,800,'bold')):txt(s,line,416,121+i*28,23,TEXT,'bold')
    pp=pages(a.body,k);r.page=min(r.page,len(pp)-1)
    matches=hits(a.body,k,query) if query and a in rows else ()
    r.resolve_matches(matches)
    if query:
        if a not in rows:message='Ficha fuera del filtro · Enter para ir a los resultados'
        elif not matches:message='Coincidencia en índice o fuente Markdown; sin texto visible'
        elif r.search_focused:message=f'{len(matches)} coincidencias · Enter para localizar'
        else:message=f'Coincidencia {r.match_index+1 if r.match_index is not None else "—"} de {len(matches)} · F3 / Mayús+F3'
        txt(s,message,416,183,12,AMBER)
        app.button(('tech_match',-1),'↑',1125,176,43,25,'plain',disabled=not matches)
        app.button(('tech_match',1),'↓',1174,176,43,25,'plain',disabled=not matches)
    else:txt(s,'Ficha técnica · revisar versión y condiciones de cada ensayo',416,183,13,MUTED)
    rule(s,(416,204),(1219,204))
    page_marks={}
    for j,hit in enumerate(matches):
        if hit.page==r.page:page_marks.setdefault((hit.item,hit.cell,hit.row),[]).append((hit,j==r.match_index))
    for i,(kind,data,y,h) in enumerate(pp[r.page]):
        x=416;yy=214+y
        if kind=='space':continue
        if kind=='rule':rule(s,(x,yy+5),(x+WIDTH,yy+5));continue
        if kind=='math':
            key,w,hh=data
            try:s.blit(formula(key,w,hh,getattr(s,'k',1)),(x+(WIDTH-w)//2,yy+6))
            except (OSError,pg.error):txt(s,'Ecuación no disponible · consulta el archivo Markdown.',x,yy,14,AMBER)
        elif kind=='code':
            rect(s,(x,yy,WIDTH,h),(13,23,27));rich_draw(s,((0,data,'mono'),),x+6,yy+1,15,AMBER,page_marks.get((i,-1,0),()))
        elif kind=='table':
            widths,cells,header=data;xx=x
            for c,(w,cell) in enumerate(zip(widths,cells)):
                rect(s,(xx,yy,w,h),(37,68,64) if header else (20,32,35));rect(s,(xx,yy,w,h),LINE,0,1)
                for j,line in enumerate(cell):rich_draw(s,line,xx+7,yy+6+j*19,14,TEXT,page_marks.get((i,c,j),()))
                xx+=w
        else:
            size,line=data;rich_draw(s,line,x,yy,size,SEA if kind=='heading' else (MUTED if kind=='note' else TEXT),page_marks.get((i,-1,0),()))
    app.button(('tech_page',-1),'Anterior',400,675,155,33,disabled=r.page==0)
    txt(s,f'Página {r.page+1} de {len(pp)}',815,684,13,MUTED,'mono','center')
    app.button(('tech_page',1),'Siguiente',1080,675,155,33,disabled=r.page==len(pp)-1)
