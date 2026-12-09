import test from 'node:test';
import assert from 'node:assert/strict';
import {AG_GRID_LOCALE_RU_RU} from '../src/grid-locale.js';

test('AG Grid filter operators are localized in Russian',()=>{
  const expected={
    equals:'Равно',
    notEqual:'Не равно',
    contains:'Содержит',
    notContains:'Не содержит',
    startsWith:'Начинается с',
    endsWith:'Заканчивается на',
    blank:'Пусто',
    notBlank:'Не пусто',
    empty:'Выберите один вариант',
  };
  for(const [key,value] of Object.entries(expected)) assert.equal(AG_GRID_LOCALE_RU_RU[key],value,key);
});

test('AG Grid common table controls are localized in Russian',()=>{
  const expected={
    filterOoo:'Фильтр...',
    applyFilter:'Применить',
    resetFilter:'Сбросить',
    clearFilter:'Очистить',
    cancelFilter:'Отмена',
    loadingOoo:'Загрузка...',
    noRowsToShow:'Нет строк для отображения',
    sortAscending:'Сортировать по возрастанию',
    sortDescending:'Сортировать по убыванию',
  };
  for(const [key,value] of Object.entries(expected)) assert.equal(AG_GRID_LOCALE_RU_RU[key],value,key);
});
