import test from 'node:test';
import assert from 'node:assert/strict';
import {matchesQueue,filterParts,nextPartAction,supplierLinks} from '../src/procurement.js';
const rows=['recommended','requested','approved','ordered','purchased','delivered','cancelled'].map((status,i)=>({status,id:i+1,order_id:42,title:'Разъём',payment:'unpaid'}));
test('operational queue includes purchase, order and delivery without history',()=>{assert.deepEqual(filterParts(rows,'active','all','').map(x=>x.status),['requested','approved','ordered','purchased']);assert.deepEqual(filterParts(rows,'unpaid','all','000042').map(x=>x.status),['approved','ordered','purchased','delivered']);assert.equal(matchesQueue({...rows[4],payment:'paid'},'unpaid'),false)});
test('approval not offered to buyer; next operation stays contextual',()=>{assert.equal(nextPartAction('requested',false),null);assert.equal(nextPartAction('requested',true).status,'approved');assert.equal(nextPartAction('ordered',false).status,'purchased');assert.equal(nextPartAction('purchased',false).status,'delivered');assert.equal(nextPartAction('delivered',false),null)});
test('supplier links are explicit safe HTTP links only',()=>{assert.deepEqual(supplierLinks('https://shop.example/p/5, javascript:alert(1) http://user:pass@host.test/ https://shop.example/p/5'),['https://shop.example/p/5']);assert.deepEqual(supplierLinks('нет ссылки'),[])});
