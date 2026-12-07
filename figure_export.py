"""54I: export from measured data, never from a screen capture.
SVG and PDF use the same vector primitives; PNG uses the installed Pygame.
No optional Python packages, network, or reference charge required.
"""
from dataclasses import dataclass, asdict, replace
from pathlib import Path
import csv
import html
import json
import math
import shutil
import tempfile
from collections import Counter
from errors import UserError
from quantization_view import histogram, diagnostics, grid_levels

STYLES=('Académico','MILLIKAN','Monocromático')
FORMATS=('PNG','SVG','PDF')
WIDTHS=(8,12,16,20)
DPIS=(150,300,600)
LINE_SIZES=(1.,1.5,2.)
POINT_SIZES=(.75,1.,1.5)
FONT_SIZES=(.85,1.,1.15)
OPTION_VALUES={'style':STYLES,'format':FORMATS,'width':WIDTHS,'dpi':DPIS,'line_scale':LINE_SIZES,'point_scale':POINT_SIZES,'font_scale':FONT_SIZES}
PALETTES={
    'Académico':('#ffffff','#202830','#d9dfe5','#245a91','#a34e15'),
    'MILLIKAN':('#101b20','#eae6d5','#405658','#79c8b6','#edb66e'),
    'Monocromático':('#ffffff','#171717','#dddddd','#343434','#747474'),
}
W,H=960,600

@dataclass(frozen=True)
class Options:
    style:str='Académico'
    format:str='PDF'
    width:int=16
    dpi:int=300
    title:bool=True
    legend:bool=True
    grid:bool=True
    line_scale:float=1.
    point_scale:float=1.
    font_scale:float=1.
    def __post_init__(self):
        if self.style not in STYLES or self.format not in FORMATS or self.width not in WIDTHS or self.dpi not in DPIS or self.line_scale not in LINE_SIZES or self.point_scale not in POINT_SIZES or self.font_scale not in FONT_SIZES:
            raise UserError('Configuración de exportación inválida.')
    def change(self,key):
        values=OPTION_VALUES
        old=getattr(self,key)
        return replace(self,**{key:values[key][(values[key].index(old)+1)%len(values[key])] if key in values else not old})
    def choose(self,key,value):
        if key not in OPTION_VALUES or value not in OPTION_VALUES[key]:raise UserError('Opción inválida.')
        return replace(self,**{key:value})
    @property
    def pixels(self):
        w=round(self.width/2.54*self.dpi);return w,round(w*H/W)

@dataclass(frozen=True)
class Figure:
    name:str
    title:str
    xlabel:str
    ylabel:str
    points:tuple=()
    line:tuple=()
    means:tuple=()
    bars:tuple=() # (left,right,height)
    guides:tuple=()
    errors:tuple=() # (x,low,high)
    zero:bool=False
    note:str=''
    stacked:bool=False
    symmetric:bool=False
    xzero:bool=False
    categories:tuple=() # (x,label)
    line_label:str='Ajuste'
    point_label:str='Observaciones'
    extra_lines:tuple=() # (label, points), two additional comparison curves
    complex_limit:float=0. # positive: square, equally scaled real/imaginary axes


def trajectory_figures(data, prefix, label, included):
    if not data or not data['points']:return []
    note=f'{label} · N={data["count"]} · '+('Incluido' if included else 'Excluido')
    if data.get('rms_um') is not None:note+=f' · RMS={data["rms_um"]:.3g} µm'
    if not data['fit']:note+=' · Sin ajuste válido'
    line_label='Recta entre extremos' if data.get('manual') else 'Regresión lineal'
    out=[Figure(prefix+'_posicion','Trayectoria registrada','Tiempo desde inicio (s)','Desplazamiento (µm)',tuple(data['points']),tuple(data['fit']),note=note,line_label=line_label)]
    if data.get('residuals'):
        out.append(Figure(prefix+'_residuos','Residuos de la trayectoria','Tiempo desde inicio (s)','Residuo (µm)',tuple(data['residuals']),zero=True,symmetric=True,note=note))
    return out


def force_figure(data,label):
    if not data or not data['points']:return None
    if data.get('kind')=='velocity':
        return Figure('velocidad_voltaje','Regresión velocidad–voltaje','Voltaje aplicado (V)','Velocidad (µm/s)',tuple(data['points']),tuple(data['line']),tuple(data['means']),note=label+' · '+data['result']['status']+(' · radio común; datos de esta época' if data['result'].get('shared_epoch_tramos') else ''),line_label='Ajuste con intercepto común' if data['result'].get('shared_epoch_tramos') else 'Regresión lineal')
    return Figure('fuerza_voltaje','Regresión fuerza–voltaje','Voltaje aplicado (V)','Fuerza reconstruida (fN)',tuple(data['points']),tuple(data['line']),tuple(data['means']),note=label,line_label='Regresión lineal')


def quant_figures(charges,resolved,candidate,bins=None):
    if not charges:return []
    counts,top=histogram(charges,bins);levels,dense=grid_levels(top,candidate)
    diag=diagnostics(resolved,candidate)
    note=f'{len(charges)} cargas · {len(resolved)} aptas · '+(f'Propuesta = {candidate*1e19:.6g} × 10^-19 C' if candidate else 'Sin propuesta')
    if dense:note+=' · Múltiplos no dibujados (demasiados)'
    guides=tuple(q for _,q in levels)
    xlabel='|q| (10^-19 C)'
    out=[Figure('distribucion','Distribución de cargas',xlabel,'Apilamiento visual',tuple((q,0.) for q in charges),guides=guides,note=note+' · Altura sin significado físico',stacked=True,xzero=True,point_label='Cargas reconstruidas'),
         Figure('histograma','Histograma de cargas',xlabel,'Frecuencia',bars=tuple((top*i/len(counts),top*(i+1)/len(counts),n) for i,n in enumerate(counts)),guides=guides,note=note,xzero=True)]
    if diag['points']:
        out.append(Figure('residuos_cuantizacion','Residuos de cuantización',xlabel,'|q| / Delta - n',tuple(diag['points']),zero=True,symmetric=True,xzero=True,note=note,point_label='Cargas aptas'))
        occupied=dict(diag['levels'])
        out.append(Figure('niveles','Niveles de cuantización','Entero asignado n','Frecuencia',bars=tuple((n-.4,n+.4,c) for n,c in occupied.items()),note=note,categories=tuple((n,str(n)) for n in occupied) if len(occupied)<=20 else ()))
    return out


def fourier_figures(data):
    if not data['rows']:return []
    note=f"{data['count']} cargas {'con u finita (exploratorio)' if data.get('include_all') else 'aptas'} · {data['pairs']} pares dependientes · "+data['status']
    if data.get('estimate') is not None:note+=f" Δ={data['estimate']:.6g} × 10^-19 C."
    guide=(data['peaks'][0]['f'],) if data.get('estimate') is not None else ()
    if data.get('variant')=='absolute':
        return [Figure(name,title,'Frecuencia (10^19 C^-1)',ylabel,line=line,guides=guide,note=note,line_label='Espectro') for name,title,ylabel,line in (
            ('fourier_absolutas','Fourier de diferencias absolutas','|H(f)|',tuple((r[0],r[1]) for r in data['rows'])),
            ('fourier_absolutas_real','Parte real de H','Re H(f)',tuple((r[0],r[2]) for r in data['rows'])),
            ('fourier_absolutas_imaginaria','Parte imaginaria de H','Im H(f)',tuple(data['imaginary_rows'])))]
    return [Figure(name,title,'Frecuencia (10^19 C^-1)',ylabel,line=tuple((r[0],r[col]) for r in data['rows']),guides=guide,note=note,line_label='Espectro')
            for name,title,ylabel,col in [('fourier_directo','Fourier directo','|F(f)|',1),('fourier_diferencias','Fourier sobre diferencias simétricas','D(f)',2)]]


def fourier_validation_figures(result):
    if not result:return []
    out=[]
    for name,title in (('continuous','Control continuo uniforme'),('discrete','Control discreto construido')):
        e=result['controls'][name]['example']
        if e['rows']:
            out.append(Figure('fourier_control_'+name,title,'Frecuencia (10^19 C^-1)','|H(f)|' if result.get('variant')=='absolute' else '|F(f)|',line=tuple((f,a) for f,a,d in e['rows']),note='Primera réplica sintética; misma ventana; no datos experimentales.',line_label='Espectro'))
    b=result['bootstrap']
    if b:
        counts=b['counts'];names=('near','half','double','other','unresolved');labels=('Próximo','Mitad','Doble','Otros','Sin solución')
        out.append(Figure('fourier_bootstrap','Estabilidad espectral por gotas','Resultado del remuestreo','Réplicas',bars=tuple((i-.3,i+.3,counts[k]) for i,k in enumerate(names)),categories=tuple(enumerate(labels)),note=f"{result['groups']} grupos; semilla {result['seed']}; ventana fija; tolerancia relativa 10%"))
    return out


def statistics_figures(result):
    if not result:return []
    delta=result['fit']['spacing_C']*1e19
    note=f'Semilla {result["seed"]} · incertidumbres condicionales'
    out=[];conv=result['convergence']
    rows=[r for r in conv if r['median_C'] is not None]
    if rows:
        points=tuple((r['size'],r['median_C']*1e19) for r in rows)
        # Error bars describe successful replicates; do not connect across failed sizes.
        out.append(Figure('convergencia','Convergencia de la separación','Número de grupos','Separación (10^-19 C)',points,errors=tuple((r['size'],r['p025_C']*1e19,r['p975_C']*1e19) for r in rows),line=((min(x for x,_ in points),delta),(max(x for x,_ in points),delta)),note=note+' · P2.5–P97.5 de éxitos',categories=tuple((r['size'],str(r['size'])) for r in conv),line_label='Ajuste completo',point_label='Mediana'))
    for key,title in [('bootstrap','Bootstrap por grupos'),('monte_carlo','Sensibilidad a perturbaciones gaussianas')]:
        r=result[key]
        if not r:continue
        vals=[v*1e19 for v in r['estimates_C'] if v is not None]
        if not vals:continue
        lo=min(vals+[delta]);hi=max(vals+[delta]);pad=max((hi-lo)*.04,abs(delta)*.002,1e-12);lo-=pad;hi+=pad
        n=max(8,min(32,math.ceil(math.sqrt(len(vals)))));counts=[0]*n
        for v in vals:counts[min(n-1,int((v-lo)/(hi-lo)*n))]+=1
        out.append(Figure(key,title,'Separación (10^-19 C)','Frecuencia de éxitos',bars=tuple((lo+(hi-lo)*i/n,lo+(hi-lo)*(i+1)/n,c) for i,c in enumerate(counts)),guides=(delta,),note=note+f' · {r["successes"]}/{r["attempts"]} éxitos',line_label='Ajuste completo'))
    m=result['monte_carlo']
    if m:
        counts=(m['near_baseline'],m['successes']-m['near_baseline'],m['failures'])
        out.append(Figure('sensibilidad','Sensibilidad del estimador','Resultado del ajuste','Intentos',bars=tuple((i-.3,i+.3,n) for i,n in enumerate(counts)),categories=((0,'Próximas'),(1,'Alejadas'),(2,'Sin solución')),note=note+' · Tolerancia relativa 10%'))
    o=result['omission']
    if o:
        p=tuple((i+1,100*(v/result['fit']['spacing_C']-1)) for i,v in enumerate(o['estimates_C']) if v is not None)
        if p:out.append(Figure('omision','Omisión de grupos','Índice de grupo omitido','Cambio relativo (%)',p,zero=True,symmetric=True,note=note+f' · {o["successes"]}/{o["attempts"]} éxitos',point_label='Ajustes exitosos'))
    return out


def _limits(values,zero=False):
    lo=min(values);hi=max(values)
    if zero:lo=min(0,lo);hi=max(0,hi)
    p=max((hi-lo)*.06,max(abs(lo),abs(hi),1e-9)*.015)
    return lo-p,hi+p


def _nice(lo,hi,count=5,integer=False):
    raw=(hi-lo)/count
    mag=10**math.floor(math.log10(raw)) if raw>0 else 1.
    step=next((n*mag for n in (1,2,2.5,5,10) if n*mag>=raw),10*mag)
    if integer:step=max(1,math.ceil(step))
    return tuple(i*step for i in range(math.ceil(lo/step-1e-10),math.floor(hi/step+1e-10)+1))


def scene(fig,opt):
    """Platform-independent scene: physical units are applied by exporters."""
    bg,fg,grid,data,accent=PALETTES[opt.style];out=[]
    def rect(x,y,w,h,c):out.append(('rect',x,y,w,h,c))
    def line(x,y,u,v,c,stroke=1.5):out.append(('line',x,y,u,v,c,stroke*(opt.line_scale if c in (data,accent) else 1.)))
    def circle(x,y,r,c,fill=True):out.append(('circle',x,y,r*opt.point_scale,c,fill))
    def text(x,y,t,size=17,anchor='start',c=fg):out.append(('text',x,y,str(t),round(size*opt.font_scale),anchor,c))
    rect(0,0,W,H,bg)
    if opt.title:text(W/2,38,fig.title,26,'middle')
    x0,y0,x1,y1=112,92,910,460
    vals=list(fig.points)+list(fig.line)+[p for _,series in fig.extra_lines for p in series]+list(fig.means)+[(a,0) for a,b,h in fig.bars]+[(b,h) for a,b,h in fig.bars]+[(x,a) for x,a,b in fig.errors]+[(x,b) for x,a,b in fig.errors]
    if not vals:raise UserError('La figura no tiene observaciones verificables.')
    if any(not math.isfinite(x) or not math.isfinite(y) for x,y in vals):raise UserError('La figura contiene datos no finitos.')
    xs=[x for x,y in vals]+list(fig.guides);ys=[y for x,y in vals]
    a,b=_limits(xs);c,d=_limits(ys,fig.zero)
    if fig.xzero:a=0.
    if fig.bars:c=0;d=max(1,max(ys)*1.12)
    if fig.symmetric:d=max(abs(c),abs(d));c=-d
    if fig.stacked:c,d=0.,1.
    if fig.complex_limit:
        limit=fig.complex_limit
        if not math.isfinite(limit) or limit<=0 or any(max(abs(x),abs(y))>limit+1e-12 for x,y in vals):raise UserError('Escala compleja inválida.')
        a=c=-limit;b=d=limit
        side=y1-y0;x0=(W-side)/2;x1=x0+side
    def X(v):return x0+(v-a)/(b-a)*(x1-x0)
    def Y(v):return y1-(v-c)/(d-c)*(y1-y0)
    text(x0,y0-18,fig.ylabel,18)
    ticks=fig.categories or tuple((v,f'{v:.4g}') for v in _nice(a,b,6))
    for v,label in ticks:
        x=X(v)
        if opt.grid:line(x,y0,x,y1,grid,1)
        text(x,y1+26,label,15,'middle')
    if not fig.stacked:
        for v in _nice(c,d,5,integer=bool(fig.bars)):
            y=Y(v)
            if opt.grid:line(x0,y,x1,y,grid,1)
            text(x0-10,y+5,f'{v:.4g}',15,'end')
    line(x0,y0,x0,y1,fg);line(x0,y1,x1,y1,fg)
    if fig.zero or fig.complex_limit:line(x0,Y(0),x1,Y(0),fg if fig.complex_limit else accent,1.2)
    if fig.complex_limit:line(X(0),y0,X(0),y1,fg,1.2)
    for g in fig.guides:line(X(g),y0,X(g),y1,accent,1.3)
    for left,right,height in fig.bars:
        if height:rect(X(left)+1,Y(height),max(.5,X(right)-X(left)-2),Y(0)-Y(height),data)
    for x,lo,hi in fig.errors:
        line(X(x),Y(lo),X(x),Y(hi),data,2);line(X(x)-5,Y(lo),X(x)+5,Y(lo),data,2);line(X(x)-5,Y(hi),X(x)+5,Y(hi),data,2)
    for (x,y),(u,v) in zip(fig.line,fig.line[1:]):line(X(x),Y(y),X(u),Y(v),accent,2.5)
    extra_colors=(data, '#8068ad' if opt.style!='Monocromático' else '#999999')
    for (label,series),color in zip(fig.extra_lines,extra_colors):
        for (x,y),(u,v) in zip(series,series[1:]):line(X(x),Y(y),X(u),Y(v),color,1.8)
    if fig.complex_limit and len(fig.points)==1:
        x,y=fig.points[-1];line(X(0),Y(0),X(x),Y(0),data,1.5);line(X(x),Y(0),X(x),Y(y),extra_colors[1],1.5);line(X(0),Y(0),X(x),Y(y),accent,2.5)
    elif fig.complex_limit and len(fig.points)==2:
        for (x,y),color in zip(fig.points,(accent,data)):line(X(0),Y(0),X(x),Y(y),color,2.5)
    if fig.stacked:
        counts=Counter(int(X(q)/13) for q,_ in fig.points);seen=Counter();top=max(counts.values(),default=1)
        for q,_ in sorted(fig.points):
            col=int(X(q)/13);seen[col]+=1;circle(X(q),y1-7-(seen[col]-1)*(y1-y0-16)/top,3.2,data)
    else:
        for x,y in fig.points:circle(X(x),Y(y),3.2,data)
    for x,y in fig.means:circle(X(x),Y(y),6,fg,False)
    text((x0+x1)/2,514,fig.xlabel,19,'middle')
    if opt.legend:
        items=[]
        if fig.points:items.append(('dot',fig.point_label,data))
        if fig.bars:items.append(('dot',fig.ylabel,data))
        if fig.line or fig.guides or fig.zero:items.append(('line',fig.line_label if fig.line else ('Ajuste completo' if fig.line_label=='Ajuste completo' else 'Múltiplos de la propuesta') if fig.guides else 'Residuo cero',accent))
        if fig.means:items.append(('ring','Media por voltaje',fg))
        items.extend(('line',label,color) for (label,_),color in zip(fig.extra_lines,extra_colors))
        for i,(kind,label,color) in enumerate(items):
            x=115+i*260
            if kind=='line':line(x,543,x+23,543,color,2.5)
            else:circle(x+9,543,4,color,kind!='ring')
            text(x+30,549,label,16)
    if fig.note:
        # Long notes are deliberately wrapped rather than clipped at small widths.
        import textwrap
        for j,part in enumerate(textwrap.wrap(fig.note,110)[:2]):text(W/2,570+j*16,part,13,'middle')
    return out


def _svg(commands,opt):
    p=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{opt.width}cm" height="{opt.width*H/W:g}cm" viewBox="0 0 {W} {H}">']
    for kind,*v in commands:
        if kind=='rect':x,y,w,h,c=v;p.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{c}"/>')
        elif kind=='line':x,y,u,t,c,s=v;p.append(f'<line x1="{x:g}" y1="{y:g}" x2="{u:g}" y2="{t:g}" stroke="{c}" stroke-width="{s:g}"/>')
        elif kind=='circle':x,y,r,c,f=v;p.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{c if f else "none"}" stroke="{c}" stroke-width="1.6"/>')
        else:x,y,t,size,anchor,c=v;p.append(f'<text x="{x:g}" y="{y:g}" font-family="Arial, sans-serif" font-size="{size}" text-anchor="{anchor}" fill="{c}">{html.escape(t)}</text>')
    return '\n'.join(p+['</svg>'])


def _rgb(c):return tuple(int(c[i:i+2],16) for i in (1,3,5))


def _png(path,commands,opt):
    import pygame as pg
    if not pg.font.get_init():pg.font.init()
    w,h=opt.pixels;k=w/W;s=pg.Surface((w,h));fonts={}
    for kind,*v in commands:
        if kind=='rect':x,y,a,b,c=v;pg.draw.rect(s,_rgb(c),(round(x*k),round(y*k),max(1,round(a*k)),max(1,round(b*k))))
        elif kind=='line':x,y,u,t,c,sw=v;pg.draw.line(s,_rgb(c),(round(x*k),round(y*k)),(round(u*k),round(t*k)),max(1,round(sw*k)))
        elif kind=='circle':x,y,r,c,f=v;pg.draw.circle(s,_rgb(c),(round(x*k),round(y*k)),max(1,round(r*k)),0 if f else max(1,round(k)))
        else:
            x,y,t,size,anchor,c=v
            if size not in fonts:fonts[size]=pg.font.SysFont('Arial',max(1,round(size*k)))
            font=fonts[size];img=font.render(t,True,_rgb(c));dx=img.get_width()*(.5 if anchor=='middle' else 1 if anchor=='end' else 0)
            s.blit(img,(round(x*k-dx),round(y*k-font.get_ascent())))
    pg.image.save(s,str(path))
    set_png_dpi(path,opt.dpi)


def set_png_dpi(path,dpi):
    # PNG physical resolution: Pygame does not guarantee a pHYs chunk.
    import struct,zlib
    raw=path.read_bytes();offset=8;parts=[raw[:8]];ppm=round(dpi/.0254)
    if raw[:8]!=b'\x89PNG\r\n\x1a\n':raise UserError('No se pudo generar el PNG.')
    payload=struct.pack('>IIB',ppm,ppm,1);chunk=b'pHYs'+payload
    phys=struct.pack('>I',len(payload))+chunk+struct.pack('>I',zlib.crc32(chunk)&0xffffffff)
    while offset<len(raw):
        if offset+12>len(raw):raise UserError('PNG incompleto.')
        size=struct.unpack_from('>I',raw,offset)[0];end=offset+size+12;typ=raw[offset+4:offset+8]
        if end>len(raw):raise UserError('PNG incompleto.')
        if typ!=b'pHYs':parts.append(raw[offset:end])
        if typ==b'IHDR':parts.append(phys)
        offset=end
    path.write_bytes(b''.join(parts))


def _pdf_text(t):
    # WinAnsi core Helvetica. Use legible equivalents for unsupported symbols.
    t=t.translate(str.maketrans({'−':'-','Δ':'Delta','χ':'chi','²':'2','¹':'1','⁹':'9','⁻':'-','→':'->'}))
    raw=t.encode('cp1252','replace')
    return '('+''.join('\\%03o'%b if b<32 or b>=127 else '\\'+chr(b) if b in (40,41,92) else chr(b) for b in raw)+')'


def _pdf_stream(commands):
    out=[]
    def color(c):return ' '.join(f'{x/255:.5f}' for x in _rgb(c))
    for kind,*v in commands:
        if kind=='rect':x,y,w,h,c=v;out.append(f'{color(c)} rg {x:.4f} {H-y-h:.4f} {w:.4f} {h:.4f} re f')
        elif kind=='line':x,y,u,t,c,s=v;out.append(f'{color(c)} RG {s:g} w {x:.4f} {H-y:.4f} m {u:.4f} {H-t:.4f} l S')
        elif kind=='circle':
            x,y,r,c,f=v;y=H-y;k=.55228475*r
            out.append(f'{color(c)} {"rg" if f else "RG"} 1.6 w {x+r:.4f} {y:.4f} m {x+r:.4f} {y+k:.4f} {x+k:.4f} {y+r:.4f} {x:.4f} {y+r:.4f} c {x-k:.4f} {y+r:.4f} {x-r:.4f} {y+k:.4f} {x-r:.4f} {y:.4f} c {x-r:.4f} {y-k:.4f} {x-k:.4f} {y-r:.4f} {x:.4f} {y-r:.4f} c {x+k:.4f} {y-r:.4f} {x+r:.4f} {y-k:.4f} {x+r:.4f} {y:.4f} c {"f" if f else "S"}')
        else:
            x,y,t,size,anchor,c=v
            # Core Helvetica approximate text width; fixed generous margins.
            width=sum(.27 if ch in ' ilI.,:;!' else .82 if ch in 'MWmw' else .55 for ch in t)*size
            x-=width*(.5 if anchor=='middle' else 1 if anchor=='end' else 0)
            out.append(f'BT /F1 {size} Tf {color(c)} rg 1 0 0 1 {x:.4f} {H-y:.4f} Tm {_pdf_text(t)} Tj ET')
    return '\n'.join(out).encode('ascii')


def write_pdf(path,pages,width_cm):
    """Small vector-only PDF with standard font, no raster screenshot."""
    k=width_cm/2.54*72/W;objects=[b'<< /Type /Catalog /Pages 2 0 R >>',None,b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'];kids=[]
    for commands in pages:
        n=len(objects)+1;kid=n;kids.append(f'{kid} 0 R')
        content=f'q {k:.8f} 0 0 {k:.8f} 0 0 cm\n'.encode()+_pdf_stream(commands)+b'\nQ'
        objects.extend([f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W*k:.5f} {H*k:.5f}] /Resources << /Font << /F1 3 0 R >> >> /Contents {n+1} 0 R >>'.encode(),f'<< /Length {len(content)} >>\nstream\n'.encode()+content+b'\nendstream'])
    objects[1]=f'<< /Type /Pages /Count {len(kids)} /Kids [{" ".join(kids)}] >>'.encode()
    raw=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
    for i,o in enumerate(objects,1):offsets.append(len(raw));raw.extend(f'{i} 0 obj\n'.encode()+o+b'\nendobj\n')
    xref=len(raw);raw.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:raw.extend(f'{offset:010d} 00000 n \n'.encode())
    raw.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode());path.write_bytes(raw)


def write_figure(folder,fig,opt):
    path=folder/(fig.name+'.'+opt.format.lower());cmd=scene(fig,opt)
    if opt.format=='SVG':path.write_text(_svg(cmd,opt),encoding='utf-8')
    elif opt.format=='PDF':write_pdf(path,[cmd],opt.width)
    else:_png(path,cmd,opt)
    return path


def _csv(path,header,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(header);writer.writerows(rows)


def write_statistics(folder,result):
    if not result:return
    (folder/'estadistica.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    rows=[]
    for mode,entries in [('convergencia',result['convergence']),('bootstrap',[result['bootstrap']]),('monte_carlo',[result['monte_carlo']]),('omision',[result['omission']])]:
        for r in entries:
            if not r:continue
            labels=r.get('labels')
            for i,v in enumerate(r['estimates_C']):rows.append((mode,r.get('size'),i+1,labels[i] if labels else None,v,'sin solución' if v is None else 'válido'))
    _csv(folder/'replicas.csv',['metodo','grupos_por_seleccion','intento','grupo_omitido','separacion_C','estado'],rows)


def write_figure_data(folder,fig):
    rows=[]
    for kind,points in [('observacion',fig.points),('ajuste',fig.line),('media',fig.means)]:
        rows.extend((kind,x,None if fig.stacked else y,None,None,None) for x,y in points)
    for label,series in fig.extra_lines:rows.extend((label,x,y,None,None,None) for x,y in series)
    rows.extend(('intervalo',x,None,None,lo,hi) for x,lo,hi in fig.errors)
    rows.extend(('barra',a,h,b,None,None) for a,b,h in fig.bars)
    rows.extend(('guia',x,None,None,None,None) for x in fig.guides)
    _csv(folder/(fig.name+'.csv'),['tipo','x','y','x_derecha','y_inferior','y_superior'],rows)


def report_lines(meta,result):
    lines=['MILLIKAN | Informe de sesión simulada',f'Sesión: {meta["session"]}',f'Tiempo experimental: {meta["time_s"]:.2f} s',f'Separación de placas actual: {meta["gap_m"]:.6g} m',f'Temperatura y presión finales: {meta["temperature_K"]:.2f} K; {meta["pressure_Pa"]:.6g} Pa',f'Lecturas incluidas: {len(meta["reading_ids"])} | Segmentos excluidos: {len(meta["excluded_segments"])}',f'Cargas reconstruidas del conjunto de ajuste: {len(meta["charges"])}', 'Modelo: arrastre de Stokes con corrección de Cunningham y flotación.', 'F reconstruida = beta v + W; q = pendiente de F(V) por d.', 'La unidad compatible se busca sin utilizar el valor de referencia de e.', 'Las figuras de trayectoria e inspector corresponden a los registros seleccionados.', 'La propuesta manual y el ajuste estadístico automático se conservan separados.',f'Propuesta actual de cuantización: {meta["candidate_C"] if meta["candidate_C"] is not None else "sin propuesta"} C']
    if meta.get('reconstruction_mode') in ('general','general_shared','general_weighted'):
        lines[lines.index('F reconstruida = beta v + W; q = pendiente de F(V) por d.')]='Regresión v = aV + b; radio por b, carga q = beta d a.'
        lines.append('Solo ajustes resueltos; incertidumbre condicional del modelo browniano y de píxel, radio preliminar inferido.' if meta.get('reconstruction_mode')=='general_weighted' else 'Solo ajustes resueltos; incertidumbre residual condicional bajo hipótesis iid.')
        if meta.get('reconstruction_mode')=='general_shared':lines.append('Intercepto común por gota y método; Cuantización usa una carga por gota. Covarianzas conjuntas en CSV.')
    if meta.get('fourier') is not None:
        f=meta['fourier']
        lines.append(f"Fourier: {f['count']} cargas {'con u finita' if f.get('include_all') else 'aptas'}, {f['pairs']} pares dependientes. {f['status']}")
        if f.get('estimate') is not None:
            lines.append(f"Separación espectral: {f['estimate']:.7g} × 10^-19 C; incertidumbre condicional en validación si disponible.")
        lines.append('Diferencias absolutas: módulo complejo; no constituye evidencia independiente de las cargas ni prueba cuantización.' if f.get('variant')=='absolute' else 'Fourier directo y diferencias simétricas comparten picos; no son estimadores independientes.')
        if f.get('include_all'):lines.append('Filtro exploratorio: todas las cargas no nulas con incertidumbre finita positiva; incluye |q| <= 2u.')
        if f.get('explorer'):lines.append('Explorador: estado, frecuencia, procedencia y sumas parciales exportadas. Los bloques conservan sus extremos exactos; no son pares independientes.')
        v=f.get('validation')
        if v:
            lines.append(f"Validación Fourier: {v['groups']} grupos; {v['replicates']} réplicas por procedimiento; semilla {v['seed']}; ventana fija {v['bounds']}.")
            b=v['bootstrap']
            if b:
                lines.append(f"Bootstrap: {b['counts']}; u del pico próximo (±10%): {b['near_sigma']}; P2.5–P97.5: {b['near_p025']} a {b['near_p975']} (10^-19 C). No incluye cambios de armónico.")
            else:lines.append('Bootstrap por gotas no disponible por identidad insuficiente.')
            for name,c in v['controls'].items():lines.append(f"Control {name}: {c['summary']['successes']}/{v['replicates']} picos resueltos; amplitud mediana {c['median_amplitude']}; al menos observada {c['at_least_observed']}/{v['replicates']}.")
            lines.append('Controles ilustrativos condicionados al intervalo, incertidumbres y pico observado; no constituyen una prueba de hipótesis ni un p-valor.')
    if result:
        f=result['fit'];lines.extend([f'Ajuste automático estadístico: {f["spacing_C"]:.7g} C',f'Incertidumbre estándar condicional: {f["conditional_sigma_C"]:.5g} C',f'Cargas aptas: {f["count"]} | Niveles: {f["levels"]} | Semilla: {result["seed"]}',f'Chi2/(N-1): {f["chi2"]/f["dof"]:.5g}'])
        for key,label in [('bootstrap','Bootstrap'),('monte_carlo','Monte Carlo'),('omission','Omisión')]:
            r=result[key]
            if r:lines.append(f'{label}: {r["successes"]}/{r["attempts"]} ajustes válidos; fallos {r["failures"]}.')
    else:lines.append('No hay un análisis estadístico vigente exportable.')
    lines.extend(['Limitaciones: datos simulados; incertidumbres condicionales, no presupuesto metrológico.', 'Los percentiles describen éxitos; no garantizan cobertura ni identifican e de forma única.', 'Los datos originales y la selección se conservan por separado en los CSV.'])
    return lines


def _tex_escape(t):
    chars={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(chars.get(c,c) for c in t)


def export_package(parent,figures,opt,meta,result=None,*,bundle=False,export_data=None):
    """Write a new folder transactionally; callback exports CSV to a staging folder."""
    if not figures and not bundle:raise UserError('No hay una gráfica disponible en esta vista.')
    parent=Path(parent);parent.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='.exportando_',dir=parent));dest=parent/('MILLIKAN_'+work.name.removeprefix('.exportando_'))
    try:
        figdir=work/'figuras';figdir.mkdir();pdfdir=work/'figuras_pdf'
        for f in figures:
            write_figure(figdir,f,opt)
            write_figure_data(figdir,f)
        (work/'configuracion.json').write_text(json.dumps(dict(options=asdict(opt),metadata=meta,figures=[asdict(f) for f in figures]),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        explorer=meta.get('fourier',{}).get('explorer') if meta.get('fourier') else None
        if explorer:
            from fourier_export_view import write_snapshot
            write_snapshot(work,explorer)
        fv=meta.get('fourier',{}).get('validation') if meta.get('fourier') else None
        if fv:
            (work/'fourier_validacion.json').write_text(json.dumps(fv,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
            for name,r in ([('bootstrap',fv['bootstrap'])] if fv['bootstrap'] else [])+[(k,c['summary']) for k,c in fv['controls'].items()]:
                amps=fv['controls'][name]['amplitudes'] if name in fv['controls'] else [None]*r['attempts']
                _csv(work/('fourier_'+name+'_replicas.csv'),['replica','delta_1e-19_C','amplitud'],[(i+1,d,a) for i,(d,a) in enumerate(zip(r['estimates'],amps))])
        if bundle:
            if export_data:export_data(work/'datos')
            write_statistics(work,result)
            lines=report_lines(meta,result)
            (work/'informe.md').write_text('# '+lines[0]+'\n\n'+'\n\n'.join(lines[1:])+'\n',encoding='utf-8')
            # Academic summary page plus selected figures. PDF vector copies also support LaTeX.
            import textwrap
            pages=[];cmds=[('rect',0,0,W,H,'#ffffff')];y=38
            for i,t in enumerate(lines):
                for line in textwrap.wrap(t,100):
                    if y>560:
                        pages.append(cmds);cmds=[('rect',0,0,W,H,'#ffffff'),('text',40,36,'MILLIKAN | Informe (continuación)',22,'start','#202830')];y=72
                    cmds.append(('text',40,y,line,22 if i==0 else 14,'start','#202830'));y+=30 if i==0 else 23
            pages.append(cmds)
            write_pdf(work/'informe.pdf',pages+[scene(f,opt) for f in figures],20)
            if opt.format!='PDF':
                pdfdir.mkdir()
                for f in figures:write_figure(pdfdir,f,replace(opt,format='PDF'))
            tex=[r'\documentclass[11pt]{article}',r'\usepackage[T1]{fontenc}',r'\usepackage[utf8]{inputenc}',r'\usepackage{graphicx}',r'\usepackage[margin=2cm]{geometry}',r'\begin{document}',r'\section*{MILLIKAN: informe de sesión simulada}']
            tex.extend(_tex_escape(t)+r'\par' for t in lines[1:])
            for f in figures:tex.extend([r'\clearpage',r'\begin{center}',r'\includegraphics[width=\linewidth]{'+('figuras' if opt.format=='PDF' else 'figuras_pdf')+'/'+f.name+'.pdf}',r'\end{center}'])
            tex.append(r'\end{document}');(work/'informe.tex').write_text('\n'.join(tex)+'\n',encoding='utf-8')
        if dest.exists():raise UserError('La carpeta de destino ya existe; repite la exportación.')
        work.rename(dest);return dest
    except Exception:
        shutil.rmtree(work,ignore_errors=True);raise
