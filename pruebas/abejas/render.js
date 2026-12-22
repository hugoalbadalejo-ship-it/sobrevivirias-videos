const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');
const [,,mode,a,b,w]=process.argv;
(async()=>{const srv=http.createServer((q,r)=>{const f=path.join(__dirname,decodeURIComponent(q.url.split('?')[0]));if(!f.startsWith(__dirname)||!fs.existsSync(f)||fs.statSync(f).isDirectory()){r.writeHead(404);return r.end()}
 r.writeHead(200,{'content-type':{'.html':'text/html','.js':'text/javascript'}[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(r)}).listen(0,'127.0.0.1');await new Promise(r=>srv.on('listening',r));
 const br=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});const p=await br.newPage();
 p.on('console',m=>/error/i.test(m.type())&&console.log(m.text()));p.on('pageerror',e=>console.log('ERR',e.message));
 await p.goto(`http://127.0.0.1:${srv.address().port}/index.html?w=${w||1080}`);await p.waitForFunction('window.ready',{timeout:60000});
 const list=mode=='shots'?a.split(',').map(Number).map(t=>[t,`shots/${t.toFixed(2)}.jpg`]):await(async()=>{const D=+(process.env.END||Math.round((await p.evaluate("DUR"))*30)),l=[];for(let i=+a;i<D;i+=+b)l.push([i/30,`frames/${String(i).padStart(4,'0')}.jpg`]);return l})();
 fs.mkdirSync('shots',{recursive:true});fs.mkdirSync('frames',{recursive:true});const t0=Date.now();
 for(const[t,f]of list){const d=await p.evaluate(t=>renderAt(t),t);fs.writeFileSync(f,Buffer.from(d.split(',')[1],'base64'))}
 console.log(list.length,'frames',((Date.now()-t0)/list.length)|0,'ms/frame');await br.close();srv.close()})();
