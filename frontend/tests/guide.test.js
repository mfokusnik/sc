import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {parseGuide,searchGuide,isRelevant,guideExcerpt,normalizeGuide,helpTopics,articleAnchor,helpForError} from '../src/guide-model.js';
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
 assert.deepEqual(articles.filter(a=>isRelevant(a,buyer)).map(a=>a.id),['start','personal-desk','purchases','missing-action','connection','login-help','private-messages','my-profile']);
 assert.ok(isRelevant(articles.find(a=>a.id==='forms'),director));
 assert.ok(!isRelevant(articles.find(a=>a.id==='admin'),director));
 assert.ok(isRelevant(articles.find(a=>a.id==='private-messages'),buyer));
 assert.ok(!isRelevant(articles.find(a=>a.id==='device-reference'),buyer));
});

const scenarios=[
  [
    "orders",
    "не сохраняется заявка",
    "save-error"
  ],
  [
    "orders",
    "ошибся в имей",
    "correct-facts"
  ],
  [
    "orders",
    "как отменить оплату",
    "undo-payment"
  ],
  [
    "orders",
    "клиент вернулся с той же проблемой",
    "warranty"
  ],
  [
    "orders",
    "не печатает принтер",
    "print-error"
  ],
  [
    "orders",
    "не могу найти заявку",
    "missing-order"
  ],
  [
    "orders",
    "куда положить технику",
    "callback-storage"
  ],
  [
    "intake,orders",
    "нет тарифа",
    "refill"
  ],
  [
    "buy",
    "деталь не подошла",
    "purchases"
  ],
  [
    "orders,own_wages",
    "почему нет зарплаты",
    "missing-wage"
  ],
  [
    "forms,orders",
    "как добавить новое поле",
    "forms"
  ],
  [
    "forms,orders",
    "новый статус",
    "workflow"
  ],
  [
    "orders",
    "нет кнопки",
    "missing-action"
  ],
  [
    "orders",
    "не открывается qr",
    "print-error"
  ],
  [
    "orders",
    "нет связи с сервисом",
    "connection"
  ],
  [
    "orders",
    "как распечатать этикетку",
    "documents"
  ],
  [
    "orders",
    "заявка уже изменена другим сотрудником",
    "save-error"
  ],
  [
    "orders",
    "не дозвонился",
    "callback-storage"
  ],
  [
    "orders",
    "внести аванс",
    "advance"
  ],
  [
    "orders",
    "забыли пароль",
    "login-help"
  ],
  [
    "orders",
    "исправить оплту",
    "undo-payment"
  ],
  [
    "orders",
    "не могу найти старую завку",
    "missing-order"
  ],
  [
    "orders",
    "клиент опять пришел по гаранти",
    "warranty"
  ],
  [
    "orders",
    "не получается сохранить",
    "save-error"
  ],
  [
    "orders",
    "снять ошибочную отметку платежа",
    "undo-payment"
  ],
  [
    "orders",
    "не грузится куар",
    "print-error"
  ]
];
for(const [roles,query,expected] of scenarios)test('new employee: '+query,()=>{
 const relevant=articles.filter(a=>isRelevant(a,p=>roles.split(',').includes(p)));
 assert.equal(searchGuide(relevant,query)[0]?.id,expected);
});
test('context suggestions and cross references point to actual articles',()=>{
 assert.equal(helpTopics('order',articles)[0].id,'save-error');
 assert.equal(helpTopics('parts',articles)[0].id,'purchases');
 const known=new Set(articles.map(a=>articleAnchor(a.title)));
 for(const article of articles)for(const match of article.body.matchAll(/\]\(#([^\)]+)\)/g))assert.ok(known.has(match[1]),article.id+': '+match[1]);
});

const extendedScenarios=[
  [
    "orders",
    "Сначала исправьте отметку об оплате",
    "undo-payment"
  ],
  [
    "orders",
    "Укажите результат рассмотрения гарантии перед выдачей",
    "warranty"
  ],
  [
    "orders",
    "Нет суммы к оплате",
    "estimate"
  ],
  [
    "orders",
    "Оплата уже отмечена в старой базе, дата неизвестна. Повторная оплата запрещена.",
    "payment"
  ],
  [
    "orders",
    "Диагностика уже в смете",
    "estimate"
  ],
  [
    "orders",
    "Техника уже выдана",
    "callback-storage"
  ],
  [
    "orders",
    "Дополнительный статус отключён",
    "save-error"
  ],
  [
    "orders",
    "Войдите в систему",
    "login-help"
  ],
  [
    "orders",
    "Неверный CSRF-токен",
    "login-help"
  ],
  [
    "orders",
    "запчасть есть но не видно у закупщика",
    "purchases"
  ],
  [
    "orders",
    "хочу поменять мастера",
    "repair"
  ],
  [
    "intake,orders",
    "ошибка в телефоне клиента",
    "intake"
  ],
  [
    "orders",
    "можно ли удалить дубликат",
    "duplicate"
  ],
  [
    "orders",
    "забыл где квитанция",
    "documents"
  ],
  [
    "buy",
    "Нельзя отменить оплаченную закупку без урегулирования оплаты",
    "purchases"
  ],
  [
    "forms,orders",
    "поле не появилось после сохранения",
    "forms"
  ]
];
for(const [roles,query,expected] of extendedScenarios)test('help follow-up: '+query,()=>{
 const visible=articles.filter(a=>isRelevant(a,p=>roles.split(',').includes(p)));
 assert.equal(searchGuide(visible,query)[0]?.id,expected);
});
test('recognized error messages open the exact article without passing raw message',()=>{
 for(const [,query,expected] of [...extendedScenarios.slice(0,9),extendedScenarios[14]])assert.equal(helpForError(query),expected);
 assert.equal(helpForError('unrecognized'),null);
 assert.equal(helpForError('unknown',409),'save-error');
 assert.equal(helpForError('unknown',403),'missing-action');
 assert.equal(helpForError('unknown',0),'connection');
});

const documentationScenarios=[['settings','правила работы и архив','archive'],['settings','как начать новую серию','archive'],['settings','как добавить правило контроля сроков','archive'],['settings','как добавить категорию оборудования','equipment-catalog'],['staff_profiles','должностные обязанности','staff-profiles'],['buy','как поставить аватарку','my-profile'],['settings','как настроить автоматический бэкап','backup-schedule']];
for(const [permission,query,expected] of documentationScenarios)test('documentation: '+query,()=>{const visible=articles.filter(a=>isRelevant(a,p=>p===permission));assert.equal(searchGuide(visible,query)[0]?.id,expected);});
test('admin contextual help resolves new articles',()=>{for(const [page,id] of [['operations','archive'],['equipment-catalog','equipment-catalog'],['staff-profiles','staff-profiles'],['backup','backup-schedule']])assert.equal(helpTopics(page,articles)[0]?.id,id);assert.equal(helpForError('Недопустимый источник запроса',403),'connection');});

test('new administrator can find commercial rules and staff accounts',()=>{for(const [permission,query,id,page] of [['pricing','создать коммерческое правило','commercial-rules','rules'],['users','создать сотрудника','staff-accounts','users']]){assert.equal(searchGuide(articles.filter(a=>isRelevant(a,p=>p===permission)),query)[0]?.id,id);assert.equal(helpTopics(page,articles)[0]?.id,id);}});

test('all contextual help targets exist and new error messages have guidance',()=>{const ids=new Set(articles.map(a=>a.id));for(const page of ['order','parts','purchase-context','device-library','print-templates','operations','users','wages','equipment-catalog','backup'])assert.ok(helpTopics(page,articles).length);assert.equal(helpTopics('device-library',articles)[0].id,'device-library-settings');assert.equal(helpForError('Ошибка обсуждения на сервере. Код: abc123',500),'connection');assert.equal(helpForError('Некорректный ответ сервера (HTTP 502)',502),'connection');assert.ok(ids.has('free-print'));});
test('buyer can find purchase discussion without repair journal permissions',()=>{const visible=articles.filter(a=>isRelevant(a,p=>p==='buy'));assert.equal(searchGuide(visible,'обсуждение закупки')[0]?.id,'purchases');assert.ok(!visible.some(a=>a.id==='discussion'));});
test('administrator finds custom forms and the local device library',()=>{const visible=articles.filter(a=>isRelevant(a,p=>['settings','forms'].includes(p)));assert.equal(searchGuide(visible,'удалить бланк')[0]?.id,'free-print');assert.equal(searchGuide(visible,'включить справочник техники')[0]?.id,'device-library-settings');});
