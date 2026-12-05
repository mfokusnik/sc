import React,{useEffect,useMemo,useRef,useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {ActionIcon,Alert,Anchor,Avatar,Badge,Box,Button,Group,Image,Loader,Menu,Paper,Popover,Stack,Text,Textarea,Title,Tooltip,UnstyledButton} from '@mantine/core';
import {IconAt,IconHash,IconBold,IconItalic,IconStrikethrough,IconQuote,IconList,IconPhoto,IconCamera,IconSend,IconX,IconArrowBackUp,IconPin,IconDots,IconPencil,IconTrash} from '@tabler/icons-react';
import {useDebouncedValue} from '@mantine/hooks';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {api,dateTime,rub} from './api.js';
import {Load,notify} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';

const token=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
const labelRef=r=>(r.kind==='staff'?'@':'#')+r.label;
const refKey=r=>r.kind+':'+r.id;
const MAX_PHOTOS=5, MAX_SIZE=10*1024*1024, MAX_TOTAL=30*1024*1024;
const accepted=['image/jpeg','image/png','image/webp'];
const photoUrl=id=>'/api/attachments/'+id;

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
const markdownComponents={img:({alt})=><Text component="span" c="dimmed">[Изображение: {alt||'внешнее'}]</Text>,a:({href,children})=><Anchor href={href} target="_blank" rel="noopener noreferrer">{children}</Anchor>};
function PhotoPreview({file,remove}){
 const [url,U]=useState('');
 useEffect(()=>{const value=URL.createObjectURL(file);U(value);return()=>URL.revokeObjectURL(value)},[file]);
 return <Box className="discussion-preview">{url&&<Image src={url} alt={file.name||'Фото'} h={82} w={96} fit="cover" radius="sm"/>}<ActionIcon aria-label="Убрать фото" size="sm" variant="filled" color="dark" onClick={remove} className="discussion-remove-photo"><IconX size={13}/></ActionIcon></Box>;
}
function ReferenceChip({r,remove}){
 const label=labelRef(r);
 if(r.kind==='service'&&!remove)return <Popover withinPortal zIndex={450} position="bottom" width={260} withArrow><Popover.Target><UnstyledButton className="discussion-service-link" aria-label={'Услуга: '+r.label}><Badge variant="light" color="teal" tt="none" size="lg" className="discussion-ref">{label}</Badge></UnstyledButton></Popover.Target><Popover.Dropdown><Stack gap={5}><Text size="xs" c="dimmed">Ссылка на позицию прайса</Text><Text fw={650} size="sm">{r.label}</Text>{r.model&&<Text size="xs" c="dimmed">Модель: {r.model}</Text>}<Text fw={650}>{rub(r.price)}</Text><Text size="xs" c="dimmed">Цена на момент добавления ссылки. Смета не изменена.</Text></Stack></Popover.Dropdown></Popover>;
 return <Badge variant="light" color={r.kind==='staff'?'blue':'teal'} tt="none" size="lg" className="discussion-ref" title={r.kind==='service'&&r.price!=null?label+' · '+rub(r.price)+' (на момент ссылки)':label} rightSection={remove&&<ActionIcon size="xs" variant="transparent" aria-label={'Убрать '+label} onClick={remove}><IconX size={12}/></ActionIcon>}>{label}{r.kind==='service'&&r.price!=null?' · '+rub(r.price):''}</Badge>;
}
function CommentCard({row,onReply,onEdit,onPin,onDelete,onJump,busy}){
 return <article id={'comment-'+row.id} className="discussion-comment" tabIndex={-1}>
  <Group align="start" gap="sm" wrap="nowrap">
   <Avatar radius="xl" size="md" color="teal">{row.author.split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase()}</Avatar>
   <Box flex={1} miw={0}>
    <Group justify="space-between" align="start" wrap="nowrap" gap={4}>
     <Box miw={0}><Group gap={6}><Text size="sm" fw={650}>{row.author}</Text>{row.pinned&&<Badge color="gray" variant="light" tt="none" leftSection={<IconPin size={11}/>}>Закреплено</Badge>}</Group><Text size="xs" c="dimmed">{dateTime(row.created_at)}{row.edited_at?' · изменён':''}</Text></Box>
     {!row.deleted_at&&<Menu withinPortal zIndex={450} position="bottom-end"><Menu.Target><ActionIcon variant="subtle" color="gray" aria-label="Действия с комментарием" disabled={busy}><IconDots size={19}/></ActionIcon></Menu.Target><Menu.Dropdown><Menu.Item leftSection={<IconArrowBackUp size={15}/>} onClick={()=>onReply(row)}>Ответить</Menu.Item><Menu.Item leftSection={<IconPin size={15}/>} onClick={()=>onPin(row)}>{row.pinned?'Открепить':'Закрепить'}</Menu.Item>{row.can_edit&&<><Menu.Divider/><Menu.Item leftSection={<IconPencil size={15}/>} onClick={()=>onEdit(row)}>Редактировать</Menu.Item><Menu.Item color="red" leftSection={<IconTrash size={15}/>} onClick={()=>onDelete(row)}>Удалить</Menu.Item></>}</Menu.Dropdown></Menu>}
    </Group>
    {row.deleted_at?<Text c="dimmed" size="sm" mt="xs" fs="italic">Комментарий удалён</Text>:<>
     {row.reply&&<UnstyledButton className="discussion-quote" onClick={()=>onJump(row.reply.id)}><Text size="xs" fw={650}>{row.reply.author}</Text><Text size="xs" c="dimmed" lineClamp={2}>{row.reply.excerpt}</Text></UnstyledButton>}
     {row.body&&<Box className="discussion-markdown"><ReactMarkdown remarkPlugins={[strikePlugin]} components={markdownComponents}>{row.body}</ReactMarkdown></Box>}
     {!!row.refs.length&&<Group gap={5} mt="xs">{row.refs.map(r=><ReferenceChip key={refKey(r)} r={r}/>)}</Group>}
     {!!row.photo_ids.length&&<Group gap="xs" mt="sm" className="discussion-photos">{row.photo_ids.map(id=><Anchor key={id} href={photoUrl(id)} target="_blank" rel="noopener noreferrer" aria-label={'Открыть фотографию '+id}><Image src={photoUrl(id)} alt="Фото из комментария" loading="lazy" w={124} h={100} fit="cover" radius="sm"/></Anchor>)}</Group>}
     <Button variant="subtle" color="gray" size="compact-xs" mt={5} leftSection={<IconArrowBackUp size={14}/>} onClick={()=>onReply(row)} disabled={busy}>Ответить</Button>
    </>}
   </Box>
  </Group>
 </article>;
}
export function Discussion({orderId,active,initialFocus,onDraftChange}){
 const qc=useQueryClient(),path='/orders/'+orderId+'/discussion';
 const [body,B]=useState(''),[refs,R]=useState([]),[photos,P]=useState([]),[reply,RP]=useState(null),[editing,E]=useState(null),[busy,BS]=useState(false),[older,O]=useState([]),[cursor,C]=useState(undefined),[focus,F]=useState(initialFocus||0),[suggest,S]=useState(null),[choice,CH]=useState(0);
 const editor=useRef(null),fileInput=useRef(null),cameraInput=useRef(null),composer=useRef(null),requestKey=useRef(token()),gate=useRef(false),pendingFocus=useRef(initialFocus||0);
 const dirty=!!(body.trim()||refs.length||photos.length||reply||editing);
 useEffect(()=>{onDraftChange?.(dirty)},[dirty,onDraftChange]);
 useEffect(()=>()=>onDraftChange?.(false),[onDraftChange]);
 const q=useQuery({queryKey:['discussion',orderId,focus],queryFn:({signal})=>api(path+'?focus='+focus,'GET',undefined,signal),enabled:active,refetchInterval:active?15000:false});
 const [search]=useDebouncedValue(suggest?.term||'',180);
 const choices=useQuery({queryKey:['discussion-refs',orderId,suggest?.kind,search],queryFn:({signal})=>api(path+'/references?kind='+suggest.kind+'&q='+encodeURIComponent(search),'GET',undefined,signal),enabled:active&&!!suggest});
 const waiting=!!suggest&&search!==suggest.term;
 const matches=waiting?[]:choices.data||[];
 const rows=useMemo(()=>Array.from(new Map([...older,...(q.data?.items||[])].map(r=>[r.id,r])).values()).sort((a,b)=>b.id-a.id),[older,q.data]);
 const next=cursor===undefined?q.data?.next_before:cursor;
 useEffect(()=>{if(active&&pendingFocus.current&&rows.some(r=>r.id===pendingFocus.current)){const id=pendingFocus.current;pendingFocus.current=0;requestAnimationFrame(()=>{const element=document.getElementById('comment-'+id);element?.scrollIntoView({block:'center'});element?.focus({preventScroll:true})})}},[rows,active]);
 const jump=id=>{pendingFocus.current=id;if(rows.some(r=>r.id===id)){const element=document.getElementById('comment-'+id);element?.scrollIntoView({block:'center'});element?.focus({preventScroll:true});pendingFocus.current=0}else F(id)};
 const run=async fn=>{if(gate.current)return;gate.current=true;BS(true);try{await fn()}catch(e){notify(e.message,true,e.status);if(e.status===409)await qc.invalidateQueries({queryKey:['discussion',orderId]})}finally{gate.current=false;BS(false)}};
 const refresh=async row=>{if(row)O(old=>old.map(x=>x.id===row.id?row:x));await Promise.all([qc.invalidateQueries({queryKey:['discussion',orderId]}),qc.invalidateQueries({queryKey:['inbox']}),qc.invalidateQueries({queryKey:['order',orderId]})])};
 const reset=()=>{B('');R([]);P([]);RP(null);E(null);S(null);requestKey.current=token()};
 const switchDraft=async()=>!dirty||await confirmDialog({title:'Черновик комментария',message:'Заменить текущий несохранённый текст?',confirmLabel:'Заменить',color:'orange'});
 const startReply=async row=>{if(editing&&!await switchDraft())return;if(editing)reset();RP(row);composer.current?.scrollIntoView({block:'nearest'});editor.current?.focus()};
 const startEdit=async row=>{if(!await switchDraft())return;reset();B(row.body);R(row.refs);E(row);composer.current?.scrollIntoView({block:'nearest'});editor.current?.focus()};
 const detect=(value,pos)=>{
  const left=value.slice(0,pos),m=left.match(/(?:^|\s)([@#])([^@#\n]{0,80})$/);
  if(!m){S(null);return}
  const marker=m[1],term=m[2],kind=marker==='@'?'staff':'service',start=pos-term.length-1;
  if(refs.some(r=>r.kind===kind&&term.startsWith(r.label+' '))){S(null);return}
  S({kind,term:term.trim(),start,end:pos});CH(0);
 };
 const change=value=>{B(value);detect(value,editor.current?.selectionStart??value.length)};
 const replaceSelection=(before,after='',fallback='')=>{
  const el=editor.current,start=el?.selectionStart??body.length,end=el?.selectionEnd??start,selected=body.slice(start,end)||fallback;
  const value=body.slice(0,start)+before+selected+after+body.slice(end);
  if(value.length>12000)return;
  B(value);S(null);requestAnimationFrame(()=>{el?.focus();el?.setSelectionRange(start+before.length,start+before.length+selected.length)});
 };
 const marker=char=>{const el=editor.current,start=el?.selectionStart??body.length,end=el?.selectionEnd??start,space=start&&!/\s/.test(body[start-1])?' ':'',value=body.slice(0,start)+space+char+body.slice(end),pos=start+space.length+1;B(value);detect(value,pos);requestAnimationFrame(()=>{el?.focus();el?.setSelectionRange(pos,pos)})};
 const pick=r=>{if(!suggest||waiting)return;if(refs.length>=20&&!refs.some(x=>refKey(x)===refKey(r))){notify('Не более 20 ссылок в комментарии',true);return}const insertion=labelRef(r)+' ',value=body.slice(0,suggest.start)+insertion+body.slice(suggest.end),pos=suggest.start+insertion.length;if(value.length>12000)return;B(value);R(old=>old.some(x=>refKey(x)===refKey(r))?old:[...old,r]);S(null);requestAnimationFrame(()=>{editor.current?.focus();editor.current?.setSelectionRange(pos,pos)})};
 const addPhotos=items=>{
  if(editing){notify('Добавьте новые фотографии отдельным ответом',true);return}
  const list=Array.from(items||[]);let next=[...photos];
  for(const file of list){if(!accepted.includes(file.type)||file.size>MAX_SIZE||next.length>=MAX_PHOTOS||next.reduce((n,f)=>n+f.size,0)+file.size>MAX_TOTAL){notify('До 5 фото JPEG, PNG или WebP: 10 МБ на файл, 30 МБ всего',true);continue}next.push(file)}
  P(next);
 };
 const submit=()=>run(async()=>{
  if(!body.trim()&&!photos.length&&!refs.length&&!editing?.photo_ids.length)return;
  const selected=refs.filter(r=>body.includes(labelRef(r))).map(({kind,id})=>({kind,id}));
  if(!body.trim()&&!photos.length&&!selected.length&&!editing?.photo_ids.length)return;
  let row;
  if(editing)row=await api(path+'/'+editing.id,'PATCH',{version:editing.version,body,refs:selected});
  else {const fd=new FormData();fd.append('payload',JSON.stringify({body,refs:selected,reply_to_id:reply?.id||null,request_key:requestKey.current}));photos.forEach(file=>fd.append('photos',file));row=await api(path,'POST',fd)}
  reset();await refresh(row);F(row.id);pendingFocus.current=row.id;
 });
 const pin=row=>run(async()=>refresh(await api(path+'/'+row.id+'/pin','PATCH',{version:row.version,pinned:!row.pinned})));
 const remove=async row=>{if(!await confirmDialog({title:'Удалить комментарий',message:'В обсуждении останется отметка об удалении. История сохранится.',confirmLabel:'Удалить',color:'red'}))return;run(async()=>refresh(await api(path+'/'+row.id+'?version='+row.version,'DELETE')))};
 const loadOlder=()=>run(async()=>{const data=await api(path+'?before='+next);O(old=>[...old,...data.items]);C(data.next_before)});
 const keyDown=e=>{if(suggest&&matches.length&&['ArrowDown','ArrowUp','Enter'].includes(e.key)&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey){e.preventDefault();if(e.key==='Enter')pick(matches[Math.min(choice,matches.length-1)]);else CH(v=>(v+(e.key==='ArrowDown'?1:-1)+matches.length)%matches.length);return}if(e.key==='Escape'&&suggest){e.stopPropagation();S(null)}if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();submit()}};
 return <Stack className="discussion" gap="md">
  <Group justify="space-between"><Box><Title order={4}>Обсуждение заявки</Title><Text size="xs" c="dimmed">Внутренние сообщения сотрудников · не печатаются для клиента</Text></Box></Group>
  <Paper withBorder p="sm" className="discussion-composer" ref={composer} onDragOver={e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault()}} onDrop={e=>{if(e.dataTransfer.files.length){e.preventDefault();if(!busy)addPhotos(e.dataTransfer.files)}}}>
   <Stack gap="xs">
    {(reply||editing)&&<Group className="discussion-reply-draft" justify="space-between" wrap="nowrap"><Box miw={0}><Text size="xs" fw={650}>{editing?'Редактирование комментария':'Ответ: '+reply.author}</Text>{reply&&<Text size="xs" lineClamp={2}>{reply.body||'Фотография / ссылка'}</Text>}</Box><ActionIcon disabled={busy} variant="subtle" color="gray" aria-label="Отменить ответ или редактирование" onClick={()=>editing?reset():RP(null)}><IconX size={17}/></ActionIcon></Group>}
    <Group gap={4} className="discussion-toolbar">
     {[[IconBold,'Жирный',()=>replaceSelection('**','**','текст')],[IconItalic,'Курсив',()=>replaceSelection('*','*','текст')],[IconStrikethrough,'Зачёркнутый',()=>replaceSelection('~~','~~','текст')],[IconQuote,'Цитата',()=>replaceSelection('\n> ','','цитата')],[IconList,'Список',()=>replaceSelection('\n- ','','пункт')],[IconAt,'Упомянуть сотрудника',()=>marker('@')],[IconHash,'Указать услугу',()=>marker('#')],[IconPhoto,'Прикрепить фото',()=>fileInput.current?.click()],[IconCamera,'Снять фото',()=>cameraInput.current?.click()]].map(([Icon,title,click])=><Tooltip key={title} label={title}><ActionIcon variant="subtle" color="gray" size="lg" aria-label={title} onClick={click} disabled={busy||(editing&&['Прикрепить фото','Снять фото'].includes(title))}><Icon size={18}/></ActionIcon></Tooltip>)}
    </Group>
    <input ref={fileInput} type="file" accept="image/jpeg,image/png,image/webp" multiple hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/><input ref={cameraInput} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" hidden onChange={e=>{addPhotos(e.currentTarget.files);e.currentTarget.value=''}}/>
    <Textarea ref={editor} aria-label="Текст комментария" placeholder="Напишите сообщение… @сотрудник, #услуга" value={body} onChange={e=>change(e.currentTarget.value)} onKeyDown={keyDown} onPaste={e=>{const files=Array.from(e.clipboardData.files);if(files.length&&!busy&&!editing){e.preventDefault();addPhotos(files)}}} autosize minRows={3} maxRows={10} maxLength={12000} disabled={busy}/>
    {suggest&&<Paper withBorder p="xs" className="discussion-suggestions"><Group justify="space-between" gap={4}><Text size="xs" c="dimmed">{suggest.kind==='staff'?'Сотрудники с доступом к заявкам':'Услуги и позиции прайса этой категории'}</Text><ActionIcon aria-label="Закрыть подсказки" variant="subtle" color="gray" onClick={()=>S(null)}><IconX size={15}/></ActionIcon></Group>{waiting||choices.isFetching?<Loader size="xs"/>:choices.isError?<Text size="xs" c="red">Не удалось загрузить варианты</Text>:matches.length?matches.map((r,i)=><UnstyledButton key={refKey(r)} className="discussion-choice" data-active={i===choice||undefined} onMouseDown={e=>e.preventDefault()} onClick={()=>pick(r)}><Text size="sm" fw={500}>{labelRef(r)}</Text>{r.price!=null&&<Text size="xs" c="dimmed">{rub(r.price)}{r.model?' · '+r.model:''}</Text>}</UnstyledButton>):<Text size="xs" c="dimmed">Совпадений нет. Уточните название.</Text>}</Paper>}
    {!!refs.length&&<Group gap={5}>{refs.filter(r=>body.includes(labelRef(r))).map(r=><ReferenceChip key={refKey(r)} r={r} remove={()=>{R(old=>old.filter(x=>refKey(x)!==refKey(r)));B(old=>old.replace(labelRef(r),r.label))}}/>)}</Group>}
    {!!photos.length&&<Group gap="xs">{photos.map((file,i)=><PhotoPreview key={i+':'+file.name+':'+file.lastModified} file={file} remove={()=>P(old=>old.filter((_,j)=>j!==i))}/>)}</Group>}
    {editing?.photo_ids.length>0&&<Text size="xs" c="dimmed">При редактировании исходные фотографии сохраняются. Новые фото можно отправить ответом.</Text>}
    <Group justify="space-between"><Text size="xs" c="dimmed">Ctrl+Enter · до 5 фото · Markdown</Text><Group gap="xs">{dirty&&<Button variant="subtle" color="gray" disabled={busy} size="xs" onClick={async()=>{if(await confirmDialog('Очистить черновик комментария?'))reset()}}>Отмена</Button>}<Button leftSection={<IconSend size={16}/>} onClick={submit} loading={busy} disabled={!body.trim()&&!photos.length&&!editing?.photo_ids.length}>{editing?'Сохранить':'Отправить'}</Button></Group></Group>
   </Stack>
  </Paper>
  <Load query={q}>{data=><Stack gap="xs">
   {!!data.pinned.length&&<Paper p="sm" withBorder className="discussion-pinned"><Group gap={6}><IconPin size={16}/><Text size="sm" fw={650}>Закреплённые</Text></Group>{data.pinned.map(r=><UnstyledButton key={r.id} className="discussion-choice" onClick={()=>jump(r.id)}><Text size="xs" fw={600}>{r.author}</Text><Text size="sm" lineClamp={2}>{r.body||'Фотография / ссылка'}</Text></UnstyledButton>)}</Paper>}
   {!rows.length?<Text size="sm" c="dimmed" ta="center" py="xl">Пока нет сообщений. Начните обсуждение.</Text>:rows.map(row=><CommentCard key={row.id} row={row} onReply={startReply} onEdit={startEdit} onPin={pin} onDelete={remove} onJump={jump} busy={busy}/>)}
   {next&&<Button variant="default" loading={busy} onClick={loadOlder}>Показать предыдущие сообщения</Button>}
  </Stack>}</Load>
 </Stack>;
}
