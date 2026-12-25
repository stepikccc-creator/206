"""End-to-end tests through Game.event, including switching back to classic rules."""
import pygame as pg
import night as classic
from .night import (Night, ROOM, BED, CLOSET, RIGHT, OWN, DYUHA, HALL, WINDOW,
                    CEILING, SPOTS, LAST, INSPECTION, HOLD, CAMPAIGN, WINDOW_WARNING)


def verify_bonus(g, key, click, show):
    def release():
        g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(510,440)))

    def retry():
        g.start()
        key(pg.K_RETURN)
        assert g.mode=='play' and g.n is b.n and not b.held and b.place==ROOM
        assert b.opened_at is None and not b.travel
        return g.n

    # Start on the victory screen of night five.
    assert g.mode=='win' and g.chapter==4 and g.cfg['passed']==5
    wins=g.cfg['wins']
    custom=g.cfg['custom'][:]
    key(pg.K_RETURN)
    assert g.mode=='brief'
    show()
    key(pg.K_ESCAPE)
    assert g.mode=='menu' and not g.dev
    click(*g.positions()[1].center)
    assert g.mode=='brief'
    click(*g.positions()[0].center)
    assert g.mode=='intro' and g.chapter==5 and type(g.n) is Night
    b=g.bonus
    assert b and b.n is g.n and g.n.aggression==CAMPAIGN
    assert g.n.door==classic.door.NIGHTS[5]
    show()
    key(pg.K_RETURN)
    key(pg.K_2)
    g.update(.08)
    show()
    key(pg.K_ESCAPE)
    remaining=b.travel
    g.update(1)
    assert b.travel==remaining and b.n.time==.08
    click(*g.positions()[1].center)
    assert g.mode=='guide'
    show()
    key(pg.K_ESCAPE)
    key(pg.K_ESCAPE)
    g.update(.5)
    assert g.mode=='play' and b.place==CLOSET

    n=retry()
    click(1078,656)
    assert b.place==ROOM and not b.travel
    g.mouse=(245,565)
    assert b.nav()==OWN
    click(145,610)
    assert b.target==BED and b.rush.turn<0
    g.update(.55)
    assert b.place==BED
    n.stage[BED]=1
    click(510,440)
    assert b.held
    g.update(HOLD[BED]+.05)
    assert n.stage[BED]==0
    release()

    n=retry()
    key(pg.K_1)
    g.update(.9)
    n.stage[WINDOW]=LAST[WINDOW]
    n.due[WINDOW]=n.time+WINDOW_WARNING
    click(730,410)
    g.update(1.2)
    assert g.torch and n.final_stage(WINDOW) and not n.count[WINDOW]
    release()
    assert not g.torch
    for p,point in zip(SPOTS,((817,259),(1195,373),(1000,558),(350,602))):
        n=retry()
        n.spot=p
        n.stage[CLOSET]=0
        click(*point)
        g.update(.55)
        assert b.place==p
        if p in (CLOSET,RIGHT):
            # Same closed doors regardless of where Dyuha is.
            b.scene(p)
            found=pg.image.tobytes(g.s,'RGB')
            n.spot=OWN
            b.scene(p)
            assert pg.image.tobytes(g.s,'RGB')==found
            click(510,440)
            g.update(.45)
            assert b.door_fraction()==1 and not b.held and g.torch
            show()
            key(pg.K_SPACE)
            assert g.cabinet_shut and not g.torch and not b.door_fraction()
            release()
            click(510,440)
            assert not g.torch and not b.held
            key(pg.K_SPACE,pg.KEYUP)
            assert not g.cabinet_shut and not g.torch and b.door_fraction()==1
            release()
            key(pg.K_RIGHT)
            g.update(.4)
            key(pg.K_LEFT)
            g.update(.4)
            n.spot=p
            assert b.place==p and not b.door_fraction()
            click(510,440)
            g.update(.2)
            assert 0<b.door_fraction()<1
            show()
            g.update(.25)
            assert not b.held and n.hold[CLOSET]==0
            release()
        show()
        click(510,440)
        g.update(.8)
        release()
        g.update(.05)
        assert n.hold[CLOSET]==0
        click(510,440)
        g.update(2.69)
        assert n.spot==p and b.held and HOLD[CLOSET]==2.7
        show()
        g.update(.02)
        release()
        assert n.taken==p and n.count[CLOSET]==1 and not b.held
        show()

    n=retry()
    n.stage[HALL]=LAST[HALL]
    g.update(.1)
    if g.audio.ok:assert not pg.mixer.Channel(1).get_busy()
    key(pg.K_3)
    g.update(.7)
    if g.audio.ok:assert pg.mixer.Channel(1).get_busy()
    show()
    click(640,675)
    assert n.result==HALL and g.mode=='scare'
    n=retry()
    key(pg.K_3)
    g.update(.7)
    n.stage[HALL]=2
    click(123,671)
    assert n.hall_light and n.lit_stage==2 and n.stage[HALL]==0
    show()
    g.update(1)
    assert n.hall_light and n.count[HALL]==1
    release()
    assert not n.hall_light
    n.stage[HALL]=LAST[HALL]
    g.update(.05)
    key(pg.K_SPACE)
    click(1100,670)
    release()
    assert b.held and not n.hall_light and not b.travel
    g.update(.2)
    key(pg.K_SPACE,pg.KEYUP)
    g.update(.03)
    assert n.hold[HALL]==0 and n.inside is None and n.ready(HALL)
    key(pg.K_SPACE)
    g.update(n.door.hold+.01)
    assert n.count[HALL]==2 and not n.ready(HALL)
    if g.audio.ok:assert not pg.mixer.Channel(1).get_busy()
    key(pg.K_SPACE,pg.KEYUP)
    key(pg.K_DOWN)
    g.update(.55)
    click(1195,373)
    g.update(.55)
    key(pg.K_h)
    assert b.place==RIGHT and not b.travel

    for i in (BED,CLOSET,HALL,WINDOW):
        n=retry()
        n.stage[i]=LAST[i]
        n.due[i]=.02
        if i==CLOSET:n.spot=RIGHT
        g.update(.03)
        assert n.result==i and g.mode=='scare'
        show()
        g.update(2)
        assert g.mode=='lost'
        show()
        key(pg.K_RETURN)
        assert g.mode=='intro' and g.bonus is b and not g.n.result

    for level in range(3):
        n=Night(level,seed=77,aggression=(0,0,0,20))
        for stage in range(1,LAST[WINDOW]+1):
            n.tick(n.due[WINDOW]-n.time+.001)
            if stage!=LAST[WINDOW]:assert not n.events
        assert [event[1] for event in n.events]==['creak']
        assert abs(n.due[WINDOW]-n.time-2.5)<.0001
        n.tick(2.49)
        assert n.result is None
        n.tick(.02)
        assert n.result==WINDOW
        g.cfg['level']=level
        n=retry()
        key(pg.K_1)
        n.stage[WINDOW]=LAST[WINDOW]-1
        n.due[WINDOW]=.02
        g.update(.03)
        g.event(pg.event.Event(pg.KEYDOWN,key=pg.K_UNKNOWN,scancode=pg.KSCAN_S))
        g.update(.1)
        assert n.inside==WINDOW and b.target==CEILING
        g.update(1.4)
        show()
        g.update(INSPECTION-1.35)
        assert n.count[WINDOW]==1 and b.target==ROOM
        retry()
        g.n.rng.seed(12+level)
        play_bonus(g,key,click)
        assert g.mode=='win' and all(g.n.count) and g.cfg['passed']==5
        assert g.cfg['bonus_won'] and g.cfg['wins']==wins+level+1
        show()
    assert g.cfg['custom']==custom
    key(pg.K_ESCAPE)
    assert g.mode=='menu' and g.bonus is None
    for custom_mode in (True,False):
        click(*g.positions()[2 if custom_mode else 0].center)
        if custom_mode:
            g.cfg['custom']=[20]*4
            click(159,526)
        else:
            assert g.mode=='confirm'
            click(*g.positions()[0].center)
            assert g.cfg['passed']==0 and not g.cfg['bonus_won']
            key(pg.K_RETURN)
            g.n.time=g.n.duration-.01
            g.update(.05)
            key(pg.K_RETURN)
            assert g.chapter==1
        key(pg.K_RETURN)
        assert type(g.n) is classic.Night and g.bonus is None
        key(pg.K_s)
        key(pg.K_h)
        assert not g.travel and g.place==ROOM
        key(pg.K_1)
        g.update(.9)
        g.n.stage[WINDOW]=LAST[WINDOW]
        click(740,400)
        g.update(classic.HOLD[WINDOW]+.01)
        release()
        assert g.n.count[WINDOW]==1
        key(pg.K_3)
        g.update(.8)
        g.n.stage[HALL]=LAST[HALL]
        click(640,675)
        assert g.mode=='scare' and g.n.result==HALL
        g.update(2)
        key(pg.K_ESCAPE)
    print('Bonus checks passed, including returning to custom and campaign rules')


def play_bonus(g,key,click):
    """Use player controls for a complete sixth night at the selected difficulty."""
    n,b=g.n,g.bonus
    for frame in range(6500):
        if g.mode!='play':break
        if not b.travel and n.final_stage(WINDOW) and b.place!=CEILING:
            key(pg.K_s)
        if not b.travel and not b.held and n.inside is None:
            targets={BED:BED,HALL:HALL,CLOSET:n.spot,WINDOW:CEILING}
            danger=[i for i in (BED,HALL) if n.ready(i)]
            if n.spot is not None:danger.append(CLOSET)
            if n.final_stage(WINDOW):danger.append(WINDOW)
            if not danger and n.stage[HALL]>0:danger.append(HALL)
            target=targets[min(danger,key=lambda i:n.due[i])] if danger else ROOM
            if target==b.place:
                if target in (CLOSET,RIGHT):
                    if not g.torch:click(640,360)
                    elif b.door_fraction()==1:
                        g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(640,360)))
                        click(640,360)
                elif n.ready(target):key(pg.K_SPACE)
                elif target==HALL:
                    click(640,360)
                    g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(640,360)))
            elif target==ROOM:key(pg.K_DOWN)
            elif target in (BED,HALL,CLOSET):key({BED:pg.K_4,HALL:pg.K_3,CLOSET:pg.K_2}[target])
            elif target in SPOTS:
                if b.place==ROOM:click(*{RIGHT:(1195,373),OWN:(350,602),DYUHA:(1000,558)}[target])
                elif b.place in SPOTS:key(pg.K_RIGHT if b.adjacent(1)==target else pg.K_LEFT)
                else:key(pg.K_DOWN)
        g.update(.05)
        if b.held and not n.ready(b.place):key(pg.K_SPACE,pg.KEYUP)
    print('Bonus',n.level,n.count,n.result,n.time)


def verify_preview(g):
    assert g.preview and g.mode=='brief'
    before=dict(g.cfg)
    g.render()
    for _ in range(2):
        g.event(pg.event.Event(pg.KEYDOWN,key=pg.K_RETURN))
    assert g.mode=='play' and g.bonus and type(g.n) is Night
    g.update(.1)
    g.render()
    g.n.time=g.n.duration-.01
    g.update(.05)
    assert g.mode=='win' and g.cfg==before
    g.event(pg.event.Event(pg.KEYDOWN,key=pg.K_ESCAPE))
    assert not g.alive
    print('Preview passed, progression unchanged')
