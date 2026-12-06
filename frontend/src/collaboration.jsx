import {HintIcon} from './ui-actions.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {Alert,Badge,Box,Button,Drawer,Group,Indicator,Paper,SegmentedControl,Stack,Text,TextInput,Textarea,Title,UnstyledButton} from '@mantine/core';
import {useMediaQuery} from '@mantine/hooks';
import {useQuery} from '@tanstack/react-query';
import {IconBell,IconCheck,IconArrowRight,IconSwitchHorizontal} from '@tabler/icons-react';
import {notifications} from '@mantine/notifications';
import {api,cents,rub,number,dateTime} from './api.js';
import {Load,useAction,useData} from './shared.jsx';

const names={pending:'На согласовании',accepted:'Согласован',rejected:'Отклонён',withdrawn:'Отозван',superseded:'Закрыт без ожидания'};
export function Alternatives({part,has,closed=false}){
 const [show,S]=useState(false),[form,F]=useState({title:'',price:'',supplier:'',note:''}),[note,N]=useState('');
 const q=useData(['alternatives',part.id],'/parts/'+part.id+'/alternatives'),action=useAction();
 const eligible=has('buy')&&!closed&&['requested','approved'].includes(part.status)&&part.payment==='unpaid'&&part.actual==null&&!part.alternative_pending;
 const set=(k,v)=>F(old=>({...old,[k]:v}));
 const submit=e=>{e.preventDefault();action.run(()=>api('/parts/'+part.id+'/alternatives','POST',{version:part.version,title:form.title,estimated:cents(form.price),supplier:form.supplier,note:form.note}),()=>{S(false);F({title:'',price:'',supplier:'',note:''})})};
 const decide=(a,decision)=>action.run(()=>api('/parts/'+part.id+'/alternatives/'+a.id+'/decision','POST',{version:part.version,decision,note}),()=>N(''));
 return <Stack gap="xs">
 {part.alternative_pending&&<Badge color="orange" variant="light" tt="none">Ожидает решения по аналогу</Badge>}
 {q.data?.map(a=><Paper key={a.id} withBorder p="sm" className="alternative-card"><Stack gap={6}><Group justify="space-between" wrap="wrap"><Text fw={650}>Аналог: {a.title}</Text><Badge color={a.state==='accepted'?'teal':a.state==='pending'?'orange':'gray'} variant="light" tt="none">{names[a.state]}</Badge></Group>
 <Group justify="space-between" align="start"><Box><Text size="xs" c="dimmed">Первоначально: {a.original.title}</Text><Text size="sm">{rub(a.original.estimated)} → {rub(a.estimated)}</Text></Box><Text size="xs" c="dimmed">{a.proposed_by_name}</Text></Group>
 {a.supplier&&<Text size="sm">Поставщик: {a.supplier}</Text>}{a.note&&<Text size="sm" className="preserve">{a.note}</Text>}
 {a.decided_by_name&&<Text size="xs" c="dimmed">{a.decided_by_name} · {dateTime(a.decided_at)}</Text>}{a.decision_note&&<Text size="sm" className="preserve">{a.decision_note}</Text>}
 {!closed&&a.state==='pending'&&(a.can_decide||a.can_withdraw)&&<><Textarea label="Комментарий к решению" placeholder="Например: согласовано с клиентом" value={note} onChange={e=>N(e.currentTarget.value)} minRows={2} autosize/><Group grow gap="xs">{a.can_decide&&<><Button type="button" variant="default" loading={action.busy} onClick={()=>decide(a,'rejected')}>Отклонить</Button><Button type="button" loading={action.busy} onClick={()=>decide(a,'accepted')}>Согласовать аналог</Button></>}{a.can_withdraw&&<Button type="button" variant="default" loading={action.busy} onClick={()=>decide(a,'withdrawn')}>Отозвать</Button>}</Group></>}
 </Stack></Paper>)}
 {q.isError&&<Button variant="subtle" size="xs" onClick={()=>q.refetch()}>Повторить загрузку предложений</Button>}
 {eligible&&!show&&<Button type="button" variant="light" leftSection={<IconSwitchHorizontal size={16}/>} onClick={()=>S(true)}>Предложить аналог</Button>}
 {eligible&&show&&<Paper withBorder p="sm"><form onSubmit={submit}><Stack gap="xs"><Title order={5}>Предложить аналог</Title><TextInput label="Название аналога" required maxLength={240} value={form.title} onChange={e=>set('title',e.currentTarget.value)}/><TextInput label="Цена закупки, ₽" required inputMode="decimal" value={form.price} onChange={e=>set('price',e.currentTarget.value)}/><TextInput label="Поставщик" maxLength={200} value={form.supplier} onChange={e=>set('supplier',e.currentTarget.value)}/><Textarea label="Отличия, совместимость, срок" value={form.note} maxLength={4000} onChange={e=>set('note',e.currentTarget.value)}/><Group grow><Button type="button" variant="default" onClick={()=>S(false)}>Отмена</Button><Button type="submit" loading={action.busy}>Отправить инженеру</Button></Group></Stack></form></Paper>}
 </Stack>
}

export function Inbox({openTarget,userId}){
 const [opened,O]=useState(false),[limit,L]=useState(50),[view,V]=useState('all'),mobile=useMediaQuery('(max-width:47.99em)'),action=useAction();
 const q=useQuery({queryKey:['inbox',userId,limit],queryFn:({signal})=>api('/notifications?limit='+limit,'GET',undefined,signal),refetchInterval:30000});
 const attention=useQuery({queryKey:['attention',userId],queryFn:({signal})=>api('/attention','GET',undefined,signal),enabled:opened,refetchInterval:opened?30000:false});
 const seen=useRef(null);
 useEffect(()=>{if(!q.data)return;const last=q.data.items[0]?.id||0;if(seen.current!==null&&last>seen.current){const fresh=q.data.items.filter(n=>n.id>seen.current&&!n.read_at);if(fresh.length)notifications.show({id:'inbox-'+last,title:'Новое уведомление',message:fresh.length===1?fresh[0].message:'Новых уведомлений: '+fresh.length,autoClose:6000})}seen.current=Math.max(seen.current||0,last)},[q.data]);
 const unread=q.data?.unread||0;
 return <><Indicator disabled={!unread} label={unread>99?'99+':unread} size={16} offset={4} color="red"><HintIcon variant="subtle" color="gray" aria-label={'Уведомления'+(unread?' ('+unread+')':'')} onClick={()=>O(true)}><IconBell size={20}/></HintIcon></Indicator>
 <Drawer opened={opened} onClose={()=>O(false)} position="right" size={mobile?'100%':420} title="Уведомления" zIndex={500}><Stack gap="sm">
 <Group justify="space-between"><Text size="sm" c="dimmed">Непрочитанные: {unread}</Text><Button type="button" size="xs" variant="subtle" disabled={!unread} loading={action.busy} onClick={()=>action.run(()=>api('/notifications/read','POST'))}>Прочитать все</Button></Group>
 <Load query={q}>{data=><Stack gap={4}><Title order={5}>Требует внимания</Title><SegmentedControl fullWidth size="xs" value={view} onChange={V} data={[{value:'all',label:'Все'},{value:'unread',label:'Новые'},{value:'messages',label:'Обсуждения'},{value:'decisions',label:'Действия'},{value:'tasks',label:'Задачи'}]}/>{view==='tasks'&&<Load query={attention}>{a=><Stack gap="xs"><Text size="sm" fw={600}>Звонки сегодня / просрочены ({a.callbacks.length})</Text>{a.callbacks.map(t=><UnstyledButton key={t.order_id} className="inbox-item" onClick={async()=>{if(await openTarget(t)!==false)O(false)}}><Text size="sm">#{number(t.order_id)} · {t.device}</Text><Text size="xs" c="dimmed">{t.due.split('-').reverse().join('.')}</Text></UnstyledButton>)}{!a.callbacks.length&&<Text size="xs" c="dimmed">Нет звонков</Text>}<Text size="sm" fw={600}>Аналоги на согласовании ({a.alternatives.length})</Text>{a.alternatives.map(t=><UnstyledButton key={t.part_id} className="inbox-item" onClick={async()=>{if(await openTarget(t)!==false)O(false)}}><Text size="sm">{t.title}</Text><Text size="xs" c="dimmed">#{number(t.order_id)} · {t.device}</Text></UnstyledButton>)}{!a.alternatives.length&&<Text size="xs" c="dimmed">Нет ожидающих решений</Text>}{a.wage_requests?.length>0&&<><Text size="sm" fw={600}>Запросы на выплату ({a.wage_requests.length})</Text>{a.wage_requests.map(t=><UnstyledButton key={t.wage_request_id} className="inbox-item" onClick={async()=>{if(await openTarget(t)!==false)O(false)}}><Text size="sm">{t.employee} · {t.state==='approved'?'Ожидает выдачи':'На согласовании'}</Text></UnstyledButton>)}</>}</Stack>}</Load>}{data.items.filter(n=>view==='all'||view==='unread'&&!n.read_at||view==='messages'&&n.comment_id||view==='decisions'&&!n.comment_id&&!n.read_at).map(n=><UnstyledButton className="inbox-item" data-unread={!n.read_at||undefined} key={n.id} onClick={async()=>{if(await openTarget(n)===false)return;O(false);if(!n.read_at)action.run(()=>api('/notifications/'+n.id+'/read','POST'))}}><Group align="start" wrap="nowrap"><Box flex={1} style={{minWidth:0}}><Text fw={n.read_at?400:650} size="sm">{n.message}</Text><Text size="xs" c="dimmed">{n.wage_request_id?'Расчёты с сотрудниками':`#${number(n.order_id)}`} · {dateTime(n.created_at)}</Text></Box><IconArrowRight size={16}/></Group></UnstyledButton>)}{view!=='tasks'&&!data.items.filter(n=>view==='all'||view==='unread'&&!n.read_at||view==='messages'&&n.comment_id||view==='decisions'&&!n.comment_id&&!n.read_at).length&&<Text c="dimmed" size="sm" ta="center" py="xl">Уведомлений пока нет</Text>}{view!=='tasks'&&data.items.length===limit&&limit<100&&<Button variant="default" onClick={()=>L(100)}>Показать ещё</Button>}</Stack>}</Load>
 </Stack></Drawer></>
}
