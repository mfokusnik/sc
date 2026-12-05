import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseGuide,searchGuide,isRelevant,guideExcerpt,normalizeGuide} from '../src/guide-model.js';
const markdown=readFileSync(new URL('../../app/static/staff-guide.md',import.meta.url),'utf8');
const articles=parseGuide(markdown);
test('staff guide has unique article identities and meaningful sections',()=>{
 assert.ok(articles.length>=18);
 assert.equal(new Set(articles.map(a=>a.id)).size,articles.length);
 for(const a of articles){assert.ok(a.group&&a.title&&a.summary&&a.body.length>100);assert.ok(a.permissions.length);assert.ok(!a.body.includes('<!-- guide:'));assert.equal(new Set(a.headings.map(h=>h.id)).size,a.headings.length);}
});
test('search ignores case, ё and punctuation; title matches outrank incidental text',()=>{
 assert.equal(normalizeGuide('  ПРИЁМ, IMEI! '),'прием imei');
 assert.equal(searchGuide(articles,'приём техники')[0].id,'intake');
 assert.ok(searchGuide(articles,'гаранти').some(a=>a.id==='warranty'));
 assert.equal(searchGuide(articles,'фотобарабан').some(a=>a.id==='forms'),true);
 assert.equal(searchGuide(articles,'unknownxyz').length,0);
 assert.ok(guideExcerpt(articles.find(a=>a.id==='forms'),'фотобарабан').length>0);
});
test('role relevance separates operational, manager and admin articles',()=>{
 const buyer=p=>p==='buy',director=p=>['forms','orders','intake','reports','wages','pricing'].includes(p);
 assert.deepEqual(articles.filter(a=>isRelevant(a,buyer)).map(a=>a.id),['start','purchases']);
 assert.ok(isRelevant(articles.find(a=>a.id==='forms'),director));
 assert.ok(!isRelevant(articles.find(a=>a.id==='admin'),director));
});
