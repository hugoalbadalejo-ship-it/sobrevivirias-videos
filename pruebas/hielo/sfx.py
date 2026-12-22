# Sonido del hielo. Voz + efectos + pulso grave, todo sintetizado.
import numpy as np, subprocess, json, sys
SR=44100; D=float(sys.argv[1]) if len(sys.argv)>1 else 12.1; N=int(SR*D); rng=np.random.default_rng(7)
mix=np.zeros(N); bed=np.zeros(N); vo=np.zeros(N)
def add(b,x,t,g=1.):
    i=int(t*SR)
    if i>=N: return
    x=x[:max(0,N-i)]; b[i:i+len(x)]+=x*g
T=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi):
    f=np.fft.rfft(x); q=np.fft.rfftfreq(len(x),1/SR); return np.fft.irfft(f/(1+(q/hi)**6)*(1-1/(1+(q/max(lo,1))**6)),len(x))
norm=lambda x:x/np.abs(x).max()
noise=lambda n,lo,hi:norm(band(rng.normal(size=n),lo,hi))
def fade(x,a,b):
    n,m=int(a*SR),int(b*SR); x=x.copy(); x[:n]*=np.linspace(0,1,n); x[-m:]*=np.linspace(1,0,m); return x
for l in json.load(open('timeline.json'))['lineas']:
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','../public/'+l['audio'],'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,np.float32).astype(float); add(vo,x,l['inicio'])
vo*=.105/max(1e-9,np.sqrt((vo[np.abs(vo)>.02]**2).mean()))
def wind(a,b,g):
    t=T(b-a); add(bed,fade(noise(len(t),250,1300)*(.6+.4*np.sin(2*np.pi*.4*t)),.05,.2),a,g)
wind(0,2.2,.1); wind(3.3,6.3,.07)
def crk(c,g,f=2600):  # chasquido de hielo
    t=T(.16); add(mix,(noise(len(t),700,7000)*np.exp(-t*55)+.6*np.sin(2*np.pi*np.cumsum(f*np.exp(-t*18)+180)/SR)*np.exp(-t*26)),c,g)
for i,c in enumerate((.12,.26,.36,.46,.55,.62,.69,.75,.8,.85,.9,.94)): crk(c,.16+.022*i,rng.uniform(1700,3600))
def boom(d=1.4):
    t=T(d); return norm(np.sin(2*np.pi*np.cumsum(38+90*np.exp(-t*12))/SR)*np.exp(-t*3.6)+noise(len(t),90,4200)*np.exp(-t*6)*.9)
add(mix,boom(),.93,.62)
for c in rng.uniform(1.0,1.7,14): crk(c,.17,rng.uniform(1500,3800))
def splash(c,g,d=1.1):
    t=T(d); add(mix,noise(len(t),350,5200)*np.minimum(1,t/.03)*np.exp(-t*4.2),c,g)
splash(1.32,.42); splash(1.95,.34); splash(3.28,.5,.9)
# bajo el agua: grave y burbujas
t=T(1.08); add(mix,fade(noise(len(t),40,320)*(.8+.2*np.sin(2*np.pi*6*t)),.03,.05),2.22,.36)
for c in rng.uniform(2.25,3.2,24):
    t=T(.075); f=rng.uniform(280,850); add(mix,np.sin(2*np.pi*np.cumsum(f*(1+1.5*t/.075))/SR)*np.exp(-t*34),c,.12)
def gasp(c,g,d=.34):
    t=T(d); add(mix,noise(len(t),900,3800)*np.sin(np.pi*t/d)**1.5*(1+t/d),c,g)
for i,c in enumerate((3.6,4.62,5.04,5.42,5.78)): gasp(c,.13)
def beat(c,g):
    for o,k in((0,1),(.13,.7)):
        t=T(.22); add(mix,np.sin(2*np.pi*np.cumsum(48+55*np.exp(-t*35))/SR)*np.exp(-t*16),c+o,g*k)
u=np.arange(0,1.8,.002); s=np.clip(u/1.7,0,1); ph=u*(1.8+1.4*s*s*(3-2*s))
for i in np.where(np.diff(np.floor(ph))>0)[0]: beat(6.3+u[i],.36)
beat(6.3,.36)
def pulse(a,b,bpm,g,f=55):
    c=a
    while c<b-.1:
        t=T(.32); add(bed,np.sin(2*np.pi*np.cumsum(f*(1+.6*np.exp(-t*30)))/SR)*np.exp(-t*11),c,g); c+=30/bpm
pulse(3.3,6.25,110,.2); pulse(8.16,min(D,19.4),120,.17)
def pad(a,b,fr,g):
    if a>=D: return
    b=min(b,D); t=T(b-a); add(bed,fade(sum(np.sin(2*np.pi*f*t+i)+.35*np.sin(4*np.pi*f*t) for i,f in enumerate(fr))/len(fr),.3,.3),a,g)
pad(0,3.3,(98,116.5,146.8),.06); pad(3.3,8.1,(92.5,110,138.6),.08)
def whoosh(c,d=.4,g=.2):
    t=T(d); add(mix,noise(len(t),400,3800)*np.sin(np.pi*t/d)**2,c-.18,g)
for c in(2.22,3.3,4.62,6.3,8.1,8.3): whoosh(c)
def pop(c,f,g=.28):
    t=T(.14); add(mix,np.sin(2*np.pi*np.cumsum(f*(1+1.1*t/.14))/SR)*np.exp(-t*28),c,g)
for c,f in((3.4,520),(4.05,380),(4.8,480),(9.62,520),(12.43,600)): pop(c,f)
if D>20:
    for c in(12.43,17.4,19.5,22.12,24.2,25.9,27.6,30.42,32.35,34.08,36.88,38.58,40.75,42.32,43.72,46.3,49.05,51.0,52.72,56.15,58.42): whoosh(c,.4,.16)
    for i in range(3):
        t=T(.1); add(mix,np.sin(2*np.pi*880*t)*np.exp(-t*45),17.4+i*.7,.35)
    t=T(.5); add(mix,np.sin(2*np.pi*1320*t)*np.exp(-t*9),19.5,.26)
    pulse(19.6,24.1,150,.22); pulse(25.95,30.3,84,.15); pulse(32.4,36.8,110,.18); pulse(36.9,42.2,132,.19); pulse(42.3,46.1,120,.17); pulse(46.4,52.6,104,.15); pulse(52.8,56,60,.2,48)
    pad(19.5,25.9,(92.5,110,138.6),.08); pad(25.9,32.3,(110,130.8,164.8),.07); pad(32.3,46.3,(98,116.5,146.8),.06); pad(46.3,52.7,(130.8,164.8,196),.06); pad(52.7,56.1,(82.4,98,123.5),.09); pad(56.1,58.4,(98,116.5,146.8),.07); pad(58.4,D,(130.8,164.8,196,261.6),.1)
    wind(26,58.4,.06)
    for c in np.arange(19.6,22,.5): splash(c,.2,.5)
    for i in range(5): gasp(20.75+i*.3,.15)
    splash(23.05,.3,.7); t=T(1.7); add(mix,fade(noise(len(t),40,300)*(.8+.2*np.sin(2*np.pi*4*t)),.05,.2),24.2,.2)
    for c in rng.uniform(24.25,25.8,26):
        t=T(.075); f=rng.uniform(240,750); add(mix,np.sin(2*np.pi*np.cumsum(f*(1+1.5*t/.075))/SR)*np.exp(-t*34),c,.11)
    for i in range(6):
        t=T(.05); add(mix,np.sin(2*np.pi*1500*t)*np.exp(-t*90),27.7+i*.42,.16)
    gasp(30.55,.13,.75); gasp(31.2,.12,.6)
    for i in range(12): crk(34.45+i*.15,.09,rng.uniform(2600,4200))
    for c in np.arange(38.7,41.6,.2): splash(c,.15,.32)
    t=T(.8); add(mix,fade(noise(len(t),200,1400),.1,.4),41.0,.2)
    for i in range(9): crk(42.55+i*.11,.13+.01*i,rng.uniform(1700,3600))
    t=T(.35); add(mix,np.sign(np.sin(2*np.pi*150*t))*fade(np.ones(len(t)),.01,.08)*.5,42.9,.13)
    for c in np.arange(43.85,45.5,.24):
        t=T(.12); add(mix,noise(len(t),90,700)*np.exp(-t*30),c,.22)
    def ding(c):
        for i,f in enumerate((784,1047,1319)):
            t=T(.8); add(mix,(np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t))*np.exp(-t*5.5),c+i*.085,.13)
    ding(31.1); ding(41.5); ding(45.45)
    for c,f in((26.3,520),(33.2,480),(35.15,420),(36.95,480),(37.45,560),(39.45,560),(47.12,480),(47.6,600),(48.32,720),(49.9,600),(51.7,600),(54.3,360),(58.45,520),(58.85,620),(59.4,700)): pop(c,f)
    t=T(2.4); add(mix,fade(noise(len(t),1500,6000)*(rng.random(len(t))>.997),.1,.3),58.5,.5)
    for c in(59.95,60.2):
        t=T(.13); add(mix,np.sin(2*np.pi*np.cumsum(420+500*np.exp(-t*25))/SR)*np.exp(-t*22),c,.2)
env=np.convolve(np.abs(vo),np.ones(2205)/2205,'same'); duck=1-.72*np.clip(env/.05,0,1)
bg=bed*duck*.85+mix*(.12+.88*duck); out=np.tanh((vo+bg)*1.12); m=int(.15*SR); out[-m:]*=np.linspace(1,0,m)
out.astype(np.float32).tofile('mix.f32'); w=env>.03
print('voz/fondo dB:',round(20*np.log10(np.sqrt((vo[w]**2).mean())/np.sqrt((bg[w]**2).mean())),1))
for a,b in((.35,1.5),(1.8,2.7),(3.1,4.4),(4.6,6),(6.5,7.9),(8.2,9),(9.6,12))+(((19.6,21.9),(22.3,24.1),(24.4,25.4),(26,32),(32.5,36.6),(37,42.1),(42.5,46),(46.5,55.9),(56.4,59.9)) if D>20 else ()):
    q=slice(int(a*SR),int(b*SR)); print(a,round(20*np.log10(np.sqrt((vo[q]**2).mean())/np.sqrt((bg[q]**2).mean())),1))
