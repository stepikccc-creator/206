"""Render the game's original mono sound bank. Only needed to change the sounds."""
from pathlib import Path
import numpy as np
import wave
out=Path(__file__).parent/'sound'
out.mkdir(exist_ok=True)
R=32000
rng=np.random.default_rng(864)
def start(n):
    global t
    t=np.arange(int(n*R))/R
def sin(f):
    return np.sin(2*np.pi*t*f)
def osc(freq):
    return np.sin((2*np.pi/R)*np.cumsum(freq+0*t))
def wind(f):
    stride=max(1,int(R/f))
    x=np.arange(0,len(t)+stride,stride)
    return np.interp(t*R,x,rng.normal(size=len(x)))
def peak(p,w):return np.exp(-((t-p)/w)**2)
def strike(p,decay):
    x=np.clip(t-p,0,None)
    return (1-np.exp(-x*900))*np.exp(-decay*x)
def save(name,y,v=.65,tail=.04,echo=0):
    if echo:
        for i,s in enumerate([.043,.089,.129,.232,.287]):
            k=int(R*s)
            y[k:]+=y[:-k].copy()*echo/(1+i*.36)
    y*=np.clip(t*500,0,1)*np.clip((t[-1]-t)/tail,0,1)
    y=np.tanh(y/(np.std(y)*4+.00001))
    with wave.open(str(out/(name+'.wav')),'wb') as f:
        f.setparams((1,2,R,0,'NONE',''))
        f.writeframes((y*v*32760).astype('<i2').tobytes())
for menu in (True,False):
    start(16)
    y=(.38*sin(50)+.13*sin(100)+.04*sin(200)+.22*wind(290)+.07*wind(2200))*(1+.32*sin(.25))
    y+=(.55*sin(60)+.39*sin(60.25)+.12*sin(119.75))*(1+.3*sin(.125))
    y+=(sin(179.5)+sin(184)+.7*sin(272))*peak(8,3)*.07
    if menu:
        y+=.22*wind(15900)+.6*osc(45+sin(.1875)*1.6)+.14*sin(120.5)
        for i,f in enumerate([246,233,165,164,123]):
            y+=strike(i*2.6+.1,.82)*(.55*sin(f)+.38*sin(f*.993)+.19*sin(f*2.01)+.06*sin(f*4.32))
    save('tape' if menu else 'air',y,.23 if menu else .14,.05)
start(.28)
save('click',strike(.002,61)*(wind(5400)+sin(1200))+strike(.063,67)*(wind(6300)+sin(840)),.28)
save('tick',strike(.003,42)*(wind(2600)+sin(245)),.16)
start(.75)
save('static',wind(16000)*(.3+peak(.045,.03)+peak(.25,.04)+peak(.41,.013))+.34*np.sign(sin(68)),.34,.16)
save('heart',(.9*strike(.01,16)+.53*strike(.22,20))*(osc(70+30*peak(.03,.03))+.16*wind(154)),.47)
start(1.5)
save('slam',strike(.008,13)*(wind(820)+wind(102)+sin(84)+.3*wind(7000))+strike(.08,5)*(sin(57)+.3*sin(124)),.64,.3,.44)
save('knock',sum(strike(p,19)*(sin(93)+.55*sin(199)+.2*wind(2200)+.72*wind(236)) for p in [.02,.265,.61]),.5,.1,.39)
save('step',strike(.01,11)*(.8*wind(232)+.25*wind(1800)+.8*sin(84))+.29*peak(.138,.067)*wind(2800),.38,.2,.26)
save('run',sum(strike(p,17)*(wind(273)+.25*wind(2300)+sin(f)) for p,f in zip([.015,.15,.29,.45,.56],[119,87,114,80,61])),.42,.24,.31)
save('rustle',(peak(.23,.2)+peak(.74,.24))*(.48*wind(5400)+wind(760))*(1+.19*sin(14))+.7*strike(.34,9)*sin(89),.24)
save('breath',(peak(.32,.23)+peak(1.08,.27))*(wind(740)+.4*wind(1760)+.44*osc(117+10*sin(1.1))),.28,.19,.3)
save('wood',(.32*wind(490)+.4*wind(1250)+osc(164+30*sin(1.7)+11*sin(23)))*(peak(.28,.2)+.5*peak(.68,.1))+.7*strike(.76,18)*sin(84),.36,.1,.28)
start(2)
f=690+198*sin(.72)+71*sin(1.8)+31*sin(24)+wind(80)*14
save('creak',(.7*osc(f)+.44*osc(f*1.53)+.15*osc(f*2.3)+.4*wind(1640))*(.64*peak(.24,.18)+peak(.94,.32))*(.7+.3*sin(17))+.49*strike(1.37,12)*wind(230),.35,.2,.37)
save('glass',sum(strike(p,11)*(sin(1260)+sin(1276)+.37*sin(2540)+.56*wind(2800)+sin(331)) for p in [.02,.194,.551]),.33,.2,.34)
save('low',osc(53+42*np.exp(-6*t))*strike(.021,1.9)+.24*wind(280)*peak(.22,.2),.57,.35,.23)
for i,f in enumerate((255,325,199,390)):
    start(1.48)
    b=f*(.78+.38*peak(.23,.17)+.13*sin(4)+.04*sin(33)-t*.13)+wind(133)*9
    y=sum((1/n**.65)*osc(b*n) for n in range(1,13))
    y=np.tanh(2.5*y)+.35*wind(8200)+.54*osc(b*.496)+.85*osc(62+94*np.exp(-t*9))
    save('fear'+str(i),y*(.7+peak(.12,.12)+.54*peak(.59,.25)),.83,.56,.34)
start(8)
y=.15*wind(260)+.08*wind(4800)
for i,f in enumerate([329.63,493.88,587.33,739.99,659.25]):
    y+=strike(.02+i*.52,.91)*(sin(f)+.75*sin(f*.998)+.3*sin(f*2.02))
for p in (2,3.8,4.2,5.5,6.7):
    y+=peak(p,.082)*osc(2510+sin(5)*480)*.32
save('dawn',y,.35,1,.29)

# Soft soles rolling onto linoleum, with a gradual attack and a short tail.
def sole(p,rise,fall):
    x=np.maximum(t-p,0)
    return (1-np.exp(-x/rise))**2*np.exp(-x/fall)

def softened(y,sigma):
    x=np.arange(-4*sigma,4*sigma+1)
    k=np.exp(-.5*(x/sigma)**2)
    return np.convolve(y,k/k.sum(),mode='same')

for i in range(4):
    start(.285)
    heel=sole(.002,.011,.036)
    toe=sole(.033+.004*(i%2),.014,.028)
    pitch=(82,75,79,72)[i]
    thud=osc(pitch+23*np.exp(-32*t))
    tread=wind(680)+.18*wind(2150)+.05*wind(7500)
    floor=heel*(.92*thud+.78*wind(195)+.39*tread)+toe*(.26*thud+.56*tread)
    scuff=peak(.093+.005*i,.034)*(wind(950)+.1*wind(5100))
    step=floor+.082*scuff
    step=softened(step,5)-softened(step,108)
    save('stride'+str(i),step,.245,.09,.045)
start(.51)
save('swish',(.63*wind(240)+.29*wind(1120)+.09*wind(4900))*
     (peak(.115,.075)+.47*peak(.304,.105)),.14,.11)
