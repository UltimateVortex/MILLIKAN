"""Visual-only tutorial layer. Uses current hit zones, never creates or consumes input.
Logical geometry is independent of the native raster and the physical clock.
"""
from dataclasses import dataclass
from math import sin, pi, hypot, cos
from time import monotonic
from .live_coach import matches
from .tutorial_preferences import DEFAULTS, COLORS, normalize

WIDTH, HEIGHT = 1280, 720
DIM = 184
FADE_IN, FADE_OUT = .32, .24
GOLD = (236, 182, 110)
INK = (238, 234, 217)


def clip_box(box, width=WIDTH, height=HEIGHT):
    x,y,w,h=box
    a,b=max(0,x),max(0,y)
    c,d=min(width,x+w),min(height,y+h)
    return (a,b,c-a,d-b) if c>a and d>b else None


def target_boxes(buttons, targets, width=WIDTH, height=HEIGHT):
    """Use only actual currently drawn hit targets, including duplicate controls."""
    result=[]
    for area,key in buttons:
        if not any(matches(key,t) or (isinstance(t,tuple) and len(t)==2 and t[1]=='*' and isinstance(key,tuple) and key[0]==t[0]) or (isinstance(t,tuple) and len(t)==2 and t[0]=='slider' and isinstance(key,tuple) and key[:2]==t) for t in targets):continue
        x,y,w,h=tuple(area)
        # The voltage slider's actual hit zone is only the rail. Keep its
        # label, current reading and applied voltage visible as well.
        voltage=isinstance(key,tuple) and key[:2]==('slider','volt')
        optical=isinstance(key,tuple) and key[:2] in (('slider','light'),('slider','focus'))
        top,bottom=(76,0) if voltage else (21,5) if optical else (5,5)
        # A04: enlarge the visual spotlight only (never the click zone).
        px,py=(round((w+10)*.125),round((h+top+bottom)*.125)) if key=='tutorial_bulb' else (0,0)
        box=clip_box((x-5-px,y-top-py,w+10+2*px,h+top+bottom+2*py),width,height)
        if box and box not in result:result.append(box)
    return tuple(result)


def overlaps(a,b):
    return a[0]<b[0]+b[2] and b[0]<a[0]+a[2] and a[1]<b[1]+b[3] and b[1]<a[1]+a[3]


@dataclass(frozen=True)
class Placement:
    card: tuple
    start: tuple | None
    end: tuple | None
    secondary: tuple = ()


def place(boxes, size, width=WIDTH, height=HEIGHT):
    """Prefer an open space beside the most prominent usable control."""
    cw,ch=size; margin=18; gap=46
    if not boxes:
        return Placement(((width-cw)//2, (height-ch)//2,cw,ch),None,None)
    primary=max(boxes,key=lambda b:(b[2]*b[3],b[0]))
    x,y,w,h=primary; cx,cy=x+w/2,y+h/2
    clamp=lambda v,lo,hi:max(lo,min(hi,v))
    candidates=[(x-cw-gap,clamp(cy-ch/2,margin,height-ch-margin),'left'),
                (x+w+gap,clamp(cy-ch/2,margin,height-ch-margin),'right'),
                (clamp(cx-cw/2,margin,width-cw-margin),y-ch-gap,'above'),
                (clamp(cx-cw/2,margin,width-cw-margin),y+h+gap,'below')]
    for a,b,side in candidates:
        a,b=round(a),round(b);card=(a,b,cw,ch)
        if a<margin or b<margin or a+cw>width-margin or b+ch>height-margin:continue
        if any(overlaps(card,q) for q in boxes):continue
        if side=='left':start=(a+cw+5,cy);end=(x-8,cy)
        elif side=='right':start=(a-5,cy);end=(x+w+8,cy)
        elif side=='above':start=(cx,b+ch+5);end=(cx,y-8)
        else:start=(cx,b-5);end=(cx,y+h+8)
        # Avoid arrows through secondary highlights.
        path=(min(start[0],end[0])-5,min(start[1],end[1])-5,abs(start[0]-end[0])+10,abs(start[1]-end[1])+10)
        if any(overlaps(path,q) for q in boxes if q!=primary):continue
        return Placement(card,start,end)
    # No safe arrow is better than a misleading arrow through a control.
    for b in range(margin,max(margin+1,height-ch-margin+1),20):
        for a in range(margin,max(margin+1,width-cw-margin+1),20):
            card=(a,b,cw,ch)
            if not any(overlaps(card,q) for q in boxes):return Placement(card,None,None)
    return Placement((margin,height-ch-margin,cw,ch),None,None)


def place_spray(boxes, size, width=WIDTH, height=HEIGHT):
    """A04: balance the card between two alternatives, when both are visible.

    Do not invent a second target or draw through a spotlight when the
    camera projection leaves insufficient room. Fall back to standard layout.
    """
    if len(boxes)!=2:return place(boxes,size,width,height)
    left,right=sorted(boxes,key=lambda b:b[0])
    cw,ch=size; margin=18; gap=28
    l_edge=left[0]+left[2];r_edge=right[0]
    if r_edge-l_edge<cw+2*gap:return place(boxes,size,width,height)
    ly=left[1]+left[3]/2;ry=right[1]+right[3]/2
    x=round((l_edge+r_edge-cw)/2)
    y=round(max(margin,min(height-ch-margin,(ly+ry-ch)/2)))
    card=(x,y,cw,ch)
    if x<margin or x+cw>width-margin or any(overlaps(card,b) for b in boxes):
        return place(boxes,size,width,height)
    # Start close to the card's corresponding edge, pointing outward.
    clamp_y=lambda cy:max(y+12,min(y+ch-12,cy))
    right_arrow=((x+cw+5,clamp_y(ry)),(r_edge-8,ry))
    left_arrow=((x-5,clamp_y(ly)),(l_edge+8,ly))
    return Placement(card,*right_arrow,(left_arrow,))


def wrap(text, measure, limit):
    lines=[];line=''
    for word in text.split():
        nxt=(line+' '+word).strip()
        if line and measure(nxt)>limit:
            lines.append(line);line=word
        else:line=nxt
    if line:lines.append(line)
    return lines


def arrow_points(start,end,t,intensity=50,period=1.25):
    dx,dy=end[0]-start[0],end[1]-start[1];length=hypot(dx,dy)
    if length<1:return ()
    ux,uy=dx/length,dy/length
    # Tip never crosses the edge of the target; subtle directional motion.
    shift=min(14.*intensity/100,length*.22)*(1+sin(t*2*pi/period))/2
    tip=(end[0]-ux*shift,end[1]-uy*shift)
    back=(tip[0]-ux*10,tip[1]-uy*10)
    return (start,tip,(back[0]-uy*5,back[1]+ux*5),(back[0]+uy*5,back[1]-ux*5))


PERIOD=1.65

def attention_geometry(button, bounds, intensity, now):
    """Centered breathing; never extend beyond the spotlight or change hitboxes."""
    x,y,w,h=button;bx,by,bw,bh=bounds
    u=(1-cos(2*pi*(now%PERIOD)/PERIOD))/2
    scale=min(1+.09*intensity/100*u,bw/max(1,w),bh/max(1,h),
              1+2*min(x-bx,bx+bw-x-w)/max(1,w),
              1+2*min(y-by,by+bh-y-h)/max(1,h))
    scale=max(1,scale)
    nw,nh=round(w*scale),round(h*scale)
    return (x+(w-nw)//2,y+(h-nh)//2,nw,nh),u


def target_kind(key):
    return 'region' if (isinstance(key,str) and key.startswith('tutorial_') and key not in ('tutorial_register','tutorial_spray_key')) or (isinstance(key,tuple) and key[0]=='slider') else 'button'


def attention_targets(buttons,targets,logical):
    """Original rectangles and padded spotlights, with no input mutation."""
    out=[]
    for area,key in buttons:
        boxes=target_boxes([(area,key)],targets,*logical)
        if not boxes:continue
        original=clip_box(tuple(area),*logical)
        if original is None:continue
        entry=(original,boxes[0],target_kind(key))
        if entry not in out:out.append(entry)
    return tuple(out)


def paint_attention(pg,target,original,bounds,kind,pref,now,alpha=1.,k=1.):
    """Draw over a revealed target. Only small local surfaces are allocated."""
    mode=pref['effect'];i=pref['intensity'];color=COLORS[pref['color']]
    pulse=kind=='button' and mode in ('pulse','hybrid')
    halo=mode in ('halo','hybrid') or (mode=='pulse' and kind!='button')
    if pulse and hasattr(target,'subsurface') and hasattr(pg,'transform'):
        dest,u=attention_geometry(original,bounds,i,now)
        if alpha>0 and min(original[2:])>0:
            src=target.subsurface(pg.Rect(*original)).copy()
            if dest[2:]!=original[2:]:src=pg.transform.smoothscale(src,dest[2:])
            # Slight color-dependent light, not an additional rigid outline.
            if hasattr(pg,'BLEND_RGB_ADD'):
                src.fill(tuple(round(c*.10*u*i/100) for c in color),special_flags=pg.BLEND_RGB_ADD)
            src.set_alpha(round(255*alpha));target.blit(src,dest[:2])
    if halo:
        x,y,w,h=bounds;phase=(now%PERIOD)/PERIOD
        gap=max(1,round(k*(2+14*i/100*phase)))
        # Local transparent layer, bounded expansion even for wide regions.
        layer=pg.Surface((w+2*gap,h+2*gap),pg.SRCALPHA)
        pg.draw.rect(layer,(*color,round(210*(1-phase)**1.5*alpha*(.35+.65*i/100))),
                     (0,0,w+2*gap,h+2*gap),max(1,round(k*1.5)),border_radius=max(2,round(8*k)+gap))
        target.blit(layer,(x-gap,y-gap))


def draw_preview(pg,target,font,pref,now=None):
    """Small independent sample. Uses the same attention painter as the guide."""
    now=monotonic() if now is None else now
    pref=normalize(pref);w,h=target.get_size();k=w/654
    px=lambda v:round(v*k)
    box=lambda x,y,a,b:(px(x),px(y),px(a),px(b))
    def label(text,x,y,n,c,face='sans'):
        target.blit(font(max(1,px(n)),face).render(text,True,c),(px(x),px(y)))
    target.fill((9,19,23))
    pg.draw.rect(target,(18,30,34),box(14,14,365,108),border_radius=px(8))
    pg.draw.rect(target,(74,90,88),box(14,14,365,108),max(1,px(1)),border_radius=px(8))
    pg.draw.rect(target,GOLD,box(28,26,26,2))
    label('Invertir polaridad',28,35,22,GOLD,'serif')
    label('Pulsa P o el botón de polaridad.',28,72,15,INK)
    b=box(433,46,195,42);bounds=box(427,40,207,54)
    pg.draw.rect(target,(32,47,51),b,border_radius=px(7))
    pg.draw.rect(target,(72,96,99),b,max(1,px(1)),border_radius=px(7))
    label('Polaridad +',445,56,16,INK)
    pg.draw.rect(target,(17,30,34),box(601,55,25,24),border_radius=px(4))
    label('P',609,59,13,(201,231,239),'mono')
    paint_attention(pg,target,b,bounds,'button',pref,now,k=k)
    if pref['arrows']:
        animated=pref['effect'] in ('arrow','hybrid')
        pts=arrow_points((386,67),(420,67),now if animated else 0,pref['intensity'] if animated else 0,PERIOD)
        pts=[(px(x),px(y)) for x,y in pts];c=COLORS[pref['color']]
        pg.draw.line(target,c,pts[0],pts[1],max(1,px(2)))
        pg.draw.polygon(target,c,[pts[1],pts[2],pts[3]])


# A keyboard cue, not an actual control or hit zone. The ocular deliberately
# has no atomizer button. Show the same key used in the first spray.
SPRAY_KEY_BOX = (689, 92, 145, 44)


def visual_arrow(box, logical):
    x,y,w,h=box;lw,lh=logical
    candidates=[((x-38,y+h/2),(x-7,y+h/2)),((x+w+38,y+h/2),(x+w+7,y+h/2)),
                ((x+w/2,y-38),(x+w/2,y-7)),((x+w/2,y+h+38),(x+w/2,y+h+7))]
    if w<=130:candidates=candidates[2:]+candidates[:2]
    return next(((a,b) for a,b in candidates if all(5<=u<=lw-5 and 5<=v<=lh-5 for u,v in (a,b))),None)


def draw_spray_key(pg,target,logical,font,runner):
    sx,sy=target.get_size()[0]/logical[0],target.get_size()[1]/logical[1]
    x,y,w,h=SPRAY_KEY_BOX
    px=lambda a:round(a*sx)
    py=lambda a:round(a*sy)
    b=(px(x),py(y),px(w),py(h))
    pg.draw.rect(target,(23,37,41),b,border_radius=max(2,px(6)))
    pg.draw.rect(target,(57,76,77),b,max(1,px(1)),border_radius=max(2,px(6)))
    pg.draw.rect(target,(13,23,27),(px(x+8),py(y+7),px(25),py(25)),border_radius=max(1,px(4)))
    target.blit(font(max(1,px(17)),'mono').render('A',True,INK),(px(x+15),py(y+8)))
    u=max(0,min(1,getattr(runner,'bulb_progress',0)))
    label='Suelta' if u>=1-1e-9 else 'Mantén'
    target.blit(font(max(1,px(16)),'sans').render(label,True,INK),(px(x+43),py(y+7)))
    pg.draw.rect(target,(43,60,64),(px(x+8),py(y+36),px(w-16),max(1,py(3))),border_radius=max(1,px(1)))
    if u>0:pg.draw.rect(target,(117,208,190),(px(x+8),py(y+36),max(1,round(px(w-16)*u)),max(1,py(3))),border_radius=max(1,px(1)))


def draw_visual_only(pg,target,logical,buttons,action,pref,now):
    sx,sy=target.get_size()[0]/logical[0],target.get_size()[1]/logical[1]
    def point(p):return round(p[0]*sx),round(p[1]*sy)
    def native(b):
        x,y=point(b[:2]);r,d=point((b[0]+b[2],b[1]+b[3]));return x,y,r-x,d-y
    for original,bounds,kind in attention_targets(buttons,action.spec.targets,logical):
        mode=pref['effect']
        # Arrow-only with arrows disabled must retain an intelligible cue.
        effective=dict(pref,effect='halo') if mode=='arrow' and not pref['arrows'] else pref
        paint_attention(pg,target,native(original),native(bounds),kind,effective,now,k=sx)
        if pref['arrows']:
            pair=visual_arrow(bounds,logical)
            if pair:
                animated=mode in ('arrow','hybrid')
                pts=arrow_points(*pair,now if animated else 0,pref['intensity'] if animated else 0,PERIOD)
                if pts:
                    pts=[point(v) for v in pts];color=COLORS[pref['color']]
                    pg.draw.line(target,color,pts[0],pts[1],max(1,round(2*sx)))
                    pg.draw.polygon(target,color,[pts[1],pts[2],pts[3]])


class ActionOverlay:
    def __init__(self):
        self.alpha=0.;self.last=None;self.key=None;self.layers=None

    def opacity(self, waiting, now):
        dt=0 if self.last is None else max(0,min(.1,now-self.last))
        self.last=now
        self.alpha=max(0.,min(1.,self.alpha+dt/FADE_IN if waiting else self.alpha-dt/FADE_OUT))
        return self.alpha

    def _build(self, pg, size, logical, boxes, title, instruction, font, spray=False):
        lw,lh=logical;sx,sy=size[0]/lw,size[1]/lh
        def point(p):return round(p[0]*sx),round(p[1]*sy)
        def area(b):
            x,y=point(b[:2]);r,d=point((b[0]+b[2],b[1]+b[3]));return pg.Rect(x,y,r-x,d-y)
        def radius(v):return max(1,round(v*sx))
        # Cache native-size mask; transparent holes reveal the original frame.
        shade=pg.Surface(size,pg.SRCALPHA);shade.fill((2,7,10,255))
        for b in boxes:
            r=area(b);pg.draw.rect(shade,(0,0,0,0),r,border_radius=radius(7))
        cw=min(340 if any(b[2]>lw*.5 for b in boxes) else 430,lw-36);titlefont=font(radius(25),'serif');bodyfont=font(radius(19),'sans')
        parts=instruction.split('. ',1) if spray else [instruction]
        if len(parts)==2:parts[0]+='.'
        # Preserve the spoken rhythm and keep the last alternative together.
        if spray and parts[0].endswith(' o el bulbo.'):
            first=parts.pop(0)
            parts[:0]=[first[:-len(' o el bulbo.')],'o el bulbo.']
        lines=[line for part in parts for line in wrap(part,lambda s:bodyfont.size(s)[0],radius(cw-42))]
        title_lines=wrap(title,lambda s:titlefont.size(s)[0],radius(cw-42))
        title_h=titlefont.get_linesize();body_h=bodyfont.get_linesize()
        ch=max(108,round((radius(49)+len(title_lines)*title_h+len(lines)*body_h)/sy))
        layout=(place_spray if spray else place)(boxes,(cw,ch),lw,lh);card_rect=area(layout.card)
        card=pg.Surface(card_rect.size,pg.SRCALPHA)
        pg.draw.rect(card,(18,30,34,248),card.get_rect(),border_radius=radius(9))
        pg.draw.rect(card,(74,90,88,255),card.get_rect(),radius(1),border_radius=radius(9))
        pg.draw.rect(card,(*GOLD,255),(radius(20),radius(13),radius(30),radius(2)),border_radius=radius(1))
        y=radius(24)
        for line in title_lines:
            card.blit(titlefont.render(line,True,GOLD),(radius(20),y));y+=title_h
        y+=radius(7)
        for line in lines:
            card.blit(bodyfont.render(line,True,INK),(radius(20),y));y+=body_h
        arrows=[]
        pairs=((layout.start,layout.end),)+layout.secondary if layout.start is not None else ()
        for start,end in pairs:
            p,q=point(start),point(end);pad=radius(15)
            ax,ay=min(p[0],q[0])-pad,min(p[1],q[1])-pad
            arrows.append((pg.Surface((abs(p[0]-q[0])+2*pad+1,abs(p[1]-q[1])+2*pad+1),pg.SRCALPHA),(ax,ay),start,end))
        return shade,card,card_rect,arrows,layout,point,radius

    def draw(self, pg, target, logical, buttons, runner, font, now=None, preferences=None):
        now=monotonic() if now is None else now
        pref=normalize(preferences)
        waiting=runner.phase=='waiting' and runner.current is not None
        action=runner.current
        guide=getattr(action,'guide','complete')
        if guide!='complete':
            # A new visual/silent piece must never inherit the preceding card.
            self.alpha=0.;self.layers=None;self.key=None;self.last=now
            if waiting and guide=='visual':
                if action.spec.id=='A40':
                    draw_spray_key(pg,target,logical,font,runner)
                    buttons=[*buttons,(SPRAY_KEY_BOX,'tutorial_spray_key')]
                draw_visual_only(pg,target,logical,buttons,action,pref,now)
            return
        if waiting and action.spec.id=='A40':
            draw_spray_key(pg,target,logical,font,runner)
            buttons=[*buttons,(SPRAY_KEY_BOX,'tutorial_spray_key')]
        alpha=self.opacity(waiting,now)
        if waiting:
            action=runner.current
            boxes=target_boxes(buttons,action.spec.targets,*logical)
            self.attention=attention_targets(buttons,action.spec.targets,logical)
            spray=action.spec.id=='A04'
            key=(target.get_size(),logical,boxes,action.spec.title,action.instruction,spray)
            if self.key!=key:
                self.layers=self._build(pg,target.get_size(),logical,boxes,action.spec.title,action.instruction,font,spray)
                self.key=key
        elif self.key is not None and self.key[0]!=target.get_size():
            self.layers=None;self.key=None;self.alpha=0.;return
        if alpha<=0 or self.layers is None:
            if not waiting:self.layers=None;self.key=None
            return
        shade,card,card_rect,arrows,layout,point,radius=self.layers
        shade.set_alpha(round(DIM*alpha));target.blit(shade,(0,0))
        if waiting:
            def native(b):
                x,y=point(b[:2]);r,d=point((b[0]+b[2],b[1]+b[3]));return (x,y,r-x,d-y)
            for original,bounds,kind in self.attention:
                paint_attention(pg,target,native(original),native(bounds),kind,pref,now,alpha,k=target.get_size()[0]/logical[0])
        card.set_alpha(round(255*alpha));target.blit(card,card_rect)
        if not pref['arrows']:return
        for layer,origin,start,end in arrows:
            layer.fill((0,0,0,0))
            p=arrow_points(start,end,now if pref['effect'] in ('arrow','hybrid') else 0,
                           pref['intensity'] if pref['effect'] in ('arrow','hybrid') else 0,PERIOD)
            if p:
                pts=[(point(v)[0]-origin[0],point(v)[1]-origin[1]) for v in p]
                pg.draw.line(layer,COLORS[pref['color']],pts[0],pts[1],radius(2))
                pg.draw.polygon(layer,COLORS[pref['color']],[pts[1],pts[2],pts[3]])
                layer.set_alpha(round(255*alpha));target.blit(layer,origin)
