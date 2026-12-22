// Librería "bloques": personajes, perro, utilidades y rótulos
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
export const cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), lerp=(a,b,k)=>a+(b-a)*k;
export const ss=(a,b,x)=>{x=cl((x-a)/(b-a));return x*x*(3-2*x)}, lin=(a,b,x)=>cl((x-a)/(b-a));
export const back=x=>{x=cl(x);const c=1.9;return 1+(c+1)*(x-1)**3+c*(x-1)**2};
export const rnd=s=>{const x=Math.sin(s*127.1+311.7)*43758.5453;return x-Math.floor(x)};
export const mat=(c,o={})=>new THREE.MeshStandardMaterial({color:c,roughness:.45,metalness:0,...o});
export const box=(w,h,d,m,r=.04)=>{const g=r?new RoundedBoxGeometry(w,h,d,2,r):new THREE.BoxGeometry(w,h,d);const o=new THREE.Mesh(g,m);o.castShadow=o.receiveShadow=true;return o};
export const at=(o,x,y,z,p)=>{o.position.set(x,y,z);p&&p.add(o);return o};
export const rot=(o,x=0,y=0,z=0)=>o.rotation.set(x,y,z);
export const canvasTex=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');f&&f(x,w,h);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;t.userData={x,c};return t};
function drawFace(tex,o,hair){const {x}=tex.userData;x.setTransform(.5,0,0,.5,0,0);x.clearRect(0,0,512,512);const{eye=1,px=0,py=0,brow=0,mouth='smile',mo=1,sweat=0,dots=0}=o;x.lineCap='butt';
 for(const s of[-1,1]){const ex=256+s*96,ey=235;x.lineWidth=13;x.strokeStyle='#22140e';
  if(eye<.12){x.lineCap='round';x.lineWidth=16;x.beginPath();x.arc(ex,ey+25,48,Math.PI*1.12,Math.PI*1.88);x.stroke()}
  else{x.fillStyle='#fff';x.beginPath();x.ellipse(ex,ey,64,72*eye,0,0,7);x.fill();x.stroke();x.fillStyle='#22140e';x.beginPath();x.arc(ex+px*26,ey+py*26,25,0,7);x.fill();x.fillStyle='#fff';x.beginPath();x.arc(ex+px*26+9,ey+py*26-10,9,0,7);x.fill()}
  x.save();x.translate(ex,ey-104-14*eye);x.rotate(s*brow);x.fillStyle=hair;x.beginPath();x.roundRect(-54,-13,108,26,10);x.fill();x.restore()}
 x.fillStyle='#5b1220';x.strokeStyle='#22140e';x.lineWidth=11;
 if(mouth=='o'){x.beginPath();x.ellipse(256,398,44+10*mo,20+48*mo,0,0,7);x.fill();x.stroke();x.save();x.clip();x.fillStyle='#ee6b7c';x.beginPath();x.ellipse(256,398+52*mo,40,30,0,0,7);x.fill();x.restore()}
 else if(mouth=='smile'){x.beginPath();x.moveTo(170,362);x.quadraticCurveTo(256,385,342,362);x.quadraticCurveTo(320,465,256,465);x.quadraticCurveTo(192,465,170,362);x.fill();x.stroke();x.save();x.clip();x.fillStyle='#fff';x.fillRect(170,355,180,36);x.restore()}
 else if(mouth=='puff'){x.save();x.fillStyle='rgba(255,120,110,.55)';for(const s of[-1,1]){x.beginPath();x.ellipse(256+s*128,390,62,52,0,0,7);x.fill()}x.restore();x.beginPath();x.ellipse(256,396,24,18,0,0,7);x.fill();x.stroke()}
 else if(mouth=='line'){x.lineWidth=15;x.lineCap='round';x.beginPath();x.moveTo(200,396);x.quadraticCurveTo(256,404,312,388);x.stroke()}
 else{x.fillStyle='#fff';x.beginPath();x.roundRect(176,366,160,60,20);x.fill();x.stroke();x.lineWidth=7;for(let i=1;i<4;i++){x.beginPath();x.moveTo(176+i*40,368);x.lineTo(176+i*40,424);x.stroke()}x.beginPath();x.moveTo(180,396);x.lineTo(332,396);x.stroke()}
 if(sweat){x.fillStyle='#6fc6ff';x.beginPath();x.ellipse(462,190+sweat*60,17,27,0,0,7);x.fill()}
 if(dots){[[256,318,30],[108,350,24],[404,352,26],[150,120,22],[362,112,24],[256,90,20],[70,230,20],[446,226,20],[190,470,18],[336,474,20]].slice(0,dots).forEach(([a,b,q])=>{x.fillStyle='#e8453c';x.strokeStyle='#a32018';x.lineWidth=6;x.beginPath();x.arc(a,b,q,0,7);x.fill();x.stroke();x.fillStyle='rgba(255,255,255,.7)';x.beginPath();x.arc(a-q*.3,b-q*.35,q*.25,0,7);x.fill()})}
 tex.needsUpdate=true}
export const HIP=.74;
export function human({shirt=0xc3263f,trim=0x8f1a2e,pants=0x2f5fa8,skin=0xf0b487,hair=0x4a2c1c,girl=false,mark='',shoes=0xf4f4f4,scale=1}={}){
 const g=new THREE.Group(),body=new THREE.Group();g.add(body);g.scale.setScalar(scale);const M=mat(shirt),Mt=mat(trim),Ms=mat(skin),hm=mat(hair,{roughness:.7});
 const torso=new THREE.Group();body.add(torso);at(box(.72,.68,.4,M,.06),0,.34,0,torso);at(box(.74,.09,.42,Mt,.03),0,.06,0,torso);at(box(.34,.07,.36,Mt,.03),0,.67,0,torso);
 if(mark){const m=new THREE.Mesh(new THREE.PlaneGeometry(.3,.3),new THREE.MeshStandardMaterial({transparent:true,roughness:.5,map:canvasTex(128,128,x=>{x.fillStyle='#fff';x.font='110px Anton';x.textAlign='center';x.textBaseline='middle';x.fillText(mark,64,70)})}));at(m,0,.38,.205,torso)}
 const head=new THREE.Group();at(head,0,.69,0,body);at(box(.7,.62,.62,Ms,.12),0,.33,0,head);
 const ft=canvasTex(256,256),fm=new THREE.Mesh(new THREE.PlaneGeometry(.62,.62),new THREE.MeshStandardMaterial({map:ft,transparent:true,roughness:.5,polygonOffset:true,polygonOffsetFactor:-2}));at(fm,0,.34,.314,head);
 at(box(.76,.2,.7,hm,.07),0,.66,-.01,head);at(box(.76,girl?.62:.42,.2,hm,.07),0,girl?.35:.45,-.27,head);for(const s of[-1,1])at(box(.1,girl?.5:.26,.42,hm,.04),s*.35,girl?.4:.52,-.08,head);
 if(girl){at(box(.76,.12,.1,hm,.04),0,.59,.3,head);for(const s of[-1,1]){at(box(.17,.46,.17,hm,.05),s*.44,.2,-.12,head);at(box(.19,.08,.19,mat(0xff5fa2),.03),s*.44,.42,-.12,head)}}
 else{[[-.24,.1],[-.05,.14],[.15,.1],[.29,.07]].forEach(([x,h],i)=>{const b=box(.18,h+.06,.1,hm,.04);b.rotation.z=(i-1.5)*.12;at(b,x,.6-h/4,.3,head)});const tf=box(.16,.2,.16,hm,.05);tf.rotation.z=-.4;at(tf,.08,.8,0,head)}
 const limb=(x,y,w,len,c1,c2,h2)=>{const q=new THREE.Group();at(q,x,y,0,body);at(box(w,len-h2+.04,w+.06,c1,.05),0,-(len-h2)/2,0,q);at(box(w*1.02,h2,w+.08,c2,.05),0,-len+h2/2,0,q);return q};
 const aL=limb(-.5,.62,.25,.72,M,Ms,.2),aR=limb(.5,.62,.25,.72,M,Ms,.2),P=mat(pants),Sh=mat(shoes),lL=limb(-.19,0,.32,.74,P,Sh,.16),lR=limb(.19,0,.32,.74,P,Sh,.16);
 const hx='#'+new THREE.Color(hair).getHexString();let last='';
 const h={g,body,torso,head,aL,aR,lL,lR,face(o){const k=JSON.stringify(o);if(k!=last){last=k;drawFace(ft,o,hx)}},
  reset(x=0,y=0,z=0,ry=0){g.visible=true;g.position.set(x,y,z);rot(g,0,ry,0);body.position.set(0,HIP,0);[body,torso,head,lL,lR].forEach(o=>rot(o));rot(aL,0,0,-.1);rot(aR,0,0,.1);return h},
  run(t,k=1,f=11){const s=Math.sin(t*f);rot(lL,s*.95*k);rot(lR,-s*.95*k);rot(aL,-s*1.1*k,0,-.18);rot(aR,s*1.1*k,0,.18);body.position.y=HIP+Math.abs(Math.cos(t*f))*.13*k;body.rotation.x=.18*k;rot(head,-.12*k,0,s*.04);return h},
  walk(t,k=1,f=7){const s=Math.sin(t*f);rot(lL,s*.5*k);rot(lR,-s*.5*k);rot(aL,-s*.45*k,0,-.1);rot(aR,s*.45*k,0,.1);body.position.y=HIP+Math.abs(Math.cos(t*f))*.05*k;return h},
  panic(t){const s=Math.sin(t*26);rot(aL,-.2,0,-2.45+.22*s);rot(aR,-.2,0,2.45-.22*Math.sin(t*26+1.3));return h},
  crouch(k){body.position.y=HIP-.3*k;rot(lL,-1.0*k,0,-.1*k);rot(lR,-1.0*k,0,.1*k);body.rotation.x=.42*k;return h}};
 return h}
export function dogRig(){const g=new THREE.Group(),b=new THREE.Group();g.add(b);const dc=mat(0xd08a45),dd=mat(0x8a5226);
 at(box(.34,.32,.66,dc,.07),0,.36,0,b);at(box(.2,.05,.3,dd,.02),.05,.52,-.08,b);const h=new THREE.Group();at(h,0,.56,.34,b);at(box(.42,.38,.38,dc,.08),0,.1,.05,h);at(box(.24,.17,.2,mat(0xf0cfa2),.05),0,.02,.3,h);at(box(.1,.07,.06,mat(0x1c1210),.02),0,.09,.41,h);
 const e=[-1,1].map(s=>{const q=new THREE.Group();at(q,s*.22,.26,.02,h);at(box(.09,.28,.2,dd,.04),s*.02,-.12,0,q);return q});
 for(const s of[-1,1]){const w=new THREE.Mesh(new THREE.SphereGeometry(.075,16,12),mat(0xffffff,{roughness:.2}));w.scale.z=.5;at(w,s*.11,.17,.235,h);at(new THREE.Mesh(new THREE.SphereGeometry(.035,12,10),mat(0x1c1210,{roughness:.2})),s*.1,.17,.27,h)}
 at(box(.4,.07,.36,mat(0xd92b2b),.03),0,.5,.2,b);const l=[[-.11,.24],[.11,.24],[-.11,-.24],[.11,-.24]].map(([x,z])=>{const q=new THREE.Group();at(q,x,.24,z,b);at(box(.12,.26,.13,dc,.04),0,-.11,0,q);return q});
 const tl=new THREE.Group();at(tl,0,.46,-.32,b);at(box(.09,.34,.09,dd,.04),0,.14,0,tl);
 const D={g,b,h,reset(x,y,z,ry=0){g.visible=true;g.position.set(x,y,z);rot(g,0,ry,0);b.position.y=0;rot(b);rot(h);l.forEach(q=>rot(q));e.forEach((q,i)=>rot(q,0,0,(i?1:-1)*.12));rot(tl,-.7);return D},
  wag(t,k=1){rot(tl,-.7,0,Math.sin(t*20)*.6*k);return D},ears(t,k=1){e.forEach((q,i)=>rot(q,0,0,(i?1:-1)*(.12+k*(1.1+.3*Math.sin(t*24+i)))));return D},
  run(t,f=15){const s=Math.sin(t*f);l.forEach((q,i)=>rot(q,(i<2?s:-s)*.9));b.position.y=Math.abs(s)*.14;rot(b,s*.1);return D.ears(t,.7)}};return D}
// ---------- rótulos 2D ----------
export function hud(X,cam){
 const txt=(s,x,y,size,col,o={})=>{X.save();X.translate(x,y);X.rotate(o.rot||0);X.scale(o.sc??1,o.sc??1);X.globalAlpha=o.al??1;X.font=`${o.w||''} ${size}px ${o.f||'Anton'}, "Noto Color Emoji"`;const w=X.measureText(s).width;if(w>990)X.scale(990/w,990/w);X.textAlign='center';X.textBaseline='middle';X.lineJoin='round';if(o.glow){X.shadowColor=o.glow;X.shadowBlur=34;X.fillStyle=col;X.fillText(s,0,0);X.shadowBlur=0}if(o.st!==0){X.strokeStyle='#000';X.lineWidth=o.st||size*.15;X.strokeText(s,0,0)}X.fillStyle=col;X.fillText(s,0,0);X.restore()};
 const pill=(s,y,bg,k,size=62)=>{if(k<=0)return;X.save();X.translate(540,y);X.scale(back(k),back(k));X.font=size+'px Anton';const w=X.measureText(s).width+64,h=size*1.6;X.fillStyle=bg;X.beginPath();X.roundRect(-w/2,-h/2,w,h,14);X.fill();X.fillStyle='#111';X.textAlign='center';X.textBaseline='middle';X.fillText(s,0,4);X.restore()};
 const stamp=(s,y,col,k,size=100)=>{if(k<=0)return;X.save();X.translate(540,y);X.rotate(-.05);X.scale(back(k),back(k));X.font=size+'px Anton';const w=X.measureText(s).width+70,h=size*1.5;X.fillStyle='rgba(12,6,10,.82)';X.strokeStyle=col;X.lineWidth=9;X.beginPath();X.roundRect(-w/2,-h/2,w,h,16);X.fill();X.stroke();X.fillStyle=col;X.textAlign='center';X.textBaseline='middle';X.fillText(s,0,5);X.restore()};
 const arrow=(x,y,len,col,k,ang=0)=>{if(k<=0)return;X.save();X.translate(x,y);X.rotate(ang);X.scale(back(k),back(k));X.beginPath();for(const[a,b]of[[-20,-len/2],[20,-len/2],[20,len/2-55],[56,len/2-55],[0,len/2+10],[-56,len/2-55],[-20,len/2-55]])X.lineTo(a,b);X.closePath();X.lineWidth=16;X.strokeStyle='#000';X.lineJoin='round';X.stroke();X.fillStyle=col;X.fill();X.restore()};
 const proj=(x,y,z)=>{const v=new THREE.Vector3(x,y,z).project(cam);return[(v.x+1)*540,(1-v.y)*960]};
 // subtítulos: líneas=[{t0,words:[[txt,ini,fin]]}]
 const mk=(lines,keys)=>{const G=[];for(const l of lines){let g=[];const push=()=>{if(g.length)G.push(g);g=[]};for(const[w,a,b]of l.words){const n=g.reduce((s,q)=>s+q.w.length+1,0)+w.length;if(g.length&&(g.length>=3||n>17))push();g.push({w:w.toUpperCase(),a:l.t0+a,b:l.t0+b,k:keys.has(w.toLowerCase().replace(/[^a-záéíóúñ]/g,''))});if(/[.,!?:]$/.test(w))push()}push()}
  return t=>{for(let i=0;i<G.length;i++){const g=G[i],st=g[0].a-.05,nx=G[i+1]?G[i+1][0].a-.05:1e9,en=Math.min(nx,g.at(-1).b+.55);if(t<st||t>=en)continue;X.font='104px Anton';const gap=26,wd=g.map(q=>X.measureText(q.w).width);const tot=wd.reduce((a,b)=>a+b,0)+gap*(g.length-1),sc=Math.min(1,960/tot);let x=540-tot*sc/2;
   g.forEach((q,j)=>{const on=t-q.a+.03,cx=x+wd[j]*sc/2;if(on>=0)txt(q.w,cx,1475,104*sc,q.k?'#ffd60a':'#fff',{sc:.82+.18*back(on/.13)});else txt(q.w,cx,1475,104*sc,'#cfd3da',{al:.38,sc:.92});x+=(wd[j]+gap)*sc})}}};
 const frame=(title,t,D,dark=.5)=>{let g=X.createRadialGradient(540,900,600,540,960,1200);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,`rgba(0,0,0,${dark})`);X.fillStyle=g;X.fillRect(0,0,1080,1920);g=X.createLinearGradient(0,0,0,420);g.addColorStop(0,`rgba(0,0,0,${dark})`);g.addColorStop(1,'rgba(0,0,0,0)');X.fillStyle=g;X.fillRect(0,0,1080,420);txt(title,540,130,44,'#e8eaf0',{f:'Oswald',w:600,st:6})};
 const bar=(t,D)=>{X.fillStyle='rgba(255,255,255,.12)';X.fillRect(0,1908,1080,12);X.fillStyle='#ff2d2d';X.fillRect(0,1908,1080*t/D,12)};
 return{txt,pill,stamp,arrow,proj,mk,frame,bar}}
