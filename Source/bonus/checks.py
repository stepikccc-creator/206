"""End-to-end tests through Game.event, including switching back to classic rules."""
import pygame as pg
import night as classic
from .night import (Night, ROOM, BED, CLOSET, RIGHT, OWN, DYUHA, HALL, WINDOW,
                    HIDE, CEILING, SPOTS, LAST, AIR, INSPECTION, HOLD, CAMPAIGN)


def verify_bonus(g, key, click, show):
    def release():
        g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(510,440)))

    def retry():
        g.start()
        key(pg.K_RETURN)
        assert g.mode=='play' and g.n is b.n and not b.held and b.place==ROOM
        assert b.opened_at is None and not b.travel and g.n.air==AIR
        return g.n

    # Start on the victory screen of night five.
    assert g.mode=='win' and g.chapter==4 and g.cfg['passed']==5
    wins=g.cfg['wins']
    custom=g.cfg['custom'][:]
    key(pg.K_RETURN)
    assert g.mode=='brief'
    show()
    key(pg.K_ESCAPE)
    assert g.mode=='nights' and g.idx==5
    g.cfg['passed']=4
    click(*g.positions()[5].center)
    key(pg.K_RETURN)
    assert g.mode=='nights' and g.bonus is None
    show()
    g.cfg['passed']=5
    click(*g.positions()[5].center)
    assert g.mode=='brief'
    click(*g.positions()[0].center)
    assert g.mode=='intro' and g.chapter==5 and type(g.n) is Night
    b=g.bonus
    assert b and b.n is g.n and g.n.aggression==CAMPAIGN[-1]
    if g.audio.ok:assert 'door_open' in g.audio.bank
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
            assert b.door_fraction()==1 and not b.held
            show()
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

    for early in (True,False):
        n=retry()
        key(pg.K_3)
        g.update(.7)
        n.stage[HALL]=LAST[HALL]
        key(pg.K_f)
        assert n.hall_light and n.result is None
        click(480,343)
        g.update(.2)
        release()
        g.update(.03)
        assert n.inside==HALL and abs(n.check_at-n.time-3.1)<.00001
        assert any('замок' in cue[2] for cue in b.cues)
        key(pg.K_h)
        assert b.place==HALL and not b.travel
        key(pg.K_DOWN)
        g.update(.55)
        click(1195,373)
        key(pg.K_h)
        g.update(.55)
        assert b.place==RIGHT and not b.travel
        g.event(pg.event.Event(pg.KEYDOWN,key=pg.K_UNKNOWN,scancode=pg.KSCAN_H))
        g.update(.35)
        assert b.place==HIDE and n.air<AIR and AIR==7
        g.update(1.7)
        show()
        if early:
            key(pg.K_DOWN)
            g.update(.35)
            assert n.result==HALL and g.mode=='scare'
        else:
            g.update(3.6)
            assert n.count[HALL]==1 and n.inside is None
            g.update(1.4)
            assert b.target==ROOM and b.travel

    for i in (BED,CLOSET,HALL,WINDOW):
        n=retry()
        n.stage[i]=LAST[i]
        n.due[i]=.02
        if i==CLOSET:n.spot=RIGHT
        g.update(.03)
        if i==HALL:g.update(3.2)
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
    assert g.mode=='menu' and g.bonus is None and 'door_open' not in g.audio.bank
    for custom_mode in (True,False):
        click(159,418 if custom_mode else 368)
        if custom_mode:
            g.cfg['custom']=[20]*4
            click(159,526)
        else:click(*g.positions()[4].center)
        key(pg.K_RETURN)
        assert type(g.n) is classic.Night and g.bonus is None
        key(pg.K_s)
        key(pg.K_h)
        assert not g.travel and g.place==ROOM
        key(pg.K_1)
        g.update(.9)
        g.n.stage[WINDOW]=LAST[WINDOW]
        for _ in range(4):
            key(pg.K_SPACE)
            key(pg.K_SPACE,pg.KEYUP)
            g.update(.1)
        assert g.n.count[WINDOW]==1
        key(pg.K_3)
        g.update(.8)
        g.n.stage[HALL]=LAST[HALL]
        key(pg.K_f)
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
        if not b.travel and n.inside==HALL:
            if b.place==ROOM:click(1195,373)
            elif b.place==RIGHT:key(pg.K_h)
            elif b.place!=HIDE:key(pg.K_DOWN)
        if not b.travel and not b.held and n.inside is None:
            targets={BED:BED,HALL:HALL,CLOSET:n.spot,WINDOW:CEILING}
            danger=[i for i in (BED,HALL) if n.ready(i)]
            if n.spot is not None:danger.append(CLOSET)
            if n.final_stage(WINDOW):danger.append(WINDOW)
            target=targets[min(danger,key=lambda i:n.due[i])] if danger else ROOM
            if target==b.place:
                if n.ready(target):key(pg.K_SPACE)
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
