import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {Anchor,Alert,Avatar,Badge,Box,Button,Group,Paper,Select,Stack,Text,Textarea,TextInput,Title,UnstyledButton} from '@mantine/core';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,dateTime} from './api.js';
import {Heading,Load,notify,useData,useAction} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';
import {openRecordLink,remarkSCLinks} from './share-links.js';
import {loadDraft,saveDraft} from './discussion-drafts.js';
import {refKey,mergeRefs,mergeMessages,nearEnd,canMarkRead,draftKey,hasDraft,peopleFilter} from './chat-model.js';
import './messages.css';

const key=()=>{const a=crypto.getRandomValues(new Uint8Array(16));a[6]=a[6]&15|64;a[8]=a[8]&63|128;const s=Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-')};
const kinds=[{value:'order',label:'Заявка / техника'},{value:'client',label:'Клиент'},{value:'part',label:'Закупка'}];
const kindName={order:'Заявка',client:'Клиент',part:'Закупка'};
const markdown={img:({alt})=><Text component="span">[Изображение: {alt||'внешнее'}]</Text>,a:({href,children})=><Anchor href={href} target="_blank" rel="noopener noreferrer" onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&openRecordLink(href))e.preventDefault()}}>{children}</Anchor>};
const initial=()=>({body:'',refs:[],reply:null,requestKey:key()});
const dayOf=x=>dateTime(x).split(',')[0];

export function Messages({uid,openTarget,dirty,covered=false,initialRef=null}){
 const [peer,P]=useState(null),[term,T]=useState(''),[onlyUnread,U]=useState(false),[searchKind,SK]=useState('people'),[globalTerm]=useDebouncedValue(searchKind==='messages'?term:'',300),[focus,F]=useState(0),[pending,SP]=useState(initialRef);
 const mobile=useMediaQuery('(max-width:47.99em)');
 const people=useQuery({queryKey:['message-people',uid],queryFn:({signal})=>api('/messages/people','GET',undefined,signal),refetchInterval:15000});
 const found=useData(['message-global-search',uid,globalTerm],'/messages/search?q='+encodeURIComponent(globalTerm),!!globalTerm.trim());
 const [more,More]=useState([]),[next,Next]=useState(null);
 useEffect(()=>{More([]);Next(null)},[globalTerm]);
 const choose=async(id,mid=0)=>{if(dirty.current&&!await confirmDialog({title:'Черновик ещё не сохранён',message:'Остаться в диалоге, чтобы сохранить текст, или перейти к другому сотруднику?',confirmLabel:'Перейти',color:'orange'}))return;P(id);F(mid);if(mid){SK('people');T('')}};
 useEffect(()=>{if(initialRef){SP(initialRef);P(null)}},[initialRef]);
 const other=m=>m.sender_id===uid?m.recipient_id:m.sender_id;
 const loadMore=async()=>{const cursor=next??found.data?.next_before;if(!cursor)return;try{const r=await api('/messages/search?q='+encodeURIComponent(globalTerm)+'&before='+cursor);More(old=>[...old,...r.items]);Next(r.next_before??0)}catch(e){notify(e.message,true,e.status)}};
 return <Stack gap="sm"><Heading title="Сообщения" sub="Рабочая переписка · только участники диалога"/>{pending&&<Alert color="teal" title="Отправить запись коллеге"><Group justify="space-between"><Text size="sm">{pending.label}</Text><Button variant="subtle" size="xs" onClick={()=>SP(null)}>Отменить</Button></Group></Alert>}
 <Paper withBorder className="sc-chat-shell" data-mobile-open={mobile&&peer!=null?'true':undefined}>
 <aside className="sc-chat-list"><Stack gap="xs" p="sm"><Title order={4}>Диалоги</Title><Group gap={4}><Button variant={searchKind==='people'?'light':'subtle'} size="compact-sm" onClick={()=>{SK('people');T('')}}>Сотрудники</Button><Button variant={searchKind==='messages'?'light':'subtle'} size="compact-sm" onClick={()=>{SK('messages');T('')}}>Сообщения</Button></Group><TextInput aria-label={searchKind==='people'?'Найти сотрудника':'Поиск по всем сообщениям'} placeholder={searchKind==='people'?'Найти сотрудника':'Найти текст сообщения'} value={term} onChange={e=>T(e.currentTarget.value)}/>{searchKind==='people'&&<Group gap={4}><Button variant={!onlyUnread?'light':'subtle'} size="compact-sm" onClick={()=>U(false)}>Все</Button><Button variant={onlyUnread?'light':'subtle'} size="compact-sm" onClick={()=>U(true)}>Непрочитанные</Button></Group>}</Stack>
 <div className="sc-chat-people"><Load query={people}>{rows=><>{searchKind==='messages'?(globalTerm.trim()?<Load query={found}>{r=><Stack gap={2} p="xs"><Text size="xs" c="dimmed">Найденные сообщения</Text>{[...r.items,...more].map(m=><UnstyledButton key={m.id} className="sc-chat-person" onClick={()=>choose(other(m),m.id)}><Box miw={0}><Text fw={650} size="sm" truncate>{rows.find(x=>x.id===other(m))?.name||'Сотрудник'}</Text><Text size="xs" lineClamp={2}>{m.body||'Прикреплённые записи'}</Text><Text size="xs" c="dimmed">{dateTime(m.created_at)}</Text></Box></UnstyledButton>)}{!r.items.length&&<Text size="sm" c="dimmed">Ничего не найдено</Text>}{(next??r.next_before)>0&&<Button variant="default" onClick={loadMore}>Ещё результаты</Button>}</Stack>}</Load>:<Text p="md" size="sm" c="dimmed">Введите текст для поиска в своих диалогах.</Text>):<>{!rows.some(r=>r.active)&&!onlyUnread&&<Text p="sm" size="xs" c="dimmed">Нет других активных сотрудников. Неактивные учётные записи нельзя использовать для отправки сообщений. Администратор может включить нужную запись в разделе «Настройки → Сотрудники».</Text>}{peopleFilter(rows,term,onlyUnread).map(r=><UnstyledButton key={r.id} className="sc-chat-person" data-selected={r.id===peer||undefined} aria-current={r.id===peer?'true':undefined} onClick={()=>choose(r.id)}><Avatar color="teal" radius="xl" size={38}>{r.name.slice(0,1).toUpperCase()}</Avatar><Box flex={1} miw={0}><Group justify="space-between" wrap="nowrap" gap={4}><Text size="sm" fw={r.unread||r.id===peer?700:550} truncate>{r.name}</Text>{r.unread>0&&<Badge size="sm">{r.unread}</Badge>}</Group><Text size="xs" c="dimmed" truncate>{!r.active?'Неактивен · отправка недоступна':r.preview?(r.last_mine?'Вы: ':'')+r.preview:'Начать переписку'}</Text>{r.last_at&&<Text size="xs" c="dimmed">{dateTime(r.last_at)}</Text>}</Box></UnstyledButton>)}{!peopleFilter(rows,term,onlyUnread).length&&<Text p="md" size="sm" c="dimmed">{onlyUnread?'Нет непрочитанных':term.trim()?'Никого не найдено. Проверьте имя и активность учётной записи.':'Нет доступных собеседников. Для переписки нужна ещё одна активная учётная запись.'}</Text>}</>}</>}</Load></div></aside>
 {peer!=null?<Conversation key={peer} uid={uid} peer={peer} person={people.data?.find(r=>r.id===peer)} initialFocus={focus} onBack={()=>choose(null)} openTarget={openTarget} dirty={dirty} covered={covered} pending={pending} consumePending={()=>SP(null)}/>:<div className="sc-chat-empty"><Title order={4}>Выберите сотрудника</Title><Text size="sm" c="dimmed" ta="center">Напишите сообщение или передайте заявки и контакты. Они откроются прямо из переписки.</Text></div>}
 </Paper></Stack>
}

function Conversation({uid,peer,person,initialFocus,onBack,openTarget,dirty,covered,pending,consumePending}){
 const qc=useQueryClient(),action=useAction(),[draft,D]=useState(initial),[ready,Ready]=useState(false),[storageError,ErrorState]=useState(false),[saving,Saving]=useState(false),[mode,Mode]=useState('chat'),[focus,F]=useState(initialFocus||0),[find,Q]=useState(''),[queryTerm]=useDebouncedValue(find,250),[older,O]=useState([]),[cursor,C]=useState(null),[attach,A]=useState(false),[kind,K]=useState('order'),[search,S]=useState(''),[term]=useDebouncedValue(search,250),[near,Near]=useState(true),[unreadStart,UnreadStart]=useState(null),[visible,Visible]=useState(()=>document.visibilityState==='visible');
 const feed=useRef(null),editor=useRef(null),marked=useRef(0),writes=useRef(Promise.resolve()),seq=useRef(0),lastId=useRef(0),keepScroll=useRef(null),sending=useRef(false);
 const dk=draftKey(uid,peer),active=!!person?.active;
 const params=new URLSearchParams({...focus?{focus:String(focus)}:mode==='shared'?{shared:'true'}:mode==='search'?{q:queryTerm}:{}});
 const q=useQuery({queryKey:['messages',uid,peer,mode,focus,mode==='search'?queryTerm:''],queryFn:({signal})=>api('/messages/'+peer+'?'+params,'GET',undefined,signal),refetchInterval:mode==='chat'&&!focus?10000:false,enabled:mode!=='search'||!!queryTerm.trim()});
 const choices=useData(['message-refs',uid,kind,term],'/personal/references?kind='+kind+'&q='+encodeURIComponent(term),active&&attach&&!!term.trim());
 const rows=mergeMessages(older,q.data?.items||[]);
 const update=patch=>{dirty.current=true;D(old=>({...old,...patch,requestKey:key()}))};
 useEffect(()=>{let live=true;loadDraft(dk).then(v=>{if(live&&v)D({...initial(),...v})}).catch(()=>{if(live)ErrorState(true)}).finally(()=>{if(live){Ready(true)}});return()=>{live=false}},[dk]);
 useEffect(()=>{if(!ready||!pending||!active)return;if(draft.refs.length>=20&&!draft.refs.some(x=>refKey(x)===refKey(pending))){notify('В черновике уже 20 записей. Уберите одну, чтобы добавить новую.',true);return}dirty.current=true;D(old=>({...old,refs:mergeRefs(old.refs,[pending]),requestKey:key()}));consumePending()},[ready,pending,active,draft.refs.length]);
 useEffect(()=>{
  if(!ready)return;const n=++seq.current;const payload=hasDraft(draft)?draft:null;
  dirty.current=true;Saving(true);
  writes.current=writes.current.catch(()=>{}).then(()=>saveDraft(dk,payload));
  writes.current.then(()=>{if(seq.current===n){dirty.current=false;Saving(false);ErrorState(false)}}).catch(()=>{if(seq.current===n){dirty.current=!!payload;Saving(false);ErrorState(true)}});
 },[draft,ready,dk]);
 useEffect(()=>()=>{seq.current++;dirty.current=false},[dirty]);
 useEffect(()=>{const handler=()=>Visible(document.visibilityState==='visible');document.addEventListener('visibilitychange',handler);return()=>document.removeEventListener('visibilitychange',handler)},[]);
 const switchMode=(next,id=0)=>{Mode(next);F(id);O([]);C(null);keepScroll.current=null;lastId.current=0;Near(true)};
 useEffect(()=>{switchMode('chat',initialFocus||0)},[initialFocus]);
 useEffect(()=>{O([]);C(null)},[queryTerm]);
 useLayoutEffect(()=>{
  const el=feed.current;if(!el||!q.data)return;
  if(keepScroll.current!=null){el.scrollTop=el.scrollHeight-keepScroll.current;keepScroll.current=null;return}
  if(focus){el.querySelector('[data-message-id="'+focus+'"]')?.scrollIntoView({block:'center'});return}
  const newest=q.data.items.at(-1)?.id||0;
  if(mode==='chat'&&newest!==lastId.current){if(!lastId.current){const unread=q.data.items.find(m=>m.sender_id===peer&&!m.read_at);if(unread){UnreadStart(v=>v??unread.id);const target=el.querySelector('[data-message-id="'+unread.id+'"]');if(target)el.scrollTop+=target.getBoundingClientRect().top-el.getBoundingClientRect().top-24;else el.scrollTop=el.scrollHeight}else el.scrollTop=el.scrollHeight}else if(near)el.scrollTop=el.scrollHeight;lastId.current=newest;Near(nearEnd(el.scrollHeight,el.scrollTop,el.clientHeight))}
 },[q.data,older,focus,mode]);
 useEffect(()=>{
  if(!q.data||!feed.current||!canMarkRead({visible,covered,near:nearEnd(feed.current.scrollHeight,feed.current.scrollTop,feed.current.clientHeight),mode,focus}))return;
  const unread=rows.filter(m=>m.sender_id===peer&&!m.read_at);
  if((person?.unread||0)>unread.length)return;
  const newest=unread.at(-1);
  if(!newest||newest.id<=marked.current)return;
  UnreadStart(v=>v??unread[0].id);
  marked.current=newest.id;api('/messages/'+peer+'/read','POST',{through:newest.id}).then(()=>qc.invalidateQueries({queryKey:['message-people',uid]})).catch(()=>{marked.current=0});
 },[q.data,older,person?.unread,visible,covered,near,mode,focus,peer,uid,qc]);
 const send=async()=>{
  if(!ready||!active||sending.current||!hasDraft(draft)||(!draft.body.trim()&&!draft.refs.length))return;
  sending.current=true;const sent=draft;try{
   await action.run(()=>api('/messages/'+peer,'POST',{body:sent.body,refs:sent.refs.map(({kind,id})=>({kind,id})),reply_to_id:sent.reply?.id||null,request_key:sent.requestKey}),()=>{D(initial());A(false);S('');switchMode('chat');requestAnimationFrame(()=>editor.current?.focus())});
  }finally{sending.current=false}
 };
 const loadOlder=async()=>{const before=cursor??q.data?.next_before;if(!before||action.busy)return;await action.run(()=>api('/messages/'+peer+'?'+new URLSearchParams({before:String(before),...mode==='shared'?{shared:'true'}:mode==='search'?{q:queryTerm}:{}})),r=>{if(feed.current)keepScroll.current=feed.current.scrollHeight-feed.current.scrollTop;O(old=>mergeMessages(r.items,old));C(r.next_before??0)})};
 const ack=(m)=>action.run(()=>api('/messages/'+peer+'/'+m.id+'/accept','PUT',{accepted:!m.accepted_at}),r=>O(old=>old.map(x=>x.id===r.id?r:x)));
 const jump=id=>switchMode('chat',id);
 const scrollBottom=()=>{if(feed.current)feed.current.scrollTop=feed.current.scrollHeight;Near(true)};
 const name=person?.name||'Сотрудник';
 return <section className="sc-chat-conversation"><header className="sc-chat-header"><Group wrap="nowrap" gap="xs"><Button className="sc-chat-back" variant="subtle" onClick={onBack}>← Диалоги</Button><Avatar color="teal" radius="xl">{name.slice(0,1).toUpperCase()}</Avatar><Box miw={0} flex={1}><Text fw={700} truncate>{name}</Text><Text size="xs" c="dimmed">{active?'Личная переписка':'Неактивный сотрудник'}</Text></Box></Group><Group gap={4} wrap="wrap"><Button size="compact-sm" variant={mode==='chat'&&!focus?'light':'subtle'} onClick={()=>switchMode('chat')}>Переписка</Button><Button size="compact-sm" variant={mode==='shared'?'light':'subtle'} onClick={()=>switchMode('shared')}>Переданные записи</Button><Button size="compact-sm" variant={mode==='search'?'light':'subtle'} onClick={()=>switchMode('search')}>Поиск</Button></Group>{mode==='search'&&<TextInput mt="xs" aria-label="Поиск в переписке" placeholder="Найти сообщение" value={find} onChange={e=>Q(e.currentTarget.value)}/>}</header>
 {focus>0&&<Group p="xs" justify="space-between" className="sc-chat-context"><Text size="sm">Контекст сообщения</Text><Button size="xs" variant="light" onClick={()=>switchMode('chat')}>К последним</Button></Group>}
 <div className="sc-chat-feed" ref={feed} onScroll={e=>{const el=e.currentTarget;Near(nearEnd(el.scrollHeight,el.scrollTop,el.clientHeight))}} aria-label="История сообщений">
 {mode==='search'&&!queryTerm.trim()?<Text ta="center" c="dimmed" p="lg">Введите слово или фразу для поиска.</Text>:<Load query={q}>{data=><Stack gap="sm">{(cursor??data.next_before)>0&&<Button variant="subtle" size="xs" onClick={loadOlder} loading={action.busy}>{mode==='chat'&&!focus&&(person?.unread||0)>rows.filter(m=>m.sender_id===peer&&!m.read_at).length?'Загрузить более ранние · есть непрочитанные':'Загрузить более ранние'}</Button>}
 {rows.map((m,i)=><React.Fragment key={m.id}>{(!i||dayOf(rows[i-1].created_at)!==dayOf(m.created_at))&&<Text className="sc-chat-date" size="xs" c="dimmed" ta="center">{dayOf(m.created_at)}</Text>}{unreadStart===m.id&&!focus&&mode==='chat'&&<div className="sc-chat-unread">Новые сообщения</div>}<article className="sc-chat-bubble" data-mine={m.sender_id===uid?'true':undefined} data-focused={m.id===focus?'true':undefined} data-message-id={m.id}>
 <Group justify="space-between" gap={4}><Text size="xs" fw={650}>{m.sender_id===uid?'Вы':name}</Text><Text size="xs" c="dimmed">{dateTime(m.created_at)}</Text></Group>
 {m.reply&&<UnstyledButton className="sc-chat-quote" onClick={()=>jump(m.reply.id)}><Text fw={600} size="xs">{m.reply.sender_id===uid?'Вы':name}</Text><Text size="xs" lineClamp={2}>{m.reply.excerpt}</Text></UnstyledButton>}
 {m.body&&<div className="sc-chat-text"><ReactMarkdown remarkPlugins={[remarkSCLinks]} components={markdown}>{m.body}</ReactMarkdown></div>}
 {m.refs.map(r=><UnstyledButton key={refKey(r)} className="sc-chat-ref" disabled={r.unavailable} onClick={()=>openTarget(r)}><Box miw={0} flex={1}><Text size="xs" c="dimmed">{kindName[r.kind]||'Запись'}{r.archived?' · Архив':''}</Text><Text size="sm" fw={600}>{r.label}</Text></Box><Text aria-hidden="true">↗</Text></UnstyledButton>)}
 <Group justify="space-between" gap={4} mt={4}><Group gap={4}>{mode!=='chat'||focus?<Button size="compact-xs" variant="subtle" onClick={()=>jump(m.id)}>К сообщению</Button>:null}{active&&<Button size="compact-xs" variant="subtle" disabled={action.busy||!ready} onClick={()=>{update({reply:{id:m.id,sender_id:m.sender_id,excerpt:m.body.slice(0,180)||'Прикреплённые записи'}});editor.current?.focus()}}>Ответить</Button>}{m.sender_id!==uid&&<Button size="compact-xs" variant={m.accepted_at?'light':'subtle'} color={m.accepted_at?'teal':'gray'} loading={action.busy} onClick={()=>ack(m)}>{m.accepted_at?'✓ Принято':'Принять'}</Button>}</Group>{m.sender_id===uid&&<Text size="xs" c={m.accepted_at?'teal':'dimmed'}>{m.accepted_at?'✓ Принято':m.read_at?'Прочитано':'Отправлено'}</Text>}</Group></article></React.Fragment>)}
 {!rows.length&&<Text p="xl" ta="center" c="dimmed">{mode==='shared'?'Записи пока не передавались':mode==='search'?'Ничего не найдено':'Начните переписку с коллегой'}</Text>}</Stack>}</Load>}
 </div>{!near&&mode==='chat'&&!focus&&<Button variant="light" size="xs" className="sc-chat-latest" onClick={scrollBottom}>↓ К последним сообщениям</Button>}
 {active?<footer className="sc-chat-compose">{storageError&&<Alert color="orange">Не удалось сохранить черновик в этом браузере. Скопируйте текст перед выходом.</Alert>}
 {draft.reply&&<Group className="sc-chat-quote" justify="space-between" wrap="nowrap"><Box miw={0}><Text fw={600} size="xs">Ответ на сообщение</Text><Text size="xs" lineClamp={2}>{draft.reply.excerpt}</Text></Box><Button size="compact-xs" variant="subtle" disabled={action.busy} onClick={()=>update({reply:null})}>Отменить</Button></Group>}
 {!!draft.refs.length&&<div className="sc-chat-attached">{draft.refs.map(r=><Group className="sc-chat-chip" key={refKey(r)} gap={4} wrap="nowrap"><Text size="xs" truncate>{r.label}</Text><Button size="compact-xs" variant="subtle" aria-label={'Убрать '+r.label} disabled={action.busy} onClick={()=>update({refs:draft.refs.filter(x=>refKey(x)!==refKey(r))})}>×</Button></Group>)}</div>}
 {attach&&<Stack gap={4} className="sc-chat-picker"><Group grow><Select aria-label="Тип записи" data={kinds} value={kind} allowDeselect={false} onChange={v=>{K(v);S('')}} disabled={action.busy}/><TextInput aria-label="Найти запись для сообщения" placeholder="Номер, имя, модель" value={search} onChange={e=>S(e.currentTarget.value)} disabled={action.busy}/></Group>{term.trim()&&<div className="sc-chat-choices"><Load query={choices}>{list=><>{list.map(r=><Button key={refKey(r)} variant="default" size="xs" fullWidth justify="flex-start" disabled={action.busy||draft.refs.length>=20||draft.refs.some(x=>refKey(x)===refKey(r))} onClick={()=>{update({refs:mergeRefs(draft.refs,[r])});S('')}}>{r.label}</Button>)}{!list.length&&<Text size="xs" c="dimmed">Нет доступных записей</Text>}</>}</Load></div>}</Stack>}
 <Textarea ref={editor} aria-label="Сообщение" placeholder="Написать коллеге…" autosize minRows={2} maxRows={5} maxLength={12000} value={draft.body} disabled={!ready||action.busy} onChange={e=>update({body:e.currentTarget.value})} onKeyDown={e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&!e.nativeEvent.isComposing){e.preventDefault();send()}}}/>
 <Group justify="space-between" gap="xs"><Button variant={attach?'light':'default'} size="sm" disabled={!ready||action.busy} onClick={()=>A(v=>!v)}>{attach?'Скрыть поиск':'+ Запись'}</Button><Group gap={6}><Text size="xs" c="dimmed" visibleFrom="sm">{saving?'Сохраняется…':storageError?'Не сохранён':hasDraft(draft)?'Черновик сохранён':'Ctrl+Enter'}</Text><Button loading={action.busy} disabled={!ready||!draft.body.trim()&&!draft.refs.length} onClick={send}>Отправить</Button></Group></Group></footer>:<Alert color="gray">Учётная запись неактивна. История доступна, отправка отключена. Для начала переписки администратор должен активировать сотрудника в разделе «Настройки → Сотрудники».</Alert>}</section>
}
