// Reorder by stable category identity; never mutate the input or category data.
export function reorderEquipment(rows,source,target,after=false){
 if(source===target)return rows;
 const item=rows.find(r=>r.key===source);
 if(!item||!rows.some(r=>r.key===target))return rows;
 const next=rows.filter(r=>r.key!==source);
 const at=next.findIndex(r=>r.key===target)+(after?1:0);
 next.splice(at,0,item);
 return next.every((r,i)=>r===rows[i])?rows:next;
}
