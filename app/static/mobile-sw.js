/* Network-first navigation only. No CacheStorage, no offline API or queued writes.
   Never cache authenticated responses or personal data. */
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 if(event.request.method!=='GET'||event.request.mode!=='navigate'||url.origin!==self.location.origin||!['/mobile','/mobile/'].includes(url.pathname))return;
 event.respondWith(fetch(event.request,{cache:'no-store'}).catch(()=>new Response(
  '<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SC Mobile — нет связи</title><h1>Нет связи с SC</h1><p>Подключитесь к сети или VPN и откройте приложение снова. Данные не сохранены в офлайн-кэше.</p><p><a href="/mobile">Повторить</a></p></html>',
  {status:503,headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','Content-Security-Policy':"default-src 'none'; base-uri 'none'; frame-ancestors 'none'"}})));
});
