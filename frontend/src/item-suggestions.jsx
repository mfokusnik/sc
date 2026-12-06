import React from 'react';
import {Alert,Badge,Box,Button,Group,Stack,Text} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {useData,Load} from './shared.jsx';
import {rub} from './api.js';
import {lineKinds} from './wages.jsx';

export function ItemSuggestions({orderId,kind,query,active,disabled,onPick}){
 const [term]=useDebouncedValue(query.trim().slice(0,160),220);
 const q=useData(['repair-item-suggestions',orderId,kind,term],'/orders/'+orderId+'/item-suggestions?kind='+kind+'&q='+encodeURIComponent(term),active);
 if(!active)return null;
 if(term!==query.trim().slice(0,160))return <Text size="xs" c="dimmed">Подбираем совпадения…</Text>;
 return <Load query={q}>{data=>{
 const groups=[...(kind==='part'?[{title:'Запчасти из прайса',rows:data.catalog}]:[]),{title:kind==='part'?'Из предыдущих ремонтов':'Работы и материалы из истории',rows:data.history},{title:kind==='part'?'Типовые запчасти · без цены':'Типовые работы · цена уточняется',rows:data.templates||[]}];
 return <Stack gap="xs">
 {groups.map(g=><Box key={g.title}><Text fw={600} size="sm" mb={4}>{g.title}</Text>
 {!g.rows.length?<Text size="xs" c="dimmed">{term?'Совпадений нет':'Пока нет подходящих записей'}</Text>:<Stack gap={0} className="repair-suggestion-list">{g.rows.map(r=><Group key={r.source+':'+r.id} className="price-row repair-suggestion-row" wrap="nowrap" justify="space-between"><Box miw={0} flex={1}><Text size="sm" fw={550} className="preserve">{r.title}</Text><Text size="xs" c="dimmed" className="preserve">{r.model||'Без привязки к модели'}{r.line_kind?' · '+(lineKinds[r.line_kind]||r.line_kind):''}</Text>{r.source==='part_history'&&r.price>0&&<Text size="xs" c="dimmed">Ранее: {rub(r.price)} за {r.qty} шт. · {r.actual?'факт':'план'}</Text>}{r.source==='line_history'&&<Text size="xs" c="dimmed">Прежняя цена за единицу: {rub(r.price)}</Text>}{r.source==='catalog_part'&&<Text size="xs" c="dimmed">Позиция прайса · закупочную цену уточните</Text>}{r.source==='material_history'&&<Text size="xs" c="dimmed">Материал из старой сметы</Text>}{r.source.startsWith('starter_')&&<Text size="xs" c="dimmed">Справочное название · {kind==='part'?'совместимость и закупку уточните':'укажите согласованную цену'}</Text>}</Box><Button type="button" size="compact-sm" variant="light" disabled={disabled} aria-label={'Выбрать '+r.title+' ('+(r.source==='catalog_part'?'прайс':r.source.startsWith('starter_')?'справочник':'история')+')'} onClick={()=>onPick(r)}>Выбрать</Button></Group>)}</Stack>}
 </Box>)}
 <Text size="xs" c="dimmed">Подбор по категории техники и введённым словам. Проверьте совместимость и актуальную цену. Выбор заполняет форму, но не добавляет позицию автоматически.</Text>
 </Stack>
 }}</Load>;
}
