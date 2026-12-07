"""Hybrid cinematic: live 3D exterior + adapted procedural macro photography.
Only the original Director generates the decorative random samples; the
physical drops and events are read-only. No new dependencies beyond 51G6.
"""
import math
from dataclasses import replace
from .cinematic import (DURATIONS,TOTAL,ease,clamp,exterior,lamp_side,beam_level)

# The legacy Director and pygame are imported lazily; pure camera tests remain
# usable on machines without a graphics stack.
def macro_adapter(director,pg):
    from cinematics import Director, R, MARGIN, SHOTS, XFADE, HAND, DIVE, spot, soft, smooth
    class Macro(Director):
        def __init__(self):
            self.original=director;self.bases={};self.plates={};self.light=1.;self.gap=8.;self.side=-1;self.auto=True;self.dose=1.
        def __getattr__(self,name):return getattr(self.original,name)
        def configure(self,lab,angles,auto):
            light=round(clamp(lab.light)*16)/16;gap=round(float(lab.gap)*1000,2);side=lamp_side(angles)
            if (light,gap,side)!=(self.light,self.gap,self.side):
                self.bases={k:v for k,v in self.bases.items() if k[0]!='chamber'}
            self.light,self.gap,self.side,self.auto=light,gap,side,auto;self.dose=clamp(getattr(lab,'discharge_volume',1.))
        def grade(self,s):
            # SDL-native operations: no pixels3d views, locked surfaces or
            # pygame.surfarray dependency in the cinematic path.
            gray=pg.transform.grayscale(s)
            gray.fill((220,240,255),special_flags=pg.BLEND_RGB_MULT)
            gray.set_alpha(204)
            s.blit(gray,(0,0))
        def base_nozzle(self,size):
            key=('nozzle',size);fresh=key not in self.bases;result=super().base_nozzle(size)
            if fresh:self.grade(result[0])
            return result
        def nozzle(self,surface,lt):
            # Restore the faint expanding wisps: the old version calculated
            # these samples but skipped drawing them. Keep unlit aerosol subtle.
            super().nozzle(surface,lt)
            from cinematics import MOUTH_AT,NOZZLE_PUSH
            W,H=surface.get_size();_,_,_,_,d,mouth=self.base_nozzle((W,H));mx,my=mouth
            u=smooth(lt/(SHOTS[1].duration+XFADE));zf=1.+NOZZLE_PUSH*u
            px,py=W*(MOUTH_AT[0]-.04*u),H*(MOUTH_AT[1]-.02*u);axis=math.atan2(d[0],d[1])
            for te,ang,v0,r0,r1,ph in self.wisps:
                tt=lt-te
                if not 0<tt<1.4:continue
                travel=v0*(1-math.exp(-2.6*tt))/2.6*.85;a=axis+ang
                x=mx+math.sin(a)*travel+math.sin(tt*2+ph)*4;y=my+math.cos(a)*travel+16*tt*tt
                f=min(1.,tt/.25)*min(1.,(1.4-tt)/.7);r=(r0+(r1-r0)*smooth(tt))*zf
                soft(surface,(x-mx)*zf+px,(y-my)*zf+py,r,.65*f*self.dose)
        def plate(self,size):
            fresh=size not in self.plates;result=super().plate(size)
            if fresh:self.grade(result[0]);self.grade(result[1])
            return result
        def base_chamber(self,size):
            # Reuse original macro geometry, but replace its painted fixed lamp
            # with a dynamic, white/amber light sheet. Plates use cool steel.
            key=('chamber',size)
            if key in self.bases:return self.bases[key]
            from cinematics import gradient,strip,steel
            W,H=size;ox,oy=-MARGIN*W,-MARGIN*H;bw,bh=round(W*(1+2*MARGIN)*R),round(H*(1+2*MARGIN)*R)
            s=gradient((bw,bh),(4,9,12),(11,22,26));xy=lambda x,y:((x-ox)*R,(y-oy)*R)
            cols=pg.Surface((bw,bh),pg.SRCALPHA)
            for xf,wd,a in ((.07,.05,190),(.93,.05,190),(.27,.032,110),(.73,.032,110)):
                strip(cols,[xy(xf*W,y) for y in (-MARGIN*H,(1+MARGIN)*H)],[wd*W*R]*2,lambda f:tuple(round(c*.65) for c in steel(f))+(a,),22)
            s.blit(pg.transform.smoothscale(pg.transform.smoothscale(cols,(max(1,bw//7),max(1,bh//7))),(bw,bh)),(0,0))
            if self.light:
                beam=pg.Surface((96,54))
                for yy in range(54):
                    for xx in range(96):
                        v=beam_level(xx/95,yy/53,self.gap,self.light,self.side)
                        beam.set_at((xx,yy),(round(67*v),round(65*v),round(48*v)))
                s.blit(pg.transform.smoothscale(beam,(round(W*R),round(H*R))),xy(0,0),special_flags=pg.BLEND_RGB_ADD)
                hx,hy=xy((-.04 if self.side<0 else 1.04)*W,.53*H);spot(s,hx,hy,.15*W*R,5*self.light)
            y1=round((.10*H-oy)*R);y2=round((.915*H-oy)*R)
            s.blit(gradient((bw,y1),(22,30,36),(62,77,84)),(0,0));pg.draw.line(s,(172,189,198),(0,y1),(bw,y1),max(2,round(3*R)))
            hx,hy=xy(.5*W,.10*H);hole=round(.034*W*R)
            pg.draw.rect(s,(5,10,13),(hx-hole,y1-round(22*R),2*hole,round(22*R)+max(2,round(3*R))))
            s.blit(gradient((bw,bh-y2),(77,90,96),(9,12,14)),(0,y2));pg.draw.line(s,(190,204,210),(0,y2),(bw,y2),max(2,round(3*R)))
            self.bases[key]=(s,ox,oy);return self.bases[key]
        def chamber_scene(self,surface,lab,lt):
            W,H=surface.get_size();base,ox,oy=self.base_chamber((W,H));u=smooth(lt/(SHOTS[3].duration+XFADE));zf=1.+.06*u;cx,cy=W*.5,H*(.50+.035*u);wx,wy=W/zf,H/zf
            rect=pg.Rect(round((cx-wx/2-ox)*R),round((cy-wy/2-oy)*R),round(wx*R),round(wy*R));rect.clamp_ip(base.get_rect());surface.blit(pg.transform.smoothscale(base.subsurface(rect),(W,H)),(0,0))
            dark=smooth((lt-SHOTS[3].duration)/(SHOTS[4].duration*.8)) if self.auto else 0.
            if dark:
                v=self.veil((W,H),(15,26,30));v.set_alpha(round(238*dark));surface.blit(v,(0,0))
            to_screen=lambda x,y:((x-cx)*zf+W/2,(y-cy)*zf+H/2)
            hx,hy=to_screen(.5*W,.105*H);t=lt+.9
            for j in sorted(range(len(self.chamber)),key=lambda k:self.chamber[k][2]):
                x,y,z,vy,amp,fr,ph,size,hero=self.chamber[j]
                if not hero and j>=self.count+round((len(self.chamber)-self.count)*(.25+.75*self.dose)):continue
                e0,dur=self.emerge[j] if j<len(self.emerge) else (0.,.9);tau=lt-e0
                if tau<0:continue
                f=(1-math.exp(-4.2*min(1.,tau/dur)))/(1-math.exp(-4.2));px=x*W+math.sin(t*fr+ph)*amp+math.sin(t*fr*2.3+ph*1.7)*amp*.35;py=y*H+vy*lt+math.cos(t*fr*.8+ph)*amp*.5
                sx,sy=to_screen(px,py);sx,sy=hx+(sx-hx)*f,hy+(sy-hy)*f
                beam=beam_level(sx/W,sy/H,self.gap,self.light,self.side);hand=0.;visibility=1.
                if hero and self.auto and j<self.count and j<len(self.ids):
                    tgt=self.eye_target(lab,self.ids[j],W,H)
                    if tgt is None:
                        visibility=1.-dark
                    else:
                        hand=smooth((lt-HAND[0])/HAND[1]);sx+=(tgt[0]-sx)*hand;sy+=(tgt[1]-sy)*hand
                if (sy>.90*H or sy<.105*H*.8) and hand<.95:continue
                fadeb=max(hand,min(1.,max(0.,(.90*H-sy)/(.06*H)))*min(1.,tau/.12))*visibility;twinkle=.78+.22*math.sin(t*5.3+ph*3)
                if hero:
                    lit=max(7.5*beam,5.5*dark*self.light);spot(surface,sx,sy,size*zf*4.2,2*max(beam,.7*dark*self.light)*fadeb);spot(surface,sx,sy,size*zf*1.9,lit*twinkle*fadeb)
                elif beam<.08:continue
                elif z>.82:soft(surface,sx,sy,(5+10*(z-.82)/.18)*zf,(.5+3*beam)*fadeb*(1-dark))
                else:
                    spot(surface,sx,sy,max(1.,size*.9*zf),6.5*beam*(.55+.45*z)*twinkle*fadeb*(1-dark))
                    if beam>.35:soft(surface,sx,sy,size*zf*2.6,beam*1.8*fadeb*(1-dark))
    return Macro()

class HybridFilm:
    def __init__(self):
        self.macro=None;self.owner=None;self.start=None;self.failed=set();self.config_ok=True
    def report(self,app,key,error):
        # Once per plan per spray, with traceback in the existing error log.
        if key not in self.failed:
            self.failed.add(key)
            app.fail(error)
            app.note('Cinemática 3D · respaldo de macro '+str(key)+': '+type(error).__name__)
    def configure(self,app,pg,angles):
        director=app.director
        if self.start!=director.start:
            self.start=director.start;self.failed.clear();self.config_ok=True
        try:
            if self.owner is not director or self.macro is None:
                self.macro=macro_adapter(director,pg);self.owner=director
            if self.config_ok:self.macro.configure(app.lab,angles,app.auto_eye)
        except Exception as error:
            self.config_ok=False;self.report(app,'configuración',error)
    def macro_scene(self,app,pg,surface,i,t):
        from cinematics import DIVE
        def render(m):
            if i==1:m.nozzle(surface,t)
            elif i==2:m.macro(surface,app.art,t,1.,(t-(DURATIONS[2]-DIVE))/DIVE,app.auto_eye)
            elif m is app.director:m.chamber_scene(surface,app.lab,t,app.auto_eye)
            else:m.chamber_scene(surface,app.lab,t)
        if self.config_ok and i not in self.failed:
            try:
                render(self.macro);return
            except Exception as error:self.report(app,i,error)
        # The original macro routines are already in the installed game.
        # Do not invoke Director.view: that would switch the whole film to 2D.
        render(app.director)

    def draw(self,bench,app,pg,surface,hz,shot):
        from cinematics import vignette,LETTERBOX,EYE_AT,EYE_R,BG,DIVE,XFADE
        W,H=surface.get_size();director=app.director;angles=bench.a+bench.aux
        self.configure(app,pg,angles)
        def exterior_at(dest,t):
            f=replace(shot,pose=exterior(angles[3],t,W/max(1,H)),cut=False,index=0,local=.8*t)
            return bench.draw(app,pg,dest,hz,film=f)
        def scene(dest,i,t):self.macro_scene(app,pg,dest,i,t)
        i=shot.index;t=shot.local
        if i==0:
            if not exterior_at(surface,t/DURATIONS[0]):return False
            # Prewarming must never cancel the 3D shot. Build at most one
            # background per frame and isolate exceptions from the exterior.
            if self.config_ok and 'precarga' not in self.failed:
                try:self.macro.warm((W,H))
                except Exception as error:self.report(app,'precarga',error)
        elif i<4:
            scene(surface,i,t)
            fade=.20
            if t<fade:
                previous=pg.Surface((W,H))
                if i==1:
                    if not exterior_at(previous,1.):return False
                else:scene(previous,i-1,DURATIONS[i-1]+t)
                previous.set_alpha(round(255*(1-ease(t/fade))));surface.blit(previous,(0,0))
        elif app.auto_eye:
            scene(surface,3,DURATIONS[3]+t)
        else:
            scene(surface,3,DURATIONS[3]+t)
            # Return to exactly the user's pre-film manual camera.
            dest=pg.Surface((W,H));q=ease(t/DURATIONS[4]);home=replace(shot,index=4)
            if not bench.draw(app,pg,dest,hz,film=home):return False
            dest.set_alpha(round(255*q));surface.blit(dest,(0,0))
        surface.blit(vignette((W,H)),(0,0))
        bar=round(H*LETTERBOX*ease(shot.seconds/.35)*ease((TOTAL-shot.seconds)/.25))
        if bar:
            pg.draw.rect(surface,(0,0,0),(0,0,W,bar));pg.draw.rect(surface,(0,0,0),(0,H-bar,W,bar))
        if i==4 and app.auto_eye:
            ex,ey=round(EYE_AT[0]*W),round(EYE_AT[1]*H);er=EYE_R*W;u=ease(t/DURATIONS[4]);radius=er+(math.hypot(W,H)-er)*(1-u)
            mask=pg.Surface((W,H),pg.SRCALPHA);mask.fill((*BG,255));pg.draw.circle(mask,(0,0,0,0),(ex,ey),round(radius));surface.blit(mask,(0,0))
            rk=u*u
            if rk>.01:
                pg.draw.circle(surface,tuple(round(c*rk) for c in (66,76,70)),(ex,ey),round(radius*.974),max(1,round(9*W/824)))
                pg.draw.circle(surface,tuple(round(c*rk) for c in (120,108,78)),(ex,ey),round(radius*.928),max(1,round(W/824)))
        return True
