import test from 'node:test';
import assert from 'node:assert/strict';
import {validateIntakeImport} from '../src/intake-import.js';
const make=()=>({schema:1,categories:{pc:{fields:[],equipment_types:[{key:'desktop',label:'Системный блок'}],templates:[],quick_phrases:{issue:['Не включается']}}},locations:[{key:'shelf',label:'Полка'}],printing:{titles:{intake:'Квитанция'}}});
test('valid and older sparse intake exports stay usable',()=>{const data=make();assert.equal(validateIntakeImport(data),data);delete data.categories.pc.equipment_types;delete data.categories.pc.templates;delete data.categories.pc.quick_phrases;assert.equal(validateIntakeImport(data),data)});
test('malformed nested lists are rejected before editor state changes',()=>{for(const [k,v] of [['equipment_types','broken'],['equipment_types',[null]],['templates',[{key:'x',label:'x',issue:7}]],['fields',[{key:'x',label:'x',options:null}]],['quick_phrases',[]],['model_examples',[5]]]){const data=make();data.categories.pc[k]=v;assert.throws(()=>validateIntakeImport(data),/Некорректные поля категории/)}});
test('malformed root, locations and print titles are rejected',()=>{for(const data of [null,[],{...make(),categories:[]},{...make(),locations:[null]},{...make(),printing:{titles:{intake:42}}}])assert.throws(()=>validateIntakeImport(data))});
