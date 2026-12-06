import test from 'node:test';
import assert from 'node:assert/strict';
import {isCompactPath,mobileActions,mobilePart,mobileQueue,purchaseOverview} from '../src/mobile-model.js';
import {filterParts} from '../src/procurement.js';

test('compact route and part id do not accept arbitrary paths or invalid ids',()=>{
 assert.equal(isCompactPath('/mobile'),true);
 assert.equal(isCompactPath('/mobile/'),true);
 assert.equal(isCompactPath('/'),false);
 assert.equal(isCompactPath('/mobile-icon/192.png'),false);
 assert.equal(mobilePart('part:42'),42);
 for(const input of ['part:0','part:-1','part:1e6','part:9007199254740993','part:42/','approved',null])assert.equal(mobilePart(input),null);
 assert.equal(mobileQueue('bogus',true),'active');
 assert.equal(mobileQueue('unpaid',false),'all');
 assert.equal(mobileQueue('ready-to-buy',true),'ready-to-buy');
});
test('buyer gets purchasing and personal notes without orders or intake rights',()=>{
 const has=(...rights)=>p=>rights.includes(p);
 assert.deepEqual(mobileActions(has('buy')),{orders:false,buy:true,intake:false,parts:true});
 assert.deepEqual(mobileActions(has('orders','intake')),{orders:true,buy:false,intake:true,parts:true});
 assert.deepEqual(mobileActions(has('orders','buy','intake')),{orders:true,buy:true,intake:true,parts:true});
});
test('mobile purchase counts equal list filters and ready list excludes unresolved or closed work',()=>{
 const rows=[
 {id:5,status:'approved',order_status:'repair'},
 {id:3,status:'approved',order_status:'repair'},
 {id:1,status:'approved',order_status:'repair',alternative_pending:true},
 {id:2,status:'requested',order_status:'repair'},
 {id:4,status:'approved',order_status:'issued'},
 {id:6,status:'ordered',order_status:'repair',alternative_pending:true},
 {id:7,status:'purchased',order_status:'issued'},
 {id:8,status:'requested',order_status:'cancelled'},
 {id:9,status:'recommended',order_status:'repair'}
 ];
 const summary=purchaseOverview(rows);
 for(const [field,queue] of [['approved','ready-to-buy'],['requested','approval-needed'],['ordered','ordered'],['purchased','purchased']]){
  assert.equal(summary[field],filterParts(rows,queue,'all','').length);
 }
 assert.deepEqual([summary.approved,summary.requested,summary.ordered,summary.purchased],[2,3,1,1]);
 assert.deepEqual(summary.priority.map(p=>p.id),[3,5]);
 assert.equal(rows[0].id,5);
});
