// Pure chat helpers, shared by the UI and dependency-free tests.
export const refKey=r=>r.kind+':'+r.id;
export const mergeRefs=(current,added)=>Array.from(new Map([...current,...added].map(r=>[refKey(r),r])).values()).slice(0,20);
export const mergeMessages=(older,recent)=>Array.from(new Map([...older,...recent].map(m=>[m.id,m])).values()).sort((a,b)=>a.id-b.id);
export const nearEnd=(height,top,viewport)=>height-top-viewport<96;
export const canMarkRead=({visible,covered,near,mode,focus})=>visible&&!covered&&near&&mode==='chat'&&!focus;
export const draftKey=(uid,peer)=>'dm:'+uid+':'+peer;
export const hasDraft=d=>!!(d.body?.trim()||d.refs?.length||d.photos?.length||d.reply);
export const peopleFilter=(rows,term,unread)=>rows.filter(r=>(!unread||r.unread>0)&&r.name.toLocaleLowerCase('ru').includes(term.trim().toLocaleLowerCase('ru')));

// A selection is staged until confirmation. Existing attachments are not altered.
export const toggleAttachment=(selected,item,existing=[])=>{
 const id=refKey(item);
 if(selected.some(r=>refKey(r)===id))return selected.filter(r=>refKey(r)!==id);
 if(item.available===false||item.unavailable||existing.some(r=>refKey(r)===id)||existing.length+selected.length>=20)return selected;
 return [...selected,item];
};
