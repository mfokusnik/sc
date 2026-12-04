import test from 'node:test';
import assert from 'node:assert/strict';
import {cents,options,partTransitions,number,api,setCsrf,ApiError} from '../src/api.js';
test('amounts: exact integer kopecks and invalid forms',()=>{
 for(const [value,expected] of [['1170',117000],['90,01',9001],['0.1',10],['0',0],['1000000',100000000]])assert.equal(cents(value),expected);
 for(const value of ['','-1','1e3','1.001','1000000.01','NaN','abc'])assert.throws(()=>cents(value));
});
test('metadata and procurement transitions',()=>{assert.deepEqual(options({pc:'Компьютер'}),[{value:'pc',label:'Компьютер'}]);assert.deepEqual(partTransitions.delivered,[]);assert.equal(number(3),'000003')});
test('request uses CSRF for writes, error retains status',async()=>{const original=globalThis.fetch;try{setCsrf('test-csrf');globalThis.fetch=async(path,opts)=>{assert.equal(path,'/api/orders');assert.equal(opts.headers['X-CSRF-Token'],'test-csrf');assert.equal(opts.credentials,'same-origin');assert.equal(JSON.parse(opts.body).version,1);return new Response(JSON.stringify({detail:'Конфликт'}),{status:409})};await assert.rejects(api('/orders','PATCH',{version:1}),e=>e instanceof ApiError&&e.status===409&&e.message==='Конфликт')}finally{globalThis.fetch=original}});
