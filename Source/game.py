"""Кавалок | Windows / macOS, Python 3.13 + pygame-ce"""
import os, sys, json, random, math
from pathlib import Path
from functools import lru_cache
import pygame as pg
from movement import Rush
from night import Night, BED, CLOSET, HALL, WINDOW, ROOM, ORDER, NAMES, PLACES, HOLD, CAMPAIGN
BONUS=len(CAMPAIGN)
ROOT=Path(__file__).resolve().parent
SAVE=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Kavalok'/'options.json'
W,H=1280,720
LIGHT_BUTTON=pg.Rect(48,646,250,52)
WHITE=(237,234,222)
MUTED=(171,182,183)
RED=(248,80,54)
GOLD=(246,196,126)
DARK=(8,10,12)
LEVELS=('Тихая ночь','Обычная ночь','Кошмар')
TIPS=('Посвети на Димаса, как только он пошевелится.',
      'Когда Дюха распахнёт шкаф, зажми створки до затишья.',
      'F — фонарик. Если слышишь дыхание, не свети! Зажми дверь.',
      'Когда Саня схватится за подоконник, быстро мигни четыре раза.')
def clamp(x,a=0,b=1):return min(b,max(a,x))
def scaled(s,size):return pg.transform.smoothscale(s,size)
def icon():
    s=pg.Surface((64,64),pg.SRCALPHA)
    pg.draw.rect(s,(14,16,19),(0,0,64,64),border_radius=11)
    pg.draw.polygon(s,RED,[(15,11),(49,7),(49,55),(15,55)])
    pg.draw.polygon(s,(43,21,23),[(18,14),(41,19),(41,55),(18,52)])
    pg.draw.circle(s,WHITE,(35,36),3)
    pg.draw.line(s,WHITE,(11,55),(53,55),3)
    return s
@lru_cache(None)
def font(n,face='ui'):
    if sys.platform=='darwin':
        file={'ui':'Arial.ttf','mono':'Menlo.ttc','title':'Impact.ttf','bold':'Arial Bold.ttf'}[face]
        fonts=Path('/System/Library/Fonts')
        path=fonts/file if face=='mono' else fonts/'Supplemental'/file
        if path.is_file():return pg.font.Font(str(path),n)
        return pg.font.SysFont('helvetica',n,bold=face in ('bold','title'))
    file={'ui':'bahnschrift.ttf','mono':'consola.ttf','title':'impact.ttf','bold':'segoeuib.ttf'}[face]
    path=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/file
    return pg.font.Font(str(path),n) if path.exists() else pg.font.SysFont('arial',n,bold=face!='mono')
@lru_cache(480)
def lettering(st,n,c,face,spacing):
    f=font(n,face)
    if not spacing:return f.render(st,True,c)
    chars=[f.render(a,True,c) for a in st]
    s=pg.Surface((sum(a.width+spacing for a in chars)-spacing,f.get_height()+4),pg.SRCALPHA)
    x=0
    for a in chars:
        s.blit(a,(x,0))
        x+=a.width+spacing
    return s
def drawtext(dst,st,x,y,n=22,c=WHITE,align='left',face='ui',spacing=0,shadow=True):
    s=lettering(st,n,c,face,spacing)
    rect=s.get_rect()
    setattr(rect,'centerx' if align=='center' else align,round(x))
    rect.centery=round(y)
    if shadow:dst.blit(lettering(st,n,(0,0,0),face,spacing),rect.move(1,2))
    dst.blit(s,rect)
    return rect
def paint(dst,col,opacity):
    if opacity<=0:return
    veil.fill(col)
    veil.set_alpha(int(clamp(opacity)*255))
    dst.blit(veil,(0,0))
def loadpic(key,cols=1,rows=1):
    raw=pg.image.load(ROOT/'art'/(key+'.png')).convert(32)
    w,h=raw.width//cols,raw.height//rows
    pics=[]
    for j in range(rows):
        for i in range(cols):
            gap=4 if rows>1 else 0
            area=raw.subsurface(pg.Rect(i*w+gap,j*h+gap,w-gap*2,h-gap*2))
            if key=='main':
                pics.append(scaled(area,(1280,960)))
            else:
                pics.append(scaled(area,(W,H)))
    return pics
class Audio:
    def __init__(self):
        self.ok=bool(pg.mixer.get_init())
        self.gain=.7
        self.bank={}
        if self.ok:
            pg.mixer.set_num_channels(32)
            pg.mixer.set_reserved(2)
            self.effects=[pg.mixer.Channel(i) for i in range(2,32)]
            for path in (ROOT/'sound').glob('*.wav'):
                self.bank[path.stem]=pg.mixer.Sound(path)
    def volume(self,n):
        self.gain=n/10
        for sound in self.bank.values():sound.set_volume(self.gain)
    def loop(self,name):
        if not self.ok:return
        pg.mixer.stop()
        if name:pg.mixer.Channel(0).play(self.bank[name],-1,fade_ms=450)
    def fx(self,name,pan=0,level=1):
        if not self.ok:return
        # Explicit pool: find_channel can return the ambience or breathing channel.
        ch=next((c for c in self.effects if not c.get_busy()),self.effects[0])
        ch.set_volume(level*(1-max(0,pan)),level*(1+min(0,pan)))
        ch.play(self.bank[name])
    def breathing(self,level):
        if not self.ok:return
        ch=pg.mixer.Channel(1)
        if not level:
            if ch.get_busy():ch.stop()
            return
        ch.set_volume(level*.78,level)
        if not ch.get_busy():ch.play(self.bank['breath'],-1,fade_ms=90)
    def paused(self,yes):
        if self.ok:(pg.mixer.pause if yes else pg.mixer.unpause)()
class Game:
    def __init__(self,testing=False,preview=False):
        global veil
        self.testing=testing
        self.preview=preview
        self.bonus=None
        self.cfg=dict(volume=7,level=1,sub=True,soft=False,full=True,wins=0,passed=0,bonus_won=False,custom=[10]*4)
        self.chapter=0
        if not testing:
            try:
                raw=json.loads(SAVE.read_text('utf8'))
                for k,v in self.cfg.items():
                    if type(raw.get(k))==type(v):self.cfg[k]=raw[k]
                self.cfg['level']=clamp(self.cfg['level'],0,2)
                self.cfg['volume']=clamp(self.cfg['volume'],0,10)
                self.cfg['passed']=clamp(self.cfg['passed'],0,5)
                values=self.cfg['custom']
                if len(values)!=4 or not all(type(v)==int and 0<=v<=20 for v in values):
                    self.cfg['custom']=[10]*4
            except (OSError,ValueError,AttributeError):pass
        pg.mixer.pre_init(32000,-16,2,512)
        pg.init()
        pg.display.set_icon(icon())
        pg.display.set_caption('КАВАЛОК   /   Общежитие')
        self.desktop=pg.display.get_desktop_sizes()[0]
        self.display()
        # Use opaque RGB for the scene and its layers, even on alpha-capable displays.
        self.s=pg.Surface((W,H),depth=32)
        veil=pg.Surface((W,H)).convert(32)
        self.s.fill(DARK)
        drawtext(self.s,'КАВАЛОК',640,340,65,WHITE,'center','title',5)
        drawtext(self.s,'ЗАГРУЗКА',640,417,16,RED,'center','mono',4)
        self.present()
        self.audio=Audio()
        self.audio.volume(0 if testing else self.cfg['volume'])
        self.art={k:loadpic(k)[0] for k in ('main','side','title','dawn')}
        self.frames=[loadpic(k,2,2) for k in ('bed','closet','hall','window')]
        self.unlit_hall=self.door_glow()
        self.scare=loadpic('scare',2,2)
        self.closed=loadpic('closed',1,2)
        r=pg.image.load(ROOT/'art'/'run.png').convert_alpha()
        r=r.subsurface(r.get_bounding_rect())
        self.runner=scaled(r,(248,171))
        self.runner.fill((88,89,99),special_flags=pg.BLEND_RGB_MULT)
        self.build_effects()
        self.rush=Rush(self.s)
        self.clock=pg.time.Clock()
        self.t=0
        self.mode='menu'
        self.since=0
        self.idx=0
        self.hover=-1
        self.mouse=(640,360)

        self.jitter=0
        self.next_glitch=2
        self.alive=True
        self.return_to='menu'
        self.select('menu')
        if preview:self.select('brief')
        pg.mouse.set_visible(False)
    def display(self):
        w,h=self.desktop
        if self.testing:self.screen=pg.display.set_mode((W,H),pg.HIDDEN)
        elif self.cfg['full']:self.screen=pg.display.set_mode((0,0),pg.FULLSCREEN)
        else:
            width=min(1440,int(w*.88),int(h*.84*16/9))
            self.screen=pg.display.set_mode((width,width*9//16))
        self.viewport=pg.Rect(0,0,W,H).fit(self.screen.get_rect())
        self.screen.fill((0,0,0))
    def present(self):
        pg.transform.scale(self.s,self.viewport.size,self.screen.subsurface(self.viewport))
        pg.display.flip()
    def save(self):
        if self.testing or self.preview:return
        try:
            SAVE.parent.mkdir(exist_ok=True,parents=True)
            SAVE.write_text(json.dumps(self.cfg),'utf8')
        except OSError:pass
    def build_effects(self):
        self.noise=[]
        rng=random.Random(243)
        for i in range(5):
            n=pg.image.frombytes(rng.randbytes(640*360),(640,360),'P')
            n.set_palette([(v,v,v) for v in range(256)])
            self.noise.append(pg.transform.scale(n.convert(32),(W,H)))
        self.lines=pg.Surface((W,H),pg.SRCALPHA)
        for y in range(1,H,3):pg.draw.line(self.lines,(0,0,0,47),(0,y),(W,y))
        # Radial attenuation for a moving torch, plus screen-edge vignetting.
        def falloff(side,kind):
            surf=pg.Surface((side,side))
            for x in range(side):
                for y in range(side):
                    a,b=(2*x/side-1),(2*y/side-1)
                    if kind=='edge':
                        k=int(255-150*clamp((a*a+b*b)*.57)**1.6)
                        color=(k,k,k)
                    else:
                        d=math.hypot(a,b)
                        fac=math.exp(-6*d*d)*.64+.36*math.exp(-60*d**4)
                        k=int(95+160*fac)
                        color=(k,k,min(k+9,255))
                    surf.set_at((x,y),color)
            return surf
        self.edge=scaled(falloff(128,'edge'),(W,H))
        self.beam=scaled(falloff(196,'lamp'),(W*2,H*2))
        self.shade=pg.Surface((W,H),pg.SRCALPHA)
        for y in range(H):
            a=max(0,1-y/110,1-(H-y)/140)
            pg.draw.line(self.shade,(1,3,6,int(a**1.25*202)),(0,y),(W,y))
        self.logo=lettering('КАВАЛОК',112,WHITE,'title',2).copy()
        for i in range(2200):
            x,y=rng.randrange(self.logo.width),rng.randrange(self.logo.height)
            pg.draw.line(self.logo,(0,0,0,rng.randrange(24,128)),(x,y),(x+rng.randrange(1,6),y))
        for i in range(18):
            y=rng.randrange(self.logo.height)
            pg.draw.line(self.logo,(10,11,13,70),(0,y),(self.logo.width,y))
    def select(self,name):
        if name=='menu' and self.bonus is not None:
            self.bonus.close()
            self.bonus=None
            self.chapter=BONUS-1
            if self.preview:
                self.alive=False
                return
        self.mode=name
        self.since=self.t
        self.idx=0
        if name=='nights':self.idx=min(BONUS,self.cfg['passed'])
        self.hover=-1

        if name=='menu' or name=='custom':
            self.audio.paused(False)
            self.audio.loop('tape')
        if name=='pause':
            self.held=False
            if self.bonus:
                self.bonus.held=False
                self.bonus.n.hold[HALL]=0
            self.audio.paused(True)
        if name=='play':self.audio.paused(False)
    def night_title(self):
        if self.bonus:return 'Ночь 6 · Бонус'
        return 'Своя ночь' if self.chapter is None else f'Ночь {self.chapter+1} из 5'
    def leave_brief(self):
        if self.preview:self.alive=False
        else:self.select('nights')
    def start(self):
        if self.chapter==BONUS:
            if not self.preview and self.cfg['passed']<BONUS:return
            if self.bonus is None:
                from bonus.session import Session
                self.bonus=Session(self,ROOT,loadpic,paint)
            self.bonus.start()
            self.n=self.bonus.n
        elif self.chapter is None:
            self.n=Night(1,aggression=self.cfg['custom'])
        else:
            self.n=Night(self.cfg['level'],aggression=CAMPAIGN[self.chapter])
        self.place=ROOM
        self.target=ROOM
        self.travel=0
        self.held=False
        self.flash=0
        self.buzz=0
        self.cues=[]

        self.audio.loop('air')
        self.select('intro')
        self.audio.fx('low')
    def go(self,where):
        if where==self.place or self.travel>0:return
        self.n.hall_light=False
        self.held=False
        self.target=where
        self.travel=self.rush.start(self.place,where,self.audio)
        self.flash=0
    def back(self):
        self.go(ROOM)
    def text(self,*args,**kwargs):return drawtext(self.s,*args,**kwargs)
    def static(self,intensity,tear=False):
        soft=self.cfg['soft']
        n=self.noise[int(self.t*22)%5]
        n.set_alpha(int(intensity*(.38 if soft else 1)))
        self.s.blit(n,(0,0))
        if tear and not soft:
            for i in range(7):
                y=random.randrange(H)
                area=pg.Rect(0,y,W,min(H-y,random.randint(2,29)))
                self.s.blit(self.s.subsurface(area).copy(),(random.randint(-38,38),y))
    def options(self):

        if self.mode=='brief':return ['Начать ночь','Выйти' if self.preview else 'Назад']
        if self.mode=='win' and self.chapter==BONUS-1:
            return ['Бонусная ночь','Сыграть снова','В главное меню']
        next_night=self.chapter is not None and self.chapter<4
        leave='Выйти' if self.preview else 'В главное меню'
        return {'menu':['Пять ночей','Своя ночь','Как играть','Настройки','Выйти'],
                'nights':[f'Ночь {i+1}' for i in range(BONUS+1)]+['Назад'],
                'custom':list(NAMES)+['Начать ночь','Назад'],
                'pause':['Продолжить','Как играть','Настройки',leave],
                'lost':['Ещё раз','Изменить уровни' if self.chapter is None else leave],
                'win':['Следующая ночь' if next_night else 'Сыграть снова','Изменить уровни' if self.chapter is None else leave],
                'guide':['Назад'],
                'config':['Громкость','Сложность','Подписи звуков','Меньше вспышек','Полный экран','Назад']}[self.mode]
    def positions(self):
        if self.mode=='brief':return [pg.Rect(87,608,338,62),pg.Rect(460,608,218,62)]
        x,y,w,h={'menu':(80,344,337,51),'pause':(92,268,450,59),
                 'custom':(90,184,1090,76),'nights':(90,178,1090,66),
                 'lost':(87,480,400,58),'win':(87,480,400,58),
                 'config':(90,183,684,66),'guide':(86,610,320,54)}[self.mode]
        return [pg.Rect(x,y+i*h,w,h) for i in range(len(self.options()))]
    def change(self,d=1):
        keys=['volume','level','sub','soft','full']
        if self.idx==5:return
        k=keys[self.idx]
        if k=='level':
            if self.return_to=='pause':return
            self.cfg[k]=(self.cfg[k]+d)%3
        elif k=='volume':
            self.cfg[k]=clamp(self.cfg[k]+d,0,10)
            self.audio.volume(self.cfg[k])
        else:self.cfg[k]=not self.cfg[k]
        if k=='full':self.display()
        self.save()
        self.audio.fx('click')
    def adjust_enemy(self,delta=0,x=None):
        if self.idx>=4:return
        levels=self.cfg['custom']
        v=levels[self.idx]+delta
        if x is not None:
            if x<455:v-=1
            elif x>1035:v+=1
            else:v=1+int((x-470)//27.5)
        levels[self.idx]=clamp(v,0,20)
        self.save()
        self.audio.fx('tick')
    def pick(self):
        m=self.mode
        i=self.idx
        self.audio.fx('click',level=.6)
        if m=='menu':
            self.return_to='menu'
            if i==4:self.alive=False
            else:self.select(('nights','custom','guide','config')[i])
        elif m=='pause':
            self.return_to='pause'
            self.select(('play','guide','config','menu')[i])
        elif m=='brief':
            if i==0:
                self.chapter=BONUS
                self.start()
            else:self.leave_brief()
        elif m=='nights':
            if i==BONUS+1:self.select('menu')
            elif i==BONUS:
                if self.cfg['passed']>=BONUS:self.select('brief')
            elif i<=self.cfg['passed']:
                self.chapter=i
                self.start()
        elif m=='custom':
            if i==5:self.select('menu')
            elif i==4:
                self.chapter=None
                self.start()
            else:self.adjust_enemy(1)
        elif m=='win' and self.chapter==BONUS-1:
            if i==0:self.select('brief')
            elif i==1:self.start()
            else:self.select('menu')
        elif m in ('lost','win'):
            if i==0:
                if m=='win' and self.chapter is not None and self.chapter<4:self.chapter+=1
                self.start()
            elif i==1 and self.chapter is None:self.select('custom')
            else:self.select('menu')
        elif m=='config' and i!=5:self.change()
        else:self.select(self.return_to)

    def nav(self):
        x,y=self.mouse
        if pg.Rect(522,649,236,63).collidepoint(x,y):return ROOM
        if self.place!=ROOM:return None
        if x<406 and 83<y<585:return WINDOW
        if 608<x<931 and 151<y<543:return CLOSET
        if x>=931 and 104<y<525:return HALL
        if x>785 and y>=525:return BED
        return None
    def press(self):
        if self.travel>0 or self.place==ROOM or self.held:return
        self.held=True
        p=self.place
        if p==HALL:self.n.hall_light=False
        if p==WINDOW:
            self.n.flash()
            self.flash=.175
            self.audio.fx('click')
        elif p==BED:self.audio.fx('click')
        else:self.audio.fx('slam',level=.6)
    def hall_switch(self):
        if self.place!=HALL or self.travel or self.held:return
        self.n.toggle_light()
        if self.n.result==HALL:self.scare_now()
        else:self.audio.fx('click',level=.65)
    def scare_now(self):
        self.select('scare')
        self.audio.loop(None)
        self.audio.fx('fear'+str(self.n.result))
    def event(self,e):
        if e.type==pg.QUIT:self.alive=False
        if e.type==pg.WINDOWFOCUSLOST:
            self.held=False
            if self.mode in ('intro','play'):self.select('pause')
        if e.type in (pg.MOUSEBUTTONUP,pg.KEYUP):
            if (e.type==pg.MOUSEBUTTONUP and e.button==1) or (e.type==pg.KEYUP and e.key==pg.K_SPACE):
                self.held=False
                if self.bonus:self.bonus.held=False
        motion=e.type==pg.MOUSEMOTION
        click=e.type==pg.MOUSEBUTTONDOWN
        key=e.key if e.type==pg.KEYDOWN else None
        if motion or click:
            v=self.viewport
            self.mouse=(clamp((e.pos[0]-v.x)*W//v.w,0,W-1),clamp((e.pos[1]-v.y)*H//v.h,0,H-1))
        if key==pg.K_F11:
            self.cfg['full']=not self.cfg['full']
            self.display()
            self.save()
            return
        if self.mode=='scare':return
        if self.mode=='intro':
            if click or key in (pg.K_SPACE,pg.K_RETURN):self.select('play')
            elif key==pg.K_ESCAPE:self.select('pause')
            return
        if self.mode=='play':
            if self.bonus:return self.bonus.event(e,key,click)
            if key==pg.K_ESCAPE:self.select('pause')
            elif key in (pg.K_BACKSPACE,pg.K_DOWN) or (click and e.button==3):self.back()
            elif key in (pg.K_1,pg.K_2,pg.K_3,pg.K_4):self.go(ORDER[key-pg.K_1])
            elif key==pg.K_f or (key is not None and getattr(e,'scancode',None)==pg.KSCAN_F):
                self.hall_switch()
            elif key==pg.K_SPACE:self.press()
            elif click and e.button==1:
                if pg.Rect(24,18,70,62).collidepoint(self.mouse):self.select('pause')
                elif self.place==HALL and LIGHT_BUTTON.collidepoint(self.mouse):self.hall_switch()
                elif self.nav()==ROOM and self.place!=ROOM:self.back()
                elif self.place==ROOM:
                    if self.nav()!=None:self.go(self.nav())
                else:self.press()
            return
        areas=self.positions()
        if motion or click:
            self.hover=next((i for i,a in enumerate(areas) if a.collidepoint(self.mouse)),-1)
            if self.hover>=0 and self.hover!=self.idx:
                self.idx=self.hover
                self.audio.fx('tick')
        if click and self.hover>=0 and e.button==1:
            if self.mode=='custom' and self.idx<4:self.adjust_enemy(x=self.mouse[0])
            elif self.mode=='config' and self.idx<5:
                self.change(-1 if self.mouse[0]<608 else 1)
            else:self.pick()
        if self.mode=='brief' and key in (pg.K_LEFT,pg.K_RIGHT):
            self.idx=1-self.idx
            self.audio.fx('tick')
        if key in (pg.K_UP,pg.K_DOWN):
            self.idx=(self.idx+(1 if key==pg.K_DOWN else -1))%len(areas)
            self.audio.fx('tick')
        if key in (pg.K_LEFT,pg.K_RIGHT) and self.mode=='config':
            self.change(1 if key==pg.K_RIGHT else -1)
        if key in (pg.K_LEFT,pg.K_RIGHT) and self.mode=='custom':
            self.adjust_enemy(1 if key==pg.K_RIGHT else -1)
        if key in (pg.K_RETURN,pg.K_SPACE):self.pick()
        if key==pg.K_ESCAPE or (click and e.button==3):
            if self.mode=='brief':self.leave_brief()
            elif self.mode in ('guide','config'):self.select(self.return_to)
            elif self.mode=='pause':self.select('play')
            elif self.mode in ('win','lost','nights','custom'):self.select('menu')
    def update(self,dt):
        self.t+=dt
        m=self.mode
        age=self.t-self.since
        if m=='menu' and self.t>=self.next_glitch:
            self.jitter=self.t+random.uniform(.075,.22)
            self.next_glitch=self.t+random.uniform(2.4,6)
            self.audio.fx('static',level=.36)
        if m=='intro' and age>=3.3:self.select('play')
        if m=='scare' and age>1.92:
            self.audio.loop(None)
            self.select('lost')
        if m!='play':return
        if self.bonus:
            self.bonus.update(dt)
            return self.check_result()
        self.buzz=max(0,self.buzz-dt)
        self.flash=max(0,self.flash-dt)
        if self.travel>0:
            self.travel=max(0,self.travel-dt)
            self.rush.advance(self.travel,self.audio)
            if self.travel==0:
                self.place=self.target
                if self.place!=HALL:self.audio.fx('click',level=.66)
                if self.place in (HALL,CLOSET):self.audio.fx('wood',level=.25 if self.place==HALL else .54)
        n=self.n
        n.tick(dt,self.place if self.held else None)
        near=self.place==HALL and not self.travel
        self.audio.breathing((.68 if near else .28) if n.final_stage(HALL) else 0)
        self.cues=[c for c in self.cues if c[1]>n.time]
        for i,sound,caption in n.events:
            pan=(.68,.22,.52,-.72)[i]
            if sound=='repel':
                if i==BED:
                    self.buzz=.45
                    self.audio.fx('static')
                else:self.audio.fx(('rustle','wood','step','glass')[i],pan,.56)
            elif sound:self.audio.fx(sound,pan,.9)
            if caption:
                self.cues=[c for c in self.cues if c[0]!=i]
                self.cues.append((i,n.time+2.7,caption))
        n.events.clear()
        self.check_result()
    def check_result(self):
        n=self.n
        if n.result=='win':
            if not self.preview:
                self.cfg['wins']+=1
                if self.bonus:self.cfg['bonus_won']=True
                elif self.chapter is not None:
                    self.cfg['passed']=max(self.cfg['passed'],self.chapter+1)
                self.save()
            self.select('win')
            self.audio.loop(None)
            self.audio.fx('dawn')
        elif n.result is not None:self.scare_now()
    def buttons(self):
        cfg=self.cfg
        values=[str(cfg['volume']*10)+' %',LEVELS[cfg['level']]]+['Вкл.' if cfg[k] else 'Выкл.' for k in ('sub','soft','full')]
        for i,(rect,name) in enumerate(zip(self.positions(),self.options())):
            x,y=rect.x,rect.centery
            sel=self.idx==i
            if sel:
                pg.draw.polygon(self.s,RED,[(x+2,y-7),(x+12,y),(x+2,y+7)])
            c=WHITE if sel else MUTED
            self.text(name,x+31+(5 if sel else 0),y,29 if self.mode!='config' else 26,c,face='bold' if sel else 'ui')
            if self.mode=='config' and i<5:
                if i==1 and self.return_to=='pause':c=(110,115,117)
                else:
                    self.text('‹',481,y,35,RED if sel else MUTED,'center')
                    self.text('›',741,y,35,RED if sel else MUTED,'center')
                self.text(values[i],611,y,23,c,'center')
    def night_picker(self):
        custom=self.mode=='custom'
        self.s.blit(self.art['title'],(0,0))
        paint(self.s,(3,6,9),.84)
        self.text('Своя ночь' if custom else 'Пять ночей',85,76,53,face='bold')
        subtitle=('Агрессивность каждого соседа. 0 — выключен, 20 — максимум.' if custom else
                  'Продержись до 06:00, чтобы открыть следующую ночь.')
        self.text(subtitle,90,142,23,MUTED)
        self.text('4 мин 30 с' if custom else LEVELS[self.cfg['level']],1174,84,24,GOLD,'right')
        for i,(r,label) in enumerate(zip(self.positions(),self.options())):
            y=r.centery
            sel=i==self.idx
            locked=not custom and i<=BONUS and i>self.cfg['passed']
            c=(131,142,149) if locked else WHITE if sel else MUTED
            if sel:
                pg.draw.rect(self.s,(26,32,38),r,border_radius=5)
                pg.draw.rect(self.s,RED,(r.x,y-21,4,42))
            self.text(label,119,y,26,c,face='bold')
            if custom and i<4:
                v=self.cfg['custom'][i]
                self.text(PLACES[i],280,y,19,MUTED)
                self.text('−',425,y,32,WHITE,'center','mono')
                self.text('+',1066,y,31,WHITE,'center','mono')
                for j in range(20):
                    color=(RED if v>=16 else GOLD) if j<v else (64,72,78)
                    pg.draw.rect(self.s,color,(470+round(j*27.5),y-10,23,20),border_radius=2)
                self.text(str(v),1153,y,29,WHITE,'right','mono')
            elif not custom and i==BONUS:
                self.text('БОНУС',339,y,19,MUTED if locked else GOLD,face='bold',spacing=2)
                self.text('Новые правила и укрытия',495,y,22,c)
                state='После пятой ночи' if locked else 'Пройдена' if self.cfg['bonus_won'] else 'Играть'
                self.text(state,1146,y,21,MUTED if locked else GOLD,'right')
            elif not custom and i<5:
                names=', '.join(NAMES[j] for j in (BED,HALL,WINDOW,CLOSET) if CAMPAIGN[i][j])
                self.text(names if i<3 else ('Все четверо ускоряются' if i==3 else 'Все четверо на максимуме'),340,y,22,c)
                state='Закрыта' if locked else 'Пройдена' if i<self.cfg['passed'] else 'Играть'
                self.text(state,1146,y,21,MUTED if locked else GOLD,'right')
        self.text('Нажми на шкалу или используй стрелки влево и вправо.' if custom else
                  'Пройденные ночи можно сыграть снова.',92,676,20,MUTED)
    def guide(self):
        self.text('Как пережить ночь',86,79,51,face='bold')
        self.text('Сбереги еду в тумбочке до 06:00. Слушай, откуда доносится звук.',90,151,25)
        for j,i in enumerate(ORDER):
            y=237+72*j
            pg.draw.rect(self.s,(100,110,112),(91,y-18,36,36),1,3)
            self.text(str(j+1),109,y,21,WHITE,'center','mono')
            self.text(PLACES[i].upper(),155,y,20,GOLD,face='bold',spacing=1)
            self.text(TIPS[i],317,y,23)
        pg.draw.line(self.s,(74,79,82),(90,499),(1186,499))
        self.text('ЛКМ по месту или 1–4 — подойти.  ЛКМ или пробел — действовать.  ПКМ — назад.',91,536,22)
        self.text('Удерживай кнопку у двери, кровати и шкафа. У окна нажимай несколько раз подряд.',91,573,22,MUTED)
    def draw_menu(self):
        age=self.t-self.since
        m=self.mode
        s=self.s
        if m=='menu':
            jig=self.t<self.jitter and not self.cfg['soft']
            dx,dy=(random.randint(-8,7),random.randint(-5,5)) if jig else (0,0)
            s.fill(DARK)
            s.blit(self.art['title'],(dx,dy))
            s.blit(self.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
            s.blit(self.logo,(77,149))
            pg.draw.rect(s,RED,(82,136,35,3))
            self.text('ОБЩЕЖИТИЕ',132,136,17,WHITE,face='mono',spacing=5)
            self.text('00:00   —   06:00',85,308,20,MUTED,face='mono',spacing=3)
            self.buttons()
            if self.cfg['wins']:
                self.text('НОЧЕЙ ПЕРЕЖИТО   '+str(self.cfg['wins']),1193,65,16,GOLD,'right','mono',2)
            self.text('Лучше играть в наушниках',82,642,19,WHITE)
            self.text('Резкие звуки и вспышки света',82,670,18,MUTED)
            self.static(69 if jig else 14,jig)
            s.blit(self.lines,(0,0))
            if jig:pg.draw.line(s,(134,131,119),(0,548),(W,548))
            if age<.44:paint(s,(0,0,0),1-age/.44)
        elif m in ('nights','custom'):self.night_picker()
        elif m=='brief' or (m=='guide' and self.bonus):
            from bonus.session import briefing
            s.blit(self.art['side'],(0,0))
            paint(s,(3,6,9),.86)
            briefing(self)
            self.buttons()
        elif m in ('pause','guide','config'):
            s.blit(self.art['side'],(0,0))
            paint(s,(3,6,9),.84)
            if m=='guide':self.guide()
            elif m=='pause':
                self.text('Пауза',90,156,62,face='bold')
                self.text(self.n.clock(),1193,156,47,WHITE,'right','mono')
                self.text(self.night_title(),1191,217,23,MUTED,'right')
            else:
                self.text('Настройки',87,96,55,face='bold')
                help_text=('Сложность влияет на пять основных ночей и бонусную ночь.' if self.idx==1 else
                           'Также отключает покачивание камеры при ходьбе.' if self.idx==3 else
                           'Меняй значения стрелками влево и вправо или нажимай на них мышью.')
                self.text(help_text,91,615,20,MUTED)
                if self.return_to=='pause':self.text('Сложность можно изменить перед началом ночи.',91,650,19,GOLD)
                elif not self.audio.ok:self.text('Звуковое устройство недоступно. Включи подписи звуков.',91,650,19,GOLD)
            self.buttons()
        elif m=='intro':
            s.blit(self.art['side'],(0,0))
            paint(s,(0,0,0),.39)
            self.text(self.night_title(),640,154,32,GOLD,'center','bold')
            self.text('00:00',640,257,93,WHITE,'center','mono')
            self.text('Сохрани еду в тумбочке до шести утра.',640,383,30,WHITE,'center')
            controls='S — лечь    H — в правый шкаф    Стрелки — поиск Дюхи' if self.bonus else 'Выбери место мышью или клавишами 1–4'
            self.text(controls,640,444,22,MUTED,'center')
            paint(s,(0,0,0),max(1-age*2,(age-2.95)*3))
        elif m=='scare':
            s.fill((0,0,0))
            if age<1.38:
                if self.cfg['soft']:s.blit(self.scare[self.n.result],(0,0))
                else:
                    zoom=1+.22*min(1,age*4)+.04*math.sin(43*age)
                    w,h=int(W*zoom),int(H*zoom)
                    s.blit(pg.transform.scale(self.scare[self.n.result],(w,h)),((W-w)//2+random.randrange(-14,15),(H-h)//2+random.randrange(-15,16)))
                    self.static(24+int(age*40),age<.28 or age>.98)
                paint(s,(0,0,0),clamp((age-1)*3))
        elif m in ('lost','win'):
            win=m=='win'
            s.blit(self.art['dawn' if win else 'side'],(0,0))
            paint(s,(8,6,4) if win else (9,3,3),.47 if win else .76)
            self.text('06:00' if win else self.n.clock(),80,158,99,WHITE,'left','mono')
            self.text('Тумбочка цела' if win else NAMES[self.n.result]+' добрался до еды',87,271,51,GOLD if win else RED,face='bold')
            self.text(self.night_title(),90,65,23,WHITE)
            victory='Ты продержался до рассвета.'
            if self.chapter==BONUS-1:victory='Все пять ночей пройдены! Открыта бонусная ночь.'
            if self.bonus:victory='Бонусная ночь пройдена!'
            tips=self.bonus.tips if self.bonus else TIPS
            self.text(victory if win else tips[self.n.result],90,355,25)
            self.text('Отбито атак  '+str(sum(self.n.count)),90,406,20,WHITE,face='mono')
            self.buttons()
            paint(s,(0,0,0),1-age*1.6)

    def door_glow(self):
        # Faint reflected light on the near jamb and handle only, independent of stage.
        mask=pg.Surface((W,H))
        for y in range(H):
            edge=round(1040-y*.066)
            for dx in range(165):
                fade=math.exp(-(dx/99)**2-((y-396)/430)**2)
                mask.set_at((edge+dx,y),tuple(round(v*fade) for v in (67,74,87)))
        pg.draw.polygon(mask,(58,62,69),[(985,505),(993,498),(1047,497),
                                         (1049,603),(1024,601),(985,515)])
        mask.blit(self.frames[HALL][0],(0,0),special_flags=pg.BLEND_RGB_MULT)
        return mask
    def scene(self,p):
        n,s=self.n,self.s
        if p==ROOM:
            s.blit(self.art['main'],(0,-184))
            u=(n.time-n.enter)/.66
            if 0<=u<1:
                x=int(1100-286*u)
                runner=self.runner
                jitter=round(8*abs(math.sin(u*math.pi*3)))
                runner.set_alpha(int(255*min(1,u*7,(1-u)*7)))
                s.blit(runner,(x-86,218+jitter))
        elif p in (CLOSET,HALL) and (self.held or n.stage[p]<0):
            s.blit(self.closed[p-1],(0,0))
        elif p==HALL and (not n.hall_light or n.final_stage(HALL)):
            s.blit(self.unlit_hall,(0,0))
            return
        else:
            s.blit(self.frames[p][n.stage[p]],(0,0))
        # Torch tracks the mouse, with light falloff outside the cone.
        x,y=self.mouse
        x=int(W*.5+(x-W*.5)*.8)
        y=int(H*.5+(y-H*.5)*.75)
        if p==BED and self.held:x,y=755,345
        if p==WINDOW and self.flash>0:x,y=750,420
        if p==BED and not self.held:paint(s,(0,1,3),.52)
        if p==HALL and self.held:
            paint(s,(0,1,3),.65)
        else:s.blit(self.beam,(x-W,y-H),special_flags=pg.BLEND_RGB_MULT)
        s.blit(self.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
        if (p==WINDOW and self.flash>0) or (p==BED and self.held):
            if not self.cfg['soft']:
                s.blit(s.copy(),(0,0),special_flags=pg.BLEND_RGB_ADD)
                if p==WINDOW:paint(s,(211,226,229),.24*self.flash/.175)
            else:paint(s,(212,224,234),.045)
        s.blit(self.shade,(0,0))
        if self.buzz>0:self.static(int(170*self.buzz/.45),True)
        else:self.static(6)
    def marker(self,i,x,y):
        active=self.nav()==i
        n=self.n
        warn=self.cfg['sub'] and n.final_stage(i)
        color=RED if warn else GOLD if active else WHITE
        radius=18 if active else 15
        pg.draw.circle(self.s,(9,10,12),(x,y),radius+1)
        pg.draw.circle(self.s,color,(x,y),radius,2 if active else 1)
        self.text(str(ORDER.index(i)+1),x,y,20,color,'center','mono')
        if active or n.time<15 or warn or self.testing:
            label=PLACES[i].upper()
            self.text(label,x,y-37,17,color,'center','bold',2)
        if warn:
            pg.draw.circle(self.s,RED,(x,y),radius+3+int(2*math.sin(5*self.t)),1)
    def hud(self):
        p,n,s=self.place,self.n,self.s
        mouse=self.mouse
        c=GOLD if pg.Rect(24,18,70,62).collidepoint(mouse) else MUTED
        for x in (47,57):pg.draw.rect(s,c,(x,39,4,19))
        self.text(PLACES[p].upper(),93,49,18,WHITE,face='mono',spacing=3)
        self.text(n.clock(),1235,49,38,WHITE,'right','mono',1)
        self.text(self.night_title(),1235,89,18,MUTED,'right')
        if self.cfg['sub']:
            for j,(i,until,msg) in enumerate(self.cues[-3:][::-1]):
                self.text(msg,640,45+29*j,21,GOLD if n.final_stage(i) else WHITE,'center')
        if p==ROOM:
            self.marker(WINDOW,320,164)
            self.marker(CLOSET,817,259)
            self.marker(HALL,1106,271)
            self.marker(BED,1078,656)
            if n.time<12:self.text('ЛКМ   Подойти                    1–4   Быстрый переход',640,669,19,MUTED,'center','mono')
            return
        ready=n.ready(p)
        hint=[
            ('Спит','ЛКМ   Удерживай свет на Димасе'),
            ('Пока тихо','Выжди. Он ещё внутри','Не закрывай раньше времени','ЛКМ   Удерживай створки'),
            ('Коридор пуст','Шаги вдали','ЛКМ   Удерживай дверь','ЛКМ   Удерживай дверь'),
            ('Двор тихий','Он слишком далеко','ЛКМ   Быстро мигни 4 раза','ЛКМ   Быстро мигни 4 раза')
        ][p]
        if p==BED:msg=hint[int(ready)] if ready or self.held else 'ЛКМ   Зажги фонарик'
        elif p==HALL:
            msg=hint[n.stage[p]] if n.hall_light else 'ЛКМ   Удерживать дверь'
            if not self.held and not n.hall_light:ready=False
            c=GOLD if n.hall_light or LIGHT_BUTTON.collidepoint(mouse) else MUTED
            if not self.held:self.light_button(c)
        elif p==CLOSET and n.stage[p]<0:msg='Шкаф закрыт'
        elif p==CLOSET and n.stage[p]==0:msg='Кто-то прячется внутри'
        else:msg=hint[n.stage[p]]
        if self.held and p in (CLOSET,HALL) and not ready:msg='Отпусти, чтобы осмотреться'
        if ready and self.held and p!=WINDOW:msg='Держи…'
        self.text(msg,332 if p==WINDOW else 640,591,25,GOLD if ready else WHITE,'center','bold')
        if ready:
            if p==WINDOW:
                for i in range(4):pg.draw.rect(s,GOLD if i<len(n.clicks) else (79,88,92),(213+i*61,622,55,5))
            else:
                pg.draw.rect(s,(79,86,91),(515,622,250,4))
                pg.draw.rect(s,GOLD,(515,622,int(250*clamp(n.hold[p]/HOLD[p])),4))
        self.text('↓   ПКМ  /  Назад',640,678,21,GOLD if self.nav()==ROOM else MUTED,'center','mono')
    def light_button(self,color):
        r=LIGHT_BUTTON
        pg.draw.rect(self.s,(7,10,14),r,border_radius=4)
        pg.draw.rect(self.s,color,r,1,4)
        self.text('F   '+('Погасить' if self.n.hall_light else 'Посветить'),r.centerx,r.centery,22,color,'center','bold')
    def render(self):
        if self.mode=='play':
            if self.bonus:self.bonus.render()
            elif self.travel>0:
                self.rush.render(self)
            else:
                self.scene(self.place)
                self.hud()
        else:self.draw_menu()
        moving=self.mode=='play' and (self.bonus.travel if self.bonus else self.travel)
        if self.mode not in ('intro','scare') and not moving:
            x,y=self.mouse
            pg.draw.circle(self.s,DARK,(x,y),4)
            pg.draw.circle(self.s,WHITE,(x,y),3)
            pg.draw.circle(self.s,WHITE,(x,y),9,1)
    def run(self):
        self.clock.tick()
        while self.alive:
            dt=min(.08,self.clock.tick(60)/1000)
            for e in pg.event.get():self.event(e)
            self.update(dt)
            self.render()
            self.present()
        pg.quit()
if __name__=='__main__':
    try:
        g=Game('--check' in sys.argv,preview='--preview-six' in sys.argv)
        if g.testing:
            if g.preview:
                from bonus.checks import verify_preview
                verify_preview(g)
            else:
                from checks import verify
                verify(g)
            pg.quit()
        else:g.run()
    except Exception:
        import traceback
        SAVE.parent.mkdir(exist_ok=True,parents=True)
        SAVE.with_name('error.log').write_text(traceback.format_exc(),encoding='utf8')
        raise
