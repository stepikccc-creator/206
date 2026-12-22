from game import *
(ROOT/'check').mkdir(exist_ok=True)
g=Game(True)
g.audio.volume(0)
g.t=1
def save(name):
    g.render()
    pg.image.save(g.s,ROOT/'check'/(name+'.png'))
    pg.image.save(scaled(g.s,(896,504)),ROOT/'check'/(name+'.jpg'))
save('menu')
for name in ['config','guide']:
    g.select(name)
    save(name)
g.start()
g.select('play')
g.n.time=3
save('room')
for i,name in enumerate(('bed','closet','hall','window')):
    g.place=i
    g.n.stage[i]=2
    save(name)
for name in ['lost','win']:
    g.select(name)
    g.n.result=1
    g.t+=1
    save(name)
pg.quit()
