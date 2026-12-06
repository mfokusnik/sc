// Imported provenance is presentation only: do not infer payment or change the record.
export const isImported=a=>!!(a&&(a.legacy_source||a.legacy_number!=null&&a.legacy_number!==''||a.legacy_raw||a.legacy_no_accrual||a.legacy_refill_quantity!=null));
export function importDetails(a={}){
 const raw=a.legacy_raw;
 const fields=Array.isArray(raw)?(a.intake_kind==='refill'?[['Прежний статус',7],['Описание картриджей',5],['Дата',10],['Сумма, ₽',11]]:[['Прежний статус',8],['Мастер',10],['Приёмщик',9],['Телефоны',7],['Дата приёма',1],['Закрытие',13],['Сумма, ₽',14]]).map(([label,i])=>[label,raw[i]]):raw&&typeof raw==='object'?[['Прежний статус',raw.status],['Мастер',raw.master],['Приёмщик',raw.reception],['Телефоны',raw.phones],['Дата приёма',raw.intake_date],['Закрытие',raw.close_date],['Сумма, ₽',raw.amount]]:[];
 return [['Прежний номер',a.legacy_number],['Количество картриджей',a.legacy_refill_quantity],...fields].filter(([,v])=>v!=null&&String(v).trim()!=='').map(([k,v])=>[k,String(v)]);
}
