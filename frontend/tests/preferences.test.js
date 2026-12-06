import test from 'node:test';
import assert from 'node:assert/strict';
import {loadPreferences,savePreferences,defaults} from '../src/preferences.js';
test('workspace settings are isolated per employee',()=>{
 const data=new Map(),storage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)};
 savePreferences(storage,1,{theme:'dark',sidebar:false});savePreferences(storage,2,{theme:'light',sidebar:true});
 assert.deepEqual(loadPreferences(storage,1),{theme:'dark',sidebar:false});
 assert.deepEqual(loadPreferences(storage,2),{theme:'light',sidebar:true});
 assert.deepEqual(loadPreferences(storage,3),defaults);
 data.set('sc:workspace:1','broken');assert.deepEqual(loadPreferences(storage,1),defaults);
 data.set('sc:workspace:1','{"theme":"invalid","sidebar":"false"}');assert.deepEqual(loadPreferences(storage,1),defaults);
});
test('blocked storage degrades gracefully',()=>{
 const storage={getItem(){throw Error('denied')},setItem(){throw Error('denied')}};
 assert.deepEqual(loadPreferences(storage,1),defaults);assert.doesNotThrow(()=>savePreferences(storage,1,defaults));
});

test('legacy system theme becomes explicit light without changing sidebar preference',()=>{
 const storage={getItem:()=>JSON.stringify({theme:'auto',sidebar:false})};
 assert.deepEqual(loadPreferences(storage,1),{theme:'light',sidebar:false});
});
