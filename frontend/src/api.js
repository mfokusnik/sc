export class ApiError extends Error {constructor(status,message,requestId=''){super(message);this.status=status;this.requestId=requestId}}
let csrf='';
export function setCsrf(value){csrf=value||''}
export async function api(path,method='GET',data,signal){
 const headers={}; let body;
 if(method!=='GET') headers['X-CSRF-Token']=csrf;
 if(data instanceof FormData) body=data;
 else if(data!==undefined){headers['Content-Type']='application/json';body=JSON.stringify(data)}
 if(method==='GET'&&typeof AbortSignal.timeout==='function'&&typeof AbortSignal.any==='function'){const timeout=AbortSignal.timeout(30000);signal=signal?AbortSignal.any([signal,timeout]):timeout}
 let response;try{response=await fetch('/api'+path,{method,headers,body,signal,credentials:'same-origin'})}catch(e){if(e.name==='AbortError')throw e;throw new ApiError(0,'Нет связи с сервисом. Повторите попытку.')} 
 if(response.status===204)return null;
 let payload;try{payload=await response.json()}catch(e){if(e.name==='AbortError')throw e;if(e.name==='TimeoutError')throw new ApiError(0,'Сервер не ответил вовремя. Повторите попытку.');if(response.ok)throw new ApiError(502,'Сервер вернул некорректный ответ. Повторите загрузку.');payload={detail:'Некорректный ответ сервера (HTTP '+response.status+')'}}
 if(!response.ok){const d=payload?.detail;throw new ApiError(response.status,typeof d==='string'?d:Array.isArray(d)?'Проверьте заполнение полей':'Не удалось выполнить действие',response.headers.get('X-Request-ID')||'')}
 return payload;
}
export const rub=n=>new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB'}).format((n??0)/100);
let businessTimezone='Asia/Novosibirsk';
export function setBusinessTimezone(value){if(value){try{new Intl.DateTimeFormat('ru-RU',{timeZone:value});businessTimezone=value}catch{}}}
export const dateTime=x=>x?new Date(/Z$|[+-]\d\d:\d\d$/.test(x)?x:x+'Z').toLocaleString('ru-RU',{dateStyle:'short',timeStyle:'short',timeZone:businessTimezone}):'—';
export const number=id=>String(id).padStart(6,'0');
export function cents(v){const s=String(v??'').trim().replace(',','.');if(!/^\d+(\.\d{1,2})?$/.test(s))throw Error('Введите сумму с точностью до копеек');const [a,b='']=s.split('.');const n=Number(a)*100+Number(b.padEnd(2,'0'));if(!Number.isSafeInteger(n)||n>100000000)throw Error('Сумма слишком велика');return n}
export const options=o=>Object.entries(o).map(([value,label])=>({value,label}));
export const roleNames={director:'Руководитель',reception:'Приёмщик',engineer:'Инженер',buyer:'Закупщик',admin:'Администратор',finance:'Финансы'};
export const partTransitions={recommended:['requested','cancelled'],requested:['approved','cancelled'],approved:['ordered','purchased','cancelled'],ordered:['purchased','cancelled'],purchased:['delivered'],delivered:[],cancelled:[]};
