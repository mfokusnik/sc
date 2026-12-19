import {HintIcon} from './ui-actions.jsx';
import {ImportMark} from './import-mark.jsx';
import {TagPanel,TagPreview,TagIcons,useTagSummaries} from './internal-tags.jsx';
import React,{useState,useMemo,useEffect} from 'react';
import {Anchor,Avatar,Box,Button,Center,Divider,Group,Paper,Select,Stack,Text,TextInput,Title,Tabs,UnstyledButton} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {IconArrowLeft,IconArrowRight,IconChevronLeft,IconChevronRight,IconPhone,IconPlus,IconSearch,IconUsers} from '@tabler/icons-react';
import {useQuery,keepPreviousData} from '@tanstack/react-query';
import {api} from './api.js';
import {useData,Load,Heading,GridTable,Status} from './shared.jsx';
import {number,rub,dateTime} from './api.js';
import {SalesList} from './sales.jsx';

function Pager({offset,total,setOffset,limit=50}){
  return <Group justify="space-between"><Text c="dimmed" size="xs">{total?`${offset+1}–${Math.min(offset+limit,total)} из ${total}`:'Нет записей'}</Text><Group gap={4}><HintIcon variant="default" aria-label="Предыдущая страница" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-limit))}><IconChevronLeft size={16}/></HintIcon><HintIcon variant="default" aria-label="Следующая страница" disabled={offset+limit>=total} onClick={()=>setOffset(offset+limit)}><IconChevronRight size={16}/></HintIcon></Group></Group>;
}
export function Clients({openClient}){
  const [value,S]=useState(''),[q]=useDebouncedValue(value,250),[offset,O]=useState(0),[sort,SS]=useState('new');
  const query=useData(['client-directory',q,offset,sort],`/client-directory?q=${encodeURIComponent(q)}&offset=${offset}&sort=${sort}`);
  useEffect(()=>{if(query.data&&offset>=query.data.total&&offset>0)O(Math.max(0,Math.floor((query.data.total-1)/50)*50))},[query.data,offset]);
  const summaries=useTagSummaries('client',(query.data?.items||[]).map(c=>c.id));
  const columns=useMemo(()=>[
    {headerName:'Клиент',field:'name',minWidth:210,flex:2,cellRenderer:p=><Group gap={10} wrap="nowrap"><Avatar color="teal" variant="light" radius="xl" size={30}>{p.value.slice(0,1).toUpperCase()}</Avatar><Text fw={600} size="sm" truncate>{p.value}</Text></Group>},
    {headerName:'Телефон',field:'phone',minWidth:160},
    {headerName:'Теги',colId:'tags',minWidth:115,maxWidth:155,sortable:false,cellRenderer:p=><TagIcons tags={summaries.data?.[p.data.id]} scope="client"/>},
    {headerName:'Обращения',field:'order_count',maxWidth:145},
    {headerName:'Последнее обращение',field:'last_order',minWidth:170,valueFormatter:p=>dateTime(p.value)}
  ],[summaries.data]);
  return <Stack className="directory-page" gap="md"><Heading title="Клиенты"/><Paper className="workspace-sheet" withBorder><Group className="sheet-toolbar" justify="space-between"><TextInput aria-label="Поиск клиентов" placeholder="Имя, телефон, серийный номер" value={value} onChange={e=>{S(e.currentTarget.value);O(0)}} leftSection={<IconSearch size={17}/>} w={340}/><Select aria-label="Сортировка клиентов" data={[{value:'new',label:'Новые карточки'},{value:'name',label:'По имени'},{value:'visits',label:'По обращениям'},{value:'recent',label:'Недавние обращения'}]} value={sort} allowDeselect={false} onChange={v=>{SS(v);O(0)}}/><Text size="sm" c="dimmed">{query.data?.total??'—'} клиентов</Text></Group><Load query={query}>{data=><><Box visibleFrom="sm"><GridTable paged rows={data.items} columns={columns} onOpen={c=>openClient(c.id)} singleClick loading={query.isFetching}/></Box><Stack hiddenFrom="sm" gap={0}>{data.items.map(c=><UnstyledButton key={c.id} className="directory-row" onClick={()=>openClient(c.id)}><Group wrap="nowrap"><Avatar color="teal">{c.name.slice(0,1)}</Avatar><Box flex={1}><Text fw={600}>{c.name}</Text><Text size="xs" c="dimmed">{c.phone} · {c.order_count} обращений</Text></Box><IconArrowRight size={16}/></Group></UnstyledButton>)}{!data.items.length&&<Center py="xl"><Text c="dimmed">Клиенты не найдены</Text></Center>}</Stack><Box className="sheet-footer"><Pager offset={offset} total={data.total} setOffset={O}/></Box></>}</Load></Paper></Stack>;
}
function ContactPhones({value}){
  if(!value)return <Text size="sm" c="dimmed">Телефон не указан</Text>;
  return <Group gap="xs">{value.split(/[/,;\n]+/).map((part,index)=>{
    const display=part.trim(),digits=display.replace(/\D/g,'');
    if(!display)return null;
    if(!/^\+?[\d ().-]+$/.test(display)||digits.length<5||digits.length>15){
      return <Text key={index} size="sm">{display}</Text>;
    }
    return <Anchor key={index} href={'tel:'+(display.startsWith('+')?'+':'')+digits} size="sm"><IconPhone size={14}/> {display}</Anchor>;
  })}</Group>;
}

export function ClientDetail({id,meta,openOrder,back,accept,has,view={}}){
  const [tab,TAB]=useState('history');
  const [offset,O]=useState(view.offset||0),[term,T]=useState(view.term||''),[kind,K]=useState(view.kind||'all');
  const [search]=useDebouncedValue(term.trim(),200);
  const q=useQuery({queryKey:['client-history',id,offset,search,kind],queryFn:({signal})=>api(`/client-directory/${id}?`+new URLSearchParams({offset,q:search,kind}),'GET',undefined,signal),placeholderData:keepPreviousData});
  const data=q.data;
  const snapshot={term,kind,offset};
  if(!data)return <Load query={q}>{()=>null}</Load>;
  return <Stack gap="lg"><Group justify="space-between"><Group wrap="nowrap"><Avatar color="teal" size={56} radius="xl">{data.client.name.slice(0,1).toUpperCase()}</Avatar><Box><Title order={2}>{data.client.name}</Title><ContactPhones value={data.client.phone}/><TagPreview id={id} scope="client" onOpen={()=>TAB('info')}/></Box></Group>{back&&<Button variant="default" leftSection={<IconArrowLeft size={16}/>} onClick={back}>К заявке</Button>}</Group><Tabs value={tab} onChange={TAB}><Tabs.List><Tabs.Tab value="history">История обслуживания</Tabs.Tab><Tabs.Tab value="info">Информация</Tabs.Tab></Tabs.List><Tabs.Panel value="info" pt="md">{tab==='info'&&<TagPanel key={id} scope="client" id={id}/>}</Tabs.Panel><Tabs.Panel value="history" pt="md"><Stack><Paper className="workspace-sheet" withBorder><Group className="sheet-toolbar" justify="space-between"><Box><Title order={4}>История обслуживания</Title><Text c="dimmed" size="xs">{data.total} обращений</Text></Box>{has('intake')&&<Group gap="xs"><Button variant="default" onClick={()=>accept(data.client,'cartridges',snapshot)}>Принять картриджи</Button><Button size="sm" leftSection={<IconPlus size={16}/>} onClick={()=>accept(data.client,'intake',snapshot)}>Новая заявка</Button></Group>}</Group><Group p="sm" grow><TextInput aria-label="Поиск в истории клиента" placeholder="Номер, модель, S/N или неисправность" value={term} onChange={e=>{T(e.currentTarget.value);O(0)}}/><Select aria-label="Вид обращения" allowDeselect={false} value={kind} data={[{value:"all",label:"Все обращения"},{value:"repair",label:"Ремонты"},{value:"refill",label:"Заправки"}]} onChange={v=>{K(v||"all");O(0)}}/></Group>{data.orders.map(o=><UnstyledButton key={o.id} className="directory-row" onClick={()=>openOrder(o.id,snapshot)}><Group justify="space-between" wrap="nowrap"><Box style={{minWidth:0}} flex={1}><Text size="xs" c="dimmed">#{o.number||number(o.id)} · {o.attributes?.legacy_missing_intake?'Дата неизвестна':dateTime(o.created_at)} <ImportMark attributes={o.attributes} inline/>{o.return_order_id?` · Повторное обращение по #${number(o.return_order_id)}`:""}</Text><Text fw={600} truncate>{o.device}</Text>{o.attributes?.serial_number&&<Text size="xs" c="dimmed" truncate>{o.attributes.serial_number}</Text>}<Text c="dimmed" size="sm" truncate>{o.issue}</Text>{o.warranty_summary?.slice(0,2).map((w,i)=><Text key={i} size="xs" c="dimmed" truncate>{w.title} · {w.until?`до ${w.until.split('-').reverse().join('.')}`:`${w.months} мес.`}</Text>)}{o.warranty_summary?.length>2&&<Text size="xs" c="dimmed">Ещё {o.warranty_summary.length-2}</Text>}</Box><Stack gap={4} align="end"><Status value={o.status} labels={meta.statuses}/><Text fw={600} className="money">{o.has_estimate===false?'Уточняется':rub(o.total)}</Text>{(o.paid_at||o.attributes?.legacy_payment_state==='paid')&&<Text size="xs" c="teal">{o.paid_at?'Оплачено':'Оплачено ранее'}</Text>}</Stack><IconArrowRight size={17}/></Group></UnstyledButton>)}{!data.orders.length&&<Center py="xl"><Text c="dimmed">{search||kind!=='all'?'По этим условиям обращений нет':'Нет обращений'}</Text></Center>}<Box className="sheet-footer"><Pager offset={offset} total={data.total} setOffset={O}/></Box></Paper><SalesList clientId={id}/></Stack></Tabs.Panel></Tabs></Stack>;
}
