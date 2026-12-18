import React,{useState} from 'react';
import {ActionIcon,Box,Button,Checkbox,Group,Modal,Paper,Select,Stack,Text,Textarea,TextInput,Tooltip} from '@mantine/core';
import {IconTag,IconStar,IconBuilding,IconHeartHandshake,IconMessage,IconWallet,IconAlertTriangle,IconUser,IconClock,IconShield,IconCamera,IconPackage,IconCheck,IconTool,IconInfoCircle,IconPlus,IconPencil,IconX} from '@tabler/icons-react';
import {api,dateTime} from './api.js';
import {Heading,Load,useAction,useData} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';

const icons={tag:IconTag,star:IconStar,building:IconBuilding,handshake:IconHeartHandshake,message:IconMessage,wallet:IconWallet,alert:IconAlertTriangle,user:IconUser,clock:IconClock,shield:IconShield,camera:IconCamera,package:IconPackage,check:IconCheck,tool:IconTool,info:IconInfoCircle};
const iconNames={tag:'Метка',star:'Звезда',building:'Организация',handshake:'Договорённость',message:'Сообщение',wallet:'Оплата',alert:'Внимание',user:'Человек',clock:'Время',shield:'Защита',camera:'Фото',package:'Комплект',check:'Проверка',tool:'Инструмент',info:'Информация'};
const scopeNames={client:'Клиент',order:'Заявка'};
const emptyTag=()=>({name:'',description:'',icon:'tag',show_in_summary:false,active:true});
const settingsPath='/internal-tags/settings';
const targetPath=(scope,id)=>'/internal-tags/'+scope+'/'+id;

function TagIcon({icon,size=18}){
 const Icon=icons[icon]||IconTag;
 return <Icon size={size} stroke={1.7} aria-hidden="true"/>;
}

// Only these neutral icons are visible outside the explicitly opened private information.
export function TagIcons({tags=[],scope,onOpen}){
 if(!tags.length)return null;
 const visible=tags.slice(0,4),extra=tags.length-visible.length;
 return <Group gap={3} wrap="nowrap" aria-label={'Внутренние теги: '+scopeNames[scope]}>
  {visible.map(t=><Tooltip key={t.id} label={t.name} events={{hover:true,focus:true,touch:true}} withinPortal>
   <ActionIcon size="sm" variant="subtle" color="gray" component={onOpen?'button':'span'} tabIndex={0} type={onOpen?'button':undefined} aria-label={scopeNames[scope]+': '+t.name} onClick={onOpen}>
    <TagIcon icon={t.icon} size={16}/>
   </ActionIcon>
  </Tooltip>)}
  {!!extra&&<Tooltip label={tags.slice(4).map(t=>t.name).join(', ')} events={{hover:true,focus:true,touch:true}} withinPortal><ActionIcon size="sm" variant="subtle" color="gray" component={onOpen?'button':'span'} tabIndex={0} type={onOpen?'button':undefined} aria-label={'Ещё '+extra+' тегов'} onClick={onOpen}>+{extra}</ActionIcon></Tooltip>}
 </Group>;
}
export function useTagSummaries(scope,ids){
 const key=[...new Set(ids.filter(Boolean))].sort((a,b)=>a-b).join(',');
 return useData(['internal-tag-summary',scope,key],'/internal-tags/summary/'+scope+'?ids='+encodeURIComponent(key),!!key);
}
export function TagPreview({scope,id,onOpen}){
 const q=useTagSummaries(scope,[id]);
 return <TagIcons tags={q.data?.[id]} scope={scope} onOpen={onOpen}/>;
}

function TagFields({value,onChange,settings=false}){
 const patch=(key,val)=>onChange({...value,[key]:val});
 return <Stack gap="sm">
  <TextInput label="Название тега" maxLength={80} required value={value.name} onChange={e=>patch('name',e.currentTarget.value)}/>
  <Textarea label="Описание / подсказка сотруднику" maxLength={300} autosize minRows={2} maxRows={4} value={value.description} onChange={e=>patch('description',e.currentTarget.value)}/>
  <Text size="sm" fw={500}>Иконка</Text>
  <Group gap={5}>
   {Object.keys(icons).map(k=><Tooltip key={k} label={iconNames[k]} events={{hover:true,focus:true,touch:true}} withinPortal><ActionIcon type="button" aria-label={iconNames[k]} aria-pressed={value.icon===k} size="lg" color={value.icon===k?'teal':'gray'} variant={value.icon===k?'filled':'default'} onClick={()=>patch('icon',k)}><TagIcon icon={k}/></ActionIcon></Tooltip>)}
  </Group>
  {settings&&<><Checkbox label="Отображать иконку на рабочих экранах" description="Если выключено, тег виден только в блоке внутренней информации." checked={value.show_in_summary} onChange={e=>patch('show_in_summary',e.currentTarget.checked)}/><Checkbox label="Доступен для назначения" description="Отключение убирает тег из подсказок, но сохраняет его в существующих карточках." checked={value.active} onChange={e=>patch('active',e.currentTarget.checked)}/></>}
 </Stack>;
}
export function TagPanel({scope,id}){
 const q=useData(['internal-tag-assigned',scope,id],targetPath(scope,id));
 const cat=useData(['internal-tag-catalog',scope],'/internal-tags/catalog/'+scope);
 const [picked,P]=useState(null),[note,N]=useState(''),[custom,C]=useState(false),[draft,D]=useState(emptyTag);
 const action=useAction();
 const rows=q.data||[];
 const options=(cat.data||[]).filter(t=>!rows.some(r=>r.id===t.id)).map(t=>({value:String(t.id),label:t.name}));
 const selected=cat.data?.find(t=>String(t.id)===picked);
 const submit=()=>{
  const payload=custom?{new_tag:{name:draft.name,description:draft.description,icon:draft.icon},note}:{tag_id:Number(picked),note};
  action.run(()=>api(targetPath(scope,id),'POST',payload),()=>{P(null);N('');C(false);D(emptyTag())});
 };
 return <Stack gap="md">
  <Load query={q}>{data=><Stack gap="xs">
   {!data.length&&<Text size="sm" c="dimmed">Нет внутренних тегов</Text>}
   {data.map(t=><Paper key={t.assignment_id} p="sm" withBorder>
    <Group align="start" wrap="nowrap">
     <Box c="dimmed" mt={2}><TagIcon icon={t.icon}/></Box>
     <Stack flex={1} gap={3} style={{minWidth:0,overflowWrap:'anywhere'}}>
      <Text fw={600} size="sm">{t.name}</Text>
      {t.description&&<Text size="xs" c="dimmed">{t.description}</Text>}
      {t.note&&<Text size="sm" style={{whiteSpace:'pre-wrap'}}>{t.note}</Text>}
      <Text size="xs" c="dimmed">{t.actor_name||'Сотрудник'} · {dateTime(t.created_at)}{!t.active?' · Тег отключён':!t.show_in_summary?' · Скрыт с рабочих экранов':''}</Text>
     </Stack>
     <Tooltip label="Снять тег" events={{hover:true,focus:true,touch:true}} withinPortal><ActionIcon type="button" variant="subtle" color="gray" aria-label={'Снять тег: '+t.name} disabled={action.busy} onClick={async()=>{if(await confirmDialog({title:'Снять тег?',message:t.name,confirmLabel:'Снять'}))action.run(()=>api(targetPath(scope,id)+'/'+t.assignment_id,'DELETE'))}}><IconX size={17}/></ActionIcon></Tooltip>
    </Group>
   </Paper>)}
  </Stack>}</Load>
  <Paper p="sm" withBorder>
   <Stack gap="sm">
    <Group justify="space-between" wrap="wrap"><Text fw={600} size="sm">Добавить тег · {scopeNames[scope]}</Text><Button type="button" size="compact-sm" variant="subtle" leftSection={custom?undefined:<IconPlus size={15}/>} onClick={()=>{C(!custom);P(null)}}>{custom?'Выбрать готовый':'Создать свой'}</Button></Group>
    {custom?<><TagFields value={draft} onChange={D}/><Text c="dimmed" size="xs">Новый тег сохранится в справочнике и будет доступен для других карточек этого типа. Иконку на рабочих экранах сможет включить администратор.</Text></>:<><Load query={cat}>{()=> <Select searchable clearable label="Тег" placeholder="Начните вводить название" data={options} nothingFoundMessage="Подходящих тегов нет" value={picked} onChange={P}/>}</Load>{selected?.description&&<Text size="xs" c="dimmed">{selected.description}</Text>}</>}
    <Textarea label="Комментарий к этой карточке (необязательно)" placeholder="Например, что именно нужно уточнить" value={note} maxLength={500} autosize minRows={2} maxRows={5} onChange={e=>N(e.currentTarget.value)}/>
    <Button type="button" loading={action.busy} disabled={q.isPending||q.isError||(custom?!draft.name.trim():!picked)} onClick={submit}>Добавить тег</Button>
   </Stack>
  </Paper>
 </Stack>;
}

// On intake the information is tied to a confirmed Client ID, not to a typed name or telephone.
export function IntakeClientTags({id}){
 const [opened,O]=useState(false);
 return <Group gap="xs" wrap="wrap">
  <TagPreview scope="client" id={id} onOpen={()=>O(true)}/>
  <Tooltip label="Внутренняя информация о клиенте" events={{hover:true,focus:true,touch:true}} withinPortal><ActionIcon type="button" variant="subtle" color="gray" aria-label="Внутренняя информация о клиенте" onClick={()=>O(true)}><IconInfoCircle size={18}/></ActionIcon></Tooltip>
  {opened&&<Modal opened title="Внутренняя информация о клиенте" onClose={()=>O(false)} size="lg"><TagPanel scope="client" id={id}/></Modal>}
 </Group>;
}

export function InternalTagSettings(){
 const q=useData(['internal-tag-settings'],settingsPath);
 const [scope,S]=useState('client'),[editing,E]=useState(null),[search,Q]=useState('');
 const action=useAction();
 const edit=t=>E(t?{...t}:emptyTag());
 const save=()=>{
  const {name,description,icon,show_in_summary,active}=editing;
  const values={name,description,icon,show_in_summary,active};
  action.run(()=>editing.id?api(settingsPath+'/'+editing.id,'PUT',values):api(settingsPath,'POST',{scope,...values}),()=>E(null));
 };
 return <Stack gap="md">
  <Heading title="Внутренние теги" sub="Справочные пометки сотрудников. Не меняют цены, статусы и правила обслуживания."><Button type="button" leftSection={<IconPlus size={16}/>} onClick={()=>edit()}>Новый тег</Button></Heading>
  <Group wrap="wrap"><Select aria-label="Область тегов" allowDeselect={false} data={[{value:'client',label:'Клиенты'},{value:'order',label:'Заявки'}]} value={scope} onChange={v=>{S(v);Q('')}}/><TextInput aria-label="Поиск тегов" placeholder="Найти тег" value={search} onChange={e=>Q(e.currentTarget.value)}/></Group>
  <Load query={q}>{data=><Stack gap="xs">
   {data.filter(t=>t.scope===scope&&t.name.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())).map(t=><Paper key={t.id} withBorder p="sm"><Group align="center" wrap="nowrap">
    <Box c="dimmed"><TagIcon icon={t.icon} size={22}/></Box><Stack flex={1} gap={3} style={{minWidth:0,overflowWrap:'anywhere'}}><Text fw={600}>{t.name}</Text>{t.description&&<Text size="xs" c="dimmed">{t.description}</Text>}<Text size="xs" c="dimmed">{!t.active?'Отключён':t.show_in_summary?'Иконка отображается':'Только в разделе информации'}</Text></Stack>
    <Tooltip label="Редактировать тег" events={{hover:true,focus:true,touch:true}} withinPortal><ActionIcon variant="default" aria-label={'Редактировать: '+t.name} onClick={()=>edit(t)}><IconPencil size={16}/></ActionIcon></Tooltip>
   </Group></Paper>)}
   {!data.some(t=>t.scope===scope&&t.name.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))&&<Text size="sm" c="dimmed">Теги не найдены</Text>}
  </Stack>}</Load>
  {editing&&<Modal opened title={(editing.id?'Редактировать тег · ':'Новый тег · ')+scopeNames[editing.scope||scope]} onClose={()=>!action.busy&&E(null)}><Stack><TagFields value={editing} onChange={E} settings/><Group justify="end"><Button type="button" variant="default" disabled={action.busy} onClick={()=>E(null)}>Отмена</Button><Button type="button" loading={action.busy} disabled={!editing.name.trim()} onClick={save}>Сохранить</Button></Group></Stack></Modal>}
 </Stack>;
}
