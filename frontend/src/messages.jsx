import React,{useEffect,useRef,useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {Anchor,Alert,Badge,Button,Group,Paper,Select,Stack,Text,Textarea,TextInput} from '@mantine/core';
import {confirmDialog} from './dialogs.jsx';
import {useDebouncedValue} from '@mantine/hooks';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,dateTime} from './api.js';
import {Heading,Load,Panel,notify,useData,useAction} from './shared.jsx';
import {linkFor,openRecordLink,remarkSCLinks} from './share-links.js';
const key=()=>{const a=crypto.getRandomValues(new Uint8Array(16));a[6]=a[6]&15|64;a[8]=a[8]&63|128;const s=Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-')};
const refKey=r=>r.kind+':'+r.id;
const kinds=[{value:'order',label:'Заявка / техника'},{value:'client',label:'Клиент'},{value:'part',label:'Закупка'}];
const markdown={img:({alt})=><Text component="span">[Изображение: {alt||'внешнее'}]</Text>,a:({href,children})=><Anchor href={href} target="_blank" rel="noopener noreferrer" onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&openRecordLink(href))e.preventDefault()}}>{children}</Anchor>};
export function Messages({uid,openTarget,dirty}){
 const [peer,P]=useState(null);
 const people=useQuery({queryKey:['message-people',uid],queryFn:()=>api('/messages/people'),refetchInterval:15000});
 return <Stack><Heading title="Сообщения" sub="Личная переписка сотрудников"/><Load query={people}>{rows=><><Select label="Сотрудник" placeholder="Выберите собеседника" searchable value={peer} onChange={async v=>{if(dirty.current&&!await confirmDialog('Отбросить черновик?'))return;dirty.current=false;P(v)}} data={rows.map(r=>({value:String(r.id),label:r.name+(r.unread?' · новых '+r.unread:'')+(!r.active?' (неактивен)':'' )}))}/>{peer&&<Conversation key={peer} uid={uid} peer={Number(peer)} active={rows.find(r=>String(r.id)===peer)?.active} openTarget={openTarget} dirty={dirty}/>}</>}</Load></Stack>
}
function Conversation({uid,peer,active,openTarget,dirty}){
 const qc=useQueryClient(),action=useAction(),[body,B]=useState(''),[refs,R]=useState([]),[kind,K]=useState('order'),[search,S]=useState(''),[term]=useDebouncedValue(search,250),[older,O]=useState([]),[cursor,C]=useState(null),request=useRef(key()),marked=useRef(0);
 const q=useQuery({queryKey:['messages',uid,peer],queryFn:()=>api('/messages/'+peer),refetchInterval:10000});
 const choices=useData(['message-refs',uid,kind,term],'/personal/references?kind='+kind+'&q='+encodeURIComponent(term),active&&!!term.trim());
 useEffect(()=>{dirty.current=!!(body.trim()||refs.length)},[body,refs,dirty]);
 useEffect(()=>()=>{dirty.current=false},[dirty]);
 useEffect(()=>{const last=q.data?.items.filter(m=>m.sender_id===peer&&!m.read_at).at(-1);if(last&&last.id>marked.current){marked.current=last.id;api('/messages/'+peer+'/read','POST',{through:last.id}).then(()=>qc.invalidateQueries({queryKey:['message-people',uid]})).catch(()=>{marked.current=0})}},[q.data,peer,qc,uid]);
 const send=()=>action.run(()=>api('/messages/'+peer,'POST',{body,refs:refs.map(({kind,id})=>({kind,id})),request_key:request.current}),()=>{B('');R([]);S('');request.current=key();dirty.current=false});
 const loadOlder=()=>action.run(()=>api('/messages/'+peer+'?before='+(cursor||q.data.next_before)),r=>{O(old=>[...r.items,...old]);C(r.next_before||-1)});
 return <Stack><Load query={q}>{data=><Panel title="Переписка">{(cursor===null?data.next_before:cursor>0)&&<Button variant="default" size="xs" onClick={loadOlder} loading={action.busy}>Более ранние сообщения</Button>}{Array.from(new Map([...older,...data.items].map(m=>[m.id,m])).values()).sort((a,b)=>a.id-b.id).map(m=><Paper withBorder p="sm" key={m.id} style={{alignSelf:m.sender_id===uid?'flex-end':'flex-start',maxWidth:'100%',width:'min(100%, 650px)'}}><Group justify="space-between"><Text fw={600} size="xs">{m.sender_id===uid?'Вы':'Собеседник'}</Text><Text size="xs" c="dimmed">{dateTime(m.created_at)} {m.sender_id===uid&&m.read_at?' · прочитано':''}</Text></Group><ReactMarkdown remarkPlugins={[remarkSCLinks]} components={markdown}>{m.body}</ReactMarkdown>{m.refs.map(r=><Button key={refKey(r)} fullWidth justify="flex-start" variant="light" mb={4} disabled={r.unavailable} onClick={()=>openTarget(r)}>{r.label}</Button>)}</Paper>)}{!data.items.length&&<Text c="dimmed">Пока нет сообщений</Text>}</Panel>}</Load>
 {active?<Panel title="Новое сообщение"><Textarea label="Текст" autosize minRows={3} maxLength={12000} value={body} onChange={e=>B(e.currentTarget.value)}/><Group grow><Select label="Что приложить" data={kinds} value={kind} allowDeselect={false} onChange={v=>{K(v);S('')}}/><TextInput label="Найти запись" placeholder="Номер, имя, модель" value={search} onChange={e=>S(e.currentTarget.value)}/></Group>{term.trim()&&<Stack gap={4}>{(choices.data||[]).map(r=><Button key={refKey(r)} variant="default" size="xs" disabled={refs.length>=20||refs.some(x=>refKey(x)===refKey(r))} onClick={()=>{R(old=>[...old,r]);S('')}}>{r.label}</Button>)}</Stack>}{refs.map(r=><Group key={refKey(r)} justify="space-between"><Text size="sm">{r.label}</Text><Button size="compact-xs" variant="subtle" onClick={()=>R(old=>old.filter(x=>refKey(x)!==refKey(r)))}>Убрать</Button></Group>)}<Button loading={action.busy} disabled={!body.trim()&&!refs.length} onClick={send}>Отправить</Button></Panel>:<Alert color="gray">Сотрудник неактивен. История доступна, отправка отключена.</Alert>}</Stack>
}
