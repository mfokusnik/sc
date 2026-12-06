import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {ActionIcon,Anchor,Alert,Avatar,Badge,Box,Button,Group,Menu,Paper,Stack,Text,Textarea,TextInput,Title,Tooltip,UnstyledButton} from '@mantine/core';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,dateTime} from './api.js';
import {Heading,Load,notify,useData,useAction} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';
import {HintIcon} from './ui-actions.jsx';
import {IconPlus,IconSend,IconMessageCircle,IconPhoto,IconCamera,IconClipboardList,IconArrowBackUp,IconCheck,IconChecks,IconArrowRight,IconX,IconArrowLeft,IconCircleCheck} from '@tabler/icons-react';
import {AttachmentCard,AttachmentPicker} from './chat-attachments.jsx';
import {PhotoDraft,MessagePhotos,DetectedRecords} from './chat-media.jsx';
import {preparePhoto,MAX_PHOTOS,MAX_TOTAL,photoInputTypes} from './photo-prepare.js';
import {openRecordLink,remarkSCLinks} from './share-links.js';
import {loadDraft,saveDraft} from './discussion-drafts.js';
import {refKey,mergeRefs,mergeMessages,nearEnd,canMarkRead,draftKey,hasDraft,peopleFilter} from './chat-model.js';
import './messages.css';

const key=()=>{const a=crypto.getRandomValues(new Uint8Array(16));a[6]=a[6]&15|64;a[8]=a[8]&63|128;const s=Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-')};
const markdown={img:({alt})=><Text component="span">[Изображение: {alt||'внешнее'}]</Text>,a:({href,children})=><Anchor href={href} target="_blank" rel="noopener noreferrer" onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&openRecordLink(href))e.preventDefault()}}>{children}</Anchor>};
const initial=()=>({body:'',refs:[],photos:[],reply:null,requestKey:key()});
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
 return <Stack gap="sm" className="sc-chat-page"><Heading title="Сообщения" sub="Рабочая переписка · только участники диалога"/>{pending&&<Alert color="teal" title="Отправить запись коллеге"><Group justify="space-between"><Text size="sm">{pending.label}</Text><Button variant="subtle" size="xs" onClick={()=>SP(null)}>Отменить</Button></Group></Alert>}
 <Paper withBorder className="sc-chat-shell" data-mobile-open={mobile&&peer!=null?'true':undefined}>
 <aside className="sc-chat-list"><Stack gap="xs" p="sm"><Title order={4}>Диалоги</Title><Group gap={4}><Button variant={searchKind==='people'?'light':'subtle'} size="compact-sm" onClick={()=>{SK('people');T('')}}>Сотрудники</Button><Button variant={searchKind==='messages'?'light':'subtle'} size="compact-sm" onClick={()=>{SK('messages');T('')}}>Сообщения</Button></Group><TextInput aria-label={searchKind==='people'?'Найти сотрудника':'Поиск по всем сообщениям'} placeholder={searchKind==='people'?'Найти сотрудника':'Найти текст сообщения'} value={term} onChange={e=>T(e.currentTarget.value)}/>{searchKind==='people'&&<Group gap={4}><Button variant={!onlyUnread?'light':'subtle'} size="compact-sm" onClick={()=>U(false)}>Все</Button><Button variant={onlyUnread?'light':'subtle'} size="compact-sm" onClick={()=>U(true)}>Непрочитанные</Button></Group>}</Stack>
 <div className="sc-chat-people"><Load query={people}>{rows=><>{searchKind==='messages'?(globalTerm.trim()?<Load query={found}>{r=><Stack gap={2} p="xs"><Text size="xs" c="dimmed">Найденные сообщения</Text>{[...r.items,...more].map(m=><UnstyledButton key={m.id} className="sc-chat-person" onClick={()=>choose(other(m),m.id)}><Box miw={0}><Text fw={650} size="sm" truncate>{rows.find(x=>x.id===other(m))?.name||'Сотрудник'}</Text><Text size="xs" lineClamp={2}>{m.body||'Прикреплённые записи'}</Text><Text size="xs" c="dimmed">{dateTime(m.created_at)}</Text></Box></UnstyledButton>)}{!r.items.length&&<Text size="sm" c="dimmed">Ничего не найдено</Text>}{(next??r.next_before)>0&&<Button variant="default" onClick={loadMore}>Ещё результаты</Button>}</Stack>}</Load>:<Text p="md" size="sm" c="dimmed">Введите текст для поиска в своих диалогах.</Text>):<>{peopleFilter(rows,term,onlyUnread).map(r=><UnstyledButton key={r.id} className="sc-chat-person" data-selected={r.id===peer||undefined} aria-current={r.id===peer?'true':undefined} onClick={()=>choose(r.id)}><Avatar color="teal" radius="xl" size={38}>{r.name.slice(0,1).toUpperCase()}</Avatar><Box flex={1} miw={0}><Group justify="space-between" wrap="nowrap" gap={4}><Text size="sm" fw={r.unread||r.id===peer?700:550} truncate>{r.name}</Text>{r.unread>0&&<Badge size="sm">{r.unread}</Badge>}</Group><Text size="xs" c="dimmed" truncate>{r.preview?(r.last_mine?'Вы: ':'')+r.preview:'Начать переписку'}</Text>{!r.active&&<Text size="xs" c="dimmed">Вход отключён</Text>}{r.last_at&&<Text size="xs" c="dimmed">{dateTime(r.last_at)}</Text>}</Box></UnstyledButton>)}{!peopleFilter(rows,term,onlyUnread).length&&<Text p="md" size="sm" c="dimmed">{onlyUnread?'Нет непрочитанных':term.trim()?'Никого не найдено. Проверьте имя сотрудника.':'Нет других сотрудников.'}</Text>}</>}</>}</Load></div></aside>
 {peer!=null?<Conversation key={peer} uid={uid} peer={peer} person={people.data?.find(r=>r.id===peer)} initialFocus={focus} onBack={()=>choose(null)} openTarget={openTarget} dirty={dirty} covered={covered} pending={pending} consumePending={()=>SP(null)}/>:<div className="sc-chat-empty"><Title order={4}>Выберите сотрудника</Title><Text size="sm" c="dimmed" ta="center">Напишите сообщение или передайте заявки и контакты. Они откроются прямо из переписки.</Text></div>}
 </Paper></Stack>
}

function Conversation({uid,peer,person,initialFocus,onBack,openTarget,dirty,covered,pending,consumePending}){
 const qc=useQueryClient(),action=useAction(),[draft,D]=useState(initial),[ready,Ready]=useState(false),[storageError,ErrorState]=useState(false),[saving,Saving]=useState(false),[mode,Mode]=useState('chat'),[focus,F]=useState(initialFocus||0),[find,Q]=useState(''),[queryTerm]=useDebouncedValue(find,250),[older,O]=useState([]),[cursor,C]=useState(null),[attach,A]=useState(false),[photoBusy,PB]=useState(false),[gallery,G]=useState(null),[dragging,Drag]=useState(false),[near,Near]=useState(true),[unreadStart,UnreadStart]=useState(null),[visible,Visible]=useState(()=>document.visibilityState==='visible');
 const feed=useRef(null),editor=useRef(null),marked=useRef(0),writes=useRef(Promise.resolve()),seq=useRef(0),lastId=useRef(0),keepScroll=useRef(null),sending=useRef(false),fileInput=useRef(null),cameraInput=useRef(null),photoGate=useRef(false),dragDepth=useRef(0),alive=useRef(true);
 const dk=draftKey(uid,peer),canCompose=!!person;
 const params=new URLSearchParams({...focus?{focus:String(focus)}:mode==='shared'?{shared:'true'}:mode==='search'?{q:queryTerm}:{}});
 const q=useQuery({queryKey:['messages',uid,peer,mode,focus,mode==='search'?queryTerm:''],queryFn:({signal})=>api('/messages/'+peer+'?'+params,'GET',undefined,signal),refetchInterval:mode==='chat'&&!focus?10000:false,enabled:mode!=='search'||!!queryTerm.trim()});
 const [detectTerm]=useDebouncedValue(draft.body,350);
 const detected=useQuery({queryKey:['message-detection',uid,peer,detectTerm],queryFn:({signal})=>api('/messages/'+peer+'/detect','POST',{body:detectTerm},signal),enabled:ready&&canCompose&&/\d/.test(detectTerm),staleTime:60000});
 const rows=mergeMessages(older,q.data?.items||[]);
 const update=patch=>{dirty.current=true;D(old=>({...old,...patch,requestKey:key()}))};
 const addPhotos=async files=>{
  const list=Array.from(files||[]);if(!list.length||!ready||!canCompose||sending.current||action.busy||photoGate.current)return;
  photoGate.current=true;dirty.current=true;PB(true);
  try{const next=[...draft.photos];for(const f of list){
   if(next.length>=MAX_PHOTOS){notify('До 5 фото в одном сообщении',true);break}
   try{const prepared=await preparePhoto(f);if(next.reduce((n,x)=>n+x.size,0)+prepared.size>MAX_TOTAL){notify('Общий размер фотографий больше 30 МБ',true);continue}next.push(prepared)}catch(e){notify(e.message,true)}
  }if(alive.current&&next.length!==draft.photos.length)update({photos:next});
  }finally{photoGate.current=false;if(alive.current){PB(false)}}
 };
 useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
 useEffect(()=>{if(photoBusy||action.busy)dirty.current=true;else if(!saving&&!storageError)dirty.current=false},[photoBusy,action.busy,saving,storageError,dirty]);
 const suggestRef=r=>{if(action.busy||photoGate.current||!ready)return;if(draft.refs.some(x=>refKey(x)===refKey(r)))return;if(draft.refs.length>=20){notify('Можно прикрепить до 20 записей',true);return}update({refs:mergeRefs(draft.refs,[r])})};
 useEffect(()=>{let live=true;loadDraft(dk).then(v=>{if(live&&v)D({...initial(),...v})}).catch(()=>{if(live)ErrorState(true)}).finally(()=>{if(live){Ready(true)}});return()=>{live=false}},[dk]);
 useEffect(()=>{if(!ready||!pending||!canCompose)return;if(draft.refs.length>=20&&!draft.refs.some(x=>refKey(x)===refKey(pending))){notify('В черновике уже 20 записей. Уберите одну, чтобы добавить новую.',true);return}dirty.current=true;D(old=>({...old,refs:mergeRefs(old.refs,[pending]),requestKey:key()}));consumePending()},[ready,pending,canCompose,draft.refs.length]);
 useEffect(()=>{
  if(!ready)return;const n=++seq.current;const payload=hasDraft(draft)?draft:null;
  dirty.current=true;Saving(true);
  writes.current=writes.current.catch(()=>{}).then(()=>saveDraft(dk,payload));
  writes.current.then(()=>{if(seq.current===n){dirty.current=photoGate.current||sending.current;Saving(false);ErrorState(false)}}).catch(()=>{if(seq.current===n){dirty.current=!!payload;Saving(false);ErrorState(true)}});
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
  if(!q.data||!feed.current||!canMarkRead({visible,covered:covered||attach||!!gallery,near:nearEnd(feed.current.scrollHeight,feed.current.scrollTop,feed.current.clientHeight),mode,focus}))return;
  const unread=rows.filter(m=>m.sender_id===peer&&!m.read_at);
  if((person?.unread||0)>unread.length)return;
  const newest=unread.at(-1);
  if(!newest||newest.id<=marked.current)return;
  UnreadStart(v=>v??unread[0].id);
  marked.current=newest.id;api('/messages/'+peer+'/read','POST',{through:newest.id}).then(()=>qc.invalidateQueries({queryKey:['message-people',uid]})).catch(()=>{marked.current=0});
 },[q.data,older,person?.unread,visible,covered,attach,gallery,near,mode,focus,peer,uid,qc]);
 const send=async()=>{
  if(!ready||!canCompose||sending.current||photoGate.current||action.busy||(!draft.body.trim()&&!draft.refs.length&&!draft.photos.length))return;
  sending.current=true;dirty.current=true;const sent=draft;try{
   const payload={body:sent.body,refs:sent.refs.map(({kind,id})=>({kind,id})),reply_to_id:sent.reply?.id||null,request_key:sent.requestKey};
   let path='/messages/'+peer,data=payload;
   if(sent.photos.length){path+='/with-photos';data=new FormData();data.append('payload',JSON.stringify(payload));sent.photos.forEach(f=>data.append('photos',f))}
   await action.run(()=>api(path,'POST',data),async()=>{await writes.current.catch(()=>{});await saveDraft(dk,null).catch(()=>{});if(alive.current){D(initial());A(false);switchMode('chat');requestAnimationFrame(()=>editor.current?.focus())}});
  }finally{sending.current=false}
 };
 const loadOlder=async()=>{const before=cursor??q.data?.next_before;if(!before||action.busy)return;await action.run(()=>api('/messages/'+peer+'?'+new URLSearchParams({before:String(before),...mode==='shared'?{shared:'true'}:mode==='search'?{q:queryTerm}:{}})),r=>{if(feed.current)keepScroll.current=feed.current.scrollHeight-feed.current.scrollTop;O(old=>mergeMessages(r.items,old));C(r.next_before??0)})};
 const ack=(m)=>action.run(()=>api('/messages/'+peer+'/'+m.id+'/accept','PUT',{accepted:!m.accepted_at}),r=>O(old=>old.map(x=>x.id===r.id?r:x)));
 const jump=id=>switchMode('chat',id);
 const scrollBottom=()=>{if(feed.current)feed.current.scrollTop=feed.current.scrollHeight;Near(true)};
 const name=person?.name||'Сотрудник';
 return <section className="sc-chat-conversation" onDragEnter={e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();dragDepth.current++;Drag(true)}}} onDragOver={e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault()}} onDragLeave={e=>{if(e.dataTransfer.types.includes('Files')&&--dragDepth.current<=0){dragDepth.current=0;Drag(false)}}} onDrop={e=>{if(e.dataTransfer.files.length){e.preventDefault();dragDepth.current=0;Drag(false);addPhotos(e.dataTransfer.files)}}}>
 {dragging&&<div className="sc-chat-drop-overlay"><IconPhoto size={40}/><Text fw={700}>Перетащите фото сюда</Text><Text size="sm">Предпросмотр перед отправкой</Text></div>}<header className="sc-chat-header"><Group wrap="nowrap" gap="xs"><HintIcon className="sc-chat-back" variant="subtle" color="gray" aria-label="К списку диалогов" onClick={onBack}><IconArrowLeft size={21}/></HintIcon><Avatar color="teal" radius="xl">{name.slice(0,1).toUpperCase()}</Avatar><Box miw={0} flex={1}><Text fw={700} truncate>{name}</Text><Text size="xs" c="dimmed">{person&&!person.active?'Вход отключён · сообщения сохраняются':'Личная переписка'}</Text></Box></Group><Group gap={4} wrap="wrap"><Button size="compact-sm" variant={mode==='chat'&&!focus?'light':'subtle'} onClick={()=>switchMode('chat')}>Переписка</Button><Button size="compact-sm" variant={mode==='shared'?'light':'subtle'} onClick={()=>switchMode('shared')}>Материалы</Button><Button size="compact-sm" variant={mode==='search'?'light':'subtle'} onClick={()=>switchMode('search')}>Поиск</Button></Group>{mode==='search'&&<TextInput mt="xs" aria-label="Поиск в переписке" placeholder="Найти сообщение" value={find} onChange={e=>Q(e.currentTarget.value)}/>}</header>
 {focus>0&&<Group p="xs" justify="space-between" className="sc-chat-context"><Text size="sm">Контекст сообщения</Text><Button size="xs" variant="light" onClick={()=>switchMode('chat')}>К последним</Button></Group>}
 <div className="sc-chat-feed" ref={feed} onScroll={e=>{const el=e.currentTarget;Near(nearEnd(el.scrollHeight,el.scrollTop,el.clientHeight))}} aria-label="История сообщений">
 {mode==='search'&&!queryTerm.trim()?<Text ta="center" c="dimmed" p="lg">Введите слово или фразу для поиска.</Text>:<Load query={q}>{data=><Stack gap="sm">{(cursor??data.next_before)>0&&<Button variant="subtle" size="xs" onClick={loadOlder} loading={action.busy}>{mode==='chat'&&!focus&&(person?.unread||0)>rows.filter(m=>m.sender_id===peer&&!m.read_at).length?'Загрузить более ранние · есть непрочитанные':'Загрузить более ранние'}</Button>}
 {rows.map((m,i)=><React.Fragment key={m.id}>{(!i||dayOf(rows[i-1].created_at)!==dayOf(m.created_at))&&<Text className="sc-chat-date" size="xs" c="dimmed" ta="center">{dayOf(m.created_at)}</Text>}{unreadStart===m.id&&!focus&&mode==='chat'&&<div className="sc-chat-unread">Новые сообщения</div>}<article className="sc-chat-bubble" data-mine={m.sender_id===uid?'true':undefined} data-focused={m.id===focus?'true':undefined} data-message-id={m.id}>
 <Group justify="space-between" gap={4}><Text size="xs" fw={650}>{m.sender_id===uid?'Вы':name}</Text><Text size="xs" c="dimmed">{dateTime(m.created_at)}</Text></Group>
 {m.reply&&<UnstyledButton className="sc-chat-quote" onClick={()=>jump(m.reply.id)}><Text fw={600} size="xs">{m.reply.sender_id===uid?'Вы':name}</Text><Text size="xs" lineClamp={2}>{m.reply.excerpt}</Text></UnstyledButton>}
 {m.body&&<div className="sc-chat-text"><ReactMarkdown remarkPlugins={[remarkSCLinks]} components={markdown}>{m.body}</ReactMarkdown></div>}
 {m.photo_ids?.length>0&&<MessagePhotos ids={m.photo_ids} onOpen={id=>G({ids:m.photo_ids,id})}/>}
 {m.refs.length>0&&<div className="sc-chat-records">{m.refs.map(r=><AttachmentCard key={refKey(r)} record={r} onOpen={openTarget}/>)}</div>}
 {m.detected?.length>0&&<DetectedRecords groups={m.detected} onOpen={openTarget}/>}
 <Group justify="space-between" gap={4} mt={4}><Group gap={4}>{mode!=='chat'||focus?<HintIcon size="sm" variant="subtle" aria-label="Перейти к сообщению" onClick={()=>jump(m.id)}><IconArrowRight size={17}/></HintIcon>:null}{canCompose&&<HintIcon size="sm" variant="subtle" color="gray" aria-label="Ответить на сообщение" disabled={action.busy||photoBusy||!ready} onClick={()=>{update({reply:{id:m.id,sender_id:m.sender_id,excerpt:m.body.slice(0,180)||'Прикреплённые записи'}});editor.current?.focus()}}><IconArrowBackUp size={18}/></HintIcon>}{m.sender_id!==uid&&<HintIcon size="sm" variant={m.accepted_at?'light':'subtle'} color={m.accepted_at?'teal':'gray'} aria-label={m.accepted_at?'Отменить отметку «Принято»':'Отметить как принятое'} aria-pressed={!!m.accepted_at} loading={action.busy} onClick={()=>ack(m)}><IconCheck size={18}/></HintIcon>}</Group>{m.sender_id===uid&&<Tooltip label={m.accepted_at?'Принято':m.read_at?'Прочитано':'Отправлено'}><Box role="img" aria-label={m.accepted_at?'Принято':m.read_at?'Прочитано':'Отправлено'} c={m.accepted_at?'teal':'dimmed'}>{m.accepted_at?<IconCircleCheck size={16}/>:m.read_at?<IconChecks size={16}/>:<IconCheck size={16}/>}</Box></Tooltip>}</Group></article></React.Fragment>)}
 {!rows.length&&<div className="sc-chat-welcome"><IconMessageCircle size={36} stroke={1.4}/><Text fw={650}>{mode==='shared'?'Материалы пока не передавались':mode==='search'?'Ничего не найдено':'Начните переписку'}</Text>{mode==='chat'&&<Text size="sm" c="dimmed" ta="center">Напишите {name} или прикрепите записи из SC.</Text>}</div>}</Stack>}</Load>}
 </div>{!near&&mode==='chat'&&!focus&&<Button variant="light" size="xs" className="sc-chat-latest" onClick={scrollBottom}>↓ К последним сообщениям</Button>}
 {canCompose?<footer className="sc-chat-compose">
 <input ref={fileInput} type="file" accept={photoInputTypes} multiple hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/>
 <input ref={cameraInput} type="file" accept="image/*" capture="environment" hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/>{storageError&&<Alert color="orange">Не удалось сохранить черновик в этом браузере. Скопируйте текст перед выходом.</Alert>}
 {draft.reply&&<Group className="sc-chat-quote" justify="space-between" wrap="nowrap"><Box miw={0}><Text fw={600} size="xs">Ответ на сообщение</Text><Text size="xs" lineClamp={2}>{draft.reply.excerpt}</Text></Box><HintIcon variant="subtle" color="gray" aria-label="Отменить ответ" disabled={action.busy} onClick={()=>update({reply:null})}><IconX size={18}/></HintIcon></Group>}
 {draft.photos.length>0&&<PhotoDraft files={draft.photos} disabled={action.busy||photoBusy} onRemove={index=>update({photos:draft.photos.filter((_,i)=>i!==index)})}/>}
 {photoBusy&&<Text size="xs" c="dimmed">Подготовка фотографий…</Text>}
 {draft.body===detectTerm&&detected.data?.length>0&&<DetectedRecords groups={detected.data} existing={draft.refs} onSelect={suggestRef} disabled={action.busy||photoBusy}/>}
 {!!draft.refs.length&&<><Text size="xs" fw={600} c="dimmed">Записи · {draft.refs.length}</Text><div className="sc-chat-attached">{draft.refs.map(r=><AttachmentCard key={refKey(r)} record={r} compact disabled={action.busy||photoBusy} onRemove={()=>update({refs:draft.refs.filter(x=>refKey(x)!==refKey(r))})}/>)}</div></>}
 <div className="sc-chat-input-row"><Menu position="top-start" withinPortal zIndex={1400}><Menu.Target><Tooltip label="Добавить вложения"><ActionIcon size={44} radius="xl" variant="subtle" color="gray" aria-label="Добавить вложения" disabled={!ready||action.busy||photoBusy}><IconPlus size={24} stroke={1.8}/></ActionIcon></Tooltip></Menu.Target><Menu.Dropdown><Menu.Item leftSection={<IconPhoto size={19}/>} disabled={draft.photos.length>=MAX_PHOTOS} onClick={()=>fileInput.current?.click()}>Фото</Menu.Item><Menu.Item leftSection={<IconCamera size={19}/>} disabled={draft.photos.length>=MAX_PHOTOS} onClick={()=>cameraInput.current?.click()}>Снять фото</Menu.Item><Menu.Divider/><Menu.Item leftSection={<IconClipboardList size={19}/>} disabled={draft.refs.length>=20} onClick={()=>A(true)}>Запись SC</Menu.Item></Menu.Dropdown></Menu>
 <Textarea className="sc-chat-input" ref={editor} aria-label="Сообщение" placeholder="Написать сообщение…" autosize minRows={1} maxRows={5} variant="unstyled" maxLength={12000} value={draft.body} disabled={!ready||action.busy} onChange={e=>update({body:e.currentTarget.value})} onPaste={e=>{const photos=Array.from(e.clipboardData.files);if(photos.length){e.preventDefault();addPhotos(photos)}}} onKeyDown={e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&!e.nativeEvent.isComposing){e.preventDefault();send()}}}/>
 <Tooltip label="Отправить · Ctrl+Enter"><ActionIcon size={44} radius="xl" variant="filled" aria-label="Отправить сообщение" loading={action.busy} disabled={!ready||photoBusy||!draft.body.trim()&&!draft.refs.length&&!draft.photos.length} onClick={send}><IconSend size={21} stroke={1.8}/></ActionIcon></Tooltip></div>
 <Group justify="space-between" gap={4}><Text size="xs" c="dimmed">{saving?'Сохраняется…':storageError?'Не сохранён':hasDraft(draft)?'Черновик сохранён':''}</Text><Text size="xs" c="dimmed" visibleFrom="sm">Ctrl+Enter — отправить</Text></Group>
 {attach&&<AttachmentPicker uid={uid} peer={peer} existing={draft.refs} onClose={()=>A(false)} onConfirm={selected=>{update({refs:mergeRefs(draft.refs,selected)});A(false)}}/>}
 </footer>:<Text p="sm" c="dimmed">Загрузка данных сотрудника…</Text>}{gallery&&<MessagePhotos gallery={gallery} onClose={()=>G(null)} onOpen={id=>G({...gallery,id})}/>}</section>
}
