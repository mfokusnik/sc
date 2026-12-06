import {HintIcon} from './ui-actions.jsx';
import {confirmDialog} from './dialogs.jsx';
import {personalMenu} from './navigation.js';
import React,{useState} from 'react';
import {Alert,Box,Button,Checkbox,Group,Modal,Paper,Select,Stack,Text,TextInput,Title} from '@mantine/core';
import {IconArrowUp,IconArrowDown,IconSparkles} from '@tabler/icons-react';
import {useMediaQuery} from '@mantine/hooks';
import {api} from './api.js';
import {useAction} from './shared.jsx';
import {effectiveColumns,followsOrganization,requiredColumns} from './journal-layout.js';

export const routeNames={overview:'Обзор',orders:'Заявки',clients:'Клиенты',showcase:'Витрина',sales:'Продажи',parts:'Закупки','my-wages':'Мои начисления',messages:'Сообщения'};
const tabs={work:'Работа',lines:'Смета',parts:'Запчасти',docs:'Документы',history:'История',discussion:'Обсуждение'};
const columns={id:'Номер',device:'Оборудование / неисправность','client.name':'Клиент',status:'Статус',total:'Сумма',created_at:'Принято'};
const assignments={all:'Все заявки',mine:'Мои ремонты',accepted:'Принятые мной',unassigned:'Без исполнителя'};
const categories={all:'Все работы',repair:'Ремонт техники',cartridge:'Картриджи'};
const intake={client:'Сначала клиент',device:'Сначала оборудование'};
const actions={intake:'Приём техники',cartridges:'Приём картриджей'};
const opts=names=>Object.entries(names).map(([value,label])=>({value,label}));
export function MoveList({title,values,choices,onChange,required=[],showSelection=true,searchable=false,labelPrefix=''}){
 const [query,Q]=useState('');const term=query.trim().toLocaleLowerCase('ru');
 const all=[...values,...Object.keys(choices).filter(v=>!values.includes(v))].filter(v=>Object.hasOwn(choices,v)&&(!searchable||!term||choices[v].toLocaleLowerCase('ru').includes(term)));
 const move=(v,delta)=>{const i=values.indexOf(v),next=[...values];if(i<0||i+delta<0||i+delta>=next.length)return;[next[i],next[i+delta]]=[next[i+delta],next[i]];onChange(next)};
 return <Paper withBorder p="sm"><Stack gap={6}><Text fw={600} size="sm">{title}</Text>{searchable&&<TextInput aria-label={'Поиск: '+title} placeholder="Найти колонку" value={query} onChange={e=>Q(e.currentTarget.value)}/>} {!all.length&&<Text size="xs" c="dimmed">Нет совпадений</Text>}{all.map(v=>{const i=values.indexOf(v);return <Group key={v} justify="space-between" wrap="nowrap" gap={4}>{showSelection?<Checkbox label={choices[v]} checked={i>=0} disabled={required.includes(v)} onChange={e=>onChange(e.currentTarget.checked?[...values,v]:values.filter(x=>x!==v))}/>:<Text size="sm">{choices[v]}</Text>}<Group gap={2} wrap="nowrap"><HintIcon type="button" variant="subtle" color="gray" aria-label={labelPrefix+choices[v]+': выше'} disabled={i<=0} onClick={()=>move(v,-1)}><IconArrowUp size={16}/></HintIcon><HintIcon type="button" variant="subtle" color="gray" aria-label={labelPrefix+choices[v]+': ниже'} disabled={i<0||i===values.length-1} onClick={()=>move(v,1)}><IconArrowDown size={16}/></HintIcon></Group></Group>})}</Stack></Paper>
}
export function PersonalWorkspace({data,meta,has,close,onSaved}){
 const [draft,D]=useState(data.preferences),[suggestion,S]=useState(null),[notice,N]=useState('');
 const action=useAction(),mobile=useMediaQuery('(max-width:47.99em)');
 const set=(key,value)=>D(p=>({...p,[key]:value}));
 const allowed=Object.fromEntries(data.allowed.map(k=>[k,routeNames[k]]));
 const menu=personalMenu(data.allowed,draft.pinned,draft.menu_order);
 const hiddenChoices=Object.fromEntries(menu.remaining.map(k=>[k,routeNames[k]]));
 const closeDraft=async()=>{if(action.busy)return;if(JSON.stringify(draft)===JSON.stringify(data.preferences)||await confirmDialog({title:'Несохранённые настройки',message:'Закрыть без сохранения личных настроек?',confirmLabel:'Не сохранять',color:'orange'}))close()};
 const statuses={all:'Все статусы',...meta.statuses};
 const layout=meta.journal_layout||{columns:Object.keys(columns),choices:columns,standard:Object.keys(columns)};
 const currentColumns=effectiveColumns(draft,layout);
 const changeColumns=values=>{if(values.length<=80)D(p=>({...p,columns:values,follow_journal_layout:false}))};
 const names={nav:routeNames,tab:tabs,assignment:assignments,category:categories,status:statuses,intake,action:actions};
 const save=()=>action.run(()=>api('/workspace','PUT',draft),r=>{onSaved(r);close()});
 const reset=()=>{D({...data.preferences,pinned:data.allowed,menu_order:data.allowed,home:data.allowed.includes('orders')?'orders':data.allowed[0]||null,assignment:'all',category:'all',status:'all',tabs:Object.keys(tabs),columns:Object.keys(columns),follow_journal_layout:true,show_balance:false,intake_first:'client',quick_actions:Object.keys(actions)});S(null);N('Стандартные настройки подготовлены. Нажмите «Сохранить».')};
 return <Modal opened onClose={closeDraft} closeOnClickOutside={false} title="Моё рабочее пространство" size="lg" fullScreen={mobile} centered>
 <Stack gap="md"><Text size="sm">Личные настройки действуют на всех устройствах под вашей учётной записью. Они не меняют настройки коллег, доступы и правила работы.</Text>
 <Title order={4}>Личное меню</Title><Text size="sm" c="dimmed">Отметьте разделы для боковой панели и поменяйте их порядок стрелками. Остальные доступны в «Ещё». Права доступа не меняются.</Text>
 <MoveList title="Закреплённые разделы (остальные в «Ещё»)" values={menu.primary} choices={allowed} onChange={v=>set('pinned',v)}/>
 {menu.remaining.length>1&&<MoveList title="Порядок разделов в «Ещё»" values={menu.remaining} choices={hiddenChoices} showSelection={false} labelPrefix="В «Ещё»: " onChange={v=>set('menu_order',[...menu.primary,...v])}/>}
 <Select label="Стартовая страница" data={opts(allowed)} value={draft.home} onChange={v=>set('home',v)} allowDeselect={false}/>
 <Paper withBorder p="sm"><Stack gap="xs"><Group justify="space-between"><Title order={4}>Умная настройка</Title><Button variant="light" leftSection={<IconSparkles size={17}/>} loading={action.busy} onClick={()=>action.run(()=>api('/workspace/recommendation'),S)}>AI · Подобрать</Button></Group>
 <Checkbox label="Учитывать мои действия" checked={draft.learning} onChange={e=>set('learning',e.currentTarget.checked)}/>
 <Text size="xs" c="dimmed">Локальный статистический подбор, без внешней нейросети. Сохраняются только счётчики выбранных разделов, приёмок, фильтров и вкладок. Рекомендации учитывают последние 30 дней; при новых действиях более старые счётчики удаляются. Тексты заявок, телефоны и другие данные клиентов не анализируются. Включение и отключение вступают в силу после сохранения.</Text>
 {suggestion&&<Stack gap="xs"><Alert color="blue" title={suggestion.basis==='activity'?'Рекомендация по вашим действиям':'Рекомендация по роли'}>{suggestion.basis==='activity'?('Учтено '+suggestion.observations+' действий за '+suggestion.days+' дней.'):'Пока недостаточно действий для персонального вывода. Предложен стартовый вариант по роли.'}</Alert>
 <Text size="sm">Меню: {suggestion.preferences.pinned.map(k=>routeNames[k]).join(' → ')||'Все разделы в «Ещё»'}</Text><Text size="sm">Старт: {routeNames[suggestion.preferences.home]||'—'}{has('orders')?' · '+assignments[suggestion.preferences.assignment]+' · '+tabs[suggestion.preferences.tabs[0]]:''}</Text>
 {has('intake')&&<Text size="sm">Приём: {intake[suggestion.preferences.intake_first]} · {suggestion.preferences.quick_actions.map(k=>actions[k]).join(' → ')}</Text>}
 {suggestion.reasons.map((r,i)=><Text key={i} size="xs" c="dimmed">{names[r.kind]?.[r.value]||r.value}: {r.count} из {r.total} выборов</Text>)}
 <Button variant="default" onClick={()=>{D(p=>({...p,...Object.fromEntries(['pinned','home','assignment','category','status','tabs','intake_first','quick_actions'].map(k=>[k,suggestion.preferences[k]]))}));S(null);N('Рекомендация перенесена в черновик. Можно исправить вручную.')}}>Использовать как черновик</Button></Stack>}
 <Button size="compact-xs" variant="subtle" color="gray" onClick={()=>action.run(()=>api('/workspace/activity','DELETE'),()=>{S(null);N('История действий очищена.')})}>Очистить историю действий</Button>
 </Stack></Paper>
 {has('own_wages')&&<Paper withBorder p="sm"><Checkbox label="Показывать мой баланс в верхней панели" description="Только ваши начисления. Нажатие открывает расчёты." checked={!!draft.show_balance} onChange={e=>set('show_balance',e.currentTarget.checked)}/></Paper>}

 {has('orders')&&<><Select label="Очередь при открытии журнала" data={opts(assignments)} value={draft.assignment} onChange={v=>set('assignment',v)} allowDeselect={false}/><Group grow align="end"><Select label="Тип заявок" data={opts(categories)} value={draft.category} onChange={v=>set('category',v)} allowDeselect={false}/><Select label="Статус при открытии" data={opts(statuses)} value={draft.status} onChange={v=>set('status',v)} allowDeselect={false}/></Group>
 <Text size="xs" c="dimmed">Для сохранения отдельных наборов фильтров используйте «Мои представления» в журнале. Фиксированный стартовый вид имеет приоритет над базовыми настройками журнала.</Text><MoveList title="Вкладки карточки (первая открывается по умолчанию)" values={draft.tabs} choices={tabs} onChange={v=>set('tabs',v)} showSelection={false}/><Checkbox label="Использовать общий вид таблицы организации" checked={followsOrganization(draft)} onChange={e=>{if(e.currentTarget.checked)set('follow_journal_layout',true);else changeColumns(currentColumns)}}/><Text size="xs" c="dimmed">Изменение колонок ниже создаёт личный вид; настройки руководителя не перезапишут его. На телефоне используется компактная карточка.</Text><MoveList title="Колонки журнала на компьютере" values={currentColumns} choices={layout.choices} onChange={changeColumns} required={requiredColumns} searchable/></>}
 {has('intake')&&<><MoveList title="Порядок быстрых действий" values={draft.quick_actions} choices={actions} onChange={v=>set('quick_actions',v)} showSelection={false}/><Select label="Порядок заполнения приёмки" data={opts(intake)} value={draft.intake_first} onChange={v=>set('intake_first',v)} allowDeselect={false}/></>}
 {notice&&<Text size="sm" c="dimmed">{notice}</Text>}
 <Group justify="space-between"><Button variant="subtle" color="gray" onClick={reset}>Стандартный вид</Button><Group gap="xs"><Button variant="default" onClick={closeDraft}>Отмена</Button><Button loading={action.busy} onClick={save}>Сохранить</Button></Group></Group>
 </Stack></Modal>
}
