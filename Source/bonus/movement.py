"""First-person rush between viewpoints. No additional runtime dependencies."""
import math
import pygame as pg
from .night import ROOM, WINDOW, HALL, BED, CLOSET, RIGHT, OWN, DYUHA, CEILING, HIDE, SPOTS


def ease(v):
    v=max(0.,min(1.,v))
    return v*v*(3-2*v)


class Rush:
    # Lateral direction of each location, seen from the starting point.
    direction={ROOM:0., WINDOW:-1., CLOSET:.23, HALL:.9, BED:.7,
               RIGHT:1., OWN:-.2, DYUHA:.82, CEILING:0., HIDE:1.}

    def __init__(self,screen):
        self.frame=pg.Surface(screen.get_size()).convert(32)

    def start(self,origin,target,audio):
        if CEILING in (origin,target) or HIDE in (origin,target):
            self.duration,self.steps=.32,0
        elif origin in SPOTS and target in SPOTS:
            self.duration,self.steps=.36,2
        elif target==WINDOW:
            self.duration,self.steps=.80,5
        elif ROOM in (origin,target):
            self.duration,self.steps=.50,3
        else:
            self.duration,self.steps=.68,4
        self.turn=max(-1.,min(1.,self.direction[target]-self.direction[origin]))
        self.first=.04
        self.spacing=(self.duration-.17)/(self.steps-1)
        self.next_step=0
        audio.fx('swish',self.turn*.25,.74)
        return self.duration

    def advance(self,remaining,audio):
        # Use the same clock as the camera. A paused game and
        # a missed video frame must not cause doubled or missing footfalls.
        elapsed=self.duration-remaining
        while self.next_step<self.steps and elapsed>=self.first+self.next_step*self.spacing:
            i=self.next_step
            pan=(-.20 if i%2==0 else .20)+.08*self.turn
            gain=.64 if i==self.steps-1 else (.76,.69,.8,.72)[i%4]
            audio.fx('stride'+str(i%4),pan,gain)
            self.next_step+=1

    def motion(self,remaining,soft):
        u=max(0.,min(1.,1-remaining/self.duration))
        if soft:
            return u,0.,0.
        # One slow weight shift across the whole run, with zero velocity
        # at both ends. Footfalls only affect the sound, not the camera.
        weight=1.10*math.sin(math.pi*u)**2
        dx=weight*(6*self.turn+2.5*math.sin(2*math.pi*u))
        dy=4*weight
        return u,dx,dy

    def glide(self,screen,dx,dy):
        # Blend adjacent pixel positions to avoid snapping on small movements.
        # Scroll keeps the original dark rim in place at the screen edges.
        for x_axis,d in ((True,dx),(False,dy)):
            if abs(d)<.002:continue
            base=math.trunc(d)
            fraction=round(255*abs(d-base))
            if base:
                if x_axis:screen.scroll(base,0)
                else:screen.scroll(0,base)
            if fraction:
                sign=1 if d>0 else -1
                self.frame.blit(screen,(0,0))
                self.frame.set_alpha(fraction)
                screen.blit(self.frame,(sign,0) if x_axis else (0,sign))
                self.frame.set_alpha(None)

    def render(self,game):
        s=game.s
        u,dx,dy=self.motion(game.travel,game.cfg['soft'])
        if .38<=u<=.60:
            s.fill((0,0,0))
            return
        before=u<.38
        game.scene(game.place if before else game.target)
        # Reverse direction while fully dark. Keep the field of view fixed.
        self.glide(s,-dx if before else dx,-dy)
        light=ease(1-u/.38) if before else ease((u-.60)/.40)
        k=round(255*light)
        s.fill((k,k,k),special_flags=pg.BLEND_RGB_MULT)
