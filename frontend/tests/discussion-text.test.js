import test from 'node:test';
import assert from 'node:assert/strict';
import {discussionText,activeMention} from '../src/discussion-text.js';
test('preserves Unicode and punctuation, removes NUL and repairs malformed surrogate',()=>{
 const s='Ёжик 😃 🛠️ **текст** # @ % _ \\ < > & "\n- пункт';
 assert.equal(discussionText(s),s);
 assert.equal(discussionText('a\u0000b\ud800c'),'ab�c');
});
test('mention matches cursor, selected names and purchase scope',()=>{
 assert.deepEqual(activeMention('Привет @Иван',12),{kind:'staff',term:'Иван',start:7,end:12});
 assert.equal(activeMention('mail@example.com',16),null);
 assert.equal(activeMention('Чат #ремонт',11,[],true),null);
 assert.equal(activeMention('@Иван Иванов ',13,[{kind:'staff',label:'Иван Иванов'}]),null);
});
