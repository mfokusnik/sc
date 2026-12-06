import React,{useState} from 'react';
import {ActionIcon,Alert,Badge,Box,Button,Group,Modal,Stack,Text,TextInput,ThemeIcon,Tooltip,UnstyledButton} from '@mantine/core';
import {IconArrowUpRight,IconCheck,IconClipboardList,IconPackage,IconSearch,IconUser,IconX} from '@tabler/icons-react';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {useQuery} from '@tanstack/react-query';
import {api} from './api.js';
import {Load} from './shared.jsx';
import {refKey,toggleAttachment} from './chat-model.js';

const meta={order:{label:'Заявка',plural:'Заявки',Icon:IconClipboardList,color:'blue'},client:{label:'Клиент',plural:'Клиенты',Icon:IconUser,color:'teal'},part:{label:'Закупка',plural:'Закупки',Icon:IconPackage,color:'orange'}};
const getMeta=kind=>meta[kind]||{label:'Запись',Icon:IconClipboardList,color:'gray'};
function RecordIcon({kind,size=36}){const {Icon,color}=getMeta(kind);return <ThemeIcon variant="light" color={color} radius="md" size={size} className="sc-chat-record-icon"><Icon size={size===30?16:20} stroke={1.7}/></ThemeIcon>}
export function AttachmentCard({record,onOpen,onRemove,disabled=false,compact=false}){
 const unavailable=!!record.unavailable;
 const {label}=getMeta(record.kind);
 return <div className="sc-chat-card" data-compact={compact||undefined}>
  <UnstyledButton className="sc-chat-card-main" onClick={onOpen?()=>onOpen(record):undefined} component={onOpen?'button':'div'} disabled={unavailable||disabled} aria-label={onOpen?'Открыть: '+record.label:undefined}>
   <RecordIcon kind={record.kind} size={compact?30:36}/><Box miw={0} flex={1}><Text size="xs" c="dimmed">{label}{record.archived?' · Архив':''}</Text><Text size="sm" fw={600} truncate={compact}>{record.label}</Text></Box>{onOpen&&!unavailable&&<IconArrowUpRight size={16} aria-hidden="true" className="sc-chat-card-arrow"/>}
  </UnstyledButton>{onRemove&&<Tooltip label="Убрать запись"><ActionIcon variant="subtle" color="gray" size="lg" aria-label={'Убрать '+record.label} onClick={()=>onRemove(record)} disabled={disabled}><IconX size={17}/></ActionIcon></Tooltip>}
 </div>
}
export function AttachmentPicker({uid,peer,existing,onClose,onConfirm}){
 const [kind,K]=useState('all'),[search,S]=useState(''),[selected,SS]=useState([]);
 const [term]=useDebouncedValue(search.trim(),250);
 const mobile=useMediaQuery('(max-width:47.99em)');
 const q=useQuery({queryKey:['chat-attachment-search',uid,peer,kind,term],queryFn:({signal})=>api('/messages/'+peer+'/references?'+new URLSearchParams({kind,q:term}),'GET',undefined,signal)});
 const typing=search.trim()!==term;
 const existingKeys=new Set(existing.map(refKey)),selectedKeys=new Set(selected.map(refKey));
 const toggle=r=>SS(old=>toggleAttachment(old,r,existing));
 const remaining=20-existing.length-selected.length;
 return <Modal opened onClose={onClose} title={<Text fw={700} size="lg">Прикрепить записи</Text>} size="lg" centered fullScreen={mobile} zIndex={1500} classNames={{content:'sc-chat-picker-modal',body:'sc-chat-picker-body'}} closeOnClickOutside={false}>
  <div className="sc-chat-picker-layout">
   <Stack gap="sm" className="sc-chat-picker-header">
    <TextInput data-autofocus size="md" radius="md" aria-label="Поиск записей" leftSection={<IconSearch size={18}/>} placeholder="Номер заявки, имя, телефон, модель…" value={search} maxLength={100} onChange={e=>S(e.currentTarget.value)} rightSection={search?<Tooltip label="Очистить поиск"><ActionIcon variant="subtle" color="gray" aria-label="Очистить поиск" onClick={()=>S('')}><IconX size={16}/></ActionIcon></Tooltip>:null}/>
    <Group gap={6} wrap="wrap" role="group" aria-label="Тип записи">{[['all','Все'],...Object.entries(meta).map(([k,v])=>[k,v.plural])].map(([k,label])=><Button key={k} size="sm" radius="xl" variant={kind===k?'filled':'default'} aria-pressed={kind===k} onClick={()=>K(k)}>{label}</Button>)}</Group>
   </Stack>
   {!!selected.length&&<div className="sc-chat-selection"><Group gap={5}>{selected.map(r=><Badge key={refKey(r)} variant="light" tt="none" size="lg" radius="md" rightSection={<Tooltip label="Убрать из выбора"><ActionIcon variant="transparent" size="sm" aria-label={'Убрать '+r.label} onClick={()=>toggle(r)}><IconX size={14}/></ActionIcon></Tooltip>}>{r.label}</Badge>)}</Group></div>}
   <div className="sc-chat-picker-results" aria-label="Результаты поиска" aria-busy={typing||q.isFetching}>
    {typing?<Text p="md" c="dimmed" size="sm">Поиск…</Text>:<Load query={q}>{groups=><Stack gap="md">
     {!groups.some(g=>g.items.length)&&<Text ta="center" p="xl" c="dimmed">{term?'Ничего не найдено. Попробуйте другой номер, имя или модель.':'Нет доступных записей'}</Text>}
     {groups.filter(g=>g.items.length).map(g=><section key={g.kind}><Group justify="space-between" mb={5}><Text size="xs" fw={650} c="dimmed">{term?meta[g.kind].plural:'Недавние · '+meta[g.kind].plural}</Text>{g.more&&<Button size="compact-xs" variant="subtle" onClick={()=>K(g.kind)}>Все результаты</Button>}</Group><div className="sc-chat-picker-group">{g.items.map(r=>{
      const id=refKey(r),already=existingKeys.has(id),chosen=selectedKeys.has(id),blocked=r.available===false;
      return <UnstyledButton key={id} className="sc-chat-picker-item" data-selected={chosen||undefined} disabled={already||blocked||(!chosen&&remaining<=0)} aria-pressed={chosen||already} onClick={()=>toggle(r)}><RecordIcon kind={r.kind}/><Box miw={0} flex={1}><Text size="sm" fw={600}>{r.label}</Text><Text size="xs" c="dimmed">{blocked?'У получателя нет доступа':already?'Уже прикреплено':r.archived?'Архивная запись':getMeta(r.kind).label}</Text></Box><span className="sc-chat-picker-check" data-checked={chosen||already||undefined} aria-hidden="true">{(chosen||already)&&<IconCheck size={16}/>}</span></UnstyledButton>
     })}</div></section>)}
     {kind!=='all'&&groups.some(g=>g.items.length===15)&&<Text size="xs" c="dimmed">Показано до 15 записей. Уточните поиск, если нужной записи нет.</Text>}
    </Stack>}</Load>}
   </div>
   <Group justify="space-between" wrap="nowrap" className="sc-chat-picker-footer"><Box><Text size="sm" fw={600}>Выбрано: {selected.length}</Text><Text size="xs" c="dimmed">Ещё можно: {remaining} из 20</Text></Box><Group gap={8} wrap="nowrap"><Button variant="default" onClick={onClose}>Отмена</Button><Button disabled={!selected.length} onClick={()=>onConfirm(selected)}>Прикрепить{selected.length?' ('+selected.length+')':''}</Button></Group></Group>
  </div>
 </Modal>
}
