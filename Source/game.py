"""Кавалок | Windows / macOS, Python 3.13 + pygame-ce"""
import os, sys, json, random, math
from pathlib import Path
from functools import lru_cache
import pygame as pg
import door
from movement import Rush
from miha import Miha
from night import Night, BED, CLOSET, HALL, WINDOW, ROOM, ORDER, NAMES, PLACES, CAMPAIGN
BONUS=len(CAMPAIGN)
ROOT=Path(__file__).resolve().parent
SAVE=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Kavalok'/'options.json'
W,H=1280,720
WHITE=(237,234,222)
MUTED=(171,182,183)
RED=(248,80,54)
GOLD=(246,196,126)
DARK=(8,10,12)
LEVELS=('Тихая ночь','Обычная ночь','Кошмар')
TIPS=('Посвети на Димаса, как только он пошевелится.',
      'ЛКМ — проверка. Держи пробел, пока Дюха не скроется.',
      'Тихо — держи ЛКМ для света. Дыхание — держи пробел до тишины.',
      'Когда Саня схватится за подоконник, держи ЛКМ одну секунду.')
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
        self.ducked=False
        self.at_door=False
        self.bank={}
        if self.ok:
            pg.mixer.set_num_channels(32)
            pg.mixer.set_reserved(2)
            self.effects=[pg.mixer.Channel(i) for i in range(2,32)]
            for path in (ROOT/'sound').glob('*.wav'):
                self.bank[path.stem]=pg.mixer.Sound(path)
    def volume(self,n):
        self.gain=n/10
        for name,sound in self.bank.items():
            sound.set_volume(self.gain*(door.BACKGROUND if self.ducked and name!='breath' else 1))
    def loop(self,name):
        if not self.ok:return
        self.listen(False,False)
        pg.mixer.stop()
        if name:pg.mixer.Channel(0).play(self.bank[name],-1,fade_ms=450)
    def fx(self,name,pan=0,level=1):
        if not self.ok:return
        if self.at_door and name=='breath':return
        # Explicit pool: find_channel can return the ambience or breathing channel.
        ch=next((c for c in self.effects if not c.get_busy()),self.effects[0])
        ch.set_volume(level*(1-max(0,pan)),level*(1+min(0,pan)))
        ch.play(self.bank[name])
    def listen(self,near,breathing):
        if not self.ok:return
        # Dimas uses the same sample. Never let it masquerade as a door cue.
        if near and not self.at_door:
            for channel in self.effects:
                if channel.get_sound()==self.bank['breath']:channel.stop()
        self.at_door=near
        active=near and breathing
        if active==self.ducked:return
        self.ducked=active
        self.volume(self.gain*10)
        ch=pg.mixer.Channel(1)
        if active:
            ch.set_volume(door.BREATH_VOLUME)
            ch.play(self.bank['breath'],-1)
        else:ch.stop()
    def paused(self,yes):
        if self.ok:(pg.mixer.pause if yes else pg.mixer.unpause)()
class Game:
    cabinets=(CLOSET,)
    def __init__(self,testing=False,preview=False):
        global veil
        self.testing=testing
        self.preview=preview
        self.bonus=None
        self.dev=False
        self.show_tips=True
        self.cfg=dict(volume=7,level=1,soft=False,full=True,wins=0,started=False,passed=0,bonus_won=False,custom=[10]*4)
        self.chapter=0
        if not testing:
            try:
                raw=json.loads(SAVE.read_text('utf8'))
                for k,v in self.cfg.items():
                    if type(raw.get(k))==type(v):self.cfg[k]=raw[k]
                self.cfg['level']=clamp(self.cfg['level'],0,2)
                self.cfg['volume']=clamp(self.cfg['volume'],0,10)
                self.cfg['passed']=clamp(self.cfg['passed'],0,5)
                if self.cfg['bonus_won']:self.cfg['passed']=BONUS
                if self.cfg['passed']:self.cfg['started']=True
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
        self.frames=[loadpic(k,2,2) for k in ('dimas','closet','hall','window')]
        self.frames[CLOSET][0]=loadpic('bonus/empty')[0]
        self.unlit_hall=self.door_glow()
        self.scare=loadpic('scare',2,2)
        self.miha=Miha(self.frames[HALL])
        self.dimas_lunge,self.scare[BED]=loadpic('dimas-attack',1,2)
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
            pending=SAVE.with_suffix('.tmp')
            pending.write_text(json.dumps(self.cfg),'utf8')
            pending.replace(SAVE)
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
            self.bonus=None
            self.chapter=BONUS-1
            if self.preview:
                self.alive=False
                return
        self.mode=name
        self.since=self.t
        self.idx=0
        if name=='confirm':self.idx=1
        self.hover=-1

        if name=='menu' or name=='custom':
            self.audio.paused(False)
            self.audio.loop('tape')
        if name=='pause':
            self.release_actions()
            self.audio.listen(False,False)
            self.audio.paused(True)
        if name=='play':self.audio.paused(False)
    def night_title(self):
        if self.bonus:return 'Ночь 6 · Бонус'
        return 'Своя ночь' if self.chapter is None else f'Ночь {self.chapter+1} из 5'
    def leave_brief(self):
        if self.preview:self.alive=False
        else:self.select('menu')
    def start(self):
        if self.chapter==BONUS:
            if not (self.preview or self.dev) and self.cfg['passed']<BONUS:return
            if self.bonus is None:
                from bonus.session import Session
                self.bonus=Session(self,ROOT,loadpic,paint)
            self.bonus.start()
            self.n=self.bonus.n
        elif self.chapter is None:
            self.n=Night(1,aggression=self.cfg['custom'])
        else:
            self.n=Night(self.cfg['level'],aggression=CAMPAIGN[self.chapter],settings=door.NIGHTS[self.chapter])
        self.place=ROOM
        self.target=ROOM
        self.travel=0
        self.held=False
        self.torch=False
        self.cabinet_shut=False
        self.buzz=0
        self.inputs=set()
        self.pull_from=H

        self.audio.loop('air')
        self.select('intro')
        self.audio.fx('low')
    def go(self,where):
        if where==self.place or self.travel>0:return
        self.release_actions()
        self.target=where
        self.travel=self.rush.start(self.place,where,self.audio)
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

        if self.mode=='menu':
            items=['Новая игра','Продолжить','Своя ночь','Как играть','Настройки','Выйти','DEV']
            if self.dev:items.extend(f'Ночь {i+1}' for i in range(BONUS+1))
            return items
        if self.mode=='confirm':return ['Начать заново','Отмена']
        if self.mode=='brief':return ['Начать ночь','Выйти' if self.preview else 'Назад']
        if self.mode=='win' and self.chapter==BONUS-1:
            return ['Бонусная ночь','Сыграть снова','В главное меню']
        next_night=self.chapter is not None and self.chapter<4
        leave='Выйти' if self.preview else 'В главное меню'
        return {'custom':list(NAMES)+['Начать ночь','Назад'],
                'pause':['Продолжить','Как играть','Настройки',leave],
                'lost':['Ещё раз','Изменить уровни' if self.chapter is None else leave],
                'win':['Следующая ночь' if next_night else 'Сыграть снова','Изменить уровни' if self.chapter is None else leave],
                'guide':['Назад'],
                'config':['Громкость','Сложность','Меньше вспышек','Полный экран','Назад']}[self.mode]
    def positions(self):
        if self.mode=='menu':
            areas=[pg.Rect(80,340+46*i,337,46) for i in range(6)]
            areas.append(pg.Rect(1174,655,78,40))
            if self.dev:areas.extend(pg.Rect(880,198+60*i,306,52) for i in range(BONUS+1))
            return areas
        if self.mode in ('brief','confirm'):return [pg.Rect(87,608,338,62),pg.Rect(460,608,218,62)]
        x,y,w,h={'pause':(92,268,450,59),
                 'custom':(90,184,1090,76),
                 'lost':(87,480,400,58),'win':(87,480,400,58),
                 'config':(90,183,684,66),'guide':(86,610,320,54)}[self.mode]
        return [pg.Rect(x,y+i*h,w,h) for i in range(len(self.options()))]
    def change(self,d=1):
        keys=['volume','level','soft','full']
        if self.idx==len(keys):return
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
    def enabled(self,i):
        return self.mode!='menu' or i!=1 or self.cfg['started']
    def new_game(self):
        if not self.dev:
            self.cfg.update(started=True,passed=0,bonus_won=False)
            self.save()
        self.chapter=0
        self.start()
    def pick(self):
        m=self.mode
        i=self.idx
        if not self.enabled(i):return
        self.audio.fx('click',level=.6)
        if m=='menu':
            self.return_to='menu'
            if i==0:
                if self.cfg['started']:self.select('confirm')
                else:self.new_game()
            elif i==1 or (self.dev and i>=7):
                self.chapter=self.cfg['passed'] if i==1 else i-7
                if self.chapter==BONUS:self.select('brief')
                else:self.start()
            elif i==6:self.dev=not self.dev
            elif i==5:self.alive=False
            else:self.select(('custom','guide','config')[i-2])
        elif m=='confirm':
            if i==0:self.new_game()
            else:self.select('menu')
        elif m=='pause':
            self.return_to='pause'
            self.select(('play','guide','config','menu')[i])
        elif m=='brief':
            if i==0:
                self.chapter=BONUS
                self.start()
            else:self.leave_brief()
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
        elif m=='config' and i!=4:self.change()
        else:self.select(self.return_to)

    def nav(self):
        x,y=self.mouse
        if self.place!=ROOM:return None
        if x<360 and y>=490:return BED
        if x<406 and 83<y<585:return WINDOW
        if 608<x<931 and 151<y<543:return CLOSET
        if x>=931 and 104<y<525:return HALL
        return None
    def press(self):
        if self.place!=BED or self.held:return
        self.held=True
        self.audio.fx('click')
    def release_actions(self):
        self.pull_from=H
        self.inputs.clear()
        self.torch=False
        self.cabinet_shut=False
        self.n.hold[WINDOW]=self.n.hold[CLOSET]=0
        (self.bonus or self).held=False
        self.n.hall_light=False
        self.n.hold[HALL]=0

    def action_input(self,source,down):
        scene=self.bonus or self
        if scene.travel or scene.place==ROOM:return
        if scene.place==WINDOW:
            if source=='mouse':
                self.torch=down
                if down:self.audio.fx('click')
                else:self.n.hold[WINDOW]=0
            return
        if scene.place in scene.cabinets:
            if source=='space':
                if down==self.cabinet_shut:return
                self.cabinet_shut=down
                if down:
                    self.torch=False
                    scene.held=False
                    self.audio.fx('slam',level=.6)
                self.n.hold[CLOSET]=0
            elif not self.cabinet_shut:
                self.torch=down
                if down:
                    self.audio.fx('click')
                    if self.bonus:scene.press()
                elif self.bonus:
                    scene.held=False
                    self.n.hold[CLOSET]=0
            return
        if not down:
            self.inputs.discard(source)
            if scene.place==HALL:
                if source=='mouse':self.n.hall_light=False
                else:
                    scene.held=False
                    self.n.hold[HALL]=0
            elif not self.inputs:scene.held=False
            return
        if scene.place==HALL:
            # Closing the door cancels the beam. Require a fresh click to relight.
            if source=='mouse':
                if scene.held or self.n.hall_light:return
                self.n.shine()
                if self.n.result==HALL:self.scare_now()
                else:self.audio.fx('click',level=.65)
            elif not scene.held:
                self.n.hall_light=False
                scene.held=True
                self.audio.fx('slam',level=.6)
        else:
            scene.press()
            if scene.held:self.inputs.add(source)
    def scare_now(self):
        self.select('scare')
        self.audio.loop(None)
        self.audio.fx('fear'+str(self.n.result))
    def event(self,e):
        if e.type==pg.QUIT:self.alive=False
        if e.type==pg.WINDOWFOCUSLOST:
            self.held=False
            if self.mode in ('intro','play'):self.select('pause')
        if self.mode=='play':
            if e.type==pg.MOUSEBUTTONUP and e.button==1:self.action_input('mouse',False)
            if e.type==pg.KEYUP and e.key==pg.K_SPACE:self.action_input('space',False)
        motion=e.type==pg.MOUSEMOTION
        click=e.type==pg.MOUSEBUTTONDOWN
        key=e.key if e.type==pg.KEYDOWN else None
        if motion or click:
            previous_y=self.mouse[1]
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
            if motion:
                scene=self.bonus or self
                # Require a fresh downward sweep, never just a low pointer on arrival.
                if (scene.place==ROOM or scene.travel or scene.held or self.n.hall_light
                        or self.torch or self.cabinet_shut or any(getattr(e,'buttons',()))):
                    self.pull_from=H
                    return
                y=self.mouse[1]
                self.pull_from=min(self.pull_from,previous_y,y)
                if y>=H-42 and y>previous_y and y-self.pull_from>=48:
                    scene.back()
                return
            if self.chapter==0 and key is not None and (key==pg.K_x or getattr(e,'scancode',None)==pg.KSCAN_X):
                if not getattr(e,'repeat',False):self.show_tips=not self.show_tips
                return
            if key==pg.K_SPACE:
                if not getattr(e,'repeat',False):self.action_input('space',True)
                return
            if click and e.button==1:
                scene=self.bonus or self
                where=scene.nav()
                if where is not None:scene.go(where)
                else:self.action_input('mouse',True)
                return
            if self.bonus:return self.bonus.event(e,key,click)
            if key==pg.K_ESCAPE:self.select('pause')
            elif key in (pg.K_BACKSPACE,pg.K_DOWN):self.back()
            elif key in (pg.K_1,pg.K_2,pg.K_3,pg.K_4):self.go(ORDER[key-pg.K_1])
            return
        areas=self.positions()
        if motion or click:
            self.hover=next((i for i,a in enumerate(areas) if self.enabled(i) and a.collidepoint(self.mouse)),-1)
            if self.hover>=0 and self.hover!=self.idx:
                self.idx=self.hover
                self.audio.fx('tick')
        if click and self.hover>=0 and e.button==1:
            if self.mode=='custom' and self.idx<4:self.adjust_enemy(x=self.mouse[0])
            elif self.mode=='config' and self.idx<4:
                self.change(-1 if self.mouse[0]<608 else 1)
            else:self.pick()
        if self.mode in ('brief','confirm') and key in (pg.K_LEFT,pg.K_RIGHT):
            self.idx=1-self.idx
            self.audio.fx('tick')
        if key in (pg.K_UP,pg.K_DOWN):
            step=1 if key==pg.K_DOWN else -1
            self.idx=(self.idx+step)%len(areas)
            if not self.enabled(self.idx):self.idx=(self.idx+step)%len(areas)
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
            elif self.mode in ('win','lost','confirm','custom'):self.select('menu')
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
        if self.travel>0:
            self.travel=max(0,self.travel-dt)
            self.rush.advance(self.travel,self.audio)
            if self.travel==0:
                self.place=self.target
                if self.place!=HALL:self.audio.fx('click',level=.66)
                if self.place in (HALL,CLOSET):self.audio.fx('wood',level=.25 if self.place==HALL else .54)
        n=self.n
        active=self.held or self.cabinet_shut or (self.place==WINDOW and self.torch)
        n.tick(dt,self.place if active else None,ROOM if self.travel else self.place)
        self.audio.listen(self.place==HALL and not self.travel,n.ready(HALL))
        for i,sound,_ in n.events:
            pan=(-.68,.22,.52,-.72)[i]
            if sound=='repel':
                if i==BED:
                    self.buzz=.45
                    self.audio.fx('static')
                elif i==CLOSET:
                    self.audio.fx('wood',pan,.65)
                    self.audio.fx('step',pan,.45)
                else:self.audio.fx('step' if i==HALL else 'glass',pan,.56)
            elif sound:self.audio.fx(sound,pan,.9)
        n.events.clear()
        self.check_result()
    def check_result(self):
        n=self.n
        if n.result=='win':
            if not (self.preview or self.dev):
                self.cfg['wins']+=1
                if self.bonus:self.cfg['bonus_won']=True
                elif self.chapter is not None:
                    self.cfg['started']=True
                    self.cfg['passed']=max(self.cfg['passed'],self.chapter+1)
                self.save()
            self.select('win')
            self.audio.loop(None)
            self.audio.fx('dawn')
        elif n.result is not None:self.scare_now()
    def buttons(self):
        cfg=self.cfg
        values=[str(cfg['volume']*10)+' %',LEVELS[cfg['level']]]+['Вкл.' if cfg[k] else 'Выкл.' for k in ('soft','full')]
        for i,(rect,name) in enumerate(zip(self.positions(),self.options())):
            x,y=rect.x,rect.centery
            sel=self.idx==i
            if self.mode=='menu':
                if i==6:
                    color=GOLD if self.dev else WHITE if sel else MUTED
                    pg.draw.rect(self.s,DARK,rect,border_radius=5)
                    pg.draw.rect(self.s,RED if sel else color,rect,2 if sel else 1,5)
                    self.text(name,*rect.center,18,color,'center','mono',2)
                    continue
                if i==1 and self.cfg['started']:
                    name+=f"  ·  {self.cfg['passed']+1}"
                if i>=7:
                    pg.draw.rect(self.s,(30,33,38) if sel else (13,16,19),rect,border_radius=4)
                    if i==7+BONUS:self.text('БОНУС',1165,y,17,GOLD,'right','mono')
            if sel:
                pg.draw.polygon(self.s,RED,[(x+2,y-7),(x+12,y),(x+2,y+7)])
            c=(98,103,107) if not self.enabled(i) else WHITE if sel else MUTED
            self.text(name,x+31+(5 if sel else 0),y,29 if self.mode!='config' else 26,c,face='bold' if sel else 'ui')
            if self.mode=='config' and i<4:
                if i==1 and self.return_to=='pause':c=(110,115,117)
                else:
                    self.text('‹',481,y,35,RED if sel else MUTED,'center')
                    self.text('›',741,y,35,RED if sel else MUTED,'center')
                self.text(values[i],611,y,23,c,'center')
    def night_picker(self):
        self.s.blit(self.art['title'],(0,0))
        paint(self.s,(3,6,9),.84)
        self.text('Своя ночь',85,76,53,face='bold')
        self.text('Агрессивность каждого соседа. 0 — выключен, 20 — максимум.',90,142,23,MUTED)
        self.text('4 мин 30 с',1174,84,24,GOLD,'right')
        for i,(r,label) in enumerate(zip(self.positions(),self.options())):
            y=r.centery
            sel=i==self.idx
            c=WHITE if sel else MUTED
            if sel:
                pg.draw.rect(self.s,(26,32,38),r,border_radius=5)
                pg.draw.rect(self.s,RED,(r.x,y-21,4,42))
            self.text(label,119,y,26,c,face='bold')
            if i<4:
                v=self.cfg['custom'][i]
                self.text(PLACES[i],280,y,19,MUTED)
                self.text('−',425,y,32,WHITE,'center','mono')
                self.text('+',1066,y,31,WHITE,'center','mono')
                for j in range(20):
                    color=(RED if v>=16 else GOLD) if j<v else (64,72,78)
                    pg.draw.rect(self.s,color,(470+round(j*27.5),y-10,23,20),border_radius=2)
                self.text(str(v),1153,y,29,WHITE,'right','mono')
        self.text('Нажми на шкалу или используй стрелки влево и вправо.',92,676,20,MUTED)
    def guide(self):
        self.text('Как пережить ночь',86,79,51,face='bold')
        self.text('Сбереги еду в тумбочке до 6 AM. Слушай, откуда доносится звук.',90,151,25)
        for j,i in enumerate(ORDER):
            y=237+72*j
            pg.draw.rect(self.s,(100,110,112),(91,y-18,36,36),1,3)
            self.text(str(j+1),109,y,21,WHITE,'center','mono')
            self.text(PLACES[i].upper(),155,y,20,GOLD,face='bold',spacing=1)
            self.text(TIPS[i],317,y,23)
        pg.draw.line(self.s,(74,79,82),(90,499),(1186,499))
        self.text('ЛКМ или 1–4 — подойти. Для возврата веди курсор к нижнему краю. Esc — пауза.',91,536,22)
        self.text('У двери и шкафа пробел гасит свет. Отпусти пробел и снова нажми ЛКМ.',91,573,22,MUTED)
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
            self.text('12 AM   —   6 AM',85,308,20,MUTED,face='mono',spacing=3)
            if self.dev:
                pg.draw.rect(s,(7,10,14),(858,106,350,484),border_radius=7)
                self.text('Режим разработчика',882,139,26,GOLD,face='bold')
                self.text('Прогресс не сохраняется',882,171,19,MUTED)
            self.buttons()
            if self.cfg['wins']:
                self.text('НОЧЕЙ ПЕРЕЖИТО   '+str(self.cfg['wins']),1193,65,16,GOLD,'right','mono',2)
            self.text('Лучше играть в наушниках',82,642,19,WHITE)
            self.text('Резкие звуки и вспышки света',82,670,18,MUTED)
            self.static(69 if jig else 14,jig)
            s.blit(self.lines,(0,0))
            if jig:pg.draw.line(s,(134,131,119),(0,548),(W,548))
            if age<.44:paint(s,(0,0,0),1-age/.44)
        elif m=='confirm':
            s.blit(self.art['title'],(0,0))
            paint(s,(3,6,9),.84)
            self.text('Начать с первой ночи?',87,238,54,face='bold')
            note='В режиме разработчика сохранение не изменится.' if self.dev else 'Текущий прогресс будет заменён. Настройки останутся.'
            self.text(note,90,322,26,GOLD)
            self.buttons()
        elif m=='custom':self.night_picker()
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
                           'Также отключает покачивание камеры при ходьбе.' if self.idx==2 else
                           'Меняй значения стрелками влево и вправо или нажимай на них мышью.')
                self.text(help_text,91,615,20,MUTED)
                if self.return_to=='pause':self.text('Сложность можно изменить перед началом ночи.',91,650,19,GOLD)
                elif not self.audio.ok:self.text('Звуковое устройство недоступно. Проверь выход звука в системе.',91,650,19,GOLD)
            self.buttons()
        elif m=='intro':
            s.blit(self.art['side'],(0,0))
            paint(s,(0,0,0),.39)
            self.text(self.night_title(),640,154,32,GOLD,'center','bold')
            self.text('12 AM',640,257,93,WHITE,'center','mono')
            paint(s,(0,0,0),max(1-age*2,(age-2.95)*3))
        elif m=='scare':
            s.fill((0,0,0))
            if age<1.38:
                if self.cfg['soft']:s.blit(self.scare[self.n.result],(0,0))
                elif self.n.result==BED and age<.115:
                    s.blit(self.dimas_lunge,(0,0))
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
            self.text('6 AM' if win else self.n.clock(),80,158,99,WHITE,'left','mono')
            self.text('Тумбочка цела' if win else NAMES[self.n.result]+' добрался до еды',87,271,51,GOLD if win else RED,face='bold')
            self.text(self.night_title(),90,65,23,WHITE)
            victory='Ты продержался до рассвета.'
            if self.chapter==BONUS-1:victory='Все пять ночей пройдены! Открыта бонусная ночь.'
            if self.bonus:victory='Бонусная ночь пройдена!'
            if self.dev:victory='Ночь пройдена в режиме разработчика. Прогресс не изменён.'
            if win:self.text(victory,90,355,25)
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
    def torch_center(self):
        x,y=self.mouse
        return int(W*.5+(x-W*.5)*.8),int(H*.5+(y-H*.5)*.75)
    def torch_view(self):
        # No moving light spot until the player actually switches the torch on.
        if self.torch:
            x,y=self.torch_center()
            self.s.blit(self.beam,(x-W,y-H),special_flags=pg.BLEND_RGB_MULT)
        else:paint(self.s,(0,1,3),.76)
        self.s.blit(self.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
        self.s.blit(self.shade,(0,0))
        self.static(5)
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
        elif (p==CLOSET and (self.cabinet_shut or n.stage[p]<0)) or (p==HALL and self.held):
            s.blit(self.closed[p-1],(0,0))
        elif p==CLOSET and not self.torch:
            s.blit(self.frames[CLOSET][0],(0,0))
        elif p==HALL and (not n.hall_light or n.final_stage(HALL)):
            s.blit(self.unlit_hall,(0,0))
            return
        elif p==HALL:self.miha.illuminate(s,n)
        else:s.blit(self.frames[p][n.stage[p]],(0,0))
        if p in (WINDOW,CLOSET):return self.torch_view()
        # Torch tracks the mouse, with light falloff outside the cone.
        x,y=self.mouse
        x=int(W*.5+(x-W*.5)*.8)
        y=int(H*.5+(y-H*.5)*.75)
        if p==BED and self.held:x,y=755,345
        if p==BED and not self.held:paint(s,(0,1,3),.52)
        if p==HALL and self.held:
            paint(s,(0,1,3),.65)
        else:s.blit(self.beam,(x-W,y-H),special_flags=pg.BLEND_RGB_MULT)
        s.blit(self.edge,(0,0),special_flags=pg.BLEND_RGB_MULT)
        if p==BED and self.held:
            if not self.cfg['soft']:
                s.blit(s.copy(),(0,0),special_flags=pg.BLEND_RGB_ADD)
            else:paint(s,(212,224,234),.045)
        s.blit(self.shade,(0,0))
        if self.buzz>0:self.static(int(170*self.buzz/.45),True)
        else:self.static(6)
    def marker(self,x,y,active):
        color=WHITE if active else RED
        radius=18 if active else 15
        pg.draw.circle(self.s,DARK,(x,y),radius+2,6)
        pg.draw.circle(self.s,color,(x,y),radius,3)
        if active:pg.draw.circle(self.s,color,(x,y),5)

    def hud(self):
        scene=self.bonus or self
        target=scene.nav()
        night='Своя ночь' if self.chapter is None else f'Ночь {self.chapter+1}'
        self.text(self.n.clock(),1235,47,38,WHITE,'right','mono',1)
        self.text(night,1235,83,21,WHITE,'right','bold',1)
        if self.dev and self.bonus:
            self.bonus.draw_markers(target)
        if self.chapter==0 and self.show_tips:
            if scene.place==ROOM:
                self.marker(310,235,target==WINDOW)
                self.marker(815,276,target==CLOSET)
                self.marker(1094,277,target==HALL)
                self.marker(145,599,target==BED)
                hint=('ЛКМ   Подойти к кровати','ЛКМ   Подойти к шкафу',
                      'ЛКМ   Подойти к двери','ЛКМ   Подойти к окну')[target] if target is not None else 'Нажми ЛКМ на кружок, чтобы подойти'
            else:
                hint=('Держи ЛКМ для света','ЛКМ — проверить. Держи пробел, чтобы закрыть.',
                      'Тихо — держи ЛКМ. Дыхание — держи пробел.','Держи ЛКМ для света')[scene.place]
                hint+='      Курсор вниз — назад'
            self.text(hint,640,664,21,WHITE,'center','bold')
            self.text('X   Скрыть подсказки',1235,665,17,MUTED,'right')
        x,y=self.mouse
        sx,sy=(-1 if x>W-22 else 1),(-1 if y>H-29 else 1)
        pointer=[(x+sx*u,y+sy*v) for u,v in ((0,0),(0,22),(6,16),(11,26),(15,24),(10,14),(19,14))]
        pg.draw.polygon(self.s,DARK,pointer)
        pg.draw.lines(self.s,DARK,True,pointer,4)
        pg.draw.polygon(self.s,RED if target is not None else WHITE,pointer)

    def render(self):
        if self.mode=='play':
            if self.bonus:self.bonus.render()
            elif self.travel>0:
                self.rush.render(self)
            else:
                self.scene(self.place)
            if not (self.bonus or self).travel:self.hud()
        else:self.draw_menu()
        if self.mode not in ('intro','scare','play'):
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
