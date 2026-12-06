import React,{useState} from 'react';
import {Button,Checkbox,Group,Paper,Select,Stack,Text,TextInput} from '@mantine/core';
import {IconDeviceDesktop,IconDeviceLaptop,IconDeviceMobile,IconDeviceTablet,IconPrinter,IconPackage,IconDeviceTv,IconMapPin,IconDeviceGamepad2,IconHeadphones,IconWifi,IconBattery,IconCamera,IconWatch,IconTools,IconPlug,IconQuestionMark,IconArrowUp,IconArrowDown,IconTrash} from '@tabler/icons-react';
import {HintIcon} from './ui-actions.jsx';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {api} from './api.js';

const icons={device:IconTools,desktop:IconDeviceDesktop,pc:IconDeviceDesktop,laptop:IconDeviceLaptop,phone:IconDeviceMobile,tablet:IconDeviceTablet,printer:IconPrinter,package:IconPackage,cartridge:IconPackage,tv:IconDeviceTv,navigation:IconMapPin,monitor:IconDeviceDesktop,console:IconDeviceGamepad2,audio:IconHeadphones,network:IconWifi,ups:IconBattery,camera:IconCamera,watch:IconWatch,tools:IconTools,power:IconPlug,other:IconQuestionMark};
const names={device:'Устройство',desktop:'Компьютер',laptop:'Ноутбук',phone:'Телефон',tablet:'Планшет',printer:'Принтер',package:'Картридж',tv:'Телевизор',navigation:'Навигатор',monitor:'Монитор',console:'Приставка',audio:'Аудио',network:'Сеть',ups:'Батарея / ИБП',camera:'Камера',watch:'Часы',tools:'Инструменты',power:'Питание',other:'Другое'};
export const equipmentIcon=key=>icons[key]||IconQuestionMark;
export function IconPicker({value,onChange}){
 const Icon=equipmentIcon(value||'device');
 return <Select label="Иконка" searchable allowDeselect={false} value={value||'device'} onChange={onChange} data={Object.keys(names).map(value=>({value,label:names[value]}))} leftSection={<Icon size={19}/>} renderOption={({option})=>{const Item=equipmentIcon(option.value);return <Group gap={8}><Item size={19}/><Text size="sm">{option.label}</Text></Group>}}/>;
}
export function EquipmentCatalog({dirty,go}){
 const q=useData(['equipment-catalog'],'/equipment-catalog');
 return <Stack maw={900}><Heading title="Категории оборудования"/><Load query={q}>{data=><Editor data={data} dirty={dirty} go={go}/>}</Load></Stack>;
}
function Editor({data,dirty,go}){
 const [rows,R]=useState(data.categories),action=useAction();
 const update=next=>{dirty.current=true;R(next)};
 const patch=(i,v)=>update(rows.map((r,n)=>n===i?{...r,...v}:r));
 const move=(i,d)=>{const next=[...rows];[next[i],next[i+d]]=[next[i+d],next[i]];update(next)};
 const add=()=>update([...rows,{key:'custom-'+Array.from(crypto.getRandomValues(new Uint8Array(8)),x=>x.toString(16).padStart(2,'0')).join(''),label:'',icon:'device',active:true}]);
 const valid=rows.every(r=>r.label.trim())&&new Set(rows.filter(r=>r.active).map(r=>r.label.trim().toLocaleLowerCase())).size===rows.filter(r=>r.active).length&&rows.some(r=>r.active&&r.key!=='cartridge');
 return <Stack><Text size="sm" c="dimmed">Настройте названия, иконки, порядок и доступность категорий при приёмке. Скрытие не удаляет старые заявки, прайс и историю. Виды техники и тарифы настраиваются в «Приёмка и хранение».</Text><Button variant="light" onClick={add} disabled={rows.length>=100}>Добавить категорию</Button>{rows.map((r,i)=><Paper key={r.key} withBorder p="sm"><Stack gap="xs"><Group align="end" wrap="wrap"><TextInput label="Название категории" value={r.label} maxLength={100} onChange={e=>patch(i,{label:e.currentTarget.value})} style={{flex:1,minWidth:160}}/><IconPicker value={r.icon} onChange={icon=>patch(i,{icon})}/><Group gap={2}><HintIcon aria-label={r.label+': выше'} disabled={i===0} onClick={()=>move(i,-1)}><IconArrowUp size={18}/></HintIcon><HintIcon aria-label={r.label+': ниже'} disabled={i===rows.length-1} onClick={()=>move(i,1)}><IconArrowDown size={18}/></HintIcon>{!data.categories.some(x=>x.key===r.key)&&<HintIcon color="red" aria-label="Убрать новую категорию" onClick={()=>update(rows.filter(x=>x.key!==r.key))}><IconTrash size={18}/></HintIcon>}</Group></Group><Checkbox label="Показывать при приёмке" checked={r.active} disabled={r.key==='cartridge'} onChange={e=>patch(i,{active:e.currentTarget.checked})}/></Stack></Paper>)}<Group><Button disabled={!valid||!dirty.current} loading={action.busy} onClick={()=>action.run(()=>api('/equipment-catalog','PUT',{categories:rows}),r=>{R(r.categories);dirty.current=false;notify('Справочник сохранён')})}>Сохранить</Button><Button variant="default" onClick={()=>go('intake-settings')}>Виды техники и подсказки</Button></Group></Stack>
}
