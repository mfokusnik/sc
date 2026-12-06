import React,{useEffect,useRef,useState} from 'react';
import {Button,Checkbox,Group,Paper,Select,Stack,Text,TextInput} from '@mantine/core';
import {IconDeviceDesktop,IconDeviceLaptop,IconDeviceMobile,IconDeviceTablet,IconPrinter,IconPackage,IconDeviceTv,IconMapPin,IconDeviceGamepad2,IconHeadphones,IconWifi,IconBattery,IconCamera,IconClock,IconTools,IconPlug,IconQuestionMark,IconArrowUp,IconArrowDown,IconTrash} from '@tabler/icons-react';
import {HintIcon} from './ui-actions.jsx';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {api} from './api.js';
import {reorderEquipment} from './equipment-order.js';

const icons={device:IconTools,desktop:IconDeviceDesktop,pc:IconDeviceDesktop,laptop:IconDeviceLaptop,phone:IconDeviceMobile,tablet:IconDeviceTablet,printer:IconPrinter,package:IconPackage,cartridge:IconPackage,tv:IconDeviceTv,navigation:IconMapPin,monitor:IconDeviceDesktop,console:IconDeviceGamepad2,audio:IconHeadphones,network:IconWifi,ups:IconBattery,camera:IconCamera,watch:IconClock,tools:IconTools,power:IconPlug,other:IconQuestionMark};
const names={device:'Устройство',desktop:'Компьютер',laptop:'Ноутбук',phone:'Телефон',tablet:'Планшет',printer:'Принтер',package:'Картридж',tv:'Телевизор',navigation:'Навигатор',monitor:'Монитор',console:'Приставка',audio:'Аудио',network:'Сеть',ups:'Батарея / ИБП',camera:'Камера',watch:'Часы',tools:'Инструменты',power:'Питание',other:'Другое'};
export const equipmentIcon=key=>icons[key]||IconQuestionMark;
export function IconPicker({value,onChange,disabled=false}){
 const Icon=equipmentIcon(value||'device');
 return <Select label="Иконка" disabled={disabled} searchable allowDeselect={false} value={value||'device'} onChange={onChange} data={Object.keys(names).map(value=>({value,label:names[value]}))} leftSection={<Icon size={19}/>} renderOption={({option})=>{const Item=equipmentIcon(option.value);return <Group gap={8}><Item size={19}/><Text size="sm">{option.label}</Text></Group>}}/>;
}
export function EquipmentCatalog({dirty,go}){
 const q=useData(['equipment-catalog'],'/equipment-catalog');
 return <Stack maw={900}><Heading title="Категории оборудования"/><Load query={q}>{data=><Editor data={data} dirty={dirty} go={go}/>}</Load></Stack>;
}
function Editor({data,dirty,go}){
 const [rows,R]=useState(data.categories),[savedKeys,SK]=useState(()=>new Set(data.categories.map(r=>r.key))),[changed,C]=useState(false),[focusKey,FK]=useState(null),[dragging,D]=useState(null),[target,T]=useState(null),action=useAction();
 const newInput=useRef(null),drag=useRef(null);
 useEffect(()=>{if(focusKey&&newInput.current){newInput.current.focus({preventScroll:true});newInput.current.scrollIntoView({block:'nearest'});FK(null)}},[focusKey]);
 const update=next=>{if(action.busy||next===rows)return;dirty.current=true;C(true);R(next)};
 const patch=(key,v)=>update(rows.map(r=>r.key===key?{...r,...v}:r));
 const move=(i,d)=>{if(!rows[i+d])return;update(reorderEquipment(rows,rows[i].key,rows[i+d].key,d>0))};
 const add=()=>{if(action.busy||rows.length>=100)return;const key='custom-'+Array.from(crypto.getRandomValues(new Uint8Array(8)),x=>x.toString(16).padStart(2,'0')).join('');update([{key,label:'',icon:'device',active:true},...rows]);FK(key)};
 const endDrag=()=>{drag.current=null;D(null);T(null)};
 const dragStart=(e,key)=>{if(action.busy){e.preventDefault();return}drag.current=key;D(key);e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',key)};
 const over=(e,key)=>{if(!drag.current||drag.current===key||action.busy)return;e.preventDefault();e.dataTransfer.dropEffect='move';const rect=e.currentTarget.getBoundingClientRect();const after=e.clientY>rect.top+rect.height/2;T(old=>old?.key===key&&old.after===after?old:{key,after})};
 const drop=(e,key)=>{if(!drag.current)return;e.preventDefault();const rect=e.currentTarget.getBoundingClientRect();update(reorderEquipment(rows,drag.current,key,e.clientY>rect.top+rect.height/2));endDrag()};
 const valid=rows.every(r=>r.label.trim())&&new Set(rows.filter(r=>r.active).map(r=>r.label.trim().toLocaleLowerCase())).size===rows.filter(r=>r.active).length&&rows.some(r=>r.active&&r.key!=='cartridge');
 const save=()=>action.run(()=>api('/equipment-catalog','PUT',{categories:rows}),r=>{R(r.categories);SK(new Set(r.categories.map(x=>x.key)));C(false);dirty.current=false;notify('Справочник сохранён')});
 return <Stack>
 <Text size="sm" c="dimmed">Настройте названия, иконки, порядок и доступность категорий при приёмке. Скрытие не удаляет старые заявки, прайс и историю. Виды техники и тарифы настраиваются в «Приёмка и хранение».</Text>
 <Group justify="space-between"><Button variant="light" onClick={add} disabled={action.busy||rows.length>=100}>Добавить категорию</Button><Button disabled={!valid||!changed} loading={action.busy} onClick={save}>Сохранить</Button></Group>
 <Text size="xs" c="dimmed">Перетащите категорию за ручку слева или воспользуйтесь стрелками. Порядок применяется при приёмке после сохранения.</Text>
 {rows.map((r,i)=><Paper key={r.key} withBorder p="sm" onDragOver={e=>over(e,r.key)} onDrop={e=>drop(e,r.key)} style={{opacity:dragging===r.key?0.55:1,outline:target?.key===r.key?'2px solid var(--mantine-color-blue-5)':undefined,boxShadow:target?.key===r.key?(target.after?'0 3px 0 var(--mantine-color-blue-5)':'0 -3px 0 var(--mantine-color-blue-5)'):undefined}}><Group align="start" wrap="nowrap" gap="sm">
 <HintIcon variant="subtle" color="gray" size="lg" aria-label={'Перетащить '+(r.label||'новую категорию')} hint="Перетащить для изменения порядка. Клавиши ↑ / ↓ меняют позицию." draggable={!action.busy} disabled={action.busy} onDragStart={e=>dragStart(e,r.key)} onDragEnd={endDrag} onKeyDown={e=>{if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();move(i,e.key==='ArrowUp'?-1:1)}}} style={{cursor:action.busy?'default':dragging===r.key?'grabbing':'grab',marginTop:19}}><svg width="18" height="18" viewBox="0 0 18 18" fill="currentColor" aria-hidden="true">{[4,9,14].flatMap(y=>[6,12].map(x=><circle key={x+':'+y} cx={x} cy={y} r="1.4"/>))}</svg></HintIcon>
 <Stack gap="xs" style={{flex:1,minWidth:0}}><Group align="end" wrap="wrap"><TextInput ref={focusKey===r.key?newInput:undefined} label="Название категории" value={r.label} maxLength={100} disabled={action.busy} onChange={e=>patch(r.key,{label:e.currentTarget.value})} style={{flex:1,minWidth:140}}/><IconPicker value={r.icon} disabled={action.busy} onChange={icon=>patch(r.key,{icon})}/><Group gap={2}><HintIcon variant="subtle" color="gray" aria-label={(r.label||'Новая категория')+': выше'} disabled={action.busy||i===0} onClick={()=>move(i,-1)}><IconArrowUp size={18}/></HintIcon><HintIcon variant="subtle" color="gray" aria-label={(r.label||'Новая категория')+': ниже'} disabled={action.busy||i===rows.length-1} onClick={()=>move(i,1)}><IconArrowDown size={18}/></HintIcon>{!savedKeys.has(r.key)&&<HintIcon color="red" aria-label="Убрать новую категорию" disabled={action.busy} onClick={()=>update(rows.filter(x=>x.key!==r.key))}><IconTrash size={18}/></HintIcon>}</Group></Group><Checkbox label="Показывать при приёмке" checked={r.active} disabled={action.busy||r.key==='cartridge'} onChange={e=>patch(r.key,{active:e.currentTarget.checked})}/></Stack></Group></Paper>)}
 <Group><Button disabled={!valid||!changed} loading={action.busy} onClick={save}>Сохранить</Button><Button variant="default" disabled={action.busy} onClick={()=>go('intake-settings')}>Виды техники и подсказки</Button></Group>
 </Stack>
}
