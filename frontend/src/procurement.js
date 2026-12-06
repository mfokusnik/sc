// Operational queues, not a second source of procurement truth.
const active=new Set(['approved','ordered','purchased']);
export const queues=[['active','В работе'],['requested','На согласовании'],['approved','К покупке'],['ordered','Заказано'],['purchased','К доставке'],['unpaid','Не оплачено'],['all','Все']];
export function matchesQueue(part,queue){
 if(queue==='all')return true;
 if(queue==='ready-to-buy')return part.status==='approved'&&!part.alternative_pending&&!['issued','cancelled'].includes(part.order_status);
 if(queue==='approval-needed')return !['issued','cancelled'].includes(part.order_status)&&(part.status==='requested'||part.alternative_pending&&['approved','ordered'].includes(part.status));
 if(queue==='active')return part.status==='requested'||active.has(part.status);
 if(queue==='unpaid')return part.payment==='unpaid'&&(active.has(part.status)||part.status==='delivered');
 return part.status===queue;
}
export function filterParts(rows,queue,payment,search){
 const q=search.trim().toLocaleLowerCase('ru');
 return rows.filter(p=>matchesQueue(p,queue)&&(payment==='all'||p.payment===payment)&&[p.title,p.note,p.supplier,p.device,p.requested_by,p.order_id,String(p.order_id).padStart(6,'0')].join(' ').toLocaleLowerCase('ru').includes(q));
}
export function nextPartAction(status,canApprove){
 return ({approved:{status:'purchased',label:'Купить'},ordered:{status:'purchased',label:'Куплено'},purchased:{status:'delivered',label:'Принять поставку'},requested:canApprove?{status:'approved',label:'Согласовать'}:null})[status]||null;
}
export function supplierLinks(note){
 return [...new Set(((note||'').match(/https?:\/\/[^\s<>"']+/gi)||[]).map(s=>s.replace(/[),.;!?]+$/g,'')))].filter(s=>{try{const u=new URL(s);return ['https:','http:'].includes(u.protocol)&&!!u.hostname&&!u.username&&!u.password}catch{return false}}).slice(0,5);
}
