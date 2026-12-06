import {HintIcon} from './ui-actions.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {ActionIcon,Badge,Box,Button,Group,Modal,Paper,SegmentedControl,Stack,Text,Textarea,TextInput,Title,Tooltip,UnstyledButton} from '@mantine/core';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {IconBookmark,IconBookmarkFilled,IconNotebook,IconPlus,IconSearch,IconX,IconTrash,IconPin,IconCheck,IconArrowUpRight,IconAt,IconHash} from '@tabler/icons-react';
import {useQueryClient} from '@tanstack/react-query';
import {api,dateTime,rub,number} from './api.js';
import {Load,Status,notify,useData} from './shared.jsx';
import {confirmDialog,useScopedEscape} from './dialogs.jsx';

const refKey=r=>r.kind+':'+r.id;
const kindNames={order:'Техника и заявки',client:'Клиенты',staff:'Сотрудники',service:'Услуги',part:'Запчасти'};
const empty=()=>({title:'',body:'',refs:[],pinned:false,done:false});
function usePrivateData(kind,enabled=true){
 const qc=useQueryClient(),uid=qc.getQueryData(['session'])?.user?.id;
 return useData(['personal-'+kind,uid],'/personal/'+kind,enabled&&!!uid);
}
export function BookmarkToggle({orderId,compact=false}){
 const q=usePrivateData('bookmarks'),qc=useQueryClient(),[busy,B]=useState(false),gate=useRef(false);
 const saved=q.data?.some(r=>r.id===orderId),label=saved?'Убрать из закладок':'Добавить в закладки';
 const change=async e=>{e.stopPropagation();if(gate.current||!q.data)return;gate.current=true;B(true);try{
  const result=await api('/personal/bookmarks/'+orderId,saved?'DELETE':'PUT');
  qc.setQueryData(['personal-bookmarks',qc.getQueryData(['session'])?.user?.id],old=>saved?(old||[]).filter(r=>r.id!==orderId):[result,...(old||[]).filter(r=>r.id!==orderId)]);
  await qc.invalidateQueries({queryKey:['personal-bookmarks']});
 }catch(e){notify(e.message,true,e.status)}finally{gate.current=false;B(false)}};
 const Icon=saved?IconBookmarkFilled:IconBookmark;
 return <Tooltip label={label}><ActionIcon type="button" aria-label={label} aria-pressed={!!saved} color={saved?'teal':'gray'} variant={saved?'light':'subtle'} size={compact?'sm':'lg'} disabled={!q.data||busy} onClick={change}><Icon size={compact?16:20}/></ActionIcon></Tooltip>;
}
function RefCard({r,onOpen,onRemove,meta}){
 const navigable=!r.unavailable&&['order','client','part'].includes(r.kind);
 return <Paper withBorder p={8} className="personal-reference">
  <Group wrap="nowrap" gap={8} align="start">
   <Box flex={1} miw={0}>
    <Text size="xs" c="dimmed">{kindNames[r.kind]}</Text>
    {navigable?<UnstyledButton className="personal-ref-link" onClick={()=>onOpen?.(r)}><Group gap={4} wrap="nowrap"><Text size="sm" fw={600} className="personal-wrap">{r.label}</Text><IconArrowUpRight size={14}/></Group></UnstyledButton>:<Text size="sm" fw={600} className="personal-wrap">{r.label}</Text>}
    <Group gap={5}>{r.kind==='order'&&r.status&&<Status value={r.status} labels={meta?.statuses||{}}/>}{r.kind==='order'&&r.archived&&<Badge color="gray" variant="light" size="xs">Архив</Badge>}{r.kind==='part'&&r.status&&<Status value={r.status} labels={meta?.part_statuses||{}}/>}{r.kind==='service'&&r.price!=null&&<Text size="xs" c="dimmed">{r.model?r.model+' · ':''}{rub(r.price)}</Text>}{r.active===false&&<Badge color="gray" variant="light" size="xs">Неактивен</Badge>}</Group>
   </Box>
   {onRemove&&<HintIcon aria-label={'Убрать ссылку '+r.label} variant="subtle" color="gray" onClick={()=>onRemove(r)}><IconX size={16}/></HintIcon>}
  </Group>
 </Paper>;
}
export function PersonalDesk({initialTab='bookmarks',initialRef,has,meta,onClose,onOpen,onDirty}){
 const mobile=useMediaQuery('(max-width:47.99em)'),qc=useQueryClient();
 const [tab,T]=useState(initialTab),[filter,F]=useState('all'),[search,S]=useState(''),[edit,E]=useState(initialRef?{...empty(),refs:[initialRef]}:null),[original,Original]=useState(initialRef?empty():null),[busy,B]=useState(false),[picker,P]=useState(null),[term,Q]=useState(''),[kind,K]=useState('staff'),[highlight,H]=useState(0);
 const gate=useRef(false),bodyRef=useRef(null);
 const bookmarks=usePrivateData('bookmarks',has('orders')),notes=usePrivateData('notes');
 const allowedKinds=has('orders')?['staff','client','order','service','part']:['staff','part'];
 const kindList=picker?.marker==='@'?allowedKinds.filter(k=>['staff','client'].includes(k)):picker?.marker==='#'?allowedKinds.filter(k=>!['staff','client'].includes(k)):allowedKinds;
 const [debounced]=useDebouncedValue(term,180);
 const uid=qc.getQueryData(['session'])?.user?.id;
 const suggestions=useData(['personal-refs',uid,kind,debounced],'/personal/references?kind='+kind+'&q='+encodeURIComponent(debounced),!!picker&&kindList.includes(kind));
 const matches=debounced===term?suggestions.data||[]:[];
 const dirty=!!edit&&JSON.stringify(edit)!==JSON.stringify(original);
 useEffect(()=>{onDirty?.(dirty||busy)},[dirty,busy,onDirty]);
 useEffect(()=>()=>onDirty?.(false),[onDirty]);
 const permit=async()=>!busy&&(!dirty||await confirmDialog({title:'Несохранённая заметка',message:'Продолжить без сохранения заметки?',confirmLabel:'Не сохранять',color:'orange'}));
 const close=async()=>{if(await permit())onClose()};
 useScopedEscape(true,'personal-desk-modal',close);
 const navigate=async r=>{if(await permit()&&await onOpen(r))onClose()};
 const switchTab=async v=>{if(v!==tab&&await permit()){E(null);Original(null);P(null);S('');F('all');T(v)}};
 const start=async n=>{if(!await permit())return;const v=n?{...n,refs:[...n.refs]}:empty();E(v);Original(v);P(null);T('notes')};
 const field=(k,v)=>E(old=>({...old,[k]:v}));
 const update=async fn=>{if(gate.current)return;gate.current=true;B(true);try{await fn()}catch(e){notify(e.message,true,e.status);if(e.status===409)await notes.refetch()}finally{gate.current=false;B(false)}};
 const save=()=>update(async()=>{const payload={title:edit.title,body:edit.body,refs:edit.refs.map(({kind,id})=>({kind,id})),pinned:edit.pinned,done:edit.done};
  await api('/personal/notes'+(edit.id?'/'+edit.id:''),edit.id?'PUT':'POST',edit.id?{...payload,version:edit.version}:payload);
  E(null);Original(null);P(null);await qc.invalidateQueries({queryKey:['personal-notes']});notify('Заметка сохранена');
 });
 const remove=async n=>{if(!await confirmDialog({title:'Удалить заметку?',message:n.title||'Личная заметка',confirmLabel:'Удалить',color:'red'}))return;update(async()=>{await api('/personal/notes/'+n.id+'?version='+n.version,'DELETE');if(edit?.id===n.id){E(null);Original(null);P(null)}await qc.invalidateQueries({queryKey:['personal-notes']})})};
 const quick=async(n,key)=>update(async()=>{await api('/personal/notes/'+n.id,'PUT',{title:n.title,body:n.body,refs:n.refs.map(({kind,id})=>({kind,id})),pinned:key==='pinned'?!n.pinned:n.pinned,done:key==='done'?!n.done:n.done,version:n.version});await qc.invalidateQueries({queryKey:['personal-notes']})});
 const changeBody=(value,pos)=>{field('body',value);const left=value.slice(0,pos),m=left.match(/(?:^|\s)([@#])([^@#\n]{0,80})$/);if(!m){P(null);return}const marker=m[1],s=m[2];if(edit.refs.some(r=>s.startsWith(r.label+' '))){P(null);return}const types=marker==='@'?allowedKinds.filter(k=>['staff','client'].includes(k)):allowedKinds.filter(k=>!['staff','client'].includes(k));if(!types.length){P(null);return}if(picker?.marker!==marker||!types.includes(kind))K(types[0]);P({marker,start:pos-s.length-1,end:pos});Q(s.trim());H(0)};
 const startPicker=marker=>{const types=marker==='@'?allowedKinds.filter(k=>['staff','client'].includes(k)):allowedKinds.filter(k=>!['staff','client'].includes(k));if(!types.length)return;K(types[0]);P({marker});Q('');H(0)};
 const pick=r=>{if(edit.refs.length>=40&&!edit.refs.some(x=>refKey(x)===refKey(r))){notify('Не более 40 ссылок в заметке',true);return}
  const hasRef=edit.refs.some(x=>refKey(x)===refKey(r));let text=edit.body;
  if(picker?.start!=null){const label=picker.marker+r.label.replace(/^#/,'')+' ';text=text.slice(0,picker.start)+label+text.slice(picker.end)}
  if(text.length>24000)return;
  E(v=>({...v,body:text,refs:hasRef?v.refs:[...v.refs,r]}));P(null);bodyRef.current?.focus();
 };
 const needle=search.trim().toLocaleLowerCase('ru');
 const filteredBookmarks=(bookmarks.data||[]).filter(r=>(filter==='all'||(filter==='cartridge')===(r.category==='cartridge'))&&r.label.toLocaleLowerCase('ru').includes(needle));
 const filteredNotes=(notes.data||[]).filter(n=>(filter==='all'||filter==='active'&&!n.done||filter==='done'&&n.done||filter==='pinned'&&n.pinned)&&[n.title,n.body,...n.refs.map(r=>r.label)].join(' ').toLocaleLowerCase('ru').includes(needle));
 const saveEnabled=!!edit&&(edit.title.trim()||edit.body.trim()||edit.refs.length);
 return <Modal opened title="Моё рабочее пространство · личное" onClose={close} closeOnEscape={false} closeOnClickOutside={false} fullScreen={mobile} size="xl" zIndex={1100} closeButtonProps={{'aria-label':'Закрыть личное пространство',title:'Закрыть личное пространство'}} classNames={{content:'personal-desk-modal'}}>
  <Stack gap="md">
   <SegmentedControl fullWidth value={tab} onChange={switchTab} data={has('orders')?[{value:'bookmarks',label:'Закладки ('+(bookmarks.data?.length||0)+')'},{value:'notes',label:'Блокнот'}]:[{value:'notes',label:'Блокнот'}]}/>
   {tab==='bookmarks'&&has('orders')?<Stack gap="sm"><Text size="sm" c="dimmed">Откладывайте заявки, чтобы возвращаться к ним без повторного поиска. Закладки видны только вам.</Text><Group gap={6} wrap="wrap"><TextInput flex={1} aria-label="Поиск по закладкам" placeholder="Номер или модель" leftSection={<IconSearch size={16}/>} value={search} onChange={e=>S(e.currentTarget.value)}/><SegmentedControl value={filter} onChange={F} data={[{value:'all',label:'Все'},{value:'repair',label:'Ремонты'},{value:'cartridge',label:'Заправки'}]}/></Group><Load query={bookmarks}>{()=>filteredBookmarks.length?<Stack gap={6}>{filteredBookmarks.map(r=><Paper key={r.id} withBorder p="sm"><Group justify="space-between" wrap="nowrap"><UnstyledButton className="personal-bookmark-link" onClick={()=>navigate(r)}><Text size="sm" fw={650} className="personal-wrap">{r.label}</Text><Group gap={6} mt={4}><Text size="xs" c="dimmed">{r.category==='cartridge'?'Заправка':'Ремонт'}</Text><Status value={r.status} labels={meta.statuses}/>{r.archived&&<Badge size="xs" color="gray">Архив</Badge>}</Group></UnstyledButton><BookmarkToggle orderId={r.id}/></Group></Paper>)}</Stack>:<Paper withBorder p="lg"><Text ta="center" size="sm" c="dimmed">{needle||filter!=='all'?'Ничего не найдено':'Закладок пока нет. Нажмите значок закладки в карточке заявки или журнале.'}</Text></Paper>}</Load></Stack>:
   edit?<Stack gap="sm"><Group justify="space-between"><Title order={4}>{edit.id?'Редактирование заметки':'Новая заметка'}</Title><Group gap={5}><Button size="xs" variant={edit.pinned?'light':'default'} leftSection={<IconPin size={15}/>} aria-pressed={edit.pinned} onClick={()=>field('pinned',!edit.pinned)}>{edit.pinned?'Закреплена':'Закрепить'}</Button><Button size="xs" variant={edit.done?'light':'default'} color={edit.done?'teal':'gray'} leftSection={<IconCheck size={15}/>} aria-pressed={edit.done} onClick={()=>field('done',!edit.done)}>{edit.done?'Выполнено':'Выполнить'}</Button></Group></Group>
    <TextInput label="Заголовок" placeholder="Например: проверить на следующей смене" value={edit.title} maxLength={200} onChange={e=>field('title',e.currentTarget.value)} disabled={busy}/>
    <Group gap={6}><Button size="xs" variant="light" leftSection={<IconAt size={15}/>} onClick={()=>startPicker('@')} disabled={busy}>Люди</Button><Button size="xs" variant="light" leftSection={<IconHash size={15}/>} onClick={()=>startPicker('#')} disabled={busy}>Техника и услуги</Button></Group>
    <Textarea label="Текст заметки" placeholder="Заметка… @имя, #номер заявки или услуга" autosize minRows={6} maxRows={16} ref={bodyRef} value={edit.body} maxLength={24000} disabled={busy} onChange={e=>changeBody(e.currentTarget.value,e.currentTarget.selectionStart)} onKeyDown={e=>{if(picker&&matches.length&&['ArrowDown','ArrowUp','Enter'].includes(e.key)&&!e.shiftKey&&!e.ctrlKey&&!e.metaKey){e.preventDefault();if(e.key==='Enter')pick(matches[Math.min(highlight,matches.length-1)]);else H(v=>(v+(e.key==='ArrowDown'?1:-1)+matches.length)%matches.length)}else if(e.key==='Escape'&&picker){e.stopPropagation();P(null)}else if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&saveEnabled){e.preventDefault();save()}}}/>
    {picker&&<Paper withBorder p="sm" className="personal-picker"><Stack gap={6}><Group justify="space-between"><Text size="sm" fw={600}>Добавить связанную запись</Text><HintIcon aria-label="Закрыть поиск ссылок" variant="subtle" color="gray" onClick={()=>P(null)}><IconX size={17}/></HintIcon></Group><SegmentedControl size="xs" fullWidth value={kind} onChange={v=>{K(v);H(0)}} data={kindList.map(k=>({value:k,label:kindNames[k]}))}/><TextInput aria-label="Поиск связанных записей" value={term} onChange={e=>{Q(e.currentTarget.value);H(0)}} placeholder="Начните вводить имя или название"/>{debounced!==term?<Text size="xs" c="dimmed">Поиск…</Text>:<Load query={suggestions}>{()=>matches.length?<Stack gap={3} className="personal-results">{matches.map((r,i)=><UnstyledButton key={refKey(r)} className="discussion-choice" data-active={i===highlight||undefined} onClick={()=>pick(r)}><Text size="sm" fw={550}>{r.label}</Text><Text size="xs" c="dimmed">{kindNames[r.kind]}{r.kind==='staff'&&r.active===false?' · учётная запись неактивна':''}{r.price!=null?' · '+rub(r.price):''}</Text></UnstyledButton>)}</Stack>:<Text size="xs" c="dimmed">Совпадений нет</Text>}</Load>}</Stack></Paper>}
    {!!edit.refs.length&&<Stack gap={6}><Text size="xs" c="dimmed">Связанные записи · данные обновляются из SC</Text>{edit.refs.map(r=><RefCard key={refKey(r)} r={r} meta={meta} onOpen={navigate} onRemove={r=>field('refs',edit.refs.filter(x=>refKey(x)!==refKey(r)))}/>)}</Stack>}
    <Group justify="space-between"><Text size="xs" c="dimmed">Лично для вас. Упоминания не отправляют уведомления.</Text><Group gap={6}><Button variant="default" disabled={busy} onClick={async()=>{if(await permit()){E(null);Original(null);P(null)}}}>Отмена</Button><Button loading={busy} disabled={!saveEnabled} onClick={save}>Сохранить</Button></Group></Group>
   </Stack>:<Stack gap="sm"><Group justify="space-between"><Text size="sm" c="dimmed">Ваши заметки хранятся в учётной записи и доступны на другом устройстве.</Text><Button leftSection={<IconPlus size={16}/>} onClick={()=>start(null)}>Новая заметка</Button></Group><TextInput aria-label="Поиск по заметкам" placeholder="Текст, название, связанная запись" leftSection={<IconSearch size={16}/>} value={search} onChange={e=>S(e.currentTarget.value)}/><SegmentedControl fullWidth value={filter} onChange={F} data={[{value:'all',label:'Все'},{value:'active',label:'В работе'},{value:'pinned',label:'Важные'},{value:'done',label:'Готовые'}]}/><Load query={notes}>{()=>filteredNotes.length?<Stack gap="xs">{filteredNotes.map(n=><Paper key={n.id} withBorder p="sm" className="personal-note" data-done={n.done||undefined}><Group align="start" justify="space-between" wrap="nowrap"><UnstyledButton flex={1} miw={0} onClick={()=>start(n)}><Text fw={650} size="sm" className="personal-wrap">{n.title||'Без заголовка'}</Text><Text size="xs" c="dimmed">{dateTime(n.updated_at)}</Text></UnstyledButton><Group gap={3} wrap="nowrap" className="personal-note-actions"><Tooltip label={n.pinned?'Открепить заметку':'Закрепить заметку'}><ActionIcon variant={n.pinned?'light':'subtle'} color={n.pinned?'teal':'gray'} aria-label={n.pinned?'Открепить заметку':'Закрепить заметку'} aria-pressed={n.pinned} disabled={busy} onClick={()=>quick(n,'pinned')}><IconPin size={17}/></ActionIcon></Tooltip><Tooltip label={n.done?'Вернуть в работу':'Отметить выполненной'}><ActionIcon variant={n.done?'light':'subtle'} color={n.done?'teal':'gray'} aria-label={n.done?'Вернуть в работу':'Отметить выполненной'} aria-pressed={n.done} disabled={busy} onClick={()=>quick(n,'done')}><IconCheck size={17}/></ActionIcon></Tooltip><HintIcon variant="subtle" color="red" aria-label="Удалить заметку" disabled={busy} onClick={()=>remove(n)}><IconTrash size={17}/></HintIcon></Group></Group>{n.body&&<Text className="personal-wrap preserve" size="sm" mt="xs" lineClamp={5}>{n.body}</Text>}{!!n.refs.length&&<Stack gap={4} mt="xs">{n.refs.map(r=><RefCard key={refKey(r)} r={r} meta={meta} onOpen={navigate}/>)}</Stack>}<Button variant="subtle" size="compact-xs" mt={6} onClick={()=>start(n)}>Открыть заметку</Button></Paper>)}</Stack>:<Paper withBorder p="lg"><Text size="sm" c="dimmed" ta="center">{needle||filter!=='all'?'Ничего не найдено':'Блокнот пока пуст. Создайте первую заметку.'}</Text></Paper>}</Load></Stack>}
  </Stack>
 </Modal>;
}
