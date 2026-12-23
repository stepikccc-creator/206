"""Smoke and gameplay tests, available in the packaged game with --check."""
from night import *
import pygame as pg
def verify(g):
    dt=.05
    def key(k,typ=pg.KEYDOWN):g.event(pg.event.Event(typ,key=k))
    def click(x,y):g.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=(x,y)))
    def show():
        pg.event.pump()
        g.render()
        g.present()
    for mode in ('menu','guide','config'):
        g.select(mode)
        g.update(1)
        show()
    g.select('menu')
    g.update(8)
    show()
    click(159,368)
    assert g.mode=='nights'
    click(159,298)
    assert g.mode=='nights'
    click(159,222)
    assert g.mode=='intro'
    show()
    key(pg.K_RETURN)
    key(pg.K_ESCAPE)
    assert g.mode=='pause'
    t=g.n.time
    g.update(5)
    assert t==g.n.time
    key(pg.K_ESCAPE)
    for i,pt in zip(ORDER,((320,164),(817,259),(1106,271),(1078,656))):
        g.n=Night()
        click(*pt)
        for k in range(26):
            g.update(dt)
            if k in (3,12,25):show()
        assert g.place==i
        g.n.stage[i]=LAST[i]
        g.n.due[i]=g.n.time+9
        show()
        click(415,310)
        g.update(.1)
        show()
        g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(415,310)))
        g.n.due[i]=g.n.time+.01
        g.update(dt)
        assert g.mode=='scare' and g.n.result==i
        show()
        g.update(2)
        assert g.mode=='lost'
        show()
        key(pg.K_RETURN)
        key(pg.K_RETURN)
    def at_door(stage):
        g.start()
        key(pg.K_RETURN)
        key(pg.K_3)
        g.update(1)
        assert g.place==HALL and not g.n.hall_light
        g.n.stage[HALL]=stage
        g.n.due[HALL]=g.n.time+8
        g.update(dt)
        show()
    for stage in range(5):
        at_door(stage)
        g.scene(HALL)
        assert pg.transform.average_color(g.s,(0,0,980,720))[:3]==(0,0,0)
        assert 3<max(pg.transform.average_color(g.s,(985,480,100,120))[:3])<30
        if stage<4:
            key(pg.K_f)
            assert g.n.hall_light and g.mode=='play'
            g.scene(HALL)
            assert max(pg.transform.average_color(g.s)[:3])>5
            show()
            click(123,671)
            assert not g.n.hall_light
        key(pg.K_SPACE)
        key(pg.K_f)
        assert not g.n.hall_light
        for _ in range(44):g.update(dt)
        assert g.mode=='play' and g.n.count[HALL]==int(stage>=2)
        assert g.n.stage[HALL]==(0 if stage>=2 else stage)
        if g.audio.ok:assert not pg.mixer.Channel(1).get_busy()
        key(pg.K_SPACE,pg.KEYUP)
    at_door(3)
    key(pg.K_f)
    key(pg.K_DOWN)
    g.update(1)
    key(pg.K_3)
    g.update(1)
    assert not g.n.hall_light
    key(pg.K_f)
    g.n.due[HALL]=g.n.time+.01
    g.update(dt)
    assert g.n.stage[HALL]==4 and not g.n.hall_light and g.mode=='play'
    if g.audio.ok:assert pg.mixer.Channel(1).get_sound()==g.audio.bank['breath']
    show()
    key(pg.K_f)
    assert g.mode=='scare' and g.n.result==HALL
    show()
    at_door(4)
    click(123,671)
    assert g.mode=='scare' and g.n.result==HALL
    print('Hallway checks passed')
    for origin in range(5):
        for target in range(5):
            if origin==target:continue
            g.start()
            key(pg.K_RETURN)
            g.place=origin
            g.go(target)
            expected=.80 if target==WINDOW else .50 if ROOM in (origin,target) else .68
            assert g.travel==expected
            samples=[g.rush.motion(expected*(1-i/60),False)[1:] for i in range(61)]
            assert all(abs(x)<9 and abs(y)<=4.4 for x,y in samples)
            assert abs(samples[30][1]-4.4)<1e-6
            assert all(abs(x-a)<.7 and abs(y-b)<.3 for (x,y),(a,b) in zip(samples,samples[1:]))
            assert g.rush.motion(expected*.75,True)[1:]==(0.,0.)
            g.update(.1)
            show()
            remaining=g.travel
            key(pg.K_ESCAPE)
            g.update(1)
            assert g.travel==remaining and g.rush.next_step==1
            key(pg.K_ESCAPE)
            g.update(expected*.5-.1)
            show()
            assert g.travel>0 and pg.transform.average_color(g.s)[:3]==(0,0,0)
            while g.travel>.12:g.update(.077)
            show()
            while g.travel>0:g.update(.077)
            assert g.place==target and g.rush.next_step=={.50:3,.68:4,.80:5}[expected]
            assert not g.n.hall_light
    print('All 20 routes and mid-run pauses passed')
    g.select('menu')
    click(159,418)
    assert g.mode=='custom'
    for i in range(4):click(460,222+i*76)
    click(1020,222)
    assert g.cfg['custom']==[20,0,0,0]
    click(159,526)
    assert g.chapter is None and g.n.aggression==(20,0,0,0)
    key(pg.K_RETURN)
    g.update(10)
    assert g.n.stage[0]>0 and g.n.stage[1:]==[-1,0,0]
    g.n.time=g.n.duration-.01
    g.update(dt)
    assert g.mode=='win' and g.cfg['passed']==0
    for level in range(3):
        g.cfg['level']=level
        g.cfg['passed']=0
        g.chapter=0
        g.start()
        for chapter in range(5):
            assert g.chapter==chapter and g.n.aggression==CAMPAIGN[chapter]
            g.n.rng.seed(12+level)
            play_night(g,dt,key,show)
            assert g.cfg['passed']==chapter+1
            if chapter<4:key(pg.K_RETURN)
    from bonus.checks import verify_bonus
    verify_bonus(g,key,click,show)
    g.select('menu')
    click(162,573)
    assert not g.alive

def play_night(g,dt,key,show):
        n=g.n
        g.update(4)
        delay=0
        for frame in range(6500):
            if g.mode!='play':break
            if frame%500==0:show()
            if delay>0:delay-=dt
            elif not g.travel:
                if g.place==ROOM:
                    danger=[i for i in ORDER if n.ready(i)]
                    if danger:
                        i=min(danger,key=lambda j:(-n.stage[j],n.due[j]))
                        key(pg.K_1+ORDER.index(i))
                        delay=.25
                elif n.ready(g.place):
                    if g.place==WINDOW:
                        key(pg.K_SPACE)
                        key(pg.K_SPACE,pg.KEYUP)
                        delay=.15
                    elif not g.held:key(pg.K_SPACE)
                else:
                    key(pg.K_SPACE,pg.KEYUP)
                    key(pg.K_DOWN)
                    delay=.12
            g.update(dt)
        print(n.level,g.chapter,n.count,n.result,n.time)
        assert g.mode=='win' and all(bool(c)==bool(v) for c,v in zip(n.count,n.aggression))
        show()
if __name__=='__main__':
    from game import Game
    verify(Game(True))
    pg.quit()
