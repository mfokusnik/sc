import React,{useState} from 'react';
import {Button,Group,Paper,Stack,Text,TextInput} from '@mantine/core';
import {Heading,Load,Status,useAction,useData,notify} from './shared.jsx';
import {api} from './api.js';
import {confirmDialog} from './dialogs.jsx';
export function StatusSettings({dirty}){
 const q=useData(['status-settings'],'/status-settings');
 return <Stack maw={920}><Heading title="Статусы заявок"/><Load query={q}>{data=><Editor data={data} dirty={dirty}/>}</Load></Stack>
}
function Editor({data,dirty}){
 const [labels,L]=useState(()=>Object.fromEntries(data.items.map(r=>[r.key,r.label]))),a=useAction();
 const valid=Object.values(labels).every(v=>v.trim()&&v.trim().length<=50)&&new Set(Object.values(labels).map(v=>v.trim().toLocaleLowerCase())).size===data.items.length;
 const change=(key,value)=>{dirty.current=true;L(old=>({...old,[key]:value}))};
 return <Stack><Text size="sm" c="dimmed">Названия этапов можно адаптировать под ваш сервис. Смысл этапа, переходы, оплата, выдача и гарантия при этом не меняются.</Text><Paper withBorder p="md"><Stack>{data.items.map(r=><Group key={r.key} className="status-config-row" align="start" wrap="wrap"><Stack gap={4} style={{flex:'1 1 260px',minWidth:0}}><Text size="xs" c="dimmed">Базовый этап: {r.default}</Text><TextInput aria-label={'Название: '+r.default} maxLength={50} value={labels[r.key]} onChange={e=>change(r.key,e.currentTarget.value)}/><Text size="xs" c="dimmed">{r.meaning}</Text></Stack><Stack gap={4} align="end"><Status value={r.key} labels={labels}/><Text size="xs" c="dimmed">{r.count} заявок</Text></Stack></Group>)}</Stack></Paper><Group justify="space-between"><Button variant="default" onClick={async()=>{if(await confirmDialog({title:'Стандартные названия',message:'Восстановить исходные названия в редакторе? Для применения сохраните изменения.'})){dirty.current=true;L(Object.fromEntries(data.items.map(r=>[r.key,r.default])))}}}>Стандартные названия</Button><Button loading={a.busy} disabled={!valid} onClick={()=>a.run(()=>api('/status-settings','PUT',{labels}),()=>{dirty.current=false;notify('Названия сохранены')})}>Сохранить</Button></Group></Stack>
}
