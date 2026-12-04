// Personal, non-sensitive preferences for this browser. Never store credentials or client data.
export const defaults={theme:'auto',sidebar:true};
export function loadPreferences(storage,userId){
 try{const p=JSON.parse(storage.getItem(`sc:workspace:${userId}`)||'null');return {theme:['light','dark','auto'].includes(p?.theme)?p.theme:defaults.theme,sidebar:typeof p?.sidebar==='boolean'?p.sidebar:defaults.sidebar}}catch{return {...defaults}}
}
export function savePreferences(storage,userId,prefs){try{storage.setItem(`sc:workspace:${userId}`,JSON.stringify(prefs))}catch{/* private mode or restricted storage */}}
