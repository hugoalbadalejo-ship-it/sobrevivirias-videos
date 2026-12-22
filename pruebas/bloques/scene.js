import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
const Q=new URLSearchParams(location.search), W=+(Q.get('w')||1080), H=W*16/9, K=W/1080;
export const DUR=15.4;
// ---------- tiempos ----------
const L1=.2,L2=3.5,L3=9.95, SNAP=1.0, CUT2=1.95, CUTA=3.5, IMPA=8.78, CUTB=9.85, IMPB=13.75;
const WORDS=[
 [L1,[['Se',.1],['parte',.26],['el',.52],['cable',.66,1],['del',.92],['ascensor...',1.06,1],['y',2.22],['tú',2.32,1],['estás',2.42],['dentro.',2.66,1,3.2]]],
 [L2,[['Si',.12],['saltas...',.28,1],['sorpresa.',1.38,1],['Estás',2.3],['cayendo',2.58,1],['a',2.94],['la',3.0],['vez',3.1,1],['que',3.26],['el',3.34],['ascensor.',3.46,1],['Así',4.3],['que',4.46],['flotas.',4.62,1,5.2]]],
 [L3,[['Si',.08],['te',.18],['tumbas',.3,1],['boca',.58],['arriba,',.78,1],['el',1.58],['golpe',1.7,1],['se',2.02],['reparte',2.14,1],['por',2.58],['todo',2.8],['el',3.02],['cuerpo.',3.16,1,3.75]]]];
const GROUPS=[[0,0,3],[0,3,6],[0,6,10],[1,0,2],[1,2,3],[1,3,5],[1,5,8],[1,8,11],[1,11,14],[2,0,3],[2,3,5],[2,5,7],[2,7,9],[2,9,13]];
// ---------- utilidades ----------
const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), lerp=(a,b,k)=>a+(b-a)*k;
const ss=(a,b,x)=>{x=cl((x-a)/(b-a));return x*x*(3-2*x)};
const back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*(x-1)**3+c*(x-1)**2};
const rnd=s=>{const x=Math.sin(s*127.1+311.7)*43758.5453;return x-Math.floor(x)};
const wob=(t,s=0)=>Math.sin(t*1.7+s)*.6+Math.sin(t*2.9+s*2.3)*.4;
// ---------- escena ----------
const R=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
R.setSize(W,H,false);R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFSoftShadowMap;
R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=1.12;
const S=new THREE.Scene();S.background=new THREE.Color(0x0a0d18);S.fog=new THREE.Fog(0x0a0d18,11,24);
S.environment=new THREE.PMREMGenerator(R).fromScene(new RoomEnvironment(),.04).texture;S.environmentIntensity=.32;
const cam=new THREE.PerspectiveCamera(42,9/16,.1,60);
const mat=(c,o={})=>new THREE.MeshStandardMaterial({color:c,roughness:.42,metalness:0,...o});
const box=(w,h,d,m,r=.04)=>{const g=r?new RoundedBoxGeometry(w,h,d,3,r):new THREE.BoxGeometry(w,h,d);const o=new THREE.Mesh(g,m);o.castShadow=o.receiveShadow=true;return o};
const at=(o,x,y,z,p)=>{o.position.set(x,y,z);p&&p.add(o);return o};
const canvasTex=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');f&&f(x,w,h);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;t.userData={x,c};return t};
// luces
const key=new THREE.DirectionalLight(0xfff0dc,1.9);key.position.set(2.6,6.5,6);key.castShadow=true;key.shadow.mapSize.set(2048,2048);
Object.assign(key.shadow.camera,{left:-4,right:4,top:5,bottom:-4,near:1,far:18});key.shadow.bias=-.0006;key.shadow.radius=5;S.add(key,key.target);key.target.position.set(0,1,0);
S.add(new THREE.HemisphereLight(0xa9c4ff,0x2a2233,.55));
const lamp=new THREE.PointLight(0xffe2b0,9,7,1.4);
const red=new THREE.PointLight(0xff3322,0,9,1.5);
// hueco del ascensor
const shaft=new THREE.Group();S.add(shaft);
const brick=canvasTex(512,512,(x,w,h)=>{x.fillStyle='#1b2136';x.fillRect(0,0,w,h);for(let r=0;r<8;r++)for(let c=-1;c<4;c++){const v=rnd(r*9+c);x.fillStyle=`hsl(${224+v*10},${26+v*8}%,${21+v*7}%)`;x.beginPath();x.roundRect(c*128+(r%2)*64+4,r*64+4,120,56,7);x.fill()}});
brick.wrapS=brick.wrapT=THREE.RepeatWrapping;
const P=3.2,N=9;
const wallMat=mat(0xffffff,{map:brick,roughness:.9});
for(let i=0;i<N;i++){const g=new THREE.Group();g.position.y=(i-4)*P;shaft.add(g);
 const pb=(w,h)=>new THREE.PlaneGeometry(w,h);
 const bw=new THREE.Mesh(pb(6.4,P),wallMat);at(bw,0,0,-2.3,g);
 for(const s of[-1,1]){const sw=new THREE.Mesh(pb(7,P),wallMat);sw.rotation.y=-s*Math.PI/2;at(sw,s*2.35,0,1.2,g);
  at(box(.12,P,.16,mat(0x8a93a8,{metalness:.8,roughness:.35}),0),s*1.72,0,-1.9,g)}
 at(box(6,.26,.3,mat(0xe0a32c,{roughness:.6})),0,P/2,-2.2,g);
 for(const s of[-1,1])at(box(.3,.26,6.4,mat(0xe0a32c,{roughness:.6})),s*2.3,P/2,1,g)}
const ground=box(6,.3,8,mat(0x3a4468,{roughness:.9}),0);at(ground,0,-.34,2,S);
// líneas de velocidad
const streaks=[];for(let i=0;i<34;i++){const m=new THREE.Mesh(new THREE.BoxGeometry(.018,1,.018),new THREE.MeshBasicMaterial({color:0xcfe0ff,transparent:true,opacity:.0}));S.add(m);streaks.push(m)}
// cabina
const cab=new THREE.Group();S.add(cab);const CW=2.9,CH=3.3,CD=2.5;
const steel=mat(0xb9c3d6,{metalness:.55,roughness:.38}),wood=mat(0xc07a45,{roughness:.55}),dark=mat(0x39415a,{metalness:.4,roughness:.5});
const tiles=canvasTex(512,512,(x)=>{for(let i=0;i<4;i++)for(let j=0;j<4;j++){x.fillStyle=(i+j)%2?'#dfe6f2':'#7b8bb0';x.fillRect(i*128,j*128,128,128)}});
const floorM=at(box(CW,.16,CD,[...Array(2).fill(dark),mat(0xffffff,{map:tiles,roughness:.35}),dark,dark,dark],0),0,-.08,0,cab);
at(box(CW,CH,.12,steel),0,CH/2,-CD/2,cab);
for(let i=0;i<3;i++)at(box(.84,1.75,.06,wood,.03),(i-1)*.92,2.05,-CD/2+.08,cab);
for(let i=0;i<3;i++)at(box(.84,.78,.06,wood,.03),(i-1)*.92,.52,-CD/2+.08,cab);
for(const s of[-1,1]){at(box(.12,CH,CD,steel),s*CW/2,CH/2,0,cab);at(box(.06,CH-.4,CD-.4,wood,.02),s*(CW/2-.07),CH/2,0,cab);
 at(box(.2,CH+.2,.16,mat(0xf2c230,{roughness:.4})),s*CW/2,CH/2,CD/2,cab);
 at(box(.07,.07,CD-.5,mat(0xf3f5fa,{metalness:.8,roughness:.2}),.03),s*(CW/2-.2),1.05,0,cab)}
at(box(CW-.5,.08,.08,mat(0xf3f5fa,{metalness:.8,roughness:.2}),.03),0,1.05,-CD/2+.2,cab);
at(box(CW+.2,.2,.16,mat(0xf2c230,{roughness:.4})),0,-.06,CD/2,cab);
const top=new THREE.Group();cab.add(top);
at(box(CW+.1,.16,CD+.1,dark),0,CH+.08,0,top);at(box(CW+.2,.2,.16,mat(0xf2c230,{roughness:.4})),0,CH+.06,CD/2,top);
const lampM=mat(0xffffff,{emissive:0xffe9c4,emissiveIntensity:2});at(box(1.5,.06,1.1,lampM),0,CH-.03,0,top).castShadow=false;
at(box(1.5,.22,.4,dark),0,CH+.27,0,top);at(box(.5,.3,.5,mat(0xd64545)),0,CH+.45,0,top);
at(lamp,0,CH-.35,1.0,cab);at(red,0,CH-.6,.8,cab);
const disp=canvasTex(256,128);const dm=new THREE.Mesh(new THREE.PlaneGeometry(.8,.4),new THREE.MeshBasicMaterial({map:disp,toneMapped:false}));at(dm,0,3.05-.03,-CD/2+.13,cab);
const btn=box(.05,.9,.4,dark);at(btn,CW/2-.12,1.65,.35,cab);for(let i=0;i<8;i++){const b=new THREE.Mesh(new THREE.SphereGeometry(.045,12,8),mat(0xffd24a,{emissive:0xffaa22,emissiveIntensity:.8}));at(b,CW/2-.15,1.32+Math.floor(i/2)*.21,.25+(i%2)*.18,cab)}
// ---------- personaje ----------
const SK=0xf0b487,HA=0x4a2c1c,RE=0xc3263f,JE=0x2f5fa8;
const faceT=canvasTex(512,512);
function face(o){const {x}=faceT.userData;x.clearRect(0,0,512,512);const{eye=1,px=0,py=0,brow=0,mouth='o',mo=1,dizzy=0,sweat=0}=o;
 for(const s of[-1,1]){const ex=256+s*96,ey=235;x.lineWidth=13;x.strokeStyle='#22140e';
  if(dizzy){x.fillStyle='#fff';x.beginPath();x.arc(ex,ey,68,0,7);x.fill();x.stroke();x.lineWidth=11;x.beginPath();for(let a=0;a<15;a+=.2){const r=a*3.6;x.lineTo(ex+Math.cos(a+dizzy*s)*r,ey+Math.sin(a+dizzy*s)*r)}x.stroke()}
  else if(eye<.12){x.lineCap='round';x.lineWidth=16;x.beginPath();x.arc(ex,ey+25,48,Math.PI*1.12,Math.PI*1.88);x.stroke()}
  else{x.fillStyle='#fff';x.beginPath();x.ellipse(ex,ey,64,72*eye,0,0,7);x.fill();x.stroke();x.fillStyle='#22140e';x.beginPath();x.arc(ex+px*26,ey+py*26,25,0,7);x.fill();x.fillStyle='#fff';x.beginPath();x.arc(ex+px*26+9,ey+py*26-10,9,0,7);x.fill()}
  x.save();x.translate(ex,ey-104-14*eye);x.rotate(s*brow);x.fillStyle='#4a2c1c';x.beginPath();x.roundRect(-54,-13,108,26,10);x.fill();x.restore()}
 x.fillStyle='#5b1220';x.strokeStyle='#22140e';x.lineWidth=11;
 if(mouth=='o'){x.beginPath();x.ellipse(256,398,44+10*mo,20+48*mo,0,0,7);x.fill();x.stroke();x.save();x.clip();x.fillStyle='#ee6b7c';x.beginPath();x.ellipse(256,398+52*mo,40,30,0,0,7);x.fill();x.restore()}
 else if(mouth=='smile'){x.beginPath();x.moveTo(170,362);x.quadraticCurveTo(256,385,342,362);x.quadraticCurveTo(320,465,256,465);x.quadraticCurveTo(192,465,170,362);x.fill();x.stroke();x.save();x.clip();x.fillStyle='#fff';x.fillRect(170,355,180,36);x.restore()}
 else if(mouth=='wave'){x.lineWidth=15;x.lineCap='round';x.beginPath();for(let i=0;i<=40;i++)x.lineTo(176+i*4,398+Math.sin(i*.63)*15);x.stroke()}
 else{x.fillStyle='#fff';x.beginPath();x.roundRect(176,366,160,60,20);x.fill();x.stroke();x.lineWidth=7;for(let i=1;i<4;i++){x.beginPath();x.moveTo(176+i*40,368);x.lineTo(176+i*40,424);x.stroke()}x.beginPath();x.moveTo(180,396);x.lineTo(332,396);x.stroke()}
 if(sweat){x.fillStyle='#6fc6ff';x.beginPath();x.ellipse(462,190+sweat*60,17,27,0,0,7);x.fill()}
 faceT.needsUpdate=true}
const parts={};
function mkPart(n,c){const g=new THREE.Group();g.userData.c=new THREE.Vector3(...c);parts[n]=g;return g}
const hero=new THREE.Group();cab.add(hero);const body=new THREE.Group();hero.add(body); // body: origen en cadera
const torso=mkPart('torso',[0,.34,0]);body.add(torso);at(box(.72,.68,.4,mat(RE),.06),0,.34,0,torso);at(box(.74,.09,.42,mat(0x8f1a2e),.03),0,.06,0,torso);at(box(.34,.07,.36,mat(0x8f1a2e),.03),0,.67,0,torso);
const chest=new THREE.Mesh(new THREE.PlaneGeometry(.3,.3),new THREE.MeshStandardMaterial({transparent:true,roughness:.5,map:canvasTex(128,128,x=>{x.fillStyle='#fff';x.font='110px Anton';x.textAlign='center';x.textBaseline='middle';x.fillText('?',64,70)})}));at(chest,0,.38,.205,torso);
const head=mkPart('head',[0,.33,0]);at(head,0,.69,0,body);at(box(.7,.62,.62,mat(SK),.12),0,.33,0,head);
const fm=new THREE.Mesh(new THREE.PlaneGeometry(.62,.62),new THREE.MeshStandardMaterial({map:faceT,transparent:true,roughness:.5,polygonOffset:true,polygonOffsetFactor:-2}));at(fm,0,.34,.314,head);
const hm=mat(HA,{roughness:.7});at(box(.76,.2,.7,hm,.07),0,.66,-.01,head);at(box(.76,.42,.2,hm,.07),0,.45,-.27,head);for(const s of[-1,1])at(box(.1,.26,.42,hm,.04),s*.35,.52,-.08,head);
[[-.24,.1],[-.05,.14],[.15,.1],[.29,.07]].forEach(([x,h],i)=>{const b=box(.18,h+.06,.1,hm,.04);b.rotation.z=(i-1.5)*.12;at(b,x,.6-h/4,.3,head)});
const tuft=box(.16,.2,.16,hm,.05);tuft.rotation.z=-.4;at(tuft,.08,.8,0,head);
const limb=(n,x,y,w,len,c1,c2,h2)=>{const g=mkPart(n,[0,-len/2,0]);at(g,x,y,0,body);at(box(w,len-h2+.04,w+.06,mat(c1),.05),0,-(len-h2)/2,0,g);at(box(w*1.02,h2,w+.08,mat(c2),.05),0,-len+h2/2,0,g);return g};
const armL=limb('armL',-.5,.62,.25,.72,RE,SK,.2),armR=limb('armR',.5,.62,.25,.72,RE,SK,.2);
const legL=limb('legL',-.19,0,.32,.74,JE,0xf4f4f4,.16),legR=limb('legR',.19,0,.32,.74,JE,0xf4f4f4,.16);
const HIP=.74;
// ---------- perro ----------
const dog=new THREE.Group();cab.add(dog);const DB=new THREE.Group();dog.add(DB);const dc=mat(0xd08a45),dd=mat(0x8a5226);
at(box(.34,.32,.66,dc,.07),0,.36,0,DB);at(box(.2,.05,.3,dd,.02),.05,.52,-.08,DB);
const dh=new THREE.Group();at(dh,0,.56,.34,DB);at(box(.42,.38,.38,dc,.08),0,.1,.05,dh);at(box(.24,.17,.2,mat(0xf0cfa2),.05),0,.02,.3,dh);at(box(.1,.07,.06,mat(0x1c1210),.02),0,.09,.41,dh);
const ears=[-1,1].map(s=>{const e=new THREE.Group();at(e,s*.22,.26,.02,dh);at(box(.09,.28,.2,dd,.04),s*.02,-.12,0,e);return e});
for(const s of[-1,1]){const w=new THREE.Mesh(new THREE.SphereGeometry(.075,16,12),mat(0xffffff,{roughness:.2}));w.scale.z=.5;at(w,s*.11,.17,.235,dh);const p=new THREE.Mesh(new THREE.SphereGeometry(.035,12,10),mat(0x1c1210,{roughness:.2}));at(p,s*.1,.17,.27,dh)}
at(box(.4,.07,.36,mat(0xd92b2b),.03),0,.5,.2,DB);
const dl=[[-.11,.24],[.11,.24],[-.11,-.24],[.11,-.24]].map(([x,z])=>{const g=new THREE.Group();at(g,x,.24,z,DB);at(box(.12,.26,.13,dc,.04),0,-.11,0,g);return g});
const tail=new THREE.Group();at(tail,0,.46,-.32,DB);at(box(.09,.34,.09,dd,.04),0,.14,0,tail);
// ---------- cables ----------
const cabM=mat(0xaab2c4,{metalness:.8,roughness:.3});let cableM=[];const CT=11,BR=5.6;
function cables(t,cy){cableM.forEach(m=>{S.remove(m);m.geometry.dispose()});cableM=[];if(t>CUT2)return;
 const tube=(pts,r)=>{const m=new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts),40,r,8),cabM);m.castShadow=true;S.add(m);cableM.push(m)};
 [[-.17,.32],[.17,.66],[0,SNAP]].forEach(([x,ts],i)=>{const d=t-ts,base=cy+CH+.55;
  if(d<0){const j=.02*Math.sin(t*90+i)*ss(ts-.35,ts,t);tube([0,1,2,3].map(k=>new THREE.Vector3(x+(k%3?j:0),lerp(base,CT,k/3),0)),.045);return}
  const top=[],bot=[],e=Math.exp(-d*1.6);
  for(let k=0;k<=9;k++){const q=k/9;top.push(new THREE.Vector3(x+Math.sin(q*5-d*17+i)*q*q*.95*e*(i%2?1:-1),lerp(CT,BR+.5+Math.min(d*7,2.6),q),Math.cos(q*4-d*13)*q*q*.5*e));
   bot.push(new THREE.Vector3(x+Math.sin(q*3+d*11+i)*q*q*.8*(i%2?1:-1)*cl(d*4),lerp(base,base+(BR+(d<SNAP-ts?0:0)-CH-.55)*(1-.35*cl(d*3)),q),q*q*.4*cl(d*3)*Math.cos(d*9+i)))}
  tube(top,.045);tube(bot,.045)})}
const sparks=[];for(let i=0;i<70;i++){const m=new THREE.Mesh(new THREE.BoxGeometry(.05,.05,.05),new THREE.MeshBasicMaterial({color:i%3?0xffc93a:0xffffff,toneMapped:false}));S.add(m);sparks.push(m)}
const dust=[];for(let i=0;i<46;i++){const m=new THREE.Mesh(new THREE.IcosahedronGeometry(.16,1),new THREE.MeshStandardMaterial({color:0xd8d2c6,transparent:true,roughness:1,flatShading:true}));S.add(m);dust.push(m)}
// ---------- piezas sueltas ----------
const deb={};let debInit=null;
function mkDebris(){for(const n in parts){const src=parts[n],g=new THREE.Group(),c=src.clone(true);const strip=n=='torso'?c:c;strip.position.copy(src.userData.c).negate();strip.rotation.set(0,0,0);g.add(strip);cab.add(g);g.visible=false;deb[n]=g}}
mkDebris();
const RAD={torso:.22,head:.33,armL:.14,armR:.14,legL:.18,legR:.18};
function debris(d){if(!debInit){pose(IMPA-.001);S.updateMatrixWorld(true);debInit={};const inv=cab.matrixWorld.clone().invert();let i=0;for(const n in parts){const m=inv.clone().multiply(parts[n].matrixWorld),p=new THREE.Vector3(),q=new THREE.Quaternion(),s=new THREE.Vector3();m.decompose(p,q,s);p.copy(parts[n].userData.c.clone().applyMatrix4(m));i++;
   debInit[n]={p,q,v:new THREE.Vector3((rnd(i)-.5)*3+(p.x)*2,n=='head'?4.2:1.4+rnd(i+9)*2.2,rnd(i+5)*1.8),w:new THREE.Vector3(rnd(i+2)-.5,rnd(i+3)-.5,rnd(i+4)-.5).multiplyScalar(n=='head'?7:16)};if(n=='head')debInit[n].v.set(-.25,2.3,1.0)}}
 for(const n in parts){const o=debInit[n],p=o.p.clone(),q=o.q.clone(),v=o.v.clone(),w=o.w.clone(),r=RAD[n],h=1/120;v.y-=n=='head'?0:3;
  for(let s=0;s<d;s+=h){v.y-=13*h;p.addScaledVector(v,h);const wl=w.length();if(wl>1e-4)q.premultiply(new THREE.Quaternion().setFromAxisAngle(w.clone().normalize(),wl*h));
   if(p.y<r){p.y=r;v.y=Math.abs(v.y)*.42;if(v.y<.5)v.y=0;v.x*=.8;v.z*=.8;w.multiplyScalar(.72)}
   if(p.y<r+.02&&Math.abs(v.y)<.6){w.multiplyScalar(.9);const e=new THREE.Euler().setFromQuaternion(q);const sn=a=>Math.round(a/(Math.PI/2))*Math.PI/2;const tq=n=='head'?new THREE.Quaternion().setFromEuler(new THREE.Euler(0,.25,.12)):new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI/2,0,Math.round(e.y*2)/2+rnd(r*50)));q.slerp(tq,.06)}
   if(Math.abs(p.x)>1.15){p.x=Math.sign(p.x)*1.15;v.x*=-.5}if(p.z<-.95){p.z=-.95;v.z*=-.5}if(p.z>.95){p.z=.95;v.z*=-.4}}
  deb[n].position.copy(p);deb[n].quaternion.copy(q)}}
// ---------- poses ----------
const rot=(o,x=0,y=0,z=0)=>o.rotation.set(x,y,z);
function pose(t){hero.visible=true;for(const n in deb)deb[n].visible=false;
 hero.position.set(0,0,.1);rot(hero);body.position.set(0,HIP,0);rot(body);rot(torso);rot(head);
 dog.position.set(.88,0,.45);rot(dog,0,-.45,0);DB.position.set(0,0,0);rot(DB);dl.forEach(l=>rot(l));rot(dh);rot(tail,-.7);ears.forEach((e,i)=>rot(e,0,0,(i?1:-1)*.12));
 const fl=(k)=>{ears.forEach((e,i)=>rot(e,0,0,(i?1:-1)*(1.5+.35*Math.sin(t*26+i))*k+(i?1:-1)*.12));rot(tail,-.7,0,Math.sin(t*22)*.5*k)};
 if(t<CUT2){const k=ss(.3,.45,t),f=ss(SNAP,SNAP+.15,t);rot(head,-.35*k,0,0);rot(armL,0,0,-.12-1.9*f+.25*Math.sin(t*30)*f);rot(armR,0,0,.12+1.9*f-.25*Math.sin(t*30+1)*f);rot(legL);rot(legR);hero.position.y=.25*f;fl(f);dog.position.y=.3*f;
  face({eye:lerp(.85,1.1,k),py:-.8*k,brow:lerp(.0,.3,k),mouth:'o',mo:lerp(.1,1,f)});return}
 if(t<CUTA){const s=Math.sin(t*34);rot(armL,-.2,0,-2.45+.22*s);rot(armR,-.2,0,2.45-.22*Math.sin(t*34+1.3));rot(head,-.06,.12*Math.sin(t*13),.05*s);rot(legL,.12*s,0,-.12);rot(legR,-.12*s,0,.12);body.position.y=HIP+.02*s;fl(1);rot(dh,-.15,-.1,.06*s);dl.forEach((l,i)=>rot(l,(i<2?-.4:.4),0,0));
  face({eye:1.1,px:.12*s,py:.05,brow:.32,mouth:'o',mo:.85+.15*s,sweat:.3+((t*1.6)%1)});return}
 if(t<IMPA){const a=t-CUTA,cr=ss(.05,.25,a)*(1-ss(.3,.4,a)),up=back((a-.33)/.75)*(a>.33?1:0),f=ss(.33,1.1,a),r=t-CUTA-1.1;
  const sq=cr*.26;body.position.y=HIP-sq;rot(legL,-.8*cr);rot(legR,-.8*cr);rot(body,.3*cr);
  if(a>.33){hero.position.y=.52*up+.08*wob(t)*f;hero.position.x=.1*wob(t*.8,2)*f;const g=Math.max(0,r);
   rot(body,-.16*f+.1*wob(t,1)*f,.18*wob(t*.8,3)*f,(.2*Math.sin(g*1.25))*f);
   const swim=t*7.5;rot(armL,-.3+.35*Math.sin(swim),0,lerp(-2.7,-1.45+.55*Math.sin(swim),f));rot(armR,-.3+.35*Math.cos(swim),0,lerp(2.7,1.45-.55*Math.cos(swim),f));
   rot(legL,.55*Math.sin(swim*.8)*f,0,-.24*f);rot(legR,-.55*Math.sin(swim*.8)*f,0,.24*f);rot(head,.08*wob(t,4),.2*wob(t,5)*f,.12*wob(t,6)*f)}
  else{rot(armL,1.0*cr,0,-.25);rot(armR,1.0*cr,0,.25)}
  const df=ss(.7,1.7,a);dog.position.set(.78,.95*df+.09*wob(t,7)*df,.55);rot(dog,-.25*df,-.55,.45*df*Math.sin(t*1.1+1));fl(.75*df);dl.forEach((l,i)=>rot(l,Math.sin(t*12+i*1.6)*.7*df,0,0));
  const sp=ss(1.3,1.5,a);if(a<1.3)face({eye:.72,py:-.3,brow:-.32,mouth:'teeth'});else face({eye:1.12*back((a-1.3)/.25),px:.45*Math.sin((t-4.9)*3.2),py:.35,brow:.3*sp,mouth:a>4.3?'wave':'o',mo:.75});return}
 if(t<CUTB){const d=t-IMPA;hero.visible=false;for(const n in deb)deb[n].visible=true;debris(d);const y=Math.max(0,1.05-6*d*d-1*d);dog.position.set(.8,y,.5);rot(dog,0,-.6,.0);rot(dh,0,-.35*ss(.5,.7,d),.32*ss(.5,.7,d));fl(1-ss(.1,.4,d));face({dizzy:1+d*9,mouth:'wave',brow:.25});return}
 // B: tumbado boca arriba
 const b=t-CUTB,ld=ss(.05,.62,b),hit=t-IMPB,bo=hit>0?Math.abs(Math.sin(hit*9))*.26*Math.exp(-hit*5):0,ok=ss(.55,.8,hit);
 hero.position.set(-.18,lerp(0,.2,ld)+bo+Math.sin(ld*Math.PI)*.25,lerp(.1,.28,ld));body.position.y=lerp(HIP,0,ld);rot(body,-Math.PI/2*ld);
 const tr=(hit<0?1:0)*Math.sin(t*40)*.015;rot(armL,0,0,lerp(-.3,-1.25,ld)+tr);rot(armR,-.25*ok,0,lerp(lerp(.3,1.25,ld),2.35+.32*Math.sin(hit*15),ok)-tr);rot(legL,0,0,-.24*ld);rot(legR,0,0,.24*ld);rot(head,-.02,0,0);
 dog.position.set(.98,lerp(0,.2,ld)+bo*1.3,.35);rot(dog,0,lerp(-.45,0,ld),Math.PI*ld);DB.position.y=-.05*ld-.0;dog.position.y+=.32*ld;dl.forEach((l,i)=>rot(l,(i<2?.35:-.35)*ld+(hit>0?0:.1*Math.sin(t*20+i)),0,0));rot(tail,-.7,0,ok*Math.sin(t*20)*.6);
 if(hit<0)face({eye:b<.6?1:lerp(1,.8,ss(2,3,b)),brow:b<1.5?.2:-.12,mouth:b<1.2?'o':'teeth',mo:.5});
 else if(hit<.45)face({eye:.05,brow:-.3,mouth:'teeth'});else face({eye:1,brow:-.05,mouth:'smile'})}
// ---------- cámara ----------
function camera(t){let p,l,f=42;
 if(t<CUT2){const k=ss(0,SNAP,t);p=[lerp(2.0,1.6,k),lerp(6.6,6.2,k),lerp(9.0,8.3,k)];l=[0,lerp(3.45,3.3,k)-1.5*ss(SNAP+.1,CUT2,t),0]}
 else if(t<CUTA){const k=ss(CUT2,CUTA,t);p=[-.5+.3*k,1.75,lerp(6.6,4.7,k)];l=[.05,lerp(1.6,1.75,k),0]}
 else if(t<IMPA){const a=t-CUTA,w=ss(2.1,2.6,a)*(1-ss(4.1,4.6,a));p=[.55*Math.sin(a*.6)-.2,lerp(1.5,1.8,w),lerp(7.0,9.3,w)-.9*ss(4.3,5.2,a)];l=[0,lerp(1.72,1.6,w),0]}
 else if(t<CUTB){const k=ss(0,1,t-IMPA);p=[0,lerp(2.0,2.3,k),lerp(7.2,5.7,k)];l=[0,lerp(1.72,1.05,k),0]}
 else{const b=t-CUTB,k=ss(.1,.95,b),h=t-IMPB,z=ss(.5,1,h);p=[lerp(-.3,.12,k),lerp(2.2,6.7,k)-1.0*ss(1,3.6,b)*0-.9*z,lerp(6.8,3.7,k)-.5*z];l=[.1,lerp(1.1,.2,k),lerp(0,.12,k)]}
 let sh=0;if(t>SNAP&&t<IMPA)sh=.022;if(t>CUTB&&t<IMPB)sh=.016;if(t>=IMPA&&t<CUTB)sh=.42*Math.exp(-(t-IMPA)*6);if(t>=IMPB)sh=.36*Math.exp(-(t-IMPB)*6);
 const n=(s)=>(Math.sin(t*61+s*7)+Math.sin(t*97+s*3))*.5*sh;cam.position.set(p[0]+n(1),p[1]+n(2),p[2]+n(3));cam.fov=f;cam.up.set(0,1,0);cam.lookAt(l[0]+n(4)*.6,l[1]+n(5)*.6,l[2]);cam.rotateZ(n(6)*.25);cam.updateProjectionMatrix()}
// ---------- mundo ----------
function world(t){let cy=0,off=0,sp=0;
 if(t<CUT2){const d=Math.max(0,t-SNAP);cy=-4.9*d*d-(t>.32?.05:0)-(t>.66?.07:0)}
 else if(t<IMPA){off=(t-CUT2)*13+20;sp=1}else if(t<CUTB)off=(IMPA-CUT2)*13+20;else if(t<IMPB){off=(t-CUTB)*13;sp=1}else off=(IMPB-CUTB)*13;
 cab.position.set(0,cy,0);rot(cab,0,0,sp?.012*Math.sin(t*31):0);shaft.position.y=((off%P)+P)%P-P/2;
 const isB=t>=CUTB+.12;top.visible=!isB;dm.visible=!isB;key.position.set(...(isB?[2.4,8,3.2]:[2.6,6.5,6]));
 streaks.forEach((m,i)=>{const side=i%2?1:-1;m.visible=sp>0;m.position.set(side*(1.65+rnd(i)*.55),((rnd(i+50)*18+t*(26+rnd(i+7)*12))%18)-7,rnd(i+20)*3.6-1);m.scale.y=1.3+rnd(i+3)*2;m.material.opacity=.5*sp});
 const dead=t>=IMPA&&t<CUTB||t>=IMPB;ground.visible=dead;const fk=sp&&(Math.sin(t*47)+Math.sin(t*31)>1.25)?.25:1;lamp.intensity=(dead?5:9)*fk;lampM.emissiveIntensity=2*fk;red.intensity=sp?9*(.5+.5*Math.sin(t*12)):0;if(isB)red.position.y=2.6;else red.position.y=CH-.6;
 {const{x}=disp.userData;x.fillStyle='#120608';x.fillRect(0,0,256,128);x.fillStyle='#ff3b30';x.font='100px Anton';x.textAlign='center';x.textBaseline='middle';const fl=t<SNAP?20:t<IMPA?Math.max(1,Math.ceil(20-19*((t-SNAP)/(IMPA-SNAP)))):0;x.fillText(t<SNAP?'20':fl?'▼ '+fl:'--',128,70);disp.needsUpdate=true}
 cables(t,cy);
 sparks.forEach((m,i)=>{const b=[.32,.66,SNAP][i%3],d=t-b,L=.35+rnd(i)*.5;m.visible=d>0&&d<L&&t<CUT2;if(m.visible){const a=rnd(i+3)*6.28,v=1.5+rnd(i+8)*3.5;m.position.set([-.17,.17,0][i%3]+Math.cos(a)*v*d,BR+(rnd(i+1)*4-.6)*d-5*d*d,Math.sin(a)*v*d+.1);m.scale.setScalar(1.5*(1-d/L));m.rotation.set(d*20,d*9,0)}});
 const d=t>=IMPB?t-IMPB:t>=IMPA&&t<CUTB?t-IMPA:-1;dust.forEach((m,i)=>{m.visible=d>=0&&d<1.3;if(!m.visible)return;const a=rnd(i)*6.28,k=1-Math.exp(-d*3.5),r=(1.3+rnd(i+4)*1.5)*k+.5;let x=Math.cos(a)*r,z=Math.sin(a)*r;m.position.set(cl(x*1.1,-2.1,2.1),.05+rnd(i+6)*1.1*k,z+.35);m.scale.setScalar((.6+rnd(i+2)*1.3)*(.4+k));m.rotation.set(i,d+i,0);m.material.opacity=.75*(1-ss(.2,1.2,d))})}
// ---------- rótulos 2D ----------
const out=document.createElement('canvas');out.width=W;out.height=H;const X=out.getContext('2d');document.body.append(out);
const txt=(s,x,y,size,col,o={})=>{X.save();X.translate(x,y);X.rotate(o.rot||0);X.scale(o.sc??1,o.sc??1);X.globalAlpha=o.al??1;X.font=`${o.w||''} ${size}px ${o.f||'Anton'}, "Noto Color Emoji"`;X.textAlign=o.align||'center';X.textBaseline='middle';X.lineJoin='round';if(o.glow){X.shadowColor=o.glow;X.shadowBlur=30*K}if(o.st!==0){X.strokeStyle='#000';X.lineWidth=o.st||size*.15;X.strokeText(s,0,0);X.shadowOffsetY=6*K}X.shadowBlur=o.glow?30*K:0;X.fillStyle=col;X.fillText(s,0,0);X.restore()};
const pill=(s,y,bg,k)=>{if(k<=0)return;X.save();X.translate(540,y);X.scale(back(k),back(k));X.font='62px Anton';const w=X.measureText(s).width+64;X.fillStyle=bg;X.beginPath();X.roundRect(-w/2,-50,w,100,14);X.fill();X.fillStyle='#111';X.textAlign='center';X.textBaseline='middle';X.fillText(s,0,4);X.restore()};
const proj=(x,y,z)=>{const v=new THREE.Vector3(x,y,z).project(cam);return[(v.x+1)*540,(1-v.y)*960]};
const arrow=(x,y,len,col,k,ang=0,w=1)=>{if(k<=0)return;X.save();X.translate(x,y);X.rotate(ang);X.scale(back(k)*w,back(k)*w);X.beginPath();X.moveTo(-20,-len/2);X.lineTo(20,-len/2);X.lineTo(20,len/2-55);X.lineTo(56,len/2-55);X.lineTo(0,len/2+10);X.lineTo(-56,len/2-55);X.lineTo(-20,len/2-55);X.closePath();X.lineWidth=16;X.strokeStyle='#000';X.lineJoin='round';X.stroke();X.fillStyle=col;X.fill();X.restore()};
function caps(t){for(const[li,a,b]of GROUPS){const[o,ws]=WORDS[li];const st=o+ws[a][1]-.06,next=GROUPS[GROUPS.findIndex(g=>g[0]==li&&g[1]==a)+1];let en=next&&next[0]==li?o+ws[next[1]][1]-.06:o+(ws[b-1][3]||ws[b-1][1]+.6);en=Math.min(en,o+ws[b-1][1]+1.0);if(t<st||t>=en)continue;
  X.font='104px Anton';const list=ws.slice(a,b),gap=26,wd=list.map(w=>X.measureText(w[0].toUpperCase()).width);let rows=[[]],cur=0;list.forEach((w,i)=>{if(cur+wd[i]>900&&rows.at(-1).length){rows.push([]);cur=0}rows.at(-1).push(i);cur+=wd[i]+gap});
  rows.forEach((r,ri)=>{let tw=r.reduce((s,i)=>s+wd[i],0)+gap*(r.length-1),x=540-tw/2;r.forEach(i=>{const w=list[i],on=t-(o+w[1]-.03);const cx=x+wd[i]/2,cy=1475+ri*128;if(on>=0)txt(w[0].toUpperCase(),cx,cy,104,w[2]?'#ffd60a':'#fff',{sc:.82+.18*back(on/.13)});else txt(w[0].toUpperCase(),cx,cy,104,'#cfd3da',{al:.32,sc:.92});x+=wd[i]+gap})})}}
function overlay(t){X.setTransform(K,0,0,K,0,0);
 let g=X.createRadialGradient(540,900,560,540,960,1180);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.62)');X.fillStyle=g;X.fillRect(0,0,1080,1920);
 g=X.createLinearGradient(0,0,0,420);g.addColorStop(0,'rgba(0,0,0,.6)');g.addColorStop(1,'rgba(0,0,0,0)');X.fillStyle=g;X.fillRect(0,0,1080,420);
 txt('¿SOBREVIVIRÍAS? · EL ASCENSOR',540,130,44,'#e8eaf0',{f:'Oswald',w:600,st:6});
 if(t<CUTA){const k=back((t+.25)/.3);txt('¿TÚ SABRÍAS',540,270,118,'#ffd60a',{sc:k});txt('QUÉ HACER?',540,405,118,'#ffd60a',{sc:k})}
 if(t>=CUTA&&t<IMPA){pill('A · SALTAS',235,'#ffb020',(t-CUTA)/.25);
  const a=t-CUTA-2.45,b=1-ss(1.75,1.9,a);if(a>0&&b>0){const c1=proj(-1.36,1.75,1.3),c2=proj(.62,1.75,.4);X.globalAlpha=b;arrow(c1[0]+4,c1[1]+Math.sin(t*14)*10,270,'#ff4b3e',a/.25);arrow(c2[0],c2[1]-10+Math.sin(t*14)*10,270,'#ffd60a',(a-.45)/.25);X.globalAlpha=1;
   if(a>.7)txt('MISMA VELOCIDAD',540,385,96,'#fff',{sc:back((a-.7)/.22)*b,rot:-.04})}
  const f=t-(L2+4.62);if(f>0)txt('¡FLOTAS!',540,390,150,'#ffd60a',{sc:back(f/.22),rot:-.05})}
 if(t>=IMPA&&t<CUTB){const d=t-IMPA;txt('¡CATACRAC!',540,390,165,'#ff4b3e',{sc:back(d/.2),rot:-.06});if(d>.45)txt('❌',540,590,170,'#fff',{sc:back((d-.45)/.2),st:.01})}
 if(t>=CUTB){pill('B · TE TUMBAS',235,'#3d9bff',(t-CUTB)/.25);const a=t-(L3+2.1);
  if(a>0&&t<IMPB){const pts=[[-.18,-.62],[-.18,-.1],[-.82,-.16],[.46,-.16],[-.34,.62],[-.0,.62]];pts.forEach(([x,z],i)=>{const p=proj(x,.45,z);const k=(a-i*.07)/.2;if(k>0){X.save();const r=62+10*Math.sin(t*9+i);X.globalAlpha=.2;X.fillStyle='#35e07a';X.beginPath();X.arc(p[0],p[1],r*back(k),0,7);X.fill();X.globalAlpha=1;X.lineWidth=9;X.strokeStyle='#35e07a';X.stroke();X.restore()}});
   txt('GOLPE REPARTIDO',540,385,100,'#35e07a',{sc:back(a/.22),rot:-.035})}
  const h=t-IMPB;if(h>.5){txt('TU MEJOR OPCIÓN ✅',540,385,98,'#35e07a',{sc:back((h-.5)/.22),rot:-.035})}}
 caps(t);
 const fl=t>=IMPB?t-IMPB:t>=CUTB?9:t>=IMPA?t-IMPA:9;let w=.95*(1-cl(fl/.16));for(const c of[CUT2,CUTA])if(Math.abs(t-c)<.05)w=Math.max(w,.35);
 if(w>0){X.fillStyle=`rgba(255,255,255,${w})`;X.fillRect(0,0,1080,1920)}
 const wp=(t-CUTB+.12)/.3;if(wp>0&&wp<1){X.fillStyle='#3d9bff';const y=lerp(-1,1,wp)*1920*1.15;X.save();X.transform(1,-.12,0,1,0,60);X.fillRect(-20,y-150,1120,2220);X.restore()}
 X.fillStyle='rgba(255,255,255,.12)';X.fillRect(0,1908,1080,12);X.fillStyle='#ff2d2d';X.fillRect(0,1908,1080*t/DUR,12);X.setTransform(1,0,0,1,0,0)}
window.renderAt=(t,q=.95)=>{world(t);pose(t);camera(t);R.render(S,cam);X.drawImage(R.domElement,0,0,W,H);S.updateMatrixWorld();overlay(t);return out.toDataURL('image/jpeg',q)};
await document.fonts.load('60px Anton');await document.fonts.load('600 40px Oswald');
chest.material.map.userData.x.clearRect(0,0,128,128);{const x=chest.material.map.userData.x;x.fillStyle='#fff';x.font='110px Anton';x.textAlign='center';x.textBaseline='middle';x.fillText('?',64,70);chest.material.map.needsUpdate=true}
window.DUR=DUR;window.ready=true;
