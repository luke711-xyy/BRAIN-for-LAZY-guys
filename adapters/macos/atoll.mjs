// Local-only Atoll JSON-RPC adapter, based on the official atoll-js descriptor schema.
import fs from 'node:fs';
import {randomUUID} from 'node:crypto';
const bundleIdentifier='org.secondbrain.reminders', experienceID='second-brain-reminder-agenda';
const action=process.argv[2];
if(!['check','authorize','show','dismiss'].includes(action)) throw Error('Usage: atoll.mjs check|authorize|show <agenda.json>|dismiss');
const ws=new WebSocket('ws://127.0.0.1:9020');
const received=new Map();
const open=new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=()=>reject(Error('Atoll connection failed'));});
ws.onmessage=e=>{const obj=JSON.parse(e.data);const pending=received.get(obj.id);if(pending){received.delete(obj.id);if(obj.error)pending.reject(Error(obj.error.message));else pending.resolve(obj.result);}};
const rpc=(method,params={})=>new Promise((resolve,reject)=>{const id=randomUUID();let timer=setTimeout(()=>{received.delete(id);reject(Error('RPC timeout'));},action==='authorize'?60000:8000);received.set(id,{resolve:x=>{clearTimeout(timer);resolve(x)},reject:e=>{clearTimeout(timer);reject(e)}});ws.send(JSON.stringify({jsonrpc:'2.0',id,method,params}));});
const color={red:0.29,green:0.64,blue:0.99,alpha:1};
const element=(text,weight='regular',size=13)=>({type:'text',text:String(text).slice(0,200),font:{size,weight,design:'default',isMonospacedDigit:false},alignment:'leading'});
try {
await open;
const version=await rpc('atoll.getVersion');
const auth=await rpc('atoll.checkAuthorization',{bundleIdentifier});
if(action==='check'){console.log(JSON.stringify({version:version.version,authorized:auth.authorized}));}
else if(action==='authorize'){console.log(JSON.stringify(await rpc('atoll.requestAuthorization',{bundleIdentifier})));}
else {
 if(!auth.authorized) throw Error('Atoll authorization needed');
 if(action==='dismiss'){console.log(JSON.stringify(await rpc('atoll.dismissNotchExperience',{experienceID,bundleIdentifier})));}
 else {
  const d=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
  if(!Array.isArray(d.tasks)||!Number.isInteger(d.revision))throw Error('invalid agenda');
  const todos=d.tasks.filter(t=>t.status==='todo');const ordered=todos.sort((a,b)=>(Date.parse(a.due)||Infinity)-(Date.parse(b.due)||Infinity));
  const rows=ordered.slice(0,6).map(t=>element(`${t.due?new Date(t.due).toLocaleString('zh-CN',{timeZone:process.env.SECOND_BRAIN_TIMEZONE||Intl.DateTimeFormat().resolvedOptions().timeZone,month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}):'无截止'}  ·  ${t.title}`));
  if(!rows.length)rows.push(element('暂无安排'));
  const descriptor={id:experienceID,bundleIdentifier,priority:'normal',accentColor:color,metadata:{},tab:{title:'Second Brain 日程',iconSymbolName:'calendar',preferredHeight:Math.max(160,Math.min(380,120+rows.length*28)),allowWebInteraction:false,sections:[{id:'agenda',title:`待办 ${todos.length} 项`,layout:'stack',elements:rows}],footnote:`日程账本 · v${d.revision}`}};
  // Present the same ID rather than creating a fresh tab per refresh.
  let result; try {result=await rpc('atoll.updateNotchExperience',{descriptor});} catch(e) {result=await rpc('atoll.presentNotchExperience',{descriptor});}
  console.log(JSON.stringify({ok:true,count:todos.length,result}));
 }
}
}catch(e){console.error(e.message);process.exitCode=1}finally{ws.close();setTimeout(()=>process.exit(process.exitCode||0),250).unref()}
