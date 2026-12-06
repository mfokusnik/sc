import test from 'node:test';
import assert from 'node:assert/strict';
import {reorderEquipment} from '../src/equipment-order.js';
const rows=Object.freeze(['pc','tv','ups','other'].map(key=>Object.freeze({key,label:key,active:true})));
const keys=a=>a.map(r=>r.key);
test('drag before and after target in either direction',()=>{
 assert.deepEqual(keys(reorderEquipment(rows,'other','pc')),['other','pc','tv','ups']);
 assert.deepEqual(keys(reorderEquipment(rows,'pc','ups',true)),['tv','ups','pc','other']);
 assert.deepEqual(keys(reorderEquipment(rows,'ups','tv')),['pc','ups','tv','other']);
 assert.deepEqual(keys(reorderEquipment(rows,'tv','ups',true)),['pc','ups','tv','other']);
 assert.deepEqual(keys(rows),['pc','tv','ups','other']);
});
test('same slot, missing key and same category are no-ops',()=>{
 for(const args of [['pc','tv',false],['tv','pc',true],['pc','pc'],['absent','tv'],['pc','absent']])assert.equal(reorderEquipment(rows,...args),rows);
});
test('unsaved category moves without losing edits or identity',()=>{
 const item={key:'custom-new',label:'БП',icon:'power',active:false};
 const moved=reorderEquipment([item,...rows],item.key,'ups',true);
 assert.equal(moved[3],item);assert.deepEqual(keys(moved),['pc','tv','ups','custom-new','other']);
});
