"""Simulation in seconds. Kept independent of rendering, controls and audio."""
import random
BED, CLOSET, HALL, WINDOW = range(4)
ROOM, RIGHT, OWN, DYUHA, CEILING, HIDE = range(4,10)
SPOTS = (CLOSET, RIGHT, DYUHA, OWN)
INSPECTION, SEARCH, AIR = 3.35, 3.6, 7.0
WINDOW_WARNING = 2.5
NAMES = ('Димас','Дюха','Мишаня','Саня')
PLACES = ('Димас','Шкаф','Дверь','Окно','Комната','Правый шкаф',
          'Под своей койкой','Под койкой Дюхи','Потолок','Внутри шкафа')
ORDER = (WINDOW,CLOSET,HALL,BED)
HOLD = (1.15, 2.7, 2.05, 0)
DURATION = (216,270,300)
# Order matches BED, CLOSET, HALL, WINDOW. Zero leaves the actor dormant.
CAMPAIGN=((5,0,5,0),(7,0,7,5),(10,8,10,9),(14,14,14,14),(20,20,20,20))
# Seconds spent at each stage before natural progression.
TIMES = ((15,12,10,9),(10,9,8,10),(17,10,8,6,9),(19,13,10,9))
LAST = tuple(len(stages)-1 for stages in TIMES)
SIGNALS = (
    (None,('rustle','Шорох одеяла'),('wood','Скрип кровати'),('breath','Дыхание у кровати')),
    (('rustle','Шорох. Пахнет кислятиной'),('wood','Дюха затаился'),
     ('rustle','Запах усиливается'),('knock','Звякнула кружка')),
    (None,('step','Далёкие шаги'),('knock','Стук в коридоре'),('step','Шаги всё ближе'),
     ('breath','Дыхание у порога')),
    (None,None,None,('creak','Скрип окна'))
)
class Night:
    def __init__(self,level=1,seed=None,aggression=(10,10,10,10)):
        self.aggression=tuple(aggression)
        if len(self.aggression)!=4 or not all(type(v)==int and 0<=v<=20 for v in self.aggression):
            raise ValueError('Expected four aggression values from 0 to 20')
        self.rng=random.Random(seed)
        self.level=level
        self.duration=DURATION[level]
        self.time=0
        self.stage=[0,-1,0,0]
        self.due=[n*self.speed(i) if self.aggression[i] else float('inf')
                  for i,n in enumerate((7,36,13,23))]
        self.hold=[0.0]*4
        self.spot=None
        self.taken=None
        self.taken_at=-10
        self.inside=None
        self.check_at=self.leave_at=0
        self.air=AIR
        self.eject=False
        self.events=[]
        self.result=None
        self.pulse=0
        self.count=[0]*4
        self.hall_light=False
    def final_stage(self,i):
        return self.stage[i]==LAST[i]
    def toggle_light(self):
        if self.result is not None:return
        if self.inside!=HALL:
            self.hall_light=not self.hall_light
    def speed(self,i):
        return (1.28,1,.78)[self.level]*(1-.29*self.time/self.duration)*(.95**(self.aggression[i]-10))
    def timer(self,i):
        stage=self.stage[i]
        if i==WINDOW and self.final_stage(i):
            self.due[i]=self.time+WINDOW_WARNING
            return
        n=TIMES[i][stage] if stage>=0 else 21
        delay=n*self.speed(i)*self.rng.uniform(.85,1.15)
        if self.final_stage(i):
            delay=max(delay,(10,7.3,5.5)[self.level]*(1.25-.025*self.aggression[i]))
            # Stagger simultaneous deadlines enough to make returning possible.
            other=sorted(self.due[j] for j in range(4) if j!=i and self.final_stage(j))
            for d in other:
                if abs(self.time+delay-d)<3.8:
                    delay=d-self.time+3.8
        self.due[i]=self.time+delay
    def signal(self,i):
        s=self.stage[i]
        if s>=0 and SIGNALS[i][s]:
            self.events.append((i,*SIGNALS[i][s]))
    def reset(self,i):
        self.stage[i]=-1 if i==CLOSET else 0
        self.count[i]+=1
        self.hold[i]=0
        if i==CLOSET:
            self.taken,self.taken_at=self.spot,self.time
            self.spot=None
        if i==HALL:self.hall_light=False
        self.timer(i)
        if i!=WINDOW:
            self.events.append((i,'repel',('Димас уснул','Кишмиш у тебя','Шаги удаляются')[i]))
    def ready(self,i):
        if i in SPOTS:return self.spot==i and self.stage[CLOSET]>=0
        if i==BED:return bool(self.aggression[BED]) and self.stage[BED]>=1
        if i==HALL:return self.final_stage(HALL) and self.inside!=HALL
        return False

    def invade(self,i):
        # One intruder at a time. Other deadlines stop during the unavoidable wait.
        self.inside=i
        self.hold[i]=0
        self.hall_light=False
        self.check_at=self.time+(3.1 if i==HALL else 0)
        self.leave_at=self.check_at+(SEARCH if i==HALL else INSPECTION)
        if i==HALL:self.events.append((i,'door_open','Щёлкнул замок. Скрип входной двери'))

    def tick(self,dt,action=None,place=ROOM):
        if self.result is not None:return
        self.time+=dt
        if self.time>=self.duration:
            self.result='win'
            return
        self.eject=False
        if place==HIDE:
            self.air=max(0,self.air-dt)
            if self.air==0:
                self.eject=True
                self.events.append((HALL,'breath','Нечем дышать!'))
                if self.inside==HALL:
                    self.result=HALL
                    return
        else:self.air=min(AIR,self.air+dt*.65)
        if self.inside is not None:
            i=self.inside
            for j in range(4):self.due[j]+=dt
            if self.time>=self.check_at:
                if place!=(HIDE if i==HALL else CEILING):
                    self.result=i
                elif self.time>=self.leave_at:
                    self.inside=None
                    self.reset(i)
            return
        # Start the inspection as soon as the player lies down during the climb.
        if place==CEILING and self.final_stage(WINDOW):
            self.invade(WINDOW)
            return
        for i in range(4):
            target=self.spot if i==CLOSET else i
            active=action is not None and action==target and self.ready(target)
            if active:
                self.hold[i]+=dt
                if self.hold[i]>=HOLD[i]:
                    self.reset(i)
                    continue
            elif i==HALL and self.hold[i]>0:
                self.invade(HALL)
                return
            else:self.hold[i]=0
            if self.time>=self.due[i]:
                if self.final_stage(i):
                    if active:continue
                    if i in (HALL,WINDOW):
                        self.invade(i)
                        if i==WINDOW and place!=CEILING:self.result=i
                    else:self.result=i
                    return
                # Resolve imminent conflicts before the creak. Once heard,
                # the player always gets the same response window.
                if i==WINDOW and self.stage[i]==LAST[i]-1:
                    if self.final_stage(HALL) or any(
                        self.final_stage(j) and self.due[j]-self.time<WINDOW_WARNING+1.5
                        for j in (BED,CLOSET)):
                        continue
                self.stage[i]+=1
                if i==HALL and self.final_stage(HALL):self.hall_light=False
                if i==CLOSET and self.stage[i]==0:
                    self.spot=self.rng.choice([p for p in SPOTS if p!=self.taken])
                self.timer(i)
                self.signal(i)
        if self.time>=self.pulse:
            urgent=[i for i in range(4) if self.final_stage(i) and i not in (HALL,WINDOW)]
            if urgent:
                i=min(urgent,key=lambda x:self.due[x])
                self.events.append((i,'heart',''))
                self.pulse=self.time+max(.73,min(1.7,(self.due[i]-self.time)*.23))
            else:
                self.pulse=self.time+.45
    def clock(self):
        n=int(self.time/self.duration*360)
        return f'{n//60:02}:{n%60:02}'
