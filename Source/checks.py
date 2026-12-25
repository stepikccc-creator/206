"""Smoke and gameplay tests, available in the packaged game with --check."""
from night import *
import pygame as pg
def verify(g):
    from bonus.night import Night as BonusNight
    for rules in (Night,BonusNight):
        for level in range(3):
            timer=rules(level)
            for hour in range(7):
                timer.time=timer.duration*hour/6
                assert timer.clock()==f'{hour or 12} AM'
                if hour<6:
                    timer.time+=timer.duration/6-.001
                    assert timer.clock()==f'{hour or 12} AM'
    dt=.05
    def key(k,typ=pg.KEYDOWN):g.event(pg.event.Event(typ,key=k))
    def click(x,y):g.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=(x,y)))
    def move(y):g.event(pg.event.Event(pg.MOUSEMOTION,pos=(640,y),buttons=(0,0,0)))
    def release():g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(640,360)))
    def show():
        pg.event.pump()
        if g.mode=='play':
            labels=[]
            draw=g.text
            def record(label,*args,**kwargs):
                labels.append(label)
                return draw(label,*args,**kwargs)
            g.text=record
            try:g.render()
            finally:g.text=draw
            if (g.bonus or g).travel:assert not labels
            else:
                night='Своя ночь' if g.chapter is None else f'Ночь {g.chapter+1}'
                assert labels[:2]==[g.n.clock(),night]
                if g.chapter==0 and g.show_tips:
                    assert len(labels)==4 and 'ЛКМ' in labels[2] and 'Скрыть' in labels[3]
                else:assert len(labels)==2
        else:g.render()
        g.present()
    for mode in ('menu','guide','config'):
        g.select(mode)
        g.update(1)
        show()
    g.select('menu')
    g.update(8)
    show()
    def choose(i):click(*g.positions()[i].center)
    choose(1)
    assert g.mode=='menu' and not g.cfg['started']
    key(pg.K_DOWN)
    assert g.idx==2
    key(pg.K_UP)
    assert g.idx==0
    choose(6)
    assert g.dev and len(g.positions())==13
    show()
    before=g.cfg.copy()
    for i in range(6):
        choose(7+i)
        if i==5:choose(0)
        assert g.mode=='intro' and g.chapter==i
        key(pg.K_RETURN)
        if i==5:
            b=g.bonus
            assert len(b.room_markers)==7
            for x,y,place in b.room_markers:
                g.mouse=(x,y)
                assert b.nav()==place
            g.n.stage[WINDOW]=3
            def window_pixels():
                b.dev_window()
                return pg.image.tobytes(g.s,'RGB')
            empty=pg.image.tobytes(g.frames[WINDOW][0],'RGB')
            assert window_pixels()==empty
            g.torch=True
            g.mouse=(0,360)
            assert window_pixels()==empty
            g.mouse=(920,360)
            assert window_pixels()!=empty
            g.torch=False
            g.n.stage[WINDOW]=0
            assert not g.audio.ok or 'window_hinge' in g.audio.bank
        show()
        key(pg.K_x)
        assert g.show_tips==(i!=0)
        show()
        if i==0:
            g.event(pg.event.Event(pg.KEYDOWN,key=pg.K_x,repeat=True))
            assert not g.show_tips
            g.event(pg.event.Event(pg.KEYDOWN,key=ord('ч'),scancode=pg.KSCAN_X))
            assert g.show_tips
        if i in (0,5):
            scene=g.bonus or g
            click(145,599)
            move(704)  # Running past the bottom edge should not cause a return.
            g.update(.8)
            move(709)
            assert scene.place==BED and not scene.travel
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=3,pos=(640,360)))
            assert not scene.travel
            move(360)
            click(640,360)
            move(710)
            assert scene.held and not scene.travel
            release()
            move(719)
            assert not scene.travel
            move(550)
            move(645)
            assert not scene.travel
            move(700)
            assert scene.travel and scene.target==ROOM
            g.update(.8)
            assert scene.place==ROOM
        g.n.time=g.n.duration-.01
        g.update(dt)
        assert g.mode=='win' and g.cfg==before
        key(pg.K_ESCAPE)
    choose(6)
    assert not g.dev
    choose(0)
    assert g.mode=='intro' and g.chapter==0 and g.cfg['started']
    g.select('menu')
    choose(0)
    assert g.mode=='confirm' and g.idx==1
    show()
    key(pg.K_RETURN)
    assert g.mode=='menu'
    choose(1)
    assert g.mode=='intro' and g.chapter==0
    show()
    key(pg.K_RETURN)
    key(pg.K_ESCAPE)
    assert g.mode=='pause'
    t=g.n.time
    g.update(5)
    assert t==g.n.time
    key(pg.K_ESCAPE)
    click(1078,656)
    assert g.place==ROOM and not g.travel
    for i,pt in zip(ORDER,((310,235),(815,276),(1094,277),(145,599))):
        g.n=Night()
        click(*pt)
        for k in range(26):
            g.update(dt)
            if k in (3,12,25):show()
        assert g.place==i
        g.n.stage[i]=LAST[i]
        g.n.due[i]=g.n.time+9
        show()
        if i==HALL:key(pg.K_SPACE)
        else:click(415,310)
        g.update(.1)
        show()
        if i==HALL:key(pg.K_SPACE,pg.KEYUP)
        else:release()
        g.n.due[i]=g.n.time+.01
        g.update(dt)
        if i==CLOSET:
            assert g.mode=='play'
            key(pg.K_DOWN)
            g.update(dt)
        assert g.mode=='scare' and g.n.result==i
        show()
        g.update(2)
        assert g.mode=='lost'
        show()
        key(pg.K_RETURN)
        key(pg.K_RETURN)
    # A window requires sustained light. The closet only responds to closing.
    g.start()
    key(pg.K_RETURN)
    g.n=Night()
    n=g.n
    n.due=[200]*4
    key(pg.K_1)
    g.update(.9)
    n.stage[WINDOW]=2
    for _ in range(4):
        click(780,410)
        g.update(.15)
        release()
    assert not g.torch and not n.count[WINDOW] and not n.hold[WINDOW]
    key(pg.K_SPACE)
    g.update(1.1)
    key(pg.K_SPACE,pg.KEYUP)
    assert not g.torch and not n.count[WINDOW]
    click(780,410)
    g.update(.6)
    assert g.torch and not n.count[WINDOW]
    key(pg.K_ESCAPE)
    assert not g.torch and not n.hold[WINDOW]
    key(pg.K_ESCAPE)
    click(780,410)
    g.update(HOLD[WINDOW]+.01)
    assert g.torch and n.count[WINDOW]==1 and n.stage[WINDOW]==0
    key(pg.K_2)
    assert not g.torch
    release()
    g.update(.8)
    n.due[CLOSET]=n.time+.01
    g.update(.02)
    assert n.stage[CLOSET]==LAST[CLOSET] and n.enter==n.time
    click(640,330)
    g.update(HOLD[CLOSET]+.1)
    assert g.torch and not g.cabinet_shut and not n.count[CLOSET]
    key(pg.K_SPACE)
    release()
    g.update(.6)
    assert not g.torch and g.cabinet_shut and n.hold[CLOSET]>.5
    click(640,330)
    assert not g.torch
    key(pg.K_SPACE,pg.KEYUP)
    assert not g.torch and not g.cabinet_shut and not n.hold[CLOSET]
    release()
    key(pg.K_SPACE)
    g.update(HOLD[CLOSET]+.01)
    assert n.stage[CLOSET]==2 and g.cabinet_shut
    key(pg.K_SPACE,pg.KEYUP)
    click(640,330)
    g.update(.15)
    assert n.stage[CLOSET]==2 and g.torch
    release()
    key(pg.K_SPACE)
    g.update(HOLD[CLOSET]+.01)
    assert n.stage[CLOSET]==1
    g.update(HOLD[CLOSET])
    assert n.stage[CLOSET]==0 and n.count[CLOSET]==1 and g.cabinet_shut
    key(pg.K_SPACE,pg.KEYUP)
    g.update(n.due[CLOSET]-n.time+.01)
    assert n.stage[CLOSET]==1
    key(pg.K_SPACE)
    key(pg.K_DOWN)
    assert not g.cabinet_shut and not g.torch
    key(pg.K_SPACE,pg.KEYUP)
    print('Window torch and closet controls passed')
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
        if g.audio.ok:assert pg.mixer.Channel(1).get_busy()==(stage==4)
        if stage<4:
            key(pg.K_SPACE)
            g.update(3)
            key(pg.K_SPACE,pg.KEYUP)
            assert g.n.count[HALL]==0 and g.n.stage[HALL]==stage
            key(pg.K_f)
            assert not g.n.hall_light
            click(640,683)
            assert g.n.lit_stage==stage and g.n.stage[HALL]==0
            assert g.n.count[HALL]==int(stage>0)
            assert g.n.hall_light and g.mode=='play'
            g.scene(HALL)
            assert max(pg.transform.average_color(g.s)[:3])>5
            show()
            g.update(1)
            assert g.n.hall_light
            release()
            assert not g.n.hall_light
        key(pg.K_SPACE)
        click(44,46)
        release()
        assert not g.n.hall_light and g.held and g.mode=='play'
        for _ in range(48):g.update(dt)
        assert g.mode=='play' and g.n.count[HALL]==int(stage>0)
        assert g.n.stage[HALL]==0
        if g.audio.ok:assert not pg.mixer.Channel(1).get_busy()
        key(pg.K_SPACE,pg.KEYUP)
    at_door(0)
    click(640,360)
    g.n.due[HALL]=g.n.time+.01
    g.update(dt)
    assert g.n.hall_light and g.n.count[HALL]==1 and g.n.stage[HALL]==0
    g.event(pg.event.Event(pg.WINDOWFOCUSLOST))
    assert g.mode=='pause' and not g.n.hall_light
    release()
    at_door(3)
    click(640,360)
    key(pg.K_SPACE)
    assert g.held and not g.n.hall_light
    key(pg.K_SPACE,pg.KEYUP)
    assert not g.held and not g.n.hall_light
    release()
    click(640,360)
    key(pg.K_ESCAPE)
    assert not g.n.hall_light and g.mode=='pause'
    key(pg.K_ESCAPE)
    release()
    click(640,360)
    key(pg.K_DOWN)
    g.update(1)
    key(pg.K_3)
    g.update(1)
    assert not g.n.hall_light
    g.n.stage[HALL]=3
    key(pg.K_SPACE)
    g.n.due[HALL]=g.n.time+.01
    g.update(dt)
    assert g.n.stage[HALL]==4 and not g.n.hall_light and g.mode=='play' and g.held
    key(pg.K_SPACE,pg.KEYUP)
    key(pg.K_SPACE)
    g.update(.4)
    key(pg.K_SPACE,pg.KEYUP)
    assert g.n.hold[HALL]==0 and g.n.ready(HALL)
    key(pg.K_ESCAPE)
    if g.audio.ok:assert not pg.mixer.Channel(1).get_busy()
    key(pg.K_ESCAPE)
    g.update(dt)
    if g.audio.ok:assert pg.mixer.Channel(1).get_sound()==g.audio.bank['breath']
    show()
    click(500,360)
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
    choose(2)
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
            assert g.n.door==door.NIGHTS[chapter]
            g.n.rng.seed(12+level)
            play_night(g,dt,key,show)
            assert g.cfg['passed']==chapter+1
            if chapter<4:key(pg.K_RETURN)
    from bonus.checks import verify_bonus
    verify_bonus(g,key,click,show)
    g.select('menu')
    choose(5)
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
                    danger=[i for i in ORDER if n.ready(i) and (i!=CLOSET or n.final_stage(i))]
                    if not danger and n.ready(CLOSET):danger.append(CLOSET)
                    if n.stage[HALL]>=2 and not danger:danger.append(HALL)
                    if danger:
                        i=min(danger,key=lambda j:(not n.final_stage(j),n.due[j]))
                        key(pg.K_1+ORDER.index(i))
                        delay=.25
                elif g.place==HALL and 0<n.stage[HALL]<LAST[HALL]:
                    g.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=(640,360)))
                    g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(640,360)))
                elif (g.place==CLOSET and not n.final_stage(CLOSET) and n.hold[CLOSET]<.1
                      and (n.final_stage(HALL) or n.stage[BED]>=2 or n.ready(WINDOW))):
                    # Leave a partly repelled opponent to deal with other threats.
                    key(pg.K_SPACE,pg.KEYUP)
                    key(pg.K_DOWN)
                elif n.ready(g.place):
                    if g.place==WINDOW:
                        if not g.torch:g.event(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=(780,410)))
                    elif not (g.held or g.cabinet_shut):key(pg.K_SPACE)
                else:
                    if g.torch:g.event(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(780,410)))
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
