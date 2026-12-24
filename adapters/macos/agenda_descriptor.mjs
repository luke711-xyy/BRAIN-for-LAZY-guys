// Pure descriptor builder: one text element per task to respect Atoll's row limit.
// The full note remains in the ledger and (when dated) Apple Calendar.
const color={red:0.29,green:0.64,blue:0.99,alpha:1};
const element=text=>({type:'text',text:String(text).slice(0,200),font:{size:13,weight:'regular',design:'default',isMonospacedDigit:false},alignment:'leading'});
export function agendaDescriptor(d,{bundleIdentifier,experienceID,timeZone}){
  if(!Array.isArray(d.tasks)||!Number.isInteger(d.revision))throw Error('invalid agenda');
  const todos=d.tasks.filter(t=>t.status==='todo');
  const ordered=todos.sort((a,b)=>(Date.parse(a.due)||Infinity)-(Date.parse(b.due)||Infinity));
  const visible=ordered.slice(0,6);
  for(const t of visible)if(typeof t.note!=='string')throw Error('missing task note; regenerate current projection');
  const rows=visible.map(t=>element(`${t.due?new Date(t.due).toLocaleString('zh-CN',{timeZone,month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}):'无截止'}  ·  ${t.title}${t.note?'\n备注：'+t.note:''}`));
  if(!rows.length)rows.push(element('暂无安排'));
  const descriptor={id:experienceID,bundleIdentifier,priority:'normal',accentColor:color,metadata:{},tab:{title:'Second Brain 日程',iconSymbolName:'calendar',preferredHeight:Math.max(160,Math.min(380,120+rows.length*28+visible.filter(t=>t.note).length*26)),allowWebInteraction:false,sections:[{id:'agenda',title:`待办 ${todos.length} 项`,layout:'stack',elements:rows}],footnote:`日程账本 · v${d.revision}`}};
  return {descriptor,count:todos.length};
}
