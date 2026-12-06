export function linkFor(kind,id,extra={}){
 const url=new URL('/',location.origin);
 url.searchParams.set(kind,String(id));
 for(const [k,v] of Object.entries(extra))if(v)url.searchParams.set(k,String(v));
 return url.href;
}
export async function copyLink(url){
 try{if(navigator.clipboard){await navigator.clipboard.writeText(url);return true}}catch{}
 window.prompt('Скопируйте ссылку (Ctrl+C / ⌘C)',url);return false;
}
// Only recognized same-origin record URLs may open an in-app drawer.
export function recordLink(href){
 try{const url=new URL(href,location.origin);if(url.origin!==location.origin||!['/','/mobile','/mobile/'].includes(url.pathname))return null;
 const positive=k=>{const s=url.searchParams.get(k);return /^\d+$/.test(s||'')&&Number.isSafeInteger(Number(s))&&Number(s)>0?Number(s):null};
 const order=positive('order'),client=positive('client');
 if(order)return {kind:'order',id:order,part:positive('part'),comment:positive('comment')};
 if(client)return {kind:'client',id:client};
 }catch{}
 return null;
}
export function openRecordLink(href){const ref=recordLink(href);if(!ref)return false;window.dispatchEvent(new CustomEvent('sc:record-link',{detail:ref}));return true}

// Linkify copied SC URLs only; never load external resources or interpret HTML.
export function remarkSCLinks(){
 return tree=>{
  function walk(node){
   if(!node.children||['link','image','code','inlineCode'].includes(node.type))return;
   node.children=node.children.flatMap(child=>{
    if(child.type!=='text'){walk(child);return [child]}
    const result=[];let offset=0;
    for(const match of child.value.matchAll(/https?:\/\/[^\s<>()]+/g)){
     const url=match[0].replace(/[.,;!?]+$/,'');
     let allowed=false;
     try{const parsed=new URL(url);allowed=parsed.origin===location.origin&&(['/', '/mobile','/mobile/'].includes(parsed.pathname))&&(!!recordLink(url)||/^[A-Za-z0-9_-]{43}$/.test(parsed.searchParams.get('journal')||''))}catch{}
     if(!allowed)continue;
     if(match.index>offset)result.push({type:'text',value:child.value.slice(offset,match.index)});
     result.push({type:'link',url,children:[{type:'text',value:parsedLabel(url)}]});
     offset=match.index+url.length;
    }
    if(!result.length)return [child];
    if(offset<child.value.length)result.push({type:'text',value:child.value.slice(offset)});
    return result;
   })
  }
  walk(tree)
 }
}
function parsedLabel(url){const ref=recordLink(url);return ref?(ref.kind==='client'?'Клиент #':'Заявка #')+ref.id:'Общий вид заявок'}
