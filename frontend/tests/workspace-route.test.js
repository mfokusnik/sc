import test from 'node:test';
import assert from 'node:assert/strict';
import {readWorkspace,workspaceUrl} from '../src/workspace-route.js';
const has=p=>['orders','intake','reports','wages','own_wages','settings'].includes(p);
test('desktop history and record URL round trip',()=>{
 const u=workspaceUrl('/',{page:'orders',id:'status:ready'},{page:'order',id:5401,discussionPart:42,discussionFocus:21});
 const x=readWorkspace(u.slice(u.indexOf('?')),has,false,'overview');
 assert.equal(x.route.page,'orders');assert.equal(x.route.id,'status:ready');assert.equal(x.overlay.id,5401);assert.equal(x.overlay.discussionPart,42);
 assert.equal(readWorkspace('?view=wages',has,false).route.page,'wages');
 assert.equal(readWorkspace('?view=clients&client=3',has,false).overlay.id,3);
 assert.equal(readWorkspace('?view=orders&form=cartridges',has,false).overlay.page,'cartridges');
});
test('shared journal, mobile purchases and role boundaries',()=>{
 const token='a'.repeat(43),buyer=p=>p==='buy';
 assert.equal(readWorkspace('?journal='+token,has,false).route.id,'shared:'+token);
 assert.equal(readWorkspace('?view=parts&queue=approved&purchase=12',buyer,true).route.part,12);
 assert.equal(readWorkspace('?view=wages&order=7',buyer,false).route.page,'parts');
 assert.equal(readWorkspace('?order=7',buyer,false).overlay,null);
 assert.equal(readWorkspace('?order=7&part=8',buyer,true).overlay.page,'purchase-context');
});

test('invalid home cannot leave desktop on an empty route',()=>{assert.equal(readWorkspace('',has,false,'mobile-home').route.page,'overview');assert.equal(readWorkspace('',has,false,'intake').route.page,'overview');assert.equal(readWorkspace('',()=>false,false).route.page,'messages');assert.equal(readWorkspace('?view=unknown',p=>p==='buy',false).route.page,'parts')});
