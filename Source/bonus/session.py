"""Gameplay from 206-main. The host owns the display, menus, mixer and saves."""
import pygame as pg
from .movement import Rush
from .encounters import Encounters
from .night import Night, BED, CLOSET, HALL, WINDOW, ROOM, ORDER, PLACES, HOLD, CAMPAIGN
from .night import RIGHT, OWN, DYUHA, CEILING, HIDE, SPOTS, AIR

SLEEP_BUTTON=pg.Rect(520,649,240,52)
BACK_BUTTON=pg.Rect(998,649,234,52)
W,H=1280,720
LIGHT_BUTTON=pg.Rect(48,646,250,52)
WHITE=(237,234,222)
MUTED=(171,182,183)
GOLD=(246,196,126)
DARK=(8,10,12)
TIPS=('Посвети на Димаса, как только он пошевелится.',
      'Проверь оба шкафа и обе койки. ЛКМ — открыть, затем зажми ЛКМ на кружке.',
      'Держи дверь у порога. Услышал замок — подойди к правому шкафу и нажми H.',
      'Скрип окна — жми S в течение 2,5 секунды. Лежи, пока тень не уйдёт.')
def clamp(x,a=0,b=1):return min(b,max(a,x))


def briefing(g):
    g.text('Ночь 6',86,71,55,WHITE,face='bold')
    g.text('Б О Н У С',304,76,21,GOLD,face='bold')
    if g.preview:
        g.text('Проверка без сохранения',1180,76,21,GOLD,'right')
    g.text('Доживи до 06:00. В эту ночь соседи ведут себя иначе.',91,144,25)
    rows=(
        ('ОКНО','Саня лезет молча. Услышишь скрип — нажми S (Ы) за 2,5 секунды.',
         'Лежи, пока тень не уйдёт. Вспышки больше не помогут.'),
        ('ДЮХА','Проверь оба шкафа и загляни под обе койки. Открывай шкафы по ЛКМ.',
         'Стрелки влево и вправо меняют место. Нашёл кружку — удерживай ЛКМ 2,7 секунды.'),
        ('ДВЕРЬ','На звук дыхания зажми дверь. Если щёлкнул замок, Мишаня уже внутри.',
         'Вернись по ПКМ, выбери правый шкаф и нажми H (Р) за 3,1 секунды. После обыска выйди по ПКМ.'),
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
    g.text('1–4   Подойти       F   Фонарик       S   Лечь       H   Спрятаться       ПКМ   Назад',91,568,21,GOLD)


class Session:
    tips=TIPS
    def __init__(self,game,root,loadpic,paint):
        self.game=game
        self.s=game.s
        self.cfg=game.cfg
        self.audio=game.audio
        self.paint=paint
        self.text=game.text
        self.static=game.static
        self.rush=Rush(self.s)
        self.encounters=Encounters(game,root,loadpic)
        if self.audio.ok:
            door=pg.mixer.Sound(root/'sound'/'bonus'/'door_open.wav')
            door.set_volume(self.audio.gain)
            self.audio.bank['door_open']=door

    def close(self):
        self.audio.bank.pop('door_open',None)

    def start(self):
        # The source project's fifth night uses all four enemies at level 20.
        self.n=Night(self.cfg['level'],aggression=CAMPAIGN[-1])
        self.place=ROOM
        self.opened_at=None
        self.target=ROOM
        self.travel=0
        self.held=False
        self.buzz=0
        self.cues=[]

    def go(self,where):
        if self.travel>0:
            # Commit to S even if the creak came in the middle of a run.
            if where==CEILING and self.n.final_stage(WINDOW) and self.n.inside is None:
                self.target=CEILING
            return
        if where==self.place:return
        if where==HIDE and self.place!=RIGHT:return
        self.n.hall_light=False
        self.held=False
        self.target=where
        self.travel=self.rush.start(self.place,where,self.audio)
    def back(self):
        self.go(ROOM)
    def adjacent(self,d):
        return SPOTS[(SPOTS.index(self.place)+d)%len(SPOTS)]
    def nav(self):
        x,y=self.game.mouse
        p=self.place
        if p not in (CEILING,HIDE) and SLEEP_BUTTON.collidepoint(x,y):return CEILING
        if p!=ROOM and BACK_BUTTON.collidepoint(x,y):return ROOM
        if p in SPOTS and 250<y<475:
            if x<130:return self.adjacent(-1)
            if x>1150:return self.adjacent(1)
        if p!=ROOM:return None
        if x<406 and 83<y<555:return WINDOW
        if 608<x<931 and 151<y<520:return CLOSET
        if x>=1160 and 104<y<525:return RIGHT
        if x>=931 and 104<y<515:return HALL
        if x>785 and 515<=y<610:return DYUHA
        if x>785 and y>=610:return BED
        if x<510 and y>=555:return OWN
        return None
    def door_fraction(self):
        if self.opened_at is None:return 0
        return clamp((self.n.time-self.opened_at)/.42)
    def press(self):
        p=self.place
        if self.travel or self.held:return
        if p in (CLOSET,RIGHT) and self.door_fraction()<1:
            if self.opened_at is None:
                self.opened_at=self.n.time
                self.audio.fx('wood',level=.6)
            return
        if self.n.inside is not None:return
        if p!=BED and not self.n.ready(p):return
        self.held=True
        if p==HALL:self.n.hall_light=False
        self.audio.fx('click' if p==BED else 'slam' if p==HALL else 'rustle',level=.7)
    def hall_switch(self):
        if self.place!=HALL or self.travel or self.held:return
        self.n.toggle_light()
        self.audio.fx('click',level=.65)

    def event(self,e,key,click):
        if key==pg.K_ESCAPE:self.game.select('pause')
        elif key in (pg.K_BACKSPACE,pg.K_DOWN) or (click and e.button==3):self.back()
        elif key in (pg.K_LEFT,pg.K_RIGHT) and self.place in SPOTS:
            self.go(self.adjacent(1 if key==pg.K_RIGHT else -1))
        elif key==pg.K_s or (key is not None and getattr(e,'scancode',None)==pg.KSCAN_S):
            self.go(CEILING)
        elif key==pg.K_h or (key is not None and getattr(e,'scancode',None)==pg.KSCAN_H):
            if self.place==RIGHT:self.go(HIDE)
        elif key in (pg.K_1,pg.K_2,pg.K_3,pg.K_4):self.go(ORDER[key-pg.K_1])
        elif key==pg.K_f or (key is not None and getattr(e,'scancode',None)==pg.KSCAN_F):
            self.hall_switch()
        elif key==pg.K_SPACE:self.press()
        elif click and e.button==1:
            if pg.Rect(24,18,70,62).collidepoint(self.game.mouse):self.game.select('pause')
            elif self.place==HALL and LIGHT_BUTTON.collidepoint(self.game.mouse):self.hall_switch()
            elif self.nav() is not None:self.go(self.nav())
            else:self.press()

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
        if n.inside!=inside or (self.held and self.place!=BED and not n.ready(self.place)):
            self.held=False
        if n.eject or (inside==WINDOW and n.inside is None):self.back()
        near=self.place==HALL and not self.travel
        self.audio.breathing((.68 if near else .28) if n.ready(HALL) else 0)
        self.cues=[c for c in self.cues if c[1]>n.time]
        for i,sound,caption in n.events:
            pan=(.68,.22,.52,-.72)[i]
            if sound=='repel':
                if i==BED:
                    self.buzz=.45
                    self.audio.fx('static')
                else:self.audio.fx(('rustle','wood','step')[i],pan,.56)
            elif sound:self.audio.fx(sound,pan,.9)
            if caption:
                self.cues=[c for c in self.cues if c[0]!=i]
                self.cues.append((i,n.time+(1.6 if i==WINDOW else 2.7),caption))
        n.events.clear()

    def render(self):
        if self.travel>0:
            self.rush.render(self)
        else:
            self.scene(self.place)
            self.hud()

    def scene(self,p):
        n,s=self.n,self.s
        if p==ROOM:
            s.blit(self.game.art['main'],(0,-184))
        elif p in SPOTS or p in (CEILING,HIDE):
            self.encounters.draw(self,p)
            s.blit(self.game.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
            self.static(5)
            return
        elif p==HALL:
            if n.inside==HALL:s.blit(self.game.frames[HALL][3],(0,0))
            elif self.held:s.blit(self.game.closed[1],(0,0))
            elif n.hall_light:s.blit(self.game.frames[HALL][min(3,n.stage[p])],(0,0))
            else:
                s.blit(self.game.unlit_hall,(0,0))
                return
        else:s.blit(self.game.frames[p][n.stage[p]],(0,0))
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
    def marker(self,i,x,y):
        active=self.nav()==i
        n=self.n
        color=GOLD if active else WHITE
        radius=18 if active else 15
        pg.draw.circle(self.s,(9,10,12),(x,y),radius+1)
        pg.draw.circle(self.s,color,(x,y),radius,2 if active else 1)
        self.text(str(ORDER.index(i)+1) if i in ORDER else '·',x,y,20,color,'center','mono')
        if active or n.time<15 or self.game.testing:
            label=PLACES[i].upper()
            self.text(label,min(x,1160),y-37,17,color,'center','bold',2)
    def hud(self):
        p,n,s=self.place,self.n,self.s
        mouse=self.game.mouse
        c=GOLD if pg.Rect(24,18,70,62).collidepoint(mouse) else MUTED
        for x in (47,57):pg.draw.rect(s,c,(x,39,4,19))
        self.text(PLACES[p].upper(),93,49,18,WHITE,face='mono',spacing=3)
        self.text(n.clock(),1235,49,38,WHITE,'right','mono',1)
        self.text(self.game.night_title(),1235,89,18,MUTED,'right')
        if self.cfg['sub']:
            for j,(i,until,msg) in enumerate(self.cues[-3:][::-1]):
                self.text(msg,640,45+29*j,21,WHITE,'center')
        def button(rect,label,target):
            color=GOLD if self.nav()==target else WHITE
            pg.draw.rect(s,(9,12,16),rect,border_radius=5)
            pg.draw.rect(s,color,rect,1,5)
            self.text(label,*rect.center,20,color,'center','bold')
        if p not in (CEILING,HIDE):
            button(SLEEP_BUTTON,'S   Лечь',CEILING)
        if p!=ROOM:button(BACK_BUTTON,'ПКМ   Назад',ROOM)
        if p==RIGHT:
            self.text('H   Спрятаться',106,675,20,WHITE)
        if p==ROOM:
            for i,x,y in ((WINDOW,320,164),(CLOSET,817,259),(HALL,1106,271),
                          (BED,1078,656),(RIGHT,1195,373),(OWN,350,602),(DYUHA,1000,558)):
                self.marker(i,x,y)
            return
        ready=n.ready(p)
        ratio=None
        if p==BED:msg='ЛКМ   Удерживай свет на Димасе' if ready else 'Спит' if self.held else 'ЛКМ   Зажги фонарик'
        elif p==HALL:
            msg='ЛКМ   Держи дверь до конца' if ready else ''
            if not self.held and n.inside!=HALL:self.light_button(GOLD if n.hall_light or LIGHT_BUTTON.collidepoint(mouse) else MUTED)
        elif p==WINDOW:
            msg=''
        elif p==CEILING:
            msg='Не шевелись…' if n.inside==WINDOW else 'Ты притворяешься спящим'
        elif p==HIDE:
            ratio=n.air/AIR
            msg=('Тихо…   ' if n.inside==HALL else 'Можно выйти   ')+f'Воздух  {n.air:.1f} с'
        else:
            for d,x in ((-1,64),(1,1216)):
                color=GOLD if self.nav()==self.adjacent(d) else WHITE
                pg.draw.circle(s,DARK,(x,360),30)
                pg.draw.lines(s,color,False,[(x-6*d,346),(x+7*d,360),(x-6*d,374)],3)
            if p in (CLOSET,RIGHT) and self.door_fraction()<1:
                ready=False
                msg='ЛКМ   Открыть' if self.opened_at is None else ''
            else:msg=''
        if ready and (p not in SPOTS or self.held):
            actor=CLOSET if p in SPOTS else p
            ratio=clamp(n.hold[actor]/HOLD[actor])
            if self.held:msg='' if actor==CLOSET else 'Держи…'
        if msg:self.text(msg,640,591,25,GOLD if ready and p not in SPOTS else WHITE,'center','bold')
        if ratio is not None:
            pg.draw.rect(s,(55,62,68),(490,620,300,7))
            pg.draw.rect(s,GOLD,(490,620,int(300*ratio),7))
    def light_button(self,color):
        r=LIGHT_BUTTON
        pg.draw.rect(self.s,(7,10,14),r,border_radius=4)
        pg.draw.rect(self.s,color,r,1,4)
        self.text('F   '+('Погасить' if self.n.hall_light else 'Посветить'),r.centerx,r.centery,22,color,'center','bold')
