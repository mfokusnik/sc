// Per-account, per-thread drafts including File objects. No data is sent to a third party.
const database=()=>new Promise((resolve,reject)=>{
 const request=indexedDB.open('sc-discussion-drafts',1);
 request.onupgradeneeded=()=>request.result.createObjectStore('drafts');
 request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);
});
async function transaction(mode,action){
 const db=await database();
 try{return await new Promise((resolve,reject)=>{
  const tx=db.transaction('drafts',mode),request=action(tx.objectStore('drafts'));
  tx.oncomplete=()=>resolve(request.result);tx.onabort=tx.onerror=()=>reject(tx.error||request.error);
 })}finally{db.close()}
}
export const loadDraft=key=>transaction('readonly',store=>store.get(key));
export const saveDraft=(key,data)=>transaction('readwrite',store=>data?store.put(data,key):store.delete(key));
