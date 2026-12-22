import numpy as np, subprocess, json
SR=44100; D=51.6; N=int(SR*D); rng=np.random.default_rng(7)
mix=np.zeros(N); bed=np.zeros(N); vo=np.zeros(N)
T0=[.15,2.95,8.7,17,22.1,27,34.9,43.5,48]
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
def surf(a,b,g,per=3.2):
    t=T(b-a); add(bed,fade(noise(len(t),250,2600)*(.35+.65*np.sin(np.pi*t/per)**2),.3,.4),a,g)
surf(0,2.0,.22); surf(34.8,40.25,.16); surf(48,51.6,.2)
# el mar se retira: succión descendente
t=T(3.6); add(bed,fade(noise(len(t),120,1500)*np.linspace(1,.25,len(t)),.5,1.2),1.35,.32)
def gulls(c):
    for k in range(3):
        t=T(.28); add(mix,np.sin(2*np.pi*np.cumsum(1500+500*np.sin(np.pi*t/.28))/SR)*np.sin(np.pi*t/.28)**2,c+k*.36,.05)
gulls(.3); gulls(35.6); gulls(48.9)
def roar(a,b,g0,g1,end=.05):
    t=T(b-a); k=(t/(b-a))**1.6; x=noise(len(t),35,420)+.45*k*noise(len(t),400,2600); add(bed,fade(x*(g0+(g1-g0)*k)*(1+.15*np.sin(2*np.pi*5*t)),.4,end),a,1)
roar(19.1,25.95,.05,.62); roar(30.2,34.85,.06,.33,.3); roar(43.4,46.2,.05,.15,.3)
# música: pulso grave de tensión
def pulse(a,b,bpm,g,f=55):
    s=60/bpm; c=a
    while c<b-.1:
        t=T(.32); add(bed,np.sin(2*np.pi*np.cumsum(f*(1+.6*np.exp(-t*30)))/SR)*np.exp(-t*11),c,g); c+=s/2
pulse(5.85,8.6,100,.2); pulse(8.7,16.85,120,.17); pulse(17.2,22,110,.16); pulse(22.05,25.9,150,.26); pulse(27,31.2,150,.22); pulse(43.5,46.2,150,.2)
def pad(a,b,fr,g):
    t=T(b-a); add(bed,fade(sum(np.sin(2*np.pi*f*t+i)+.35*np.sin(2*np.pi*f*2*t) for i,f in enumerate(fr))/len(fr),.5,.5),a,g)
pad(2.8,8.7,(110,130.8,164.8),.07); pad(17,22.1,(98,116.5,146.8),.07); pad(34.8,43.5,(130.8,164.8,196),.07); pad(46.2,51.6,(130.8,164.8,196,261.6),.1)
def whoosh(d=.45):
    t=T(d); return noise(len(t),400,3800)*np.sin(np.pi*t/d)**2
for c in(2.75,5.7,8.45,16.75,21.9,26.8,34.65,40.1,43.25,44.6,46.05,47.8): add(mix,whoosh(),c,.24)
def pop(f=520):
    t=T(.14); return np.sin(2*np.pi*np.cumsum(f*(1+1.1*t/.14))/SR)*np.exp(-t*28)
for c,f in((6.05,500),(9.65,480),(11.25,560),(13.0,640),(17.0,480),(19.2,520),(27.0,480),(27.6,520),(27.9,600),(33.2,560),(35.0,480),(35.8,600),(40.3,520),(48,520),(48.7,640)): add(mix,pop(f),c,.3)
def tick(f): 
    t=T(.1); return np.sin(2*np.pi*f*t)*np.exp(-t*45)
for i in range(3): add(mix,tick(880),14.75+i*.7,.35)
t=T(.5); add(mix,np.sin(2*np.pi*1320*t)*np.exp(-t*9),16.82,.28)
def fishflap(a,b,n):
    for c in rng.uniform(a,b,n):
        t=T(.06); add(mix,noise(len(t),300,2500)*np.exp(-t*60),c,rng.uniform(.06,.14))
fishflap(3.2,5.7,16); fishflap(17,20.5,16)
def boom(d=1.5):
    t=T(d); return norm(np.sin(2*np.pi*np.cumsum(36+80*np.exp(-t*12))/SR)*np.exp(-t*3.4)+noise(len(t),80,3000)*np.exp(-t*3.5)*.9)
add(mix,boom(),25.87,.8); add(mix,boom(.9),22.4,.35); add(mix,boom(),32.55,.4); add(mix,boom(),34.2,.35)
t=T(.95); add(mix,fade(noise(len(t),60,420)*(.8+.2*np.sin(2*np.pi*9*t)),.02,.15),26.0,.35)
for c in rng.uniform(26.05,26.8,14):
    t=T(.07); f=rng.uniform(300,800); add(mix,np.sin(2*np.pi*np.cumsum(f*(1+1.5*t/.07))/SR)*np.exp(-t*35),c,.12)
def steps(a,b,per):
    for c in np.arange(a,b,per):
        t=T(.07); add(mix,noise(len(t),120,1400)*np.exp(-t*60),c,.13)
steps(24.4,25.85,.21); steps(27.05,31.25,.286); steps(44.8,46.15,.14)
def ding(c):
    for i,f in enumerate((784,1047,1319)):
        t=T(.8); add(mix,(np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t))*np.exp(-t*5.5),c+i*.085,.17)
ding(31.2); ding(46.45)
t=T(.35); add(mix,np.sign(np.sin(2*np.pi*150*t))*fade(np.ones(len(t)),.01,.08)*.5,32.2,.14)
t=T(.7); add(mix,sum(np.sin(2*np.pi*f*t) for f in(1175,1480))*np.exp(-t*7)*(.6+.4*np.sin(2*np.pi*24*t)),40.3,.09)
env=np.convolve(np.abs(vo),np.ones(2205)/2205,'same'); duck=1-.72*np.clip(env/.05,0,1)
out=np.tanh((vo+bed*duck*.85+mix*(.5+.5*duck))*1.12); out[-int(.35*SR):]*=np.linspace(1,0,int(.35*SR)); out.astype(np.float32).tofile('mix.f32')
print('voz/fondo dB en narración:',round(20*np.log10(np.sqrt((vo[env>.03]**2).mean())/np.sqrt((((bed*duck*.85+mix*(.5+.5*duck))[env>.03])**2).mean())),1))
