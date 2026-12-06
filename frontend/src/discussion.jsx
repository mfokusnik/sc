import {openRecordLink,remarkSCLinks} from './share-links.js';
import {HintIcon} from './ui-actions.jsx';
import React,{useEffect,useMemo,useRef,useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {ActionIcon,Alert,Anchor,Avatar,Badge,Box,Button,Group,Image,Loader,Menu,Modal,Paper,Popover,Stack,Text,TextInput,Textarea,Title,Tooltip,UnstyledButton} from '@mantine/core';
import {IconAt,IconHash,IconBold,IconItalic,IconStrikethrough,IconQuote,IconList,IconPhoto,IconCamera,IconSend,IconX,IconArrowBackUp,IconPin,IconDots,IconPencil,IconTrash,IconLink,IconChevronLeft,IconChevronRight} from '@tabler/icons-react';
import {useDebouncedValue} from '@mantine/hooks';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,dateTime,rub} from './api.js';
import {Load,notify} from './shared.jsx';
import {confirmDialog,useScopedEscape} from './dialogs.jsx';
import {loadDraft,saveDraft} from './discussion-drafts.js';
import {StaffAvatar} from './staff-profiles.jsx';
import {discussionText,activeMention} from './discussion-text.js';

const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
const labelRef=r=>(r.kind==='staff'?'@':'#')+r.label;
const refKey=r=>r.kind+':'+r.id;
import {MAX_PHOTOS,MAX_SIZE,MAX_TOTAL,photoInputTypes,preparePhoto} from './photo-prepare.js';
const reactionKinds=[['like','👍','Согласен'],['seen','👀','Увидел'],['done','✅','Принято']];

// ReactMarkdown never interprets raw HTML or remote images. Support inline strike
// without a new parser dependency; regular Markdown handles lists and quotations.
function strikePlugin(){
 return tree=>{
  function walk(node){
   if(!node.children)return;
   node.children=node.children.flatMap(child=>{
    if(child.type!=='text'){walk(child);return [child]}
    const parts=child.value.split(/(~~[^~\n]+~~)/g);
    return parts.filter(Boolean).map(p=>p.startsWith('~~')&&p.endsWith('~~')&&p.length>4?{type:'delete',children:[{type:'text',value:p.slice(2,-2)}]}:{type:'text',value:p});
   });
  }
  walk(tree);
 };
}
const markdownComponents={img:({alt})=><Text component="span" c="dimmed">[Изображение: {alt||'внешнее'}]</Text>,a:({href,children})=><Anchor href={href} target="_blank" rel="noopener noreferrer" onClick={e=>{if(!e.ctrlKey&&!e.metaKey&&openRecordLink(href))e.preventDefault()}}>{children}</Anchor>};
function PhotoPreview({file,remove}){
 const [url,U]=useState('');
 useEffect(()=>{const value=URL.createObjectURL(file);U(value);return()=>URL.revokeObjectURL(value)},[file]);
 return <Box className="discussion-preview">{url&&<Image src={url} alt={file.name||'Фото'} h={82} w={96} fit="cover" radius="sm"/>}<HintIcon aria-label="Убрать фото" size="sm" variant="filled" color="dark" onClick={remove} className="discussion-remove-photo"><IconX size={13}/></HintIcon></Box>;
}
function ReferenceChip({r,remove}){
 const label=labelRef(r);
 if(r.kind==='service'&&!remove)return <Popover withinPortal zIndex={900} position="bottom" width={260} withArrow><Popover.Target><UnstyledButton className="discussion-service-link" aria-label={'Услуга: '+r.label}><Badge variant="light" color="teal" tt="none" size="lg" className="discussion-ref">{label}</Badge></UnstyledButton></Popover.Target><Popover.Dropdown><Stack gap={5}><Text size="xs" c="dimmed">Ссылка на позицию прайса</Text><Text fw={650} size="sm">{r.label}</Text>{r.model&&<Text size="xs" c="dimmed">Модель: {r.model}</Text>}<Text fw={650}>{rub(r.price)}</Text><Text size="xs" c="dimmed">Цена на момент добавления ссылки. Смета не изменена.</Text></Stack></Popover.Dropdown></Popover>;
 return <Badge variant="light" color={r.kind==='staff'?'blue':'teal'} tt="none" size="lg" className="discussion-ref" title={r.kind==='service'&&r.price!=null?label+' · '+rub(r.price)+' (на момент ссылки)':label} rightSection={remove&&<HintIcon size="xs" variant="transparent" aria-label={'Убрать '+label} onClick={remove}><IconX size={12}/></HintIcon>}>{label}{r.kind==='service'&&r.price!=null?' · '+rub(r.price):''}</Badge>;
}
class SafeCommentText extends React.Component{
 state={failed:false};
 static getDerivedStateFromError(){return {failed:true}}
 render(){return this.state.failed?<Box className="discussion-plain">{this.props.body}</Box>:<ReactMarkdown remarkPlugins={[strikePlugin,remarkSCLinks]} components={markdownComponents}>{this.props.body}</ReactMarkdown>}
}
function CommentCard({row,onReply,onEdit,onPin,onDelete,onJump,onReact,onCopy,onGallery,photoUrl,busy,own}){
 return <article id={'comment-'+row.id} className="discussion-comment" data-own={own||undefined} data-pinned={row.pinned||undefined} tabIndex={-1}>
  <Group align="start" gap="sm" wrap="nowrap">
   <StaffAvatar person={row.person||{id:row.author_id,name:row.author}} size={40}/>
   <Box flex={1} miw={0}>
    <Group justify="space-between" align="start" wrap="nowrap" gap={4}>
     <Box miw={0}><Group gap={6}><Text size="sm" fw={650}>{row.author}</Text>{own&&<Text size="xs" c="dimmed">Вы</Text>}{row.person?.position&&<Text size="xs" c="dimmed">{row.person.position}</Text>}{row.pinned&&<Badge color="gray" variant="light" tt="none" leftSection={<IconPin size={11}/>}>Закреплено</Badge>}</Group><Text size="xs" c="dimmed">{dateTime(row.created_at)}{row.edited_at?' · изменён':''}</Text></Box>
     {!row.deleted_at&&<Menu withinPortal zIndex={900} position="bottom-end"><Menu.Target><HintIcon variant="subtle" color="gray" aria-label="Действия с комментарием" disabled={busy}><IconDots size={19}/></HintIcon></Menu.Target><Menu.Dropdown><Menu.Item leftSection={<IconArrowBackUp size={15}/>} onClick={()=>onReply(row)}>Ответить</Menu.Item><Menu.Item leftSection={<IconLink size={15}/>} onClick={()=>onCopy(row)}>Ссылка на сообщение</Menu.Item><Menu.Item leftSection={<IconPin size={15}/>} onClick={()=>onPin(row)}>{row.pinned?'Открепить':'Закрепить'}</Menu.Item>{row.can_edit&&<><Menu.Divider/><Menu.Item leftSection={<IconPencil size={15}/>} onClick={()=>onEdit(row)}>Редактировать</Menu.Item><Menu.Item color="red" leftSection={<IconTrash size={15}/>} onClick={()=>onDelete(row)}>Удалить</Menu.Item></>}</Menu.Dropdown></Menu>}
    </Group>
    {row.deleted_at?<Text c="dimmed" size="sm" mt="xs" fs="italic">Комментарий удалён</Text>:<>
     {row.reply&&<UnstyledButton className="discussion-quote" onClick={()=>onJump(row.reply.id)}><Text size="xs" fw={650}>{row.reply.author}</Text><Text size="xs" c="dimmed" lineClamp={2}>{row.reply.excerpt}</Text></UnstyledButton>}
     {row.body&&<Box className="discussion-markdown"><SafeCommentText key={row.version} body={row.body}/></Box>}
     {!!row.refs.length&&<Group gap={5} mt="xs">{row.refs.map(r=><ReferenceChip key={refKey(r)} r={r}/>)}</Group>}
     {!!row.photo_ids.length&&<Group gap="xs" mt="sm" className="discussion-photos">{row.photo_ids.map(id=><Anchor key={id} href={photoUrl(row.id,id)} onClick={e=>{e.preventDefault();onGallery(row,id)}} aria-label={'Открыть фотографию '+id}><Image src={photoUrl(row.id,id)} alt="Фото из комментария" loading="lazy" w={124} h={100} fit="cover" radius="sm"/></Anchor>)}</Group>}
     <Group className="discussion-actions" gap={6} mt={10}><Button variant="subtle" color="gray" size="compact-sm" leftSection={<IconArrowBackUp size={15}/>} onClick={()=>onReply(row)} disabled={busy}>Ответить</Button>{reactionKinds.filter(([kind])=>row.reactions?.some(r=>r.kind===kind)).map(([kind,emoji,label])=>{const r=row.reactions?.find(x=>x.kind===kind);return <Button key={kind} size="compact-sm" color={r?.mine?'teal':'gray'} variant={r?.mine?'light':'default'} aria-label={label} aria-pressed={!!r?.mine} title={label+(r?.staff?.length?': '+r.staff.join(', '):'')} onClick={()=>onReact(row,kind,!r?.mine)} disabled={busy}>{emoji}{r?.count?' '+r.count:''}</Button>})}<Menu withinPortal zIndex={900} position="bottom-start"><Menu.Target><Button variant="subtle" color="gray" size="compact-sm" disabled={busy}>＋ Реакция</Button></Menu.Target><Menu.Dropdown>{reactionKinds.map(([kind,emoji,label])=>{const r=row.reactions?.find(x=>x.kind===kind);return <Menu.Item key={kind} onClick={()=>onReact(row,kind,!r?.mine)}>{emoji} {label}{r?.mine?' · снять':''}</Menu.Item>})}</Menu.Dropdown></Menu></Group>{row.reactions?.some(r=>r.kind==='done')&&<Text size="xs" c="dimmed" mt={4}>Принято: {row.reactions.find(r=>r.kind==='done').staff?.join(', ')}</Text>}
    </>}
   </Box>
  </Group>
 </article>;
}
export function Discussion({orderId,partId,active,initialFocus,onDraftChange}){
 const qc=useQueryClient(),path='/orders/'+orderId+'/discussion',uid=qc.getQueryData(['session'])?.user?.id;
 const scoped=url=>url+(partId?(url.includes('?')?'&':'?')+'part_id='+partId:'');
 const call=(suffix='',...args)=>api(scoped(path+suffix),...args);
 const photoUrl=(cid,aid)=>'/api'+scoped(path+'/'+cid+'/photo/'+aid);
 const draftKey=uid?uid+':'+orderId+':'+(partId||0):null;
 const [body,B]=useState(''),[refs,R]=useState([]),[photos,P]=useState([]),[reply,RP]=useState(null),[editing,E]=useState(null),[busy,BS]=useState(false),[older,O]=useState([]),[cursor,C]=useState(undefined),[focus,F]=useState(initialFocus||0),[suggest,S]=useState(null),[choice,CH]=useState(0);
 const [ready,Ready]=useState(false),[saved,Saved]=useState(false),[storageError,StorageError]=useState(false),[query,Query]=useState(''),[term]=useDebouncedValue(query,250),[gallery,G]=useState(null),[link,Link]=useState(''),[photoBusy,PB]=useState(false),[sendError,SE]=useState(''),[showPreview,SP]=useState(false);const photoGate=useRef(false);const writes=useRef(Promise.resolve()),draftSeq=useRef(0);
 const editor=useRef(null),fileInput=useRef(null),cameraInput=useRef(null),composer=useRef(null),requestKey=useRef(token()),gate=useRef(false),pendingFocus=useRef(initialFocus||0);
 const dirty=!!(body.trim()||refs.length||photos.length||reply||editing);
 useEffect(()=>{let live=true;if(!draftKey){Ready(true);StorageError(true);return}loadDraft(draftKey).then(d=>{if(live&&d){B(d.body||'');R(d.refs||[]);P(d.photos||[]);RP(d.reply||null);E(d.editing||null);requestKey.current=d.requestKey||token();Saved(true)}}).catch(()=>{if(live)StorageError(true)}).finally(()=>{if(live)Ready(true)});return()=>{live=false}},[draftKey]);
 useEffect(()=>{if(!ready||!draftKey)return;const n=++draftSeq.current;Saved(false);const data=dirty?{body,refs,photos,reply,editing,requestKey:requestKey.current}:null;writes.current=writes.current.catch(()=>{}).then(()=>saveDraft(draftKey,data));writes.current.then(()=>{if(draftSeq.current===n){Saved(true);StorageError(false)}}).catch(()=>{if(draftSeq.current===n)StorageError(true)})},[ready,draftKey,body,refs,photos,reply,editing,dirty]);
 useEffect(()=>{onDraftChange?.(busy||photoBusy||dirty&&(!saved||storageError))},[dirty,saved,storageError,busy,photoBusy,onDraftChange]);
 useEffect(()=>()=>onDraftChange?.(false),[onDraftChange]);
 const q=useQuery({queryKey:['discussion',orderId,partId||0,focus,term],queryFn:({signal})=>call('?focus='+focus+'&q='+encodeURIComponent(term),'GET',undefined,signal),enabled:active,refetchInterval:active?15000:false});
 const [search]=useDebouncedValue(suggest?.term||'',180);
 const choices=useQuery({queryKey:['discussion-refs',orderId,partId||0,suggest?.kind,search],queryFn:({signal})=>call('/references?kind='+suggest.kind+'&q='+encodeURIComponent(search),'GET',undefined,signal),enabled:active&&!!suggest});
 const waiting=!!suggest&&search!==suggest.term;
 const matches=waiting?[]:choices.data||[];
 const rows=useMemo(()=>Array.from(new Map([...older,...(q.data?.items||[])].map(r=>[r.id,r])).values()).sort((a,b)=>b.id-a.id),[older,q.data]);
 const next=cursor===undefined?q.data?.next_before:cursor;
 useEffect(()=>{O([]);C(undefined)},[term]);
 useEffect(()=>{if(active&&pendingFocus.current&&rows.some(r=>r.id===pendingFocus.current)){const id=pendingFocus.current;pendingFocus.current=0;requestAnimationFrame(()=>{const element=document.getElementById('comment-'+id);element?.scrollIntoView({block:'center'});element?.focus({preventScroll:true})})}},[rows,active]);
 const jump=id=>{if(term){Query('');F(id);pendingFocus.current=id;return}pendingFocus.current=id;if(rows.some(r=>r.id===id)){const element=document.getElementById('comment-'+id);element?.scrollIntoView({block:'center'});element?.focus({preventScroll:true});pendingFocus.current=0}else F(id)};
 const run=async fn=>{if(gate.current)return;gate.current=true;BS(true);try{await fn()}catch(e){notify(e.message,true,e.status);if(e.status===409)await qc.invalidateQueries({queryKey:['discussion',orderId]})}finally{gate.current=false;BS(false)}};
 const refresh=async row=>{if(row)O(old=>old.map(x=>x.id===row.id?row:x));await Promise.all([qc.invalidateQueries({queryKey:['discussion',orderId]}),qc.invalidateQueries({queryKey:['inbox']}),qc.invalidateQueries({queryKey:['order',orderId]})])};
 const reset=()=>{SE('');SP(false);B('');R([]);P([]);RP(null);E(null);S(null);requestKey.current=token()};
 const switchDraft=async()=>!dirty||await confirmDialog({title:'Черновик комментария',message:'Заменить текущий несохранённый текст?',confirmLabel:'Заменить',color:'orange'});
 const startReply=async row=>{if(busy||photoBusy)return;if(editing&&!await switchDraft())return;if(editing)reset();RP(row);composer.current?.scrollIntoView({block:'nearest'});editor.current?.focus()};
 const startEdit=async row=>{if(busy||photoBusy)return;if(!await switchDraft())return;reset();B(row.body);R(row.refs);E(row);composer.current?.scrollIntoView({block:'nearest'});editor.current?.focus()};
 const detect=(value,pos)=>{S(activeMention(value,pos,refs,!!partId));CH(0)};
 const change=value=>{SE('');const clean=discussionText(value);B(clean);detect(clean,Math.min(editor.current?.selectionStart??clean.length,clean.length))};
 const replaceSelection=(before,after='',fallback='')=>{
  const el=editor.current,start=el?.selectionStart??body.length,end=el?.selectionEnd??start,selected=body.slice(start,end)||fallback;
  const value=body.slice(0,start)+before+selected+after+body.slice(end);
  if(value.length>12000)return;
  B(value);S(null);requestAnimationFrame(()=>{el?.focus();el?.setSelectionRange(start+before.length,start+before.length+selected.length)});
 };
 const marker=char=>{const el=editor.current,start=el?.selectionStart??body.length,end=el?.selectionEnd??start,space=start&&!/\s/.test(body[start-1])?' ':'',value=body.slice(0,start)+space+char+body.slice(end),pos=start+space.length+1;B(value);detect(value,pos);requestAnimationFrame(()=>{el?.focus();el?.setSelectionRange(pos,pos)})};
 const pick=r=>{if(!suggest||waiting)return;if(refs.length>=20&&!refs.some(x=>refKey(x)===refKey(r))){notify('Не более 20 ссылок в комментарии',true);return}const insertion=labelRef(r)+' ',value=body.slice(0,suggest.start)+insertion+body.slice(suggest.end),pos=suggest.start+insertion.length;if(value.length>12000)return;B(value);R(old=>old.some(x=>refKey(x)===refKey(r))?old:[...old,r]);S(null);requestAnimationFrame(()=>{editor.current?.focus();editor.current?.setSelectionRange(pos,pos)})};
 const addPhotos=async items=>{
  if(!ready||busy||photoGate.current)return;
  if(editing){notify('Добавьте новые фотографии отдельным ответом',true);return}
  const list=Array.from(items||[]);if(!list.length)return;
  photoGate.current=true;PB(true);
  try{let next=[...photos];for(const file of list){
   if(next.length>=MAX_PHOTOS){notify('До 5 фото за сообщение',true);break}
   try{const prepared=await preparePhoto(file);if(next.reduce((n,f)=>n+f.size,0)+prepared.size>MAX_TOTAL){notify('Общий размер фотографий больше 30 МБ',true);continue}next.push(prepared)}catch(e){notify(e.message,true)}
  }P(next)}finally{photoGate.current=false;PB(false)}
 };
 const submit=()=>run(async()=>{
  SE('');
  if(!ready||photoGate.current||photoBusy||!body.trim()&&!photos.length&&!refs.length&&!editing?.photo_ids.length)return;
  const selected=refs.filter(r=>body.includes(labelRef(r))).map(({kind,id})=>({kind,id}));
  if(!body.trim()&&!photos.length&&!selected.length&&!editing?.photo_ids.length)return;
  let row;
  const text=discussionText(body);
  try{
   if(editing)row=await call('/'+editing.id,'PATCH',{version:editing.version,body:text,refs:selected});
   else {const payload={body:text,refs:selected,reply_to_id:reply?.id||null,request_key:requestKey.current};if(!photos.length)row=await call('/text','POST',payload);else{const fd=new FormData();fd.append('payload',JSON.stringify(payload));photos.forEach(file=>fd.append('photos',file));row=await call('','POST',fd)}}
  }catch(e){SE((e.message||'Не удалось отправить')+(e.status?' · HTTP '+e.status:'')+'. Текст и вложения остались в редакторе. Повторная отправка не создаст дубль.');throw e}
  reset();Query('');pendingFocus.current=row.id;F(row.id);await refresh(row);
 });
 const pin=row=>run(async()=>refresh(await call('/'+row.id+'/pin','PATCH',{version:row.version,pinned:!row.pinned})));
 const remove=async row=>{if(!await confirmDialog({title:'Удалить комментарий',message:'В обсуждении останется отметка об удалении. История сохранится.',confirmLabel:'Удалить',color:'red'}))return;run(async()=>refresh(await call('/'+row.id+'?version='+row.version,'DELETE')))};
 const loadOlder=()=>run(async()=>{const data=await call('?before='+next+'&q='+encodeURIComponent(term));O(old=>[...old,...data.items]);C(data.next_before)});
 const react=(row,kind,enabled)=>run(async()=>refresh(await call('/'+row.id+'/reaction','PUT',{kind,enabled})));
 const subscription=()=>run(async()=>{await call('/subscription','PUT',{enabled:!q.data?.subscribed});await refresh()});
 const read=()=>run(async()=>{const through=Math.max(0,...(q.data?.items||[]).map(r=>r.id));if(through){await call('/read','POST',{through});await qc.invalidateQueries({queryKey:['inbox']});await qc.invalidateQueries({queryKey:['orders']});await refresh()}});
 const copy=async row=>{const url=new URL(location.origin+location.pathname);url.searchParams.set('order',orderId);url.searchParams.set('comment',row.id);if(partId)url.searchParams.set('part',partId);try{await navigator.clipboard.writeText(url.href);notify('Ссылка скопирована')}catch{Link(url.href)}};
 useScopedEscape(!!gallery,'discussion-gallery',()=>G(null));
 useScopedEscape(!!link,'discussion-link-dialog',()=>Link(''));
 const movePhoto=delta=>G(g=>g&&({...g,index:(g.index+delta+g.ids.length)%g.ids.length}));
 useEffect(()=>{if(!gallery)return;const handler=e=>{if(e.key==='ArrowLeft')movePhoto(-1);if(e.key==='ArrowRight')movePhoto(1)};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler)},[!!gallery]);
 const keyDown=e=>{if(e.nativeEvent?.isComposing)return;if(suggest&&matches.length&&['ArrowDown','ArrowUp','Enter'].includes(e.key)&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();if(e.key==='Enter')pick(matches[Math.min(choice,matches.length-1)]);else CH(v=>(v+(e.key==='ArrowDown'?1:-1)+matches.length)%matches.length);return}if(e.key==='Escape'&&suggest){e.stopPropagation();S(null)}if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();submit()}};
 return <Stack className="discussion" gap="md">
  <Group justify="space-between"><Box><Title order={4}>{partId?'Обсуждение закупки':'Обсуждение заявки'}</Title><Text size="xs" c="dimmed">Внутренние сообщения сотрудников · не печатаются для клиента</Text></Box><Group gap={5}>{q.data?.unread>0&&<Button size="xs" variant="light" disabled={busy||!!term} onClick={read}>Прочитать ({q.data.unread})</Button>}{q.data&&<Button size="xs" variant="default" disabled={busy} onClick={subscription}>{q.data.subscribed?'Отписаться':'Подписаться'}</Button>}</Group></Group>
  <TextInput aria-label="Поиск по обсуждению" placeholder="Поиск по сообщениям" value={query} onChange={e=>Query(e.currentTarget.value)} />
  <Paper withBorder p="md" className="discussion-composer" ref={composer} onDragOver={e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault()}} onDrop={e=>{if(e.dataTransfer.files.length){e.preventDefault();if(!busy)addPhotos(e.dataTransfer.files)}}}>
   <Stack gap="sm"><Group justify="space-between"><Text fw={650} size="sm">{editing?'Редактирование':reply?'Ответ сотруднику':'Новое сообщение'}</Text><Button size="compact-xs" variant="subtle" disabled={!body.trim()||busy} onClick={()=>SP(v=>!v)}>{showPreview?'Вернуться к тексту':'Предпросмотр'}</Button></Group>
    {(reply||editing)&&<Group className="discussion-reply-draft" justify="space-between" wrap="nowrap"><Box miw={0}><Text size="xs" fw={650}>{editing?'Редактирование комментария':'Ответ: '+reply.author}</Text>{reply&&<Text size="xs" lineClamp={2}>{reply.body||'Фотография / ссылка'}</Text>}</Box><HintIcon disabled={busy} variant="subtle" color="gray" aria-label="Отменить ответ или редактирование" onClick={()=>editing?reset():RP(null)}><IconX size={17}/></HintIcon></Group>}
    <Group gap={4} className="discussion-toolbar">
     {[[IconBold,'Жирный',()=>replaceSelection('**','**','текст')],[IconItalic,'Курсив',()=>replaceSelection('*','*','текст')],[IconStrikethrough,'Зачёркнутый',()=>replaceSelection('~~','~~','текст')],[IconQuote,'Цитата',()=>replaceSelection('\n> ','','цитата')],[IconList,'Список',()=>replaceSelection('\n- ','','пункт')],[IconAt,'Упомянуть сотрудника',()=>marker('@')],...(partId?[]:[[IconHash,'Указать услугу',()=>marker('#')]]),[IconPhoto,'Прикрепить фото',()=>fileInput.current?.click()],[IconCamera,'Снять фото',()=>cameraInput.current?.click()]].map(([Icon,title,click])=><Tooltip key={title} label={title}><ActionIcon variant="subtle" color="gray" size="lg" aria-label={title} onMouseDown={e=>e.preventDefault()} onClick={click} disabled={!ready||busy||photoBusy||(editing&&['Прикрепить фото','Снять фото'].includes(title))}><Icon size={18}/></ActionIcon></Tooltip>)}
    </Group>
    <input ref={fileInput} type="file" accept={photoInputTypes} multiple hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/><input ref={cameraInput} type="file" accept={photoInputTypes} capture="environment" hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/>
    {showPreview&&<Box className="discussion-markdown discussion-live-preview"><SafeCommentText key={body} body={body}/></Box>}
    <Textarea ref={editor} aria-label="Текст комментария" placeholder={partId?'Напишите сообщение… @сотрудник':'Напишите сообщение… @сотрудник, #услуга'} value={body} onChange={e=>change(e.currentTarget.value)} onKeyDown={keyDown} onPaste={e=>{const files=Array.from(e.clipboardData.files);if(files.length&&!busy&&!editing){e.preventDefault();addPhotos(files)}}} autosize minRows={3} maxRows={10} maxLength={12000} disabled={!ready||busy}/>
    {suggest&&<Paper withBorder p="xs" className="discussion-suggestions"><Group justify="space-between" gap={4}><Text size="xs" c="dimmed">{suggest.kind==='staff'?'Все сотрудники':'Услуги и позиции прайса этой категории'}</Text><HintIcon aria-label="Закрыть подсказки" variant="subtle" color="gray" onClick={()=>S(null)}><IconX size={15}/></HintIcon></Group>{waiting||choices.isFetching?<Loader size="xs"/>:choices.isError?<Text size="xs" c="red">Не удалось загрузить варианты</Text>:matches.length?matches.map((r,i)=><UnstyledButton key={refKey(r)} className="discussion-choice" data-active={i===choice||undefined} onMouseDown={e=>e.preventDefault()} onClick={()=>pick(r)}><Group wrap="nowrap" gap="xs">{r.kind==='staff'&&<StaffAvatar person={{id:r.id,name:r.label,avatar_version:r.avatar_version}} size={30}/>}<Box miw={0}><Text size="sm" fw={550}>{labelRef(r)}</Text>{r.position&&<Text size="xs" c="dimmed">{r.position}</Text>}{r.kind==='staff'&&(!r.active||!r.can_open)&&<Text size="xs" c="dimmed">{!r.active?'Вход отключён':'Нет доступа к этой заявке'}</Text>}{r.price!=null&&<Text size="xs" c="dimmed">{rub(r.price)}{r.model?' · '+r.model:''}</Text>}</Box></Group></UnstyledButton>):<Text size="xs" c="dimmed">Совпадений нет. Уточните название.</Text>}</Paper>}
    {!!refs.length&&<Group gap={5}>{refs.filter(r=>body.includes(labelRef(r))).map(r=><ReferenceChip key={refKey(r)} r={r} remove={()=>{R(old=>old.filter(x=>refKey(x)!==refKey(r)));B(old=>old.replace(labelRef(r),r.label))}}/>)}</Group>}
    {photoBusy&&<Group gap={5}><Loader size="xs"/><Text size="xs" c="dimmed">Подготовка фотографий…</Text></Group>}{!!photos.length&&<Group gap="xs">{photos.map((file,i)=><PhotoPreview key={i+':'+file.name+':'+file.lastModified} file={file} remove={()=>{if(!photoBusy&&!busy)P(old=>old.filter((_,j)=>j!==i))}}/>)}</Group>}
    {editing?.photo_ids.length>0&&<Text size="xs" c="dimmed">При редактировании исходные фотографии сохраняются. Новые фото можно отправить ответом.</Text>}
    {sendError&&<Alert color="red" title="Не удалось подтвердить сохранение" withCloseButton onClose={()=>SE('')}>{sendError}</Alert>}
    <Group justify="space-between"><Text size="xs" c={storageError?'orange':'dimmed'}>{storageError?'Черновик не сохранён в браузере':dirty&&saved?'Черновик сохранён на этом устройстве':'Ctrl+Enter · до 5 фото'}</Text><Group gap="xs">{dirty&&<Button variant="subtle" color="gray" disabled={busy} size="xs" onClick={async()=>{if(await confirmDialog('Очистить черновик комментария?'))reset()}}>Отмена</Button>}<Button leftSection={<IconSend size={16}/>} onClick={submit} loading={busy} disabled={!ready||photoBusy||!body.trim()&&!photos.length&&!editing?.photo_ids.length}>{editing?'Сохранить':'Отправить'}</Button></Group></Group>
   </Stack>
  </Paper>
  <Load query={q}>{data=><Stack gap="xs">
   {!term&&!!data.pinned.length&&<Paper p="sm" withBorder className="discussion-pinned"><Group gap={6}><IconPin size={16}/><Text size="sm" fw={650}>Закреплённые</Text></Group>{data.pinned.map(r=><UnstyledButton key={r.id} className="discussion-choice" onClick={()=>jump(r.id)}><Text size="xs" fw={600}>{r.author}</Text><Text size="sm" lineClamp={2}>{r.body||'Фотография / ссылка'}</Text></UnstyledButton>)}</Paper>}
   {!rows.length?<Text size="sm" c="dimmed" ta="center" py="xl">{term?'Сообщений не найдено':'Пока нет сообщений. Начните обсуждение.'}</Text>:rows.map(row=><CommentCard key={row.id} row={row} onReply={startReply} onEdit={startEdit} onPin={pin} onDelete={remove} onJump={jump} onReact={react} onCopy={copy} photoUrl={photoUrl} onGallery={(r,id)=>G({cid:r.id,ids:r.photo_ids,index:r.photo_ids.indexOf(id)})} busy={busy} own={row.author_id===uid}/>)}
   {next&&<Button variant="default" loading={busy} onClick={loadOlder}>Показать предыдущие сообщения</Button>}
  </Stack>}</Load>
  <Modal opened={!!gallery} onClose={()=>G(null)} closeOnEscape={false} classNames={{content:'discussion-gallery'}} title={gallery?'Фото '+(gallery.index+1)+' из '+gallery.ids.length:'Фото'} size="xl" centered zIndex={850}>{gallery&&<Stack><Image src={photoUrl(gallery.cid,gallery.ids[gallery.index])} fit="contain" mah="70dvh" alt="Фото из комментария"/><Group justify="space-between"><HintIcon aria-label="Предыдущее фото" onClick={()=>movePhoto(-1)} disabled={gallery.ids.length<2}><IconChevronLeft/></HintIcon><Anchor href={photoUrl(gallery.cid,gallery.ids[gallery.index])} target="_blank" rel="noopener noreferrer">Открыть оригинал</Anchor><HintIcon aria-label="Следующее фото" onClick={()=>movePhoto(1)} disabled={gallery.ids.length<2}><IconChevronRight/></HintIcon></Group></Stack>}</Modal>
  <Modal opened={!!link} onClose={()=>Link('')} closeOnEscape={false} classNames={{content:'discussion-link-dialog'}} title="Ссылка на сообщение" zIndex={850}><TextInput readOnly value={link} onFocus={e=>e.currentTarget.select()}/><Text size="xs" mt="xs">Скопируйте ссылку. Она откроется только у сотрудника с доступом.</Text></Modal>
 </Stack>;
}

export function PartDiscussion({orderId,partId,initialFocus}){
 const [opened,O]=useState(!!initialFocus),[dirty,D]=useState(false);
 const close=async()=>{if(!dirty||await confirmDialog('Закрыть обсуждение без сохранения черновика?'))O(false)};
 useScopedEscape(opened,'purchase-discussion-dialog',close);
 return <><Button type="button" variant="default" size="xs" onClick={()=>O(true)}>Обсуждение закупки</Button><Modal opened={opened} onClose={close} closeOnEscape={false} classNames={{content:'purchase-discussion-dialog'}} title="Обсуждение закупки" size="xl" zIndex={800} closeOnClickOutside={false}>{opened&&<Discussion orderId={orderId} partId={partId} active initialFocus={initialFocus} onDraftChange={D}/>}</Modal></>;
}
