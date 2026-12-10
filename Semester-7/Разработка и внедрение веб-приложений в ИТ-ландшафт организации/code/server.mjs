import http from 'node:http';
import crypto from 'node:crypto';
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';

const random=()=>crypto.randomBytes(32).toString('base64url');
export function verifyIdToken(token,keys,{issuer,audience,nonce,now=Math.floor(Date.now()/1000)}) {
  const parts=token.split('.'); if(parts.length!==3) throw Error('token format');
  const [h,p,s]=parts; const header=JSON.parse(Buffer.from(h,'base64url')); const c=JSON.parse(Buffer.from(p,'base64url'));
  if(header.alg!=='RS256') throw Error('algorithm');
  const jwk=keys.find(k=>k.kid===header.kid&&k.kty==='RSA'&&(!k.use||k.use==='sig')&&(!k.alg||k.alg==='RS256'));
  if(!jwk||!crypto.verify('RSA-SHA256',Buffer.from(h+'.'+p),crypto.createPublicKey({key:jwk,format:'jwk'}),Buffer.from(s,'base64url'))) throw Error('signature');
  const aud=Array.isArray(c.aud)?c.aud:[c.aud];
  if(c.iss!==issuer||!aud.includes(audience)||(aud.length>1&&c.azp!==audience)||typeof c.exp!=='number'||c.exp<=now||c.iat>now+30||c.nbf>now+30||c.nonce!==nonce||typeof c.sub!=='string'||!c.sub) throw Error('claims');
  return c;
}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const port=Number(process.env.PORT||8080),version=process.env.APP_VERSION||'0.1.0';
const issuer=process.env.OIDC_ISSUER||'http://localhost:18080/realms/minor';
const internal=process.env.OIDC_INTERNAL||issuer;
const origin=process.env.APP_ORIGIN||'http://localhost:18081';
const client=process.env.OIDC_CLIENT_ID||'minor-portal';
const secret=process.env.OIDC_CLIENT_SECRET;
const sessions=new Map(),pending=new Map(),metrics=new Map();
const dataPath=process.env.DATA_PATH||'/tmp/minor-tickets.json';
let tickets=[];try{tickets=JSON.parse(fs.readFileSync(dataPath));}catch(e){if(e.code!=='ENOENT')throw e;}
const persist=()=>{fs.writeFileSync(dataPath+'.tmp',JSON.stringify(tickets));fs.renameSync(dataPath+'.tmp',dataPath);};
let idpUp=0;setInterval(async()=>{try{idpUp=(await fetch(internal+'/.well-known/openid-configuration',{signal:AbortSignal.timeout(2000)})).ok?1:0;}catch{idpUp=0;}},4000).unref();
setInterval(()=>{const n=Date.now();for(const [k,v]of sessions)if(v.expires<n)sessions.delete(k);for(const[k,v]of pending)if(v.expires<n)pending.delete(k);},60000).unref();
function page(title,body){return `<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${title}</title><style>body{font:18px system-ui;margin:45px auto;max-width:950px;padding:24px;color:#17233b;background:#f4f7fb}article{padding:28px;background:white;border-radius:16px}a,button{display:inline-block;background:#2452bd;color:white;padding:12px 18px;border:0;border-radius:8px;text-decoration:none}input{font:inherit;padding:12px;width:65%}pre{white-space:pre-wrap;background:#eaf0f9;padding:16px}li{margin:12px 0}small{color:#53627d}</style><article><small>Учебный портал самообслуживания · версия ${esc(version)}</small><h1>${title}</h1>${body}</article></html>`;}
async function body(req){let s='';for await(const b of req){s+=b;if(s.length>16384)throw Error('body too large');}return JSON.parse(s||'{}');}
export const server=http.createServer(async(req,res)=>{
 const started=performance.now(),url=new URL(req.url,'http://local');
 const path=url.pathname,route=path.replace(/\/api\/requests\/[^/]+$/,'/api/requests/:id');
 const trace=crypto.randomUUID();res.setHeader('X-Request-ID',trace);res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','no-referrer');res.setHeader('Cache-Control','no-store');
 const sid=req.headers.cookie?.split('; ').find(x=>x.startsWith('sid='))?.slice(4);
 let session=sessions.get(sid);if(session&&session.expires<Date.now()){sessions.delete(sid);session=null;}
 const json=(status,obj)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(obj));};
 const html=s=>{res.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});res.end(s);};
 const cookie=(name,value,maxAge)=>`${name}=${value}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAge}${origin.startsWith('https:')?'; Secure':''}`;
 const csrf=()=>session&&req.headers['x-csrf-token']===session.csrf&&(!req.headers.origin||req.headers.origin===origin);
 res.on('finish',()=>{if(path==='/metrics')return;const key=JSON.stringify([req.method,route,String(res.statusCode)]);const m=metrics.get(key)||{n:0,sum:0,buckets:Array(7).fill(0)};const sec=(performance.now()-started)/1000;m.n++;m.sum+=sec;[.005,.01,.025,.05,.1,.5,2].forEach((b,i)=>{if(sec<=b)m.buckets[i]++;});metrics.set(key,m);console.log(JSON.stringify({event:'http_request',method:req.method,route,status:res.statusCode,duration_ms:Math.round(sec*1000),trace_id:trace,version}));});
 try{
  if(path==='/health')return json(200,{status:'ok',version});
  if(path==='/ready')return json(200,{status:'ready',storage:'local-json',version});
  if(path==='/demo/fail')return json(500,{error:'deliberate laboratory failure',trace_id:trace});
  if(path==='/metrics'){
   let out='# TYPE http_requests_total counter\n# TYPE http_request_duration_seconds histogram\n';
   for(const[k,m]of metrics){const[method,route,code]=JSON.parse(k);const labels=`method=${JSON.stringify(method)},route=${JSON.stringify(route)},code="${code}",version="${version}"`;out+=`http_requests_total{${labels}} ${m.n}\nhttp_request_duration_seconds_sum{${labels}} ${m.sum}\nhttp_request_duration_seconds_count{${labels}} ${m.n}\n`;[.005,.01,.025,.05,.1,.5,2].forEach((b,i)=>{out+=`http_request_duration_seconds_bucket{${labels},le="${b}"} ${m.buckets[i]}\n`;});out+=`http_request_duration_seconds_bucket{${labels},le="+Inf"} ${m.n}\n`;}
   out+=`# TYPE dependency_up gauge\ndependency_up{dependency="keycloak"} ${idpUp}\n# TYPE app_info gauge\napp_info{version="${version}"} 1\n`;
   res.writeHead(200,{'Content-Type':'text/plain; version=0.0.4'});return res.end(out);
  }
  if(path==='/auth/login'){
   const state=random(),nonce=random(),verifier=random(),tx=random();pending.set(tx,{state,nonce,verifier,expires:Date.now()+300000});
   const u=new URL(issuer+'/protocol/openid-connect/auth');for(const[k,v]of Object.entries({client_id:client,redirect_uri:origin+'/auth/callback',response_type:'code',scope:'openid profile email',state,nonce,code_challenge:crypto.createHash('sha256').update(verifier).digest('base64url'),code_challenge_method:'S256'}))u.searchParams.set(k,v);
   res.writeHead(302,{Location:u.href,'Set-Cookie':cookie('oauth_tx',tx,300)});return res.end();
  }
  if(path==='/auth/callback'){
   const tx=req.headers.cookie?.split('; ').find(x=>x.startsWith('oauth_tx='))?.slice(9);const flow=pending.get(tx);pending.delete(tx);
   if(!flow||flow.expires<Date.now()||flow.state!==url.searchParams.get('state')||!url.searchParams.get('code'))return json(400,{error:'invalid OAuth state or code'});
   const response=await fetch(internal+'/protocol/openid-connect/token',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({grant_type:'authorization_code',code:url.searchParams.get('code'),client_id:client,client_secret:secret||'',redirect_uri:origin+'/auth/callback',code_verifier:flow.verifier}),signal:AbortSignal.timeout(8000)});
   if(!response.ok)return json(401,{error:'code exchange failed'});
   const tokens=await response.json();const jwks=await(await fetch(internal+'/protocol/openid-connect/certs',{signal:AbortSignal.timeout(5000)})).json();const c=verifyIdToken(tokens.id_token,jwks.keys,{issuer,audience:client,nonce:flow.nonce});
   const id=random();sessions.set(id,{user:{sub:c.sub,name:c.name||c.preferred_username||'Учебный пользователь',email:c.email,roles:c.realm_access?.roles||[]},csrf:random(),expires:Math.min(Date.now()+3600000,c.exp*1000)});
   res.writeHead(302,{Location:'/', 'Set-Cookie':[cookie('sid',id,3600),cookie('oauth_tx','',0)]});return res.end();
  }
  if(path==='/api/me')return session?json(200,{...session.user,csrf:session.csrf}):json(401,{error:'authentication required'});
  if(path==='/auth/logout'&&req.method==='POST'){
   if(!session)return json(401,{error:'authentication required'});if(!csrf())return json(403,{error:'CSRF'});sessions.delete(sid);res.setHeader('Set-Cookie',cookie('sid','',0));return json(200,{status:'local session ended'});
  }
  if(path.startsWith('/api/')){
   if(!session)return json(401,{error:'authentication required'});
   if(req.method!=='GET'&&!csrf())return json(403,{error:'CSRF'});
   if(path==='/api/admin')return session.user.roles.includes('portal-admin')?json(200,{status:'admin allowed'}):json(403,{error:'role required'});
   const admin=session.user.roles.includes('portal-admin');
   if(path==='/api/requests'&&req.method==='GET')return json(200,tickets.filter(x=>x.owner===session.user.sub||admin).map(t=>({id:t.id,title:t.title,status:t.status})));
   if(path==='/api/requests'&&req.method==='POST'){
    const b=await body(req);if(typeof b.title!=='string'||b.title.trim().length<3||b.title.length>200||Object.keys(b).some(k=>k!=='title'))return json(400,{error:'only title allowed, length 3..200'});
    const key=req.headers['idempotency-key'];if(typeof key!=='string'||key.length>100||key.length<8)return json(400,{error:'Idempotency-Key required (8..100 chars)'});
    const old=tickets.find(t=>t.owner===session.user.sub&&t.key===key);if(old)return old.title===b.title.trim()?json(200,{id:old.id,title:old.title,status:old.status}):json(409,{error:'key payload mismatch'});
    const t={id:crypto.randomUUID(),title:b.title.trim(),status:'new',owner:session.user.sub,key};tickets.push(t);persist();return json(201,{id:t.id,title:t.title,status:t.status});
   }
   const id=path.match(/^\/api\/requests\/([a-z0-9-]+)$/)?.[1];const t=tickets.find(x=>x.id===id);
   if(id){if(!t||(!admin&&t.owner!==session.user.sub))return json(404,{error:'not found'});
    if(req.method==='GET')return json(200,{id:t.id,title:t.title,status:t.status});
    if(req.method==='PATCH'){const b=await body(req);if(Object.keys(b).some(k=>k!=='title')||typeof b.title!=='string'||b.title.trim().length<3||b.title.length>200)return json(400,{error:'only title can be changed'});t.title=b.title.trim();persist();return json(200,{id:t.id,title:t.title,status:t.status});}
    if(req.method==='DELETE'){tickets=tickets.filter(x=>x!==t);persist();return json(204,null);}
   }
   return json(404,{error:'not found'});
  }
  if(path==='/')return html(page('Портал заявок',!session?'<p>Подайте заявку в службу поддержки и следите за её состоянием.</p><a href="/auth/login">Войти через Keycloak</a>':`<h2>Профиль</h2><pre id="profile">${esc(JSON.stringify({name:session.user.name,email:session.user.email,roles:session.user.roles},null,2))}</pre><h2>Новая заявка</h2><input id="title" placeholder="Краткое описание проблемы"><button id="create">Отправить</button><h2>Мои заявки</h2><pre id="requests"></pre><button id="logout">Выйти</button><script>const csrf=${JSON.stringify(session.csrf)};async function refresh(){document.querySelector('#requests').textContent=JSON.stringify(await(await fetch('/api/requests')).json(),null,2)};refresh();document.querySelector('#create').onclick=async()=>{await fetch('/api/requests',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({title:document.querySelector('#title').value})});refresh()};document.querySelector('#logout').onclick=async()=>{await fetch('/auth/logout',{method:'POST',headers:{'X-CSRF-Token':csrf}});location.href='/'};</script>`));
  return json(404,{error:'not found'});
 }catch(e){console.log(JSON.stringify({event:'request_failed',error_type:e.name,trace_id:trace}));if(!res.headersSent)json(500,{error:'request failed',trace_id:trace});else res.end();}
});
if(process.argv[1]===fileURLToPath(import.meta.url))server.listen(port,'0.0.0.0',()=>console.log(JSON.stringify({event:'started',port,version})));
