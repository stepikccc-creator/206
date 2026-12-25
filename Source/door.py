"""Миха. Время в секундах, агрессивность от 0 до 20."""
from typing import NamedTuple

HALL=2

class Settings(NamedTuple):
    aggression: int
    first: float          # до первых шагов
    stages: tuple         # после отхода, три шага сближения, дыхание
    hold: float           # сколько держать дверь без перерыва

NIGHTS=(
    Settings( 5, 13, (17,10,8,6,10), 1.6),
    Settings( 7, 13, (17,10,8,6, 9), 1.8),
    Settings(10, 13, (17,10,8,6, 9), 2.0),
    Settings(14, 13, (17,10,8,6, 8), 2.1),
    Settings(20, 13, (17,10,8,6, 8), 2.2),
    Settings(20, 13, (17,10,8,6, 8), 2.2),
)
CUSTOM=NIGHTS[2]  # агрессивность задаёт игрок
REVEAL=.55
BREATH_VOLUME=.58
BACKGROUND=.12
SIGNALS=(None,('step','Далёкие шаги'),('step','Шаги в коридоре'),
         ('step','Шаги всё ближе'),None)

class DoorRules:
    def init_door(self,settings):
        self.door=settings
        self.hall_light=False
        self.lit_stage=0
        self.seen_at=0

    def shine(self):
        if self.result is not None:return
        if self.final_stage(HALL):
            self.result=HALL
            return
        self.hall_light=True
        self.lit_stage=self.stage[HALL]
        self.seen_at=self.time
        if self.lit_stage:self.reset(HALL)
