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
 try{const url=new URL(href,location.origin);if(url.origin!==location.origin||url.pathname!=='/')return null;
 const positive=k=>{const s=url.searchParams.get(k);return /^\d+$/.test(s||'')&&Number.isSafeInteger(Number(s))&&Number(s)>0?Number(s):null};
 const order=positive('order'),client=positive('client');
 if(order)return {kind:'order',id:order,part:positive('part'),comment:positive('comment')};
 if(client)return {kind:'client',id:client};
 }catch{}
 return null;
}
export function openRecordLink(href){const ref=recordLink(href);if(!ref)return false;window.dispatchEvent(new CustomEvent('sc:record-link',{detail:ref}));return true}
