"""Room interactions rendered from background and transparent sprite atlases."""
import math
import pygame as pg
from .movement import ease
from .night import CLOSET, HALL, WINDOW, RIGHT, OWN, DYUHA, CEILING, HIDE, HOLD, INSPECTION, AIR


class Encounters:
    def __init__(self,g,root,loadpic):
        self.views=dict(zip((CEILING,DYUHA,OWN,HIDE),loadpic('bonus/corners',2,2)))
        atlas=pg.image.load(root/'art'/'bonus'/'encounter.png').convert_alpha()
        w,h=atlas.width//2,atlas.height//2
        def cut(i):
            tile=atlas.subsurface((i%2*w,i//2*h,w,h))
            return tile.subsurface(tile.get_bounding_rect(100)).copy()
        self.duck=pg.transform.smoothscale(cut(0),(448,242))
        mug=pg.image.load(root/'art'/'bonus'/'mug.png').convert_alpha()
        self.mug=pg.transform.smoothscale(mug,(300,276))
        self.mug.fill((213,221,240,255),special_flags=pg.BLEND_RGBA_MULT)
        self.hand=pg.transform.smoothscale(cut(2),(512,397))
        mask=pg.mask.from_surface(cut(3),100)
        black=mask.to_surface(setcolor=(0,0,0,255),unsetcolor=(0,0,0,0))
        shadow=pg.Surface((220,280),pg.SRCALPHA)
        shadow.blit(pg.transform.smoothscale(black,(192,252)),(14,14))
        self.shadow=pg.transform.gaussian_blur(shadow,5)
        self.shadow.set_alpha(210)
        self.runner=[self.stride(j*math.tau/16) for j in range(16)]
        self.reverse=[pg.transform.flip(frame,True,False) for frame in self.runner]
        empty=loadpic('bonus/empty')[0]
        self.cabinets={CLOSET:(empty,g.frames[CLOSET][3]),RIGHT:[]}
        for pic in self.cabinets[CLOSET]:
            right=pg.transform.flip(pic,True,False)
            right.fill((178,161,156),special_flags=pg.BLEND_RGB_MULT)
            self.cabinets[RIGHT].append(right)
        self.closed={p:self.panels(pair[0],0) for p,pair in self.cabinets.items()}

    @staticmethod
    def panels(empty,amount):
        # Keep the outer hinges fixed. The stiles and knobs move as one.
        view=empty.copy()
        gap=round(315*amount)
        width=639-gap-86
        for left,src,dest in ((True,86,86),(False,955,641+gap)):
            panel=empty.subsurface((src,0,239,720))
            if not left:panel=pg.transform.flip(panel,True,False)
            leaf=pg.Surface((width,720)).convert(32)
            leaf.blit(pg.transform.scale(panel.subsurface((0,0,113,720)),(width-126,720)),(0,0))
            leaf.blit(panel,(width-126,0),(113,0,126,720))
            if not left:leaf=pg.transform.flip(leaf,True,False)
            view.blit(leaf,(dest,0))
        return view

    def cabinet(self,g,p,found):
        amount=ease(g.door_fraction()) if p==g.place else 0
        empty,occupied=self.cabinets[p]
        if amount<=0:
            g.s.blit(self.closed[p],(0,0))
        elif amount>=1:
            g.s.blit(occupied if found else empty,(0,0))
        else:
            view=self.panels(empty,amount)
            if found:
                # The figure is occluded by both doors until the gap opens.
                half=round(315*amount)
                view.blit(occupied,(640-half,0),(640-half,0,2*half,720))
                if amount>.66:
                    view.set_alpha(round(255*ease((1-amount)/.34)))
                    g.s.blit(occupied,(0,0))
            g.s.blit(view,(0,0))
        return amount

    @staticmethod
    def stride(phase):
        # Side-on shadow. Opposing arm/leg cycles, bent knees and lifted heels.
        frame=pg.Surface((320,440),pg.SRCALPHA)
        ink=(0,0,0,247)
        def limb(a,b,r):
            pg.draw.line(frame,ink,a,b,2*r)
            for pt in (a,b):pg.draw.circle(frame,ink,pt,r)
        hip=(144,221)
        pg.draw.polygon(frame,ink,[(143,94),(194,87),(205,124),(174,219),
                                  (158,242),(108,228),(128,150)])
        limb((175,110),(189,66),19)
        pg.draw.ellipse(frame,ink,(161,22,63,77))
        for sign in (-1,1):
            swing=sign*math.sin(phase)
            lift=sign*math.cos(phase)
            knee=(round(154+64*swing),round(302-31*swing))
            foot=(round(knee[0]-29-42*lift),round(knee[1]+77-39*lift))
            limb(hip,knee,22)
            limb(knee,foot,14)
            limb(foot,(foot[0]+30,foot[1]+7),11)
            elbow=(round(155-60*swing),round(167+11*swing))
            limb((171,111),elbow,15)
            limb(elbow,(elbow[0]+51,round(elbow[1]-24+43*swing)),11)
        return pg.transform.gaussian_blur(frame,5)

    def crossing(self,s,t):
        old=s.get_clip()
        s.set_clip((553,0,189,720))
        phase=t*3.35
        x=648+380*math.sin(phase)
        y=310+12*math.cos(t*32)
        cycle=self.runner if math.cos(phase)>0 else self.reverse
        frame=cycle[int(t*40)%len(cycle)]
        s.blit(frame,frame.get_rect(center=(round(x),round(y))))
        s.set_clip(old)

    def vapour(self,s,x,y,t,scale):
        mist=pg.Surface((180,146),pg.SRCALPHA)
        for i in range(3):
            for j in range(27):
                u=j/26
                wave=t*2.7-u*6+2*i
                px=54+29*i+math.sin(wave)*(5+11*u)
                alpha=(1-u)*(.68+.32*math.sin(wave*1.3))
                pg.draw.circle(mist,(180,186,128,int(89*alpha)),(round(px),137-5*j),4+int(u*7))
        mist=pg.transform.gaussian_blur(mist,4)
        w,h=round(180*scale),round(146*scale)
        s.blit(pg.transform.smoothscale(mist,(w,h)),(round(x-w*.55),round(y-h)))

    def draw(self,g,p):
        s,n=g.s,g.n
        if p in self.views:s.blit(self.views[p],(0,0))
        if p==CEILING:
            if n.inside==WINDOW:
                t=1-(n.leave_at-n.time)/INSPECTION
                approach=ease(min(t*2.7,(1-t)*3))
                figure=pg.transform.rotozoom(self.shadow,8*math.sin(t*8),1.45+approach*1.24)
                pos=(round(-200+835*approach),round(860+20*math.sin(t*15)))
                s.blit(figure,figure.get_rect(midbottom=pos))
            return
        if p==HIDE:
            if n.inside==HALL:
                self.crossing(s,n.time-n.check_at)
            s.fill((255,255,round(135+120*n.air/AIR)),special_flags=pg.BLEND_RGB_MULT)
            return
        found=n.ready(p)
        if p in (CLOSET,RIGHT):
            if self.cabinet(g,p,found)<1:return
        if found and p in (OWN,DYUHA):
            s.blit(self.duck,(405,round((298 if p==OWN else 327)+3*math.sin(n.time*4))))
        elapsed=n.time-n.taken_at
        taken=p==n.taken and elapsed<.72
        if not (found or taken):return
        fraction=1 if taken else n.hold[CLOSET]/HOLD[CLOSET]
        reach=ease(fraction/.28)
        pull=ease((fraction-.34)/.66)
        lower=ease(elapsed/.72) if taken else 0
        start_x,start_y=(505,502 if p==DYUHA else 480) if p in (OWN,DYUHA) else (490,496)
        x=round(start_x+(628-start_x)*pull+5*math.sin(13*n.time)*fraction+49*lower)
        y=round(start_y-58*math.sin(math.pi*pull)+315*lower)
        k=.51+.42*pull+.08*lower
        angle=reach*(3*math.sin(n.time*5)-6*pull)
        mug=pg.transform.rotozoom(self.mug,angle,k)
        s.blit(mug,mug.get_rect(center=(x,y)))
        self.vapour(s,x,y-64*k,n.time,k)
        if fraction:
            hand=pg.transform.rotozoom(self.hand,0,.78+.22*pull)
            s.blit(hand,(round(x+48*k+470*(1-reach)),round(y-44*k+330*(1-reach))))
