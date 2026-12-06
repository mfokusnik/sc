import test from 'node:test';
import assert from 'node:assert/strict';
import {palette,validHex,accentHex,contrast} from '../src/brand-theme.js';
test('palette supports named and custom colors with legible actions',()=>{
 for(const x of ['teal','orange','#FF9D32','#ffffff','#000000','#ffff00','#0000ff']){
   const p=palette(x);assert.equal(p.length,10);assert.ok(p.every(validHex));assert.ok(contrast(p[8],'#ffffff')>=4.5);assert.ok(contrast(p[5],'#191b22')>=4.5);
 }
 assert.equal(accentHex('url(x)'),accentHex('teal'));
});
