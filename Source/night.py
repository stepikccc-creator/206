"""Simulation in seconds. Kept independent of rendering, controls and audio."""
import random
import door
BED, CLOSET, HALL, WINDOW = range(4)
ROOM = 4
NAMES = ('Димас','Дюха','Мишаня','Саня')
PLACES = ('Кровать','Шкаф','Дверь','Окно','Комната')
ORDER = (WINDOW,CLOSET,HALL,BED)
HOLD = (1.15, 2.45, None, 1.0)
DURATION = (216,270,300)
# Order matches BED, CLOSET, HALL, WINDOW. Zero leaves the actor dormant.
CAMPAIGN=tuple((bed,closet,settings.aggression,window)
               for (bed,closet,window),settings in zip(
                   ((5,0,0),(7,0,5),(10,8,9),(14,14,14),(20,20,20)),door.NIGHTS))
# Seconds spent at each stage before natural progression.
TIMES = ((15,12,10,9),(10,9,8,10),door.CUSTOM.stages,(19,13,10,9))
LAST = tuple(len(stages)-1 for stages in TIMES)
SIGNALS = (
    (None,('rustle','Шорох одеяла'),('wood','Скрип кровати'),('breath','Дыхание у кровати')),
    (('run','Кто-то забежал в шкаф'),('wood','Створки скрипят'),('knock','Стук из шкафа'),('slam','Шкаф распахнулся')),
    door.SIGNALS,
    (None,('rustle','Шелест за окном'),('glass','Стук по стеклу'),('creak','Оконная рама скрипит'))
)
class Night(door.DoorRules):
    def __init__(self,level=1,seed=None,aggression=(10,10,10,10),settings=door.CUSTOM):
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
        self.events=[]
        self.result=None
        self.pulse=0
        self.enter=-10
        self.count=[0]*4
    def final_stage(self,i):
        return self.stage[i]==LAST[i]
    def speed(self,i):
        return (1.28,1,.78)[self.level]*(1-.29*self.time/self.duration)*(.95**(self.aggression[i]-10))
    def timer(self,i):
        stage=self.stage[i]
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
        self.stage[i]=0
        self.count[i]+=1
        self.hold[i]=0
        self.timer(i)
        self.events.append((i,'repel',('Димас уснул','Шкаф пуст','Шаги удаляются','Саня отступил')[i]))
    def ready(self,i):
        if i==HALL:return self.final_stage(HALL)
        return i<4 and bool(self.aggression[i]) and self.stage[i]>=(1,1,None,2)[i]
    def close_closet(self,dt):
        # Each completed step survives reopening the doors to check with the light.
        self.due[CLOSET]+=dt
        self.hold[CLOSET]+=dt
        while self.stage[CLOSET]>0 and self.hold[CLOSET]>=HOLD[CLOSET]:
            self.hold[CLOSET]-=HOLD[CLOSET]
            self.stage[CLOSET]-=1
            if self.stage[CLOSET]==0:
                self.reset(CLOSET)
                return
            self.timer(CLOSET)
            self.events.append((CLOSET,'wood','Скрип створок'))
        if self.stage[CLOSET]==0:self.hold[CLOSET]=0

    def tick(self,dt,action=None,place=ROOM):
        if self.result is not None:return
        self.time+=dt
        if self.time>=self.duration:
            self.result='win'
            return
        for i in range(4):
            if i==CLOSET and action==CLOSET and self.stage[i]>=0:
                self.close_closet(dt)
                continue
            active=i==action and self.ready(i)
            if active:
                self.hold[i]+=dt
                if self.hold[i]>=(self.door.hold if i==HALL else HOLD[i]):
                    self.reset(i)
                    continue
            else:
                self.hold[i]=0
            if self.time>=self.due[i]:
                if self.final_stage(i):
                    if active or (i==CLOSET and place==CLOSET):continue
                    self.result=i
                    return
                if i==CLOSET and self.stage[i]<0:
                    # The first rush puts him at the doors. He stays inside from now on.
                    self.stage[i]=LAST[i]
                    self.enter=self.time
                    self.events.append((i,*SIGNALS[i][0]))
                    self.timer(i)
                    continue
                self.stage[i]+=1
                if i==HALL and self.hall_light:
                    self.shine()
                    continue
                self.timer(i)
                self.signal(i)
        if self.time>=self.pulse:
            urgent=[i for i in range(4) if self.final_stage(i) and i!=HALL]
            if urgent:
                i=min(urgent,key=lambda x:self.due[x])
                self.events.append((i,'heart',''))
                self.pulse=self.time+max(.73,min(1.7,(self.due[i]-self.time)*.23))
            else:
                self.pulse=self.time+.45
    def clock(self):
        n=int(self.time/self.duration*360)
        return f'{n//60 or 12} AM'
