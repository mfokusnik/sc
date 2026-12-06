import test from 'node:test';
import assert from 'node:assert/strict';
import {mergeRefs,mergeMessages,nearEnd,canMarkRead,draftKey,hasDraft,peopleFilter,toggleAttachment} from '../src/chat-model.js';
test('drafts isolated by account and peer and duplicate references removed',()=>{
 assert.notEqual(draftKey(1,2),draftKey(2,1));
 assert.deepEqual(mergeRefs([{kind:'order',id:1}],[{kind:'order',id:1,label:'new'},{kind:'client',id:1}]),[{kind:'order',id:1,label:'new'},{kind:'client',id:1}]);
 assert.equal(mergeRefs([],Array.from({length:25},(_,id)=>({kind:'order',id}))).length,20);
 assert.equal(hasDraft({body:'   ',refs:[]}),false);
 assert.equal(hasDraft({body:'',refs:[{}]}),true);
});
test('pagination and refresh retain chronological unique messages',()=>{
 assert.deepEqual(mergeMessages([{id:1},{id:3,body:'old'}],[{id:2},{id:3,body:'updated'}]),[{id:1},{id:2},{id:3,body:'updated'}]);
});
test('never auto-read covered, hidden, searched, or scrolled-away conversations',()=>{
 const base={visible:true,covered:false,near:true,mode:'chat',focus:0};
 assert.equal(canMarkRead(base),true);
 for(const patch of [{visible:false},{covered:true},{near:false},{mode:'search'},{mode:'shared'},{focus:10}])assert.equal(canMarkRead({...base,...patch}),false);
 assert.equal(nearEnd(1000,650,300),true);assert.equal(nearEnd(1000,100,300),false);
});
test('filter contacts without changing supplied order',()=>{
 const rows=[{name:'Иван',unread:2},{name:'Ирина',unread:0},{name:'Олег',unread:1}];
 assert.deepEqual(peopleFilter(rows,'ИР',false),[rows[1]]);
 assert.deepEqual(peopleFilter(rows,'',true),[rows[0],rows[2]]);
});

test('attachment selection survives searching and respects recipient access and limits',()=>{
 const a={kind:'order',id:1,available:true},b={kind:'client',id:1,available:true},c={kind:'part',id:2,available:false};
 let selected=toggleAttachment([],a);selected=toggleAttachment(selected,b);
 assert.deepEqual(selected,[a,b]);
 assert.deepEqual(toggleAttachment(selected,c),[a,b]);
 assert.deepEqual(toggleAttachment(selected,a),[b]);
 assert.deepEqual(toggleAttachment([],a,[a]),[]);
 assert.equal(toggleAttachment([],b,Array.from({length:20},(_,i)=>({kind:'order',id:i+1}))).length,0);
 assert.deepEqual(mergeRefs([a],toggleAttachment([],b,[a])),[a,b]);
});

test('photo-only draft is not empty',()=>{assert.equal(hasDraft({body:'',refs:[],photos:[{name:'photo.png'}]}),true)});
