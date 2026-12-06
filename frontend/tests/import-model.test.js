import test from 'node:test';
import assert from 'node:assert/strict';
import {isImported,importDetails} from '../src/import-model.js';
test('ordinary records have no import marker',()=>{
 assert.equal(isImported({serial_number:'123'}),false);
 assert.equal(isImported({legacy_number:'7932'}),true);
 assert.equal(isImported({legacy_source:'excel'}),true);
});
test('legacy repair fields remain available in history without inventing missing values',()=>{
 const raw=[];raw[8]='Ожидает запчастей';raw[10]='Мастер';raw[14]=0;
 assert.deepEqual(importDetails({legacy_number:'7932',legacy_raw:raw}),[['Прежний номер','7932'],['Прежний статус','Ожидает запчастей'],['Мастер','Мастер'],['Сумма, ₽','0']]);
});
test('object imports and refill quantities retain their original values',()=>{
 assert.deepEqual(importDetails({legacy_refill_quantity:2,legacy_raw:{status:'Готово',amount:450}}),[['Количество картриджей','2'],['Прежний статус','Готово'],['Сумма, ₽','450']]);
 const raw=[];raw[7]='Выдано';raw[5]='HP';raw[11]=450;
 assert.deepEqual(importDetails({intake_kind:'refill',legacy_raw:raw}),[['Прежний статус','Выдано'],['Описание картриджей','HP'],['Сумма, ₽','450']]);
});
