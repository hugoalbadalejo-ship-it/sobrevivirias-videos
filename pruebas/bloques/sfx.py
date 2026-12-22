import numpy as np, subprocess
SR=44100; D=15.4; N=int(SR*D); rng=np.random.default_rng(4)
mix=np.zeros(N); bed=np.zeros(N); vo=np.zeros(N)
def add(b,x,t,g=1.):
    i=int(t*SR); x=x[:max(0,N-i)]; b[i:i+len(x)]+=x*g
T=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi):
    f=np.fft.rfft(x); q=np.fft.rfftfreq(len(x),1/SR)
    m=1/(1+(q/hi)**6)*(1-1/(1+(q/max(lo,1))**6)); return np.fft.irfft(f*m,len(x))
def norm(x): return x/np.abs(x).max()
def load(f):
    r=subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(r,np.float32).astype(float)
for f,t,end in[('1797932636',.2,None),('1797932640',3.5,None),('1797932643',9.95,3.72)]:
    x=load(f'audio/{f}.mp3').copy()
    if end: x=x[:int(end*SR)]; n=int(.12*SR); x[-n:]*=np.linspace(1,0,n)
    add(vo,x,t)
# cables
def twang(d=.7,b=310):
    t=T(d); return norm(sum(np.sin(2*np.pi*b*r*t*(1-.06*t))*np.exp(-t*(5+3*i)) for i,r in enumerate([1,2.76,5.4,8.9]))+band(rng.normal(size=len(t)),1500,9000)*np.exp(-t*40)*.8)
add(mix,twang(b=330),.32,.33); add(mix,twang(b=280),.66,.38); add(mix,twang(.9,190),1.0,.6)
# viento de caída
def wind(a,b,g):
    t=T(b-a); x=norm(band(rng.normal(size=len(t)),90,900)); hi=norm(band(rng.normal(size=len(t)),900,3500))
    k=t/(b-a); e=np.minimum(1,t/.4); w=(x+hi*.35*k)*e*(.45+.55*k)*(1+.2*np.sin(2*np.pi*7*t)); n=int(.02*SR); w[-n:]*=np.linspace(1,0,n); add(bed,w,a,g)
wind(1.0,8.78,.30); wind(9.85,13.75,.27)
t=T(8.78-1.0); add(bed,np.sin(2*np.pi*np.cumsum(46+22*t/t[-1])/SR)*np.minimum(1,t/1)*.8,1.0,.12)
t=T(3.9); add(bed,np.sin(2*np.pi*np.cumsum(46+24*t/t[-1])/SR)*np.minimum(1,t/.5),9.85,.10)
def whoosh(d=.45):
    t=T(d); return norm(band(rng.normal(size=len(t)),400,3800))*np.sin(np.pi*t/d)**2
for c in(1.75,3.32,9.7): add(mix,whoosh(),c,.3)
def pop(f=520):
    t=T(.14); return np.sin(2*np.pi*np.cumsum(f*(1+1.1*t/.14))/SR)*np.exp(-t*28)
for c,f in((3.52,480),(6.62,560),(8.1,640),(9.9,480),(12.05,600)): add(mix,pop(f),c,.35)
t=T(.5); add(mix,np.sin(2*np.pi*np.cumsum(170+330*(t/.5)+28*np.sin(2*np.pi*17*t))/SR)*np.exp(-t*5),3.82,.3) # boing
def boom():
    t=T(1.3); return norm(np.sin(2*np.pi*np.cumsum(38+95*np.exp(-t*16))/SR)*np.exp(-t*4.2)*1.3+band(rng.normal(size=len(t)),60,2600)*np.exp(-t*9)*.9)
add(mix,boom(),8.78,.95); add(mix,boom(),13.75,.85)
def clack(f):
    t=T(.09); return norm(np.sin(2*np.pi*f*t)*np.exp(-t*70)+.5*np.sin(2*np.pi*f*2.3*t)*np.exp(-t*110)+band(rng.normal(size=len(t)),1200,6000)*np.exp(-t*160)*.6)
for c in np.sort(rng.uniform(8.92,9.6,13)): add(mix,clack(rng.uniform(420,1150)),c,rng.uniform(.12,.3))
t=T(.42); add(mix,np.sign(np.sin(2*np.pi*135*t))*np.minimum(1,(.42-t)/.05)*.5,9.24,.2)
for i,f in enumerate((784,1047,1319)):
    t=T(.8); add(mix,(np.sin(2*np.pi*f*t)+.3*np.sin(2*np.pi*2*f*t))*np.exp(-t*5.5),14.27+i*.085,.2)
# ducking
env=np.convolve(np.abs(vo),np.ones(2205)/2205,'same'); duck=1-.5*np.clip(env/.05,0,1)
out=vo*1.0+bed*duck*.8+mix*(.55+.45*duck)
out=np.tanh(out*1.15); out[-int(.15*SR):]*=np.linspace(1,0,int(.15*SR))
(out.astype(np.float32)).tofile('mix.f32')
