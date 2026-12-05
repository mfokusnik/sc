// Markdown is the single editorial source. Metadata is hidden on GitHub.
export function parseGuide(markdown){
 const chunks=String(markdown||'').split(/(?=^## )/m);
 return chunks.slice(1).map((chunk,i)=>{
  const lines=chunk.trim().split('\n'),title=lines.shift().replace(/^## /,'');
  const meta=lines[0]?.trim().match(/^<!-- guide: (.*?) -->$/);
  const [id,group,permissions,route,visual,summary]=meta?meta[1].split(' | '):['topic-'+i,'Справочник','*','','none',title];
  if(meta)lines.shift();
  const body=lines.join('\n').trim();
  const headings=body.split('\n').filter(l=>l.startsWith('### ')).map((l,index)=>({id:id+'-section-'+index,title:l.slice(4)}));
  return {id,group,permissions:permissions.split(','),route,visual,summary,title,body,headings};
 });
}
export const normalizeGuide=s=>String(s||'').toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export const isRelevant=(article,has)=>article.permissions.includes('*')||article.permissions.some(has);
export function searchGuide(articles,query){
 const terms=normalizeGuide(query).split(' ').filter(Boolean);
 if(!terms.length)return articles;
 return articles.map(article=>{
  const title=normalizeGuide(article.title),summary=normalizeGuide(article.summary),body=normalizeGuide(article.body);
  const score=terms.every(t=>title.includes(t)||summary.includes(t)||body.includes(t))?terms.reduce((n,t)=>n+(title.includes(t)?8:0)+(summary.includes(t)?4:0)+(body.includes(t)?1:0),0):0;
  return {article,score};
 }).filter(r=>r.score>0).sort((a,b)=>b.score-a.score).map(r=>r.article);
}
export function guideExcerpt(article,query){
 const terms=normalizeGuide(query).split(' ').filter(Boolean);
 return article.body.split('\n').map(l=>l.replace(/^[#>*\s\d.]+/,'').replace(/[*`]/g,'').trim()).filter(Boolean).find(l=>terms.some(t=>normalizeGuide(l).includes(t)))?.slice(0,220)||article.summary;
}
