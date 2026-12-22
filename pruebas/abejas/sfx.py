import numpy as np, subprocess, json
SR=44100; D=48.2; N=int(SR*D); rng=np.random.default_rng(7)
mix=np.zeros(N); bed=np.zeros(N); vo=np.zeros(N)
T0=[.15,3.45,9,17.85,23.2,27.75,35.1,41.3,44.4]
def add(b,x,t,g=1.):
    i=int(t*SR); x=x[:max(0,N-i)]; b[i:i+len(x)]+=x*g
T=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi):
    f=np.fft.rfft(x); q=np.fft.rfftfreq(len(x),1/SR); return np.fft.irfft(f/(1+(q/hi)**6)*(1-1/(1+(q/max(lo,1))**6)),len(x))
norm=lambda x:x/np.abs(x).max()
noise=lambda n,lo,hi:norm(band(rng.normal(size=n),lo,hi))
for i,t in enumerate(T0):
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f'audio/{i}.mp3','-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,np.float32).astype(float); add(vo,x,t)
def fade(x,a,b):
    n,m=int(a*SR),int(b*SR); x=x.copy(); x[:n]*=np.linspace(0,1,n); x[-m:]*=np.linspace(1,0,m); return x
def buzz(a,b,g0,g1=None,muf=False,seed=1):
    g1=g0 if g1 is None else g1; n=int((b-a)*SR); t=np.arange(n)/SR; r=np.random.default_rng(seed); x=np.zeros(n)
    for k in range(26):
        f=r.uniform(170,265); ph=np.cumsum(f*(1+.05*np.sin(2*np.pi*r.uniform(.4,2.2)*t+r.uniform(0,6))))/SR
        x+=(2*(ph%1)-1)*(.55+.45*np.sin(2*np.pi*r.uniform(.5,2.5)*t+r.uniform(0,6)))
    x=norm(band(x,110,420 if muf else 2300)); add(bed,fade(x,min(.35,(b-a)/4),min(.3,(b-a)/4))*np.linspace(g0,g1,n),a)
def pulse(a,b,bpm,g,f=55):
    s=60/bpm; c=a
    while c<b-.1:
        t=T(.32); add(bed,np.sin(2*np.pi*np.cumsum(f*(1+.6*np.exp(-t*30)))/SR)*np.exp(-t*11),c,g); c+=s/2
def pad(a,b,fr,g):
    t=T(b-a); add(bed,fade(sum(np.sin(2*np.pi*f*t+i)+.35*np.sin(2*np.pi*f*2*t) for i,f in enumerate(fr))/len(fr),.5,.5),a,g)
def whoosh(d=.45):
    t=T(d); return noise(len(t),400,3800)*np.sin(np.pi*t/d)**2
def pop(f=520):
    t=T(.14); return np.sin(2*np.pi*np.cumsum(f*(1+1.1*t/.14))/SR)*np.exp(-t*28)
def boom(d=1.2):
    t=T(d); return norm(np.sin(2*np.pi*np.cumsum(40+90*np.exp(-t*16))/SR)*np.exp(-t*5)+noise(len(t),80,2600)*np.exp(-t*9)*.9)
def splash(c,g):
    t=T(1.1); add(mix,noise(len(t),250,5000)*np.minimum(1,t/.02)*np.exp(-t*4.2),c,g); add(mix,boom(.6),c,g*.5)
def steps(a,b,per):
    for c in np.arange(a,b,per):
        t=T(.07); add(mix,noise(len(t),120,1400)*np.exp(-t*60),c,.13)
def ding(c):
    for i,f in enumerate((784,1047,1319)):
        t=T(.8); add(mix,(np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t))*np.exp(-t*5.5),c+i*.085,.17)
def bubs(a,b,n):
    for c in rng.uniform(a,b,n):
        t=T(.08); f=rng.uniform(280,760); add(mix,np.sin(2*np.pi*np.cumsum(f*(1+1.5*t/.08))/SR)*np.exp(-t*32),c,.1)
t=T(.16); add(mix,norm(np.sin(2*np.pi*150*t)*np.exp(-t*30)+noise(len(t),200,2500)*np.exp(-t*60)*.6),.62,.5)
t=T(.3); add(mix,norm(np.sin(2*np.pi*95*t)*np.exp(-t*16)+noise(len(t),300,1800)*np.exp(-t*30)*.7),1.12,.6)
buzz(1.35,3.4,.05,.42,seed=2); buzz(3.4,8.95,.16,.42,seed=3); buzz(8.95,17.7,.07,seed=4); buzz(19.85,24.5,.1,.17,True,5); buzz(24.5,27.62,.3,.5,seed=6)
buzz(27.62,32.4,.34,.3,seed=7); buzz(32.4,35,.13,.13,True,8); buzz(34.98,38.0,.3,.26,seed=9); buzz(38.0,39.45,.14,.14,True,10); buzz(39.45,41.2,.24,.34,seed=11); buzz(44.4,48,.035,seed=12)
t=T(.55); add(mix,(2*((np.cumsum(260+200*t/.55)/SR)%1)-1)*fade(np.ones(len(t)),.1,.02)*.5,3.78,.22)
t=T(.2); add(mix,np.sin(2*np.pi*np.cumsum(1250-2600*t)/SR)*np.exp(-t*14),4.32,.45)
pulse(3.5,8.8,110,.15); pulse(9,17.6,120,.16); pulse(20.3,25.7,96,.17); pulse(27.7,32.3,150,.24); pulse(35.1,37.4,140,.18)
pad(.2,1.4,(196,246.9,293.7),.07); pad(17.8,20.4,(130.8,164.8,196),.06); pad(35,41.2,(98,116.5,146.8),.06); pad(41.2,48.2,(130.8,164.8,196,261.6),.1)
for c in(3.15,8.65,17.5,27.4,29.55,34.8,41.0,44.1): add(mix,whoosh(),c,.24)
for c,f in((5.35,560),(5.75,480),(7.2,520),(9.0,480),(9.15,560),(10.0,600),(12.1,640),(13.85,560),(17.8,480),(20.7,520),(22.1,480),(27.7,480),(28.4,560),(30.75,600),(33.95,520),(35.1,480),(36.4,560),(40.05,480),(44.4,520),(45.5,640)): add(mix,pop(f),c,.3)
for i in range(3):
    t=T(.1); add(mix,np.sin(2*np.pi*880*t)*np.exp(-t*45),15.6+i*.7,.35)
t=T(.5); add(mix,np.sin(2*np.pi*1320*t)*np.exp(-t*9),17.68,.28)
splash(18.69,.5); bubs(18.8,24.4,40); splash(24.55,.25); splash(38.0,.5); bubs(38.1,39.3,16); splash(39.45,.25)
t=T(.4); add(mix,np.sign(np.sin(2*np.pi*140*t))*fade(np.ones(len(t)),.01,.08)*.5,25.98,.18)
steps(27.65,32.0,.262); add(mix,boom(),32.46,.75)
for c in np.sort(rng.uniform(32.6,34.8,9)):
    t=T(.05); add(mix,norm(np.sin(2*np.pi*rng.uniform(500,900)*t)*np.exp(-t*90)),c,.1)
for c in np.arange(41.7,42.65,.06):
    t=T(.03); add(mix,np.sin(2*np.pi*1500*t)*np.exp(-t*120),c,.12)
ding(43.2)
env=np.convolve(np.abs(vo),np.ones(2205)/2205,'same'); duck=1-.72*np.clip(env/.05,0,1)
out=np.tanh((vo+bed*duck*.62+mix*(.5+.5*duck))*1.12); out[-int(.35*SR):]*=np.linspace(1,0,int(.35*SR)); out.astype(np.float32).tofile('mix.f32')
print('voz/fondo dB en narración:',round(20*np.log10(np.sqrt((vo[env>.03]**2).mean())/np.sqrt((((bed*duck*.62+mix*(.5+.5*duck))[env>.03])**2).mean())),1))
