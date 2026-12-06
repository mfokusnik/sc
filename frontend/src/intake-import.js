// Reject invalid nested values before handing imported JSON to controlled inputs.
// The API remains authoritative for ranges, references and permissions.
const record=x=>!!x&&typeof x==='object'&&!Array.isArray(x);
const strings=x=>Array.isArray(x)&&x.every(v=>typeof v==='string');
const named=x=>record(x)&&typeof x.key==='string'&&typeof x.label==='string';
const optionalRows=(value,check)=>value===undefined||Array.isArray(value)&&value.every(check);
export function validateIntakeImport(data){
 if(!record(data)||data.schema!==1||!record(data.categories)||!Array.isArray(data.locations))throw Error('Неизвестный формат конфигурации SC');
 for(const [category,policy] of Object.entries(data.categories)){
  const valid=record(policy)&&Array.isArray(policy.fields)&&policy.fields.every(f=>named(f)&&strings(f.options)&&(f.equipment_types===undefined||strings(f.equipment_types)))&&optionalRows(policy.equipment_types,t=>named(t)&&(t.icon===undefined||typeof t.icon==='string'))&&optionalRows(policy.templates,t=>named(t)&&['device','issue','kit','condition'].every(k=>t[k]===undefined||typeof t[k]==='string'))&&(policy.model_examples==null||strings(policy.model_examples))&&(policy.quick_phrases===undefined||record(policy.quick_phrases)&&Object.values(policy.quick_phrases).every(strings));
  if(!valid)throw Error('Некорректные поля категории '+category);
 }
 if(!data.locations.every(named))throw Error('Некорректные места хранения');
 if(data.printing!=null&&(!record(data.printing)||data.printing.titles!==undefined&&(!record(data.printing.titles)||!Object.values(data.printing.titles).every(v=>typeof v==='string'))))throw Error('Некорректные настройки печати');
 return data;
}
