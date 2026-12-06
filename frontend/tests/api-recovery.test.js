import test from 'node:test';
import assert from 'node:assert/strict';
import {api} from '../src/api.js';
test('invalid successful JSON cannot reach the rendering layer',async t=>{
 t.mock.method(globalThis,'fetch',async()=>new Response('<html>proxy</html>',{status:200}));
 await assert.rejects(()=>api('/meta'),e=>e.status===502);
});
test('gateway error remains retryable with actual status',async t=>{
 t.mock.method(globalThis,'fetch',async()=>new Response('<html>gateway</html>',{status:502}));
 await assert.rejects(()=>api('/meta'),e=>e.status===502);
});

test('no-content response remains valid',async t=>{
 t.mock.method(globalThis,'fetch',async()=>new Response(null,{status:204}));
 assert.equal(await api('/meta'),null);
});
