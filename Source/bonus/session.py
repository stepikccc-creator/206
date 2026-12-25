"""Gameplay from 206-main. The host owns the display, menus, mixer and saves."""
import pygame as pg
from .movement import Rush
from .encounters import Encounters
from .night import Night, BED, CLOSET, HALL, WINDOW, ROOM, ORDER, CAMPAIGN
from .night import RIGHT, OWN, DYUHA, CEILING, SPOTS

W,H=1280,720
WHITE=(237,234,222)
MUTED=(171,182,183)
GOLD=(246,196,126)
def clamp(x,a=0,b=1):return min(b,max(a,x))


def briefing(g):
    g.text('Ночь 6',86,71,55,WHITE,face='bold')
    g.text('Б О Н У С',304,76,21,GOLD,face='bold')
    if g.preview:
        g.text('Проверка без сохранения',1180,76,21,GOLD,'right')
    g.text('Доживи до 6 AM. В эту ночь соседи ведут себя иначе.',91,144,25)
    rows=(
        ('ОКНО','Саня лезет молча. Услышишь скрип — нажми S (Ы) за 2,5 секунды.',
         'Лежи, пока тень не уйдёт. Фонарик у окна Саню не отгонит.'),
        ('ДЮХА','ЛКМ — открыть и подсветить шкаф. Пробел — закрыть. Проверь и койки.',
         'Стрелки влево и вправо меняют место. Нашёл кружку — удерживай ЛКМ 2,7 секунды.'),
        ('ДВЕРЬ','Слышишь дыхание — держи пробел до ухода Михи.',
         'В тишине удерживай ЛКМ для света. При дыхании свет вызовет скример.'),
        ('ДИМАС','Посвети на Димаса, когда он зашевелится под одеялом.',
         'Держи ЛКМ до помех. Если он спит, возвращайся в комнату.'))
    for i,(name,first,second) in enumerate(rows):
        y=213+88*i
        pg.draw.line(g.s,(64,74,79),(91,y-29),(1186,y-29))
        g.text(str(i+1),103,y,21,WHITE,'center','mono')
        g.text(name,143,y,20,GOLD,face='bold',spacing=1)
        g.text(first,282,y,22,WHITE)
        g.text(second,282,y+31,19,MUTED)
    pg.draw.line(g.s,(64,74,79),(91,536),(1186,536))
    g.text('1–4   Подойти       ЛКМ   Фонарик       S   Лечь       Курсор вниз   Назад',91,568,21,GOLD)


class Session:
    cabinets=(CLOSET,RIGHT)
    room_markers=((310,235,WINDOW),(815,276,CLOSET),(1094,277,HALL),
                  (145,599,BED),(1200,315,RIGHT),(365,599,OWN),(1050,571,DYUHA))

    def draw_markers(self,target):
        if self.place==ROOM:
            for x,y,place in self.room_markers:
                self.game.marker(x,y,target==place)
    def __init__(self,game,root,loadpic,paint):
        self.game=game
        self.s=game.s
        self.cfg=game.cfg
        self.audio=game.audio
        self.paint=paint
        self.static=game.static
        self.rush=Rush(self.s)
        self.encounters=Encounters(game,root,loadpic)
        self.window_mask=None

    def dev_window(self):
        g=self.game
        frames=g.frames[WINDOW]
        self.s.blit(frames[0],(0,0))
        if not g.torch or not self.n.stage[WINDOW]:return
        # The standard torch leaves ambient light outside its beam.
        # Blend the occupied window into the empty one only inside the beam.
        if self.window_mask is None:
            mask=pg.Surface((96,96),pg.SRCALPHA)
            for r in range(48,23,-1):
                pg.draw.circle(mask,(255,255,255,round(255*(48-r)/24)),(48,48),r)
            self.window_mask=pg.transform.smoothscale(mask,(960,540))
            self.window_patch=pg.Surface((960,540),pg.SRCALPHA)
        x,y=g.torch_center()
        area=self.window_mask.get_rect(center=(x,y))
        pane=area.clip((655,0,390,665))
        if not pane:return
        self.window_patch.fill((0,0,0,0))
        self.window_patch.blit(frames[self.n.stage[WINDOW]],(pane.x-area.x,pane.y-area.y),pane)
        self.window_patch.blit(self.window_mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        self.s.blit(self.window_patch,area)

    def start(self):
        self.n=Night(self.cfg['level'],aggression=CAMPAIGN)
        self.place=ROOM
        self.opened_at=None
        self.target=ROOM
        self.travel=0
        self.held=False
        self.buzz=0

    def go(self,where):
        if self.travel>0:
            # Commit to S even if the creak came in the middle of a run.
            if where==CEILING and self.n.final_stage(WINDOW) and self.n.inside is None:
                self.target=CEILING
            return
        if where==self.place:return
        self.game.release_actions()
        self.target=where
        self.travel=self.rush.start(self.place,where,self.audio)
    def back(self):
        self.go(ROOM)
    def adjacent(self,d):
        return SPOTS[(SPOTS.index(self.place)+d)%len(SPOTS)]
    def nav(self):
        x,y=self.game.mouse
        p=self.place
        if p in SPOTS and 250<y<475:
            if x<130:return self.adjacent(-1)
            if x>1150:return self.adjacent(1)
        if p!=ROOM:return None
        if x<230 and y>=490:return BED
        if x<406 and 83<y<555:return WINDOW
        if 608<x<931 and 151<y<520:return CLOSET
        if x>=1160 and 104<y<525:return RIGHT
        if x>=931 and 104<y<515:return HALL
        if x>785 and 515<=y<610:return DYUHA
        if x<510 and y>=555:return OWN
        return None
    def door_fraction(self):
        if self.game.cabinet_shut or self.opened_at is None:return 0
        return clamp((self.n.time-self.opened_at)/.42)
    def press(self):
        p=self.place
        if self.travel or self.held:return
        if p in self.cabinets and self.door_fraction()<1:
            if self.opened_at is None:
                self.opened_at=self.n.time
                self.audio.fx('wood',level=.6)
            return
        if self.n.inside is not None:return
        if p!=BED and not self.n.ready(p):return
        self.held=True
        self.audio.fx('click' if p==BED else 'rustle',level=.7)
    def event(self,e,key,click):
        if key==pg.K_ESCAPE:self.game.select('pause')
        elif key in (pg.K_BACKSPACE,pg.K_DOWN):self.back()
        elif key in (pg.K_LEFT,pg.K_RIGHT) and self.place in SPOTS:
            self.go(self.adjacent(1 if key==pg.K_RIGHT else -1))
        elif key==pg.K_s or (key is not None and getattr(e,'scancode',None)==pg.KSCAN_S):
            self.go(CEILING)
        elif key in (pg.K_1,pg.K_2,pg.K_3,pg.K_4):self.go(ORDER[key-pg.K_1])

    def update(self,dt):
        self.buzz=max(0,self.buzz-dt)
        if self.travel>0:
            self.travel=max(0,self.travel-dt)
            self.rush.advance(self.travel,self.audio)
            if self.travel==0:
                self.place=self.target
                self.opened_at=None
                if self.place!=HALL:self.audio.fx('click',level=.66)
                if self.place==HALL:self.audio.fx('wood',level=.25)
        n=self.n
        inside=n.inside
        # The S press counts as soon as the player commits to lying down.
        at=self.place if not self.travel else CEILING if self.target==CEILING else None
        n.tick(dt,self.place if self.held else None,at)
        if n.inside!=inside or (self.held and self.place not in (BED,HALL) and not n.ready(self.place)):
            self.held=False
        if inside==WINDOW and n.inside is None:self.back()
        self.audio.listen(self.place==HALL and not self.travel,n.ready(HALL))
        for i,sound,_ in n.events:
            pan=(-.68,.22,.52,-.72)[i]
            if sound=='repel':
                if i==BED:
                    self.buzz=.45
                    self.audio.fx('static')
                else:self.audio.fx(('rustle','wood','step')[i],pan,.56)
            elif sound:
                if self.game.dev and i==WINDOW and sound=='creak':
                    sound='window_hinge'
                self.audio.fx(sound,pan,.9)
        n.events.clear()

    def render(self):
        if self.travel>0:
            self.rush.render(self)
        else:
            self.scene(self.place)

    def scene(self,p):
        n,s=self.n,self.s
        if p==ROOM:
            s.blit(self.game.art['main'],(0,-184))
        elif p in SPOTS or p==CEILING:
            self.encounters.draw(self,p)
            if p in self.cabinets:return self.game.torch_view()
            s.blit(self.game.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
            self.static(5)
            return
        elif p==HALL:
            if self.held:s.blit(self.game.closed[1],(0,0))
            elif n.hall_light:self.game.miha.illuminate(s,n)
            else:
                s.blit(self.game.unlit_hall,(0,0))
                return
        elif p==WINDOW and self.game.dev:self.dev_window()
        else:s.blit(self.game.frames[p][n.stage[p]],(0,0))
        if p==WINDOW:return self.game.torch_view()
        # Torch tracks the mouse, with light falloff outside the cone.
        x,y=self.game.mouse
        x=int(W*.5+(x-W*.5)*.8)
        y=int(H*.5+(y-H*.5)*.75)
        if p==BED and self.held:x,y=755,345
        if p==BED and not self.held:self.paint(s,(0,1,3),.52)
        if p==HALL and self.held:
            self.paint(s,(0,1,3),.65)
        else:s.blit(self.game.beam,(x-W,y-H),special_flags=pg.BLEND_RGB_MULT)
        s.blit(self.game.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
        if p==BED and self.held:
            if not self.cfg['soft']:
                s.blit(s.copy(),(0,0),special_flags=pg.BLEND_RGB_ADD)
            else:self.paint(s,(212,224,234),.045)
        s.blit(self.game.shade,(0,0))
        if self.buzz>0:self.static(int(170*self.buzz/.45),True)
        else:self.static(6)
