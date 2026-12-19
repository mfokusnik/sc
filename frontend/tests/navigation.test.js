import test from 'node:test';
import assert from 'node:assert/strict';
import {navLayout,mayOpen,sectionFor,personalMenu} from '../src/navigation.js';
const has=xs=>p=>xs.includes(p);
test('administrator settings separate from work and management',()=>{
 const h=has(['orders','intake','pricing','settings','archive','users','reports','wages','staff_access','staff_profiles','own_wages','buy']);const l=navLayout(h);
 assert.equal(l.work.length,8);assert.ok(l.work.includes('messages'));assert.equal(l.admin.length,18);assert.ok(l.admin.includes('device-library'));assert.ok(l.admin.includes('print-templates'));
 assert.ok(!l.work.includes('prices'));assert.ok(!l.manager.includes('prices'));
 assert.equal(sectionFor('intake-settings',l),'administration');assert.equal(sectionFor('journal-layout',l),'administration');assert.equal(sectionFor('mine',l),'orders');
});
test('director can manage but cannot open admin settings',()=>{
 const h=has(['orders','pricing','reports','wages','staff_access','staff_profiles','buy','forms']);const l=navLayout(h);
 assert.deepEqual(l.admin,[]);assert.ok(l.manager.includes('wage-policy'));assert.ok(l.manager.includes('prices'));assert.ok(l.manager.includes('intake-settings'));assert.ok(l.manager.includes('journal-layout'));assert.ok(l.manager.includes('print-templates'));
 assert.equal(mayOpen('administration',h),false);assert.equal(mayOpen('import',h),false);assert.equal(mayOpen('device-library',h),false);assert.equal(sectionFor('prices',l),'management');
});
test('engineer and buyer see only authorized work',()=>{
 const e=has(['orders','intake','own_wages']);assert.deepEqual(navLayout(e).admin,[]);assert.deepEqual(navLayout(e).manager,[]);assert.ok(mayOpen('accepted',e));assert.ok(!mayOpen('wages',e));assert.ok(!mayOpen('journal-layout',e));
 assert.deepEqual(navLayout(has(['buy'])),{work:['parts','messages'],admin:[],manager:[]});assert.ok(!mayOpen('unknown',e));
});

test('finance can manage wages but cannot provision staff or administer',()=>{const h=has(['wages','own_wages']);assert.ok(mayOpen('wages',h));assert.ok(mayOpen('my-wages',h));assert.ok(!mayOpen('staff-access',h));assert.ok(!mayOpen('administration',h));});

test('personal order applies to pinned and overflow menus without granting rights',()=>{
 const allowed=['overview','orders','clients','messages'];
 assert.deepEqual(personalMenu(allowed,['messages','orders'],['clients','overview','wages']),{primary:['messages','orders'],remaining:['clients','overview']});
 assert.deepEqual(personalMenu(allowed,['wages','orders','orders'],['clients','clients']),{primary:['orders'],remaining:['clients','overview','messages']});
 assert.deepEqual(personalMenu(allowed,[],null),{primary:[],remaining:allowed});
});

test('staff responsibilities are restricted to managers',()=>{assert.ok(mayOpen('staff-profiles',has(['staff_profiles'])));assert.ok(!mayOpen('staff-profiles',has(['wages','own_wages'])));});

test('equipment catalog is admin-only',()=>{assert.ok(mayOpen('equipment-catalog',has(['settings'])));assert.ok(!mayOpen('equipment-catalog',has(['forms'])));});

test('public website settings remain admin-only',()=>{assert.ok(mayOpen('website',has(['settings'])));assert.ok(!mayOpen('website',has(['orders','forms'])))});

test('internal tags catalog is admin only',()=>{assert.ok(mayOpen('internal-tags',has(['settings'])));assert.ok(!mayOpen('internal-tags',has(['orders','forms'])))});
