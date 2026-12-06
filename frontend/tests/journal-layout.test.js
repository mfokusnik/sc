import test from 'node:test';
import assert from 'node:assert/strict';
import {baseColumns,effectiveColumns,followsOrganization} from '../src/journal-layout.js';
const shared=['id','status','device','extra:pc:promo','assignee_name'];
const layout={columns:shared,choices:Object.fromEntries([...baseColumns,'extra:pc:promo','assignee_name','custom-fields'].map(k=>[k,k])),standard:[...baseColumns,'custom-fields']};
test('default accounts follow organization but legacy custom columns are preserved',()=>{
 assert.equal(followsOrganization({columns:baseColumns}),true);
 assert.deepEqual(effectiveColumns({columns:baseColumns},layout),shared);
 assert.equal(followsOrganization({columns:['id','device','status']}),false);
 assert.deepEqual(effectiveColumns({columns:['id','device','status']},layout),['id','device','status','custom-fields']);
});
test('explicit personal configuration remains independent even when standard columns match',()=>{
 const p={columns:baseColumns,follow_journal_layout:false};
 assert.deepEqual(effectiveColumns(p,layout),baseColumns);
 assert.deepEqual(effectiveColumns({...p,follow_journal_layout:true},layout),shared);
});
test('deleted optional columns disappear gracefully, required columns remain',()=>{
 const p={columns:['id','device','status','extra:pc:deleted','extra:pc:promo'],follow_journal_layout:false};
 assert.deepEqual(effectiveColumns(p,layout),['id','device','status','extra:pc:promo']);
 assert.deepEqual(effectiveColumns({...p,columns:['id']},layout),shared);
});
