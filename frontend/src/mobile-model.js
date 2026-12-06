// Compact mode is a different entry point, not a different account or role.
import {matchesQueue} from './procurement.js';
export const isCompactPath=path=>path==='/mobile'||path==='/mobile/';
export const mobileQueues=['active','requested','approved','ordered','purchased','delivered','cancelled','recommended','unpaid','all','ready-to-buy','approval-needed'];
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
 const ready=rows.filter(p=>matchesQueue(p,'ready-to-buy'));
 return {approved:ready.length,
  requested:rows.filter(p=>matchesQueue(p,'approval-needed')).length,
  ordered:rows.filter(p=>matchesQueue(p,'ordered')).length,
  purchased:rows.filter(p=>matchesQueue(p,'purchased')).length,
  priority:ready.slice().sort((a,b)=>a.id-b.id).slice(0,5)};
}
