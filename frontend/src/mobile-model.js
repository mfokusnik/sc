// Compact mode is a different entry point, not a different account or role.
export const isCompactPath=path=>path==='/mobile'||path==='/mobile/';
export const mobileQueues=['active','requested','approved','ordered','purchased','unpaid','all','ready-to-buy','approval-needed'];
export function mobileQueue(value,canBuy){
 return mobileQueues.includes(value)&&(canBuy||value!=='unpaid')?value:canBuy?'active':'all';
}
export function mobilePart(value){
 const m=/^part:([1-9]\d*)$/.exec(String(value||''));
 const n=m?Number(m[1]):0;
 return Number.isSafeInteger(n)&&n>0?n:null;
}
export function mobileActions(has){
 return {orders:has('orders'),buy:has('buy'),intake:has('intake'),parts:has('orders')||has('buy')};
}
export function purchaseOverview(rows=[]){
 const available=rows.filter(p=>!['issued','cancelled'].includes(p.order_status));
 return {approved:available.filter(p=>p.status==='approved'&&!p.alternative_pending).length,
  requested:available.filter(p=>p.status==='requested'||p.alternative_pending&&['approved','ordered'].includes(p.status)).length,
  ordered:rows.filter(p=>p.status==='ordered').length,
  purchased:rows.filter(p=>p.status==='purchased').length,
  priority:available.filter(p=>p.status==='approved'&&!p.alternative_pending).sort((a,b)=>a.id-b.id).slice(0,5)};
}
