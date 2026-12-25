"""Simulation in seconds. Kept independent of rendering, controls and audio."""
import random
import door
BED, CLOSET, HALL, WINDOW = range(4)
ROOM, RIGHT, OWN, DYUHA, CEILING = range(4,9)
SPOTS = (CLOSET, RIGHT, DYUHA, OWN)
INSPECTION = 3.35
WINDOW_WARNING = 2.5
NAMES = ('Димас','Дюха','Мишаня','Саня')
PLACES = ('Димас','Шкаф','Дверь','Окно','Комната','Правый шкаф',
          'Под своей койкой','Под койкой Дюхи','Потолок')
ORDER = (WINDOW,CLOSET,HALL,BED)
HOLD = (1.15, 2.7, None, 0)
DURATION = (216,270,300)
# Order matches BED, CLOSET, HALL, WINDOW. Zero leaves the actor dormant.
CAMPAIGN=(20,20,door.NIGHTS[5].aggression,20)
# Seconds spent at each stage before natural progression.
TIMES = ((15,12,10,9),(10,9,8,10),door.CUSTOM.stages,(19,13,10,9))
LAST = tuple(len(stages)-1 for stages in TIMES)
SIGNALS = (
    (None,('rustle','Шорох одеяла'),('wood','Скрип кровати'),('breath','Дыхание у кровати')),
    (('rustle','Шорох. Пахнет кислятиной'),('wood','Дюха затаился'),
     ('rustle','Запах усиливается'),('knock','Звякнула кружка')),
    door.SIGNALS,
    (None,None,None,('creak','Скрип окна'))
)
class Night(door.DoorRules):
    def __init__(self,level=1,seed=None,aggression=(10,10,10,10),settings=door.NIGHTS[5]):
        self.init_door(settings)
        self.aggression=tuple(aggression)
        if len(self.aggression)!=4 or not all(type(v)==int and 0<=v<=20 for v in self.aggression):
            raise ValueError('Expected four aggression values from 0 to 20')
        self.rng=random.Random(seed)
        self.level=level
        self.duration=DURATION[level]
        self.time=0
        self.stage=[0,-1,0,0]
        self.due=[n*self.speed(i) if self.aggression[i] else float('inf')
                  for i,n in enumerate((7,36,settings.first,23))]
        self.hold=[0.0]*4
        self.spot=None
        self.taken=None
        self.taken_at=-10
        self.inside=None
        self.leave_at=0
        self.events=[]
        self.result=None
        self.pulse=0
        self.count=[0]*4
    def final_stage(self,i):
        return self.stage[i]==LAST[i]
    def speed(self,i):
        return (1.28,1,.78)[self.level]*(1-.29*self.time/self.duration)*(.95**(self.aggression[i]-10))
    def timer(self,i):
        stage=self.stage[i]
        if i==WINDOW and self.final_stage(i):
            self.due[i]=self.time+WINDOW_WARNING
            return
        n=self.door.stages[stage] if i==HALL else TIMES[i][stage] if stage>=0 else 21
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
        self.timer(i)
        if i!=WINDOW:
            self.events.append((i,'repel',('Димас уснул','Кишмиш у тебя','Шаги удаляются')[i]))
    def ready(self,i):
        if i in SPOTS:return self.spot==i and self.stage[CLOSET]>=0
        if i==BED:return bool(self.aggression[BED]) and self.stage[BED]>=1
        if i==HALL:return self.final_stage(HALL)
        return False

    def tick(self,dt,action=None,place=ROOM):
        if self.result is not None:return
        self.time+=dt
        if self.time>=self.duration:
            self.result='win'
            return
        if self.inside==WINDOW:
            for j in range(4):self.due[j]+=dt
            if place!=CEILING:
                self.result=WINDOW
            elif self.time>=self.leave_at:
                self.inside=None
                self.reset(WINDOW)
            return
        # Start the inspection as soon as the player lies down during the climb.
        if place==CEILING and self.final_stage(WINDOW):
            self.inside=WINDOW
            self.leave_at=self.time+INSPECTION
            return
        for i in range(4):
            target=self.spot if i==CLOSET else i
            active=action is not None and action==target and self.ready(target)
            if active:
                self.hold[i]+=dt
                if self.hold[i]>=(self.door.hold if i==HALL else HOLD[i]):
                    self.reset(i)
                    continue
            else:self.hold[i]=0
            if self.time>=self.due[i]:
                if self.final_stage(i):
                    if active:continue
                    self.result=i
                    return
                # Resolve imminent conflicts before the creak. Once heard,
                # the player always gets the same response window.
                if i==WINDOW and self.stage[i]==LAST[i]-1:
                    if self.final_stage(HALL) or any(
                        self.final_stage(j) and self.due[j]-self.time<WINDOW_WARNING+1.5
                        for j in (BED,CLOSET)):
                        continue
                self.stage[i]+=1
                if i==HALL and self.hall_light:
                    self.shine()
                    continue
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
        return f'{n//60 or 12} AM'
