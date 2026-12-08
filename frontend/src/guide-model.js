// Markdown is the single editorial source. Metadata is hidden on GitHub.
export function parseGuide(markdown){
 const chunks=String(markdown||'').split(/(?=^## )/m);
 return chunks.slice(1).map((chunk,i)=>{
  const lines=chunk.trim().split('\n'),title=lines.shift().replace(/^## /,'');
  const meta=lines[0]?.trim().match(/^<!-- guide: (.*?) -->$/);
  const [id,group,permissions,route,visual,summary]=meta?meta[1].split(' | '):['topic-'+i,'Справочник','*','','none',title];
  if(meta)lines.shift();
  const alias=lines[0]?.trim().match(/^<!-- aliases: (.*?) -->$/);
  if(alias)lines.shift();
  const body=lines.join('\n').trim();
  const headings=body.split('\n').filter(l=>l.startsWith('### ')).map((l,index)=>({id:id+'-section-'+index,title:l.slice(4)}));
  return {id,group,permissions:permissions.split(','),route,visual,summary,title,body,headings,aliases:alias?alias[1].split(';').map(x=>x.trim()).filter(Boolean):[]};
 });
}
export const normalizeGuide=s=>String(s||'').toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export const isRelevant=(article,has)=>article.permissions.includes('*')||article.permissions.some(has);
const stop=new Set('как что где куда когда какой какая какие почему могу можно надо нужно ли в на из по с со к у о об от до для и или это тот той та же а я мы он она они мне мой моя моих'.split(' '));
// Small curated vocabulary; prefix and bounded edit distance handle inflections and typos.
const synonyms=[
 ['imei','имей','имэи','имеи','серийник','серийный'],
 ['зарплата','зарплаты','зарплату','зп','начисление','начисления','вознаграждение'],
 ['заявка','заявки','заявку','заказ','заказа','ремонт'],
 ['оплата','оплаты','оплату','оплатил','оплачено','платеж','платежа','платежу'],
 ['этикетка','этикетку','наклейка','наклейку','стикер'],
 ['чеклист','чек лист','проверки'],
 ['qr','куар','кьюар'],
 ['гарантия','гарантии','гарантию','гаранти','гарантийный','гарантийное'],
 ['вернулся','вернулась','пришел','пришла','повторно'],
 ['клиент','клиента','клиенту'],
 ['аванс','предоплата','задаток'],
 ['полка','полку','стеллаж','хранение']
];
const dictionary=new Map(synonyms.flatMap(group=>group.map(word=>[word,group[0]])));
function canonical(word){if(dictionary.has(word))return dictionary.get(word);if(word.length<5)return word;const candidates=new Set();for(const [known,value] of dictionary){if(closeWord(word,known)===.62)candidates.add(value)}return candidates.size===1?[...candidates][0]:word;}
const tokens=s=>normalizeGuide(s).split(' ').filter(w=>w&&!stop.has(w)).map(canonical);
const distinct=xs=>[...new Set(xs)];
function closeWord(a,b){
 if(a===b)return 1;
 if(a.length<3||b.length<3)return 0;
 if(Math.min(a.length,b.length)>=4&&(a.startsWith(b)||b.startsWith(a)))return .86;
 let prefix=0;while(prefix<Math.min(a.length,b.length)&&a[prefix]===b[prefix])prefix++;
 if(prefix>=4&&prefix>=Math.min(a.length,b.length)-2&&Math.abs(a.length-b.length)<=3)return .76;
 if(Math.min(a.length,b.length)<4||Math.abs(a.length-b.length)>1)return 0;
 let i=0,j=0,errors=0;
 while(i<a.length&&j<b.length){
  if(a[i]===b[j]){i++;j++;continue}
  if(++errors>1)return 0;
  if(a.length===b.length){if(a[i]===b[j+1]&&a[i+1]===b[j]){i+=2;j+=2}else{i++;j++}}
  else if(a.length>b.length)i++;else j++;
 }
 return errors+(a.length-i)+(b.length-j)<=1?.62:0;
}
const cache=new WeakMap();
function indexArticle(article){
 if(cache.has(article))return cache.get(article);
 const index={title:distinct(tokens(article.title)),headings:distinct(tokens(article.headings.map(h=>h.title).join(" "))),summary:distinct(tokens(article.summary)),body:distinct(tokens(article.body)),aliases:(article.aliases||[]).map(a=>({phrase:normalizeGuide(a),words:distinct(tokens(a))}))};
 cache.set(article,index);return index;
}
const best=(word,words)=>words.reduce((n,w)=>Math.max(n,closeWord(word,w)),0);
export function searchGuide(articles,query){
 const phrase=normalizeGuide(query),terms=distinct(tokens(query)).slice(0,12);
 if(!phrase)return articles;
 if(!terms.length)return [];
 return articles.map(article=>{
  const idx=indexArticle(article);
  let hits=0,score=0;
  for(const term of terms){
   const title=best(term,idx.title),summary=best(term,idx.summary),body=best(term,idx.body);
   const alias=Math.max(0,...idx.aliases.map(a=>best(term,a.words)));
   const heading=best(term,idx.headings);
   const match=Math.max(title,heading,summary,body,alias);
   if(match>=.6){hits++;score+=Math.max(title*9,heading*6,summary*5,alias*7,body*2)}
  }
  if(hits<Math.max(1,Math.ceil(terms.length*.5))||score<3)return {article,score:0};
  // Reward coherent problem phrases, not unrelated matches across the article.
  const phraseScore=Math.max(0,...idx.aliases.map(a=>{
   if(a.phrase===phrase)return 90;
   const coverage=terms.reduce((n,t)=>n+best(t,a.words),0)/terms.length;
   const reverse=a.words.length?a.words.reduce((n,t)=>n+best(t,terms),0)/a.words.length:0;
   return coverage>=.66&&reverse>=.6?35*coverage*reverse:0;
  }));
  const exactTitle=normalizeGuide(article.title)===phrase?100:0;
  return {article,score:score*hits/terms.length+phraseScore+exactTitle};
 }).filter(r=>r.score>0).sort((a,b)=>b.score-a.score).map(r=>r.article);
}
export function guideExcerpt(article,query){
 const terms=distinct(tokens(query));
 const lines=article.body.split('\n').filter(l=>!l.startsWith('### ')).map(l=>l.replace(/^[#>*\s\d.]+/,'').replace(/[*\x60]/g,'').replace(/\[([^\]]+)\]\(#[^)]+\)/g,'$1').trim()).filter(Boolean);
 const ranked=lines.map(line=>({line,score:terms.reduce((n,t)=>n+best(t,tokens(line)),0)})).sort((a,b)=>b.score-a.score);
 return ranked[0]?.score>0?ranked[0].line.slice(0,240):article.summary;
}
export const contextTopics={
 order:['save-error','discussion','correct-facts','undo-payment','locked-estimate','warranty','callback-storage','documents','repair','duplicate'],
 intake:['save-error','missing-order','connection','intake','print-error','duplicate'],
 cartridges:['refill','save-error','connection','print-error'],
 parts:['purchases','missing-action','connection'],
 'purchase-context':['purchases','missing-action','connection'],
 client:['intake','missing-order','warranty'],
 orders:['missing-order','journal-views','personal-desk','callback-storage','repair','connection'],
 mine:['discussion','missing-order','repair','missing-wage','save-error'],
 accepted:['missing-order','repair','save-error'],
 'my-wages':['missing-wage','earnings'],
 wages:['missing-wage','rates'],
 'intake-settings':['forms','equipment-catalog','workflow','save-error'],
 'equipment-catalog':['equipment-catalog','forms'],
 'staff-profiles':['staff-profiles','my-profile'],
 'status-settings':['workflow','missing-action'],
 reports:['reports','missing-wage'],
 backup:['backup-schedule','admin','connection'],
 scan:['print-error','documents'],
 login:['login-help','connection'],
 'staff-access':['login-help','missing-action'],
 'daily-report':['reports','rates'],
 operations:['archive','callback-storage','duplicate'],
 import:['admin','connection'],
 mail:['login-help','admin'],
 showcase:['sales','missing-action'],
 sales:['sales','missing-action'],
 prices:['rates','refill'],
 'wage-policy':['rates','missing-wage'],
 rules:['commercial-rules','rates'],
 users:['staff-accounts','staff-profiles'],
 settings:['admin','staff-accounts'],
 'print-templates':['free-print','customer-site','workflow','documents','print-error'],
 website:['customer-site'],
 'journal-layout':['journal-layout','journal-views'],
 'device-library':['device-library-settings','device-reference','equipment-catalog'],
 messages:['private-messages','my-profile']
};
export const helpTopics=(page,articles)=> (contextTopics[page]||['missing-action','connection','start']).map(id=>articles.find(a=>a.id===id)).filter(Boolean);

// GitHub-compatible anchors for cross references in the Markdown source.
export const articleAnchor=title=>String(title||'').toLocaleLowerCase('ru').replace(/[^\p{L}\p{N}\s_-]/gu,'').trim().replace(/\s+/g,'-');

// Only recognized server messages are linked; arbitrary input and client data
// are never passed to the help window or written to a diagnostic record.
const errorTopics=[
 ['connection',/нет связи с сервисом|некорректный ответ сервера|не удалось обновить данные|недопустимый источник запроса|ошибка обсуждения на сервере|сервер не ответил вовремя|некорректный ответ/],
 ['login-help',/войдите в систему|неверный csrf токен|неверный логин или пароль/],
 ['save-error',/заявка изменилась у другого сотрудника|запись уже изменена другим сотрудником|конфликт данных|проверьте заполнение полей|настройки полей изменились|дополнительный статус отключен|статус не соответствует базовому этапу|некорректное значение/],
 ['undo-payment',/сначала исправьте отметку об оплате/],
 ['payment',/оплата уже отмечена в старой базе/],
 ['warranty',/укажите результат рассмотрения гарантии перед выдачей|выдача доступна для готового ремонта с решенной гарантией|нет открытого гарантийного обращения/],
 ['estimate',/нет суммы к оплате|диагностика уже в смете|добавьте диагностику отдельно по условиям приема|диагностика бесплатна/],
 ['locked-estimate',/смета закрыта/],
 ['callback-storage',/техника уже выдана/],
 ['purchases',/нельзя отменить оплаченную закупку|плановую стоимость можно уточнить до покупки и оплаты/]
];
export function helpForError(message,status){
 const normalized=normalizeGuide(message);
 const match=errorTopics.find(([,pattern])=>pattern.test(normalized));
 if(match)return match[0];
 if(status===401)return 'login-help';
 if(status===403)return 'missing-action';
 if(status===409)return 'save-error';
 if(status===0)return 'connection';
 return null;
}
