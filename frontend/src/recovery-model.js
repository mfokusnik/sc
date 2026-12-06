// Read requests alone can be repeated; writes are never automatically replayed.
export const shouldRetryRead=(attempt,error)=>attempt<2&&error?.name!=='AbortError'&&(error?.status===undefined||error.status===0||error.status===408||error.status===429||error.status>=500);
export const retryDelay=attempt=>Math.min(1000*2**attempt,4000);
export function recoveryKind(error){
 const message=String(error?.message||'');
 return /dynamically imported module|loading chunk|chunkloaderror|importing a module script|module script failed|preload css/i.test(message)?'module-load':'render';
}
export function recoveryRecord(scope,error,at=new Date().toISOString()){
 // No query strings, stack traces, user data or server responses in persisted diagnostics.
 return {at,scope:/^[a-z-]{1,40}$/.test(scope)?scope:'application',kind:recoveryKind(error)};
}
