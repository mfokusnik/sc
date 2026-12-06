import {mayOpen} from './navigation.js';
import {mobilePart} from './mobile-model.js';
const positive=s=>/^\d+$/.test(s||'')&&Number.isSafeInteger(Number(s))&&Number(s)>0?Number(s):null;
const overlayPages=new Set(['order','client','intake','cartridges','purchase-context']);
export function readWorkspace(search,has,compact,home){
 const p=new URLSearchParams(search),view=p.get('view'),order=positive(p.get('order')),client=positive(p.get('client')),part=positive(p.get('part')),comment=positive(p.get('comment'));
 const validPage=p=>mayOpen(p,has)&&!overlayPages.has(p)&&(p!=='mobile-home'||compact);
 const fallback=compact?'mobile-home':validPage(home)?home:has('orders')?(has('reports')?'overview':'orders'):has('buy')?'parts':'messages';
 const route={page:validPage(view)?view:fallback};
 if(p.get('scan')&&has('orders')){route.page='scan';route.id=p.get('scan').slice(0,80)}
 else if(has('orders')&&/^[A-Za-z0-9_-]{43}$/.test(p.get('journal')||'')){route.page='orders';route.id='shared:'+p.get('journal')}
 else if(route.page==='parts'){route.id=p.get('queue')||undefined;route.part=mobilePart('part:'+p.get('purchase'))}
 else if(['orders','guide','messages'].includes(route.page)&&p.get('target'))route.id=p.get('target').slice(0,160);
 let overlay=null;
 if(route.page!=='scan'){
  if(order&&(has('orders')||has('buy')&&part))overlay={page:has('orders')?'order':'purchase-context',id:order,initialTab:part?'parts':comment?'discussion':undefined,discussionPart:part||undefined,discussionFocus:comment||undefined};
  else if(client&&has('orders'))overlay={page:'client',id:client};
  else if(['intake','cartridges'].includes(p.get('form'))&&has('intake'))overlay={page:p.get('form'),id:null};
 }
 return {route,overlay};
}
export function workspaceUrl(path,route,overlay){
 const p=new URLSearchParams();
 p.set('view',route.page);
 if(route.page==='scan'&&route.id)p.set('scan',route.id);
 else if(route.page==='orders'&&String(route.id||'').startsWith('shared:'))p.set('journal',route.id.slice(7));
 else if(route.page==='parts'){if(route.id)p.set('queue',route.id);if(route.part)p.set('purchase',route.part)}
 else if(['orders','guide','messages'].includes(route.page)&&route.id&&!String(route.id).startsWith('share:'))p.set('target',route.id);
 if(overlay){
  if(overlay.page==='order'||overlay.page==='purchase-context'){p.set('order',overlay.id);if(overlay.discussionPart)p.set('part',overlay.discussionPart);if(overlay.discussionFocus)p.set('comment',overlay.discussionFocus)}
  else if(overlay.page==='client')p.set('client',overlay.id);
  else if(['intake','cartridges'].includes(overlay.page))p.set('form',overlay.page);
 }
 return path+'?'+p;
}
