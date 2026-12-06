import {HintIcon} from './ui-actions.jsx';
import React,{useRef,useState,useEffect} from 'react';
import {Alert,Box,Button,Checkbox,Group,Menu,Modal,Select,Stack,Text,TextInput} from '@mantine/core';
import {IconBookmark,IconDots,IconPlus} from '@tabler/icons-react';
import {useQueryClient} from '@tanstack/react-query';
import {api} from './api.js';
import {useData,Load,notify} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';

export const blankJournal={assignment:'',category:'',status:'',warranty:'',scope:'auto',queue:'',sort:'recent',extra_field:'',extra_value:'',status_variant:''};
export const journalBase=preferences=>({...blankJournal,assignment:preferences.assignment==='all'?'':preferences.assignment||'',category:preferences.category==='all'?'':preferences.category||'',status:preferences.status==='all'?'':preferences.status||''});
export function initialJournal(data,preferences,personal,assignment,queue,status){
 if(!personal)return {...blankJournal,assignment:assignment||'',queue:queue||'',status:status||'',scope:queue||status?'active':'auto'};
 const fixed=data.views.find(v=>v.id===data.default_id);
 return {...journalBase(preferences),...(data.remember&&data.last?data.last:fixed?.filters||{})};
}
export function JournalGate({children}){
 const qc=useQueryClient(),uid=qc.getQueryData(['session'])?.user?.id;
 const q=useData(['journal-profile',uid],'/workspace/journal');
 return <Load query={q}>{data=>children(data,['journal-profile',uid])}</Load>;
}
export function useJournalProfile({data,cacheKey,filters,personal,apply}){
 const qc=useQueryClient(),last=useRef(JSON.stringify({...filters,extra_value:''})),wasRemember=useRef(data.remember),writes=useRef(Promise.resolve()),[saving,Saving]=useState(false);
 const enqueue=(path,method,body)=>{const job=writes.current.catch(()=>{}).then(()=>api('/workspace/journal'+path,method,body));writes.current=job;return job.then(result=>{qc.setQueryData(cacheKey,result);return result})};
 const serial=JSON.stringify({...filters,extra_value:''});
 useEffect(()=>{
  const old=last.current,enabledNow=data.remember&&!wasRemember.current;last.current=serial;wasRemember.current=data.remember;
  if(!personal||!data.remember||old===serial&&!enabledNow)return;
  // Ordered writes avoid an older filter overwriting a newer choice.
  enqueue('/last','PUT',JSON.parse(serial)).catch(e=>notify('Не удалось запомнить фильтры: '+e.message,true,e.status));
 },[serial,personal,data.remember]);
 const run=async(path,method,body,after)=>{Saving(true);try{const result=await enqueue(path,method,body);await after?.(result)}catch(e){notify(e.message,true,e.status)}finally{Saving(false)}};
 return {run,saving,apply};
}
export function JournalViews({data,filters,profile,personal,preferences}){
 const [dialog,D]=useState(false),[name,N]=useState(''),[editing,E]=useState(null),[makeDefault,Default]=useState(false);
 const equal=(a,b)=>JSON.stringify(Object.keys(blankJournal).map(k=>a[k]||''))===JSON.stringify(Object.keys(blankJournal).map(k=>b[k]||''));
 const selected=data.views.find(v=>equal(v.filters,filters));
 const choose=id=>{const v=data.views.find(v=>v.id===id);if(v)profile.apply(v.filters)};
 const open=v=>{N(v?.name||'');E(v?.id||null);Default(false);D(true)};
 const save=()=>profile.run('/views'+(editing?'/'+editing:''),editing?'PUT':'POST',{name:name.trim(),filters},async result=>{D(false);if(makeDefault){const v=result.views.find(v=>v.name===name.trim());if(v)await profile.run('/default','PUT',{view_id:v.id})}});
 const reset=()=>profile.apply({...blankJournal});
 return <Box className="journal-personal-views">
 <Group gap={6} wrap="wrap" align="end">
  <Select aria-label="Мои представления" label="Мои представления" placeholder="Выбрать сохранённый вид" data={data.views.map(v=>({value:v.id,label:v.name+(v.id===data.default_id?' · стартовый':'')}))} value={selected?.id||null} onChange={choose} searchable allowDeselect={false} style={{flex:'1 1 220px',maxWidth:360}}/>
  <Button size="sm" variant="light" leftSection={<IconPlus size={16}/>} onClick={()=>open(null)} disabled={profile.saving}>Сохранить вид</Button>{selected&&selected.id!==data.default_id&&<Button size="sm" variant="default" disabled={profile.saving} onClick={()=>profile.run('/default','PUT',{view_id:selected.id})}>Сделать стартовым</Button>}
  <Menu position="bottom-end" withinPortal><Menu.Target><HintIcon variant="default" size="lg" aria-label="Настройки представлений" disabled={profile.saving}><IconDots size={19}/></HintIcon></Menu.Target><Menu.Dropdown>
   <Menu.Label>Открытие журнала</Menu.Label>
   <Menu.Item onClick={()=>profile.run('/remember','PUT',{remember:!data.remember})}>{data.remember?'Не запоминать последние фильтры':'Запоминать последние фильтры'}</Menu.Item>
   {selected&&<Menu.Item onClick={()=>profile.run('/default','PUT',{view_id:selected.id})}>Открывать этот вид по умолчанию</Menu.Item>}
   {data.default_id&&<Menu.Item onClick={()=>profile.run('/default','PUT',{view_id:null})}>Убрать стартовый вид</Menu.Item>}
   <Menu.Divider/><Menu.Item onClick={()=>profile.apply(journalBase(preferences))}>Личные настройки по умолчанию</Menu.Item><Menu.Item onClick={reset}>Сбросить все фильтры</Menu.Item>
   {data.views.length>0&&<><Menu.Divider/><Menu.Label>Сохранённые виды</Menu.Label>{data.views.map(v=><React.Fragment key={v.id}><Menu.Item onClick={()=>open(v)}>Обновить / переименовать: {v.name}</Menu.Item><Menu.Item color="red" onClick={async()=>{if(await confirmDialog({title:'Удалить представление?',message:v.name,confirmLabel:'Удалить',color:'red'}))profile.run('/views/'+v.id,'DELETE')}}>Удалить: {v.name}</Menu.Item></React.Fragment>)}</>}
  </Menu.Dropdown></Menu>
 </Group>
 <Group gap={5} mt={6} wrap="wrap"><Button variant="subtle" size="compact-xs" onClick={()=>profile.apply({...blankJournal,category:'cartridge',scope:'active'})}>Заправки</Button><Button variant="subtle" size="compact-xs" onClick={()=>profile.apply({...blankJournal,category:'repair',assignment:'mine',scope:'active'})}>Только мои ремонты</Button><Button variant="subtle" size="compact-xs" onClick={()=>profile.apply({...blankJournal,warranty:'pending',scope:'active'})}>Гарантии на рассмотрении</Button><Button variant="subtle" size="compact-xs" color="gray" onClick={reset}>Снять фильтры</Button></Group>
 <Text size="xs" c="dimmed" mt={4}>{!personal?'Открыта специальная очередь: её фильтры не заменяют ваш обычный журнал.':data.remember?'Последние фильтры запоминаются автоматически (без текста поиска и значения дополнительного поля).':data.default_id?'При открытии используется закреплённый стартовый вид.':'При открытии используются личные настройки.'}</Text>
 {dialog&&<Modal opened onClose={()=>D(false)} title={editing?'Обновить представление текущими фильтрами':'Сохранить текущее представление'} size="sm" zIndex={650}><Stack><TextInput label="Название представления" data-autofocus maxLength={60} value={name} onChange={e=>N(e.currentTarget.value)} placeholder="Например: Гарантии на рассмотрении"/><Checkbox label="Открывать этот вид при входе в журнал" checked={makeDefault} onChange={e=>Default(e.currentTarget.checked)}/><Text size="xs" c="dimmed">Сохраняются выбранные фильтры, сортировка и значение дополнительного поля. Текст общего поиска не сохраняется.</Text><Group justify="end"><Button variant="default" onClick={()=>D(false)}>Отмена</Button><Button loading={profile.saving} disabled={!name.trim()} onClick={save}>Сохранить</Button></Group></Stack></Modal>}
 </Box>;
}
