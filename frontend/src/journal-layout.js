export const baseColumns=['id','device','client.name','status','total','created_at'];
export const requiredColumns=['id','device','status'];
export function followsOrganization(prefs={}){
 return prefs.follow_journal_layout??(!prefs.columns||JSON.stringify(prefs.columns)===JSON.stringify(baseColumns));
}
export function effectiveColumns(prefs={},layout={}){
 const shared=layout.columns||baseColumns;
 if(followsOrganization(prefs))return shared;
 const local=(prefs.columns||baseColumns).filter(k=>!layout.choices||Object.hasOwn(layout.choices,k));
 // Preserve the old aggregate extra field behavior for pre-existing personal layouts.
 if(prefs.follow_journal_layout==null&&layout.standard?.includes('custom-fields')&&!local.includes('custom-fields'))local.push('custom-fields');
 return requiredColumns.every(k=>local.includes(k))?local:shared;
}
