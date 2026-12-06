import test from 'node:test';
import assert from 'node:assert/strict';
import {shouldRetryRead,retryDelay,recoveryKind,recoveryRecord} from '../src/recovery-model.js';
test('bounded retries for transient read failures only',()=>{
 for(const status of [0,408,429,500,502,503]){assert.equal(shouldRetryRead(0,{status}),true);assert.equal(shouldRetryRead(1,{status}),true);assert.equal(shouldRetryRead(2,{status}),false)}
 for(const status of [400,401,403,404,409,422])assert.equal(shouldRetryRead(0,{status}),false);
 assert.equal(shouldRetryRead(0,{name:'AbortError'}),false);assert.equal(retryDelay(0),1000);assert.equal(retryDelay(1),2000);
});
test('diagnostics do not retain error text or private URLs',()=>{
 assert.equal(recoveryKind(new Error('Failed to fetch dynamically imported module: https://private.example/path')), 'module-load');
 assert.deepEqual(recoveryRecord('orders',new Error('customer phone 123'), 'now'),{at:'now',scope:'orders',kind:'render'});
 assert.equal(recoveryRecord('orders?id=123',new Error(),'now').scope,'application');
});
