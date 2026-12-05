import React,{useState} from 'react';
import {Alert,Button,Checkbox,Group,Paper,Select,SimpleGrid,Stack,Text,TextInput,Textarea,Title} from '@mantine/core';
import {Heading,Load,Panel,useAction,useData} from './shared.jsx';
import {api,options,rub} from './api.js';
const key=()=>Array.from(crypto.getRandomValues(new Uint8Array(12)),x=>x.toString(16).padStart(2,'0')).join('');
const empty=()=>({diagnosis_price_id:null,diagnosis_conditional:true,fields:[]});
export const intakePolicy=(meta,category)=>meta.intake_policy?.[category]||{fields:[],diagnosis_fee:meta.diagnosis_fee||0,diagnosis_conditional:true};
export function locationOptions(meta,current=''){return [{value:'none',label:'Не указано'},...(meta.storage_locations||[]).filter(x=>x.active||x.key===current).map(x=>({value:x.key,label:x.label+(x.active?'':' (отключено)')}))]}
export function IntakeSettings({meta,dirty}){
 const q=useData(['intake-settings'],'/intake-settings');
 return <Stack maw={1000}><Heading title="Приёмка и хранение"/><Load query={q}>{data=><Editor data={data} meta={meta} dirty={dirty}/>}</Load></Stack>
}
function Editor({data,meta,dirty}){
 const [categories,C]=useState(()=>Object.fromEntries(Object.keys(meta.categories).map(k=>[k,data.categories[k]||empty()]))),[locations,L]=useState(data.locations),[cat,K]=useState('pc'),a=useAction();
 const prices=useData(['intake-tariffs',cat],'/prices?category='+cat);
 const p=categories[cat];
 const change=v=>{dirty.current=true;C(old=>({...old,[cat]:{...old[cat],...v}}))};
 const field=(i,v)=>change({fields:p.fields.map((f,n)=>n===i?{...f,...v}:f)});
 const loc=(i,v)=>{dirty.current=true;L(old=>old.map((l,n)=>n===i?{...l,...v}:l))};
 const valid=Object.values(categories).every(c=>c.fields.every(f=>f.label.trim()))&&locations.every(l=>l.label.trim());
 const tariff=(prices.data||[]).filter(x=>x.line_kind==='labor').map(x=>({value:String(x.id),label:x.title+' · '+rub(x.price)}));
 if(p.diagnosis_price_id&&!tariff.some(x=>x.value===String(p.diagnosis_price_id)))tariff.push({value:String(p.diagnosis_price_id),label:'Недоступная позиция (выберите другую)'});
 return <Stack><Panel title="Категории техники"><Select label="Категория" data={options(meta.categories)} value={cat} allowDeselect={false} onChange={K}/><Select label="Тариф диагностики" searchable clearable placeholder="Общая стоимость из настроек организации" data={tariff} value={p.diagnosis_price_id?String(p.diagnosis_price_id):null} onChange={v=>change({diagnosis_price_id:v?Number(v):null})}/><Checkbox label="Диагностика бесплатна при ремонте" checked={p.diagnosis_conditional} onChange={e=>change({diagnosis_conditional:e.currentTarget.checked})}/><Title order={5}>Дополнительные поля</Title>{p.fields.map((f,i)=><Paper key={f.key} withBorder p="sm"><Stack gap="xs"><TextInput label="Название поля" value={f.label} maxLength={100} onChange={e=>field(i,{label:e.currentTarget.value})}/><Checkbox label="Обязательно при приёме" checked={f.required} onChange={e=>field(i,{required:e.currentTarget.checked})}/><Textarea label="Варианты выбора (каждый с новой строки)" description="Если пусто — свободный ввод" value={f.options.join('\n')} onChange={e=>field(i,{options:e.currentTarget.value.split('\n')})}/><Button variant="subtle" color="red" onClick={()=>change({fields:p.fields.filter((_,n)=>n!==i)})}>Удалить поле</Button></Stack></Paper>)}<Button variant="light" disabled={p.fields.length>=12} onClick={()=>change({fields:[...p.fields,{key:key(),label:'',required:false,options:[]}]})}>Добавить поле</Button></Panel>
 <Panel title="Места хранения">{locations.map((l,i)=><Group key={l.key} align="end" wrap="wrap"><TextInput label="Место хранения" placeholder="Стеллаж 2 / полка B3" value={l.label} style={{flex:1,minWidth:170}} onChange={e=>loc(i,{label:e.currentTarget.value})}/><Checkbox label="Активно" checked={l.active} onChange={e=>loc(i,{active:e.currentTarget.checked})}/></Group>)}<Button variant="light" disabled={locations.length>=150} onClick={()=>{dirty.current=true;L(old=>[...old,{key:key(),label:'',active:true}])}}>Добавить место</Button><Text size="xs" c="dimmed">Отключённое место остаётся в истории и доступно для поиска размещённой техники.</Text></Panel>
 <Button disabled={!valid} loading={a.busy} onClick={()=>a.run(()=>api('/intake-settings','PUT',{categories:Object.fromEntries(Object.entries(categories).map(([k,c])=>[k,{...c,fields:c.fields.map(f=>({...f,options:[...new Set(f.options.map(x=>x.trim()).filter(Boolean))]}))}])),locations}),()=>{dirty.current=false})}>Сохранить настройки</Button></Stack>
}
export function ExtraIntakeFields({fields,values,errors,onChange}){return <Stack gap="xs">{fields.map(f=>f.options.length?<Select key={f.key} label={f.label} required={f.required} data={f.options} clearable={!f.required} value={values[f.key]||null} error={errors?.['extra_fields.'+f.key]} onChange={v=>onChange(f.key,v||'')}/>:<TextInput key={f.key} label={f.label} required={f.required} maxLength={1000} value={values[f.key]||''} error={errors?.['extra_fields.'+f.key]} onChange={e=>onChange(f.key,e.currentTarget.value)}/>)}</Stack>}
export function StoragePanel({order,meta,disabled}){
 const a=useAction();
 return <Panel title="Расположение"><Select label="Место хранения" searchable data={locationOptions(meta,order.storage_key)} value={order.storage_key||'none'} allowDeselect={false} disabled={disabled||a.busy} onChange={v=>a.run(()=>api('/orders/'+order.id+'/storage','PATCH',{version:order.version,storage_key:v==='none'?'':v}))}/></Panel>
}
