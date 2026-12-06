// Preserve visible Unicode and Markdown; remove NUL and malformed surrogate halves only.
export function discussionText(value){const s=String(value??'').replace(/\u0000/g,'');return typeof s.toWellFormed==='function'?s.toWellFormed():s.replace(/[\ud800-\udfff]/gu,'�')}
export function activeMention(value,pos,refs=[],part=false){
 const left=value.slice(0,pos),m=left.match(/(?:^|\s)([@#])([^@#\n]{0,80})$/u);
 if(!m||part&&m[1]==='#')return null;
 const kind=m[1]==='@'?'staff':'service',term=m[2];
 if(refs.some(r=>r.kind===kind&&(term===r.label||term.startsWith(r.label+' '))))return null;
 return {kind,term:term.trim(),start:pos-term.length-1,end:pos};
}
