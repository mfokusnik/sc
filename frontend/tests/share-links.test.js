import test from 'node:test';
import assert from 'node:assert/strict';
import {linkFor,recordLink,remarkSCLinks} from '../src/share-links.js';
globalThis.location={origin:'https://sc.local'};
test('order and customer links round trip',()=>{
 assert.deepEqual(recordLink(linkFor('order',123,{part:7,comment:9})),{kind:'order',id:123,part:7,comment:9});
 assert.deepEqual(recordLink(linkFor('client',42)),{kind:'client',id:42});
 assert.deepEqual(recordLink('https://sc.local/mobile?client=42'),{kind:'client',id:42});
});
test('reject external and invalid identifiers',()=>{
 for(const href of ['https://bad.local/?order=1','https://sc.local/settings?order=1','/?order=0','/?order=-2','/?order=9007199254740992','javascript:alert(1)'])assert.equal(recordLink(href),null);
});
test('linkify only internal records and shared journals, preserve punctuation',()=>{
 const href=linkFor('journal','a'.repeat(43));
 const tree={type:'root',children:[{type:'paragraph',children:[{type:'text',value:`Проверь https://sc.local/?order=9, https://sc.local/?client=7 и ${href}. https://bad.local/?order=3`}]}]};
 remarkSCLinks()(tree);
 const nodes=tree.children[0].children;
 assert.equal(nodes.filter(n=>n.type==='link').length,3);
 assert.equal(nodes.at(-1).value,'. https://bad.local/?order=3');
});
