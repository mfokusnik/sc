import React,{useState,useMemo} from 'react';
import {ActionIcon,Anchor,Avatar,Box,Button,Center,Divider,Group,Paper,Stack,Text,TextInput,Title,UnstyledButton} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {IconArrowLeft,IconArrowRight,IconChevronLeft,IconChevronRight,IconPhone,IconPlus,IconSearch,IconUsers} from '@tabler/icons-react';
import {useData,Load,Heading,GridTable,Status} from './shared.jsx';
import {number,rub,dateTime} from './api.js';

function Pager({offset,total,setOffset,limit=50}){
  return <Group justify="space-between"><Text c="dimmed" size="xs">{total?`${offset+1}–${Math.min(offset+limit,total)} из ${total}`:'Нет записей'}</Text><Group gap={4}><ActionIcon variant="default" aria-label="Предыдущая страница" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-limit))}><IconChevronLeft size={16}/></ActionIcon><ActionIcon variant="default" aria-label="Следующая страница" disabled={offset+limit>=total} onClick={()=>setOffset(offset+limit)}><IconChevronRight size={16}/></ActionIcon></Group></Group>;
}
export function Clients({openClient}){
  const [value,S]=useState(''),[q]=useDebouncedValue(value,250),[offset,O]=useState(0);
  const query=useData(['client-directory',q,offset],`/client-directory?q=${encodeURIComponent(q)}&offset=${offset}`);
  const columns=useMemo(()=>[
    {headerName:'Клиент',field:'name',minWidth:210,flex:2,cellRenderer:p=><Group gap={10} wrap="nowrap"><Avatar color="teal" variant="light" radius="xl" size={30}>{p.value.slice(0,1).toUpperCase()}</Avatar><Text fw={600} size="sm" truncate>{p.value}</Text></Group>},
    {headerName:'Телефон',field:'phone',minWidth:160},
    {headerName:'Обращения',field:'order_count',maxWidth:145},
    {headerName:'Последнее обращение',field:'last_order',minWidth:170,valueFormatter:p=>dateTime(p.value)}
  ],[]);
  return <Stack className="directory-page" gap="md"><Heading title="Клиенты"/><Paper className="workspace-sheet" withBorder><Group className="sheet-toolbar" justify="space-between"><TextInput aria-label="Поиск клиентов" placeholder="Имя, телефон, серийный номер" value={value} onChange={e=>{S(e.currentTarget.value);O(0)}} leftSection={<IconSearch size={17}/>} w={340}/><Text size="sm" c="dimmed">{query.data?.total??'—'} клиентов</Text></Group><Load query={query}>{data=><><Box visibleFrom="sm"><GridTable rows={data.items} columns={columns} onOpen={c=>openClient(c.id)} singleClick loading={query.isFetching}/></Box><Stack hiddenFrom="sm" gap={0}>{data.items.map(c=><UnstyledButton key={c.id} className="directory-row" onClick={()=>openClient(c.id)}><Group wrap="nowrap"><Avatar color="teal">{c.name.slice(0,1)}</Avatar><Box flex={1}><Text fw={600}>{c.name}</Text><Text size="xs" c="dimmed">{c.phone} · {c.order_count} обращений</Text></Box><IconArrowRight size={16}/></Group></UnstyledButton>)}{!data.items.length&&<Center py="xl"><Text c="dimmed">Клиенты не найдены</Text></Center>}</Stack><Box className="sheet-footer"><Pager offset={offset} total={data.total} setOffset={O}/></Box></>}</Load></Paper></Stack>;
}
export function ClientDetail({id,meta,openOrder,back,accept,has}){
  const [offset,O]=useState(0);const q=useData(['client-history',id,offset],`/client-directory/${id}?offset=${offset}`);
  return <Load query={q}>{data=><Stack gap="lg"><Group justify="space-between"><Group wrap="nowrap"><Avatar color="teal" size={56} radius="xl">{data.client.name.slice(0,1).toUpperCase()}</Avatar><Box><Title order={2}>{data.client.name}</Title><Anchor href={`tel:${data.client.phone.replace(/[^+\d]/g,'')}`} size="sm"><IconPhone size={14}/> {data.client.phone}</Anchor></Box></Group>{back&&<Button variant="default" leftSection={<IconArrowLeft size={16}/>} onClick={back}>К заявке</Button>}</Group><Paper className="workspace-sheet" withBorder><Group className="sheet-toolbar" justify="space-between"><Box><Title order={4}>История обслуживания</Title><Text c="dimmed" size="xs">{data.total} обращений</Text></Box>{has('intake')&&<Button size="sm" leftSection={<IconPlus size={16}/>} onClick={()=>accept(data.client)}>Новая заявка</Button>}</Group>{data.orders.map(o=><UnstyledButton key={o.id} className="directory-row" onClick={()=>openOrder(o.id)}><Group justify="space-between" wrap="nowrap"><Box style={{minWidth:0}} flex={1}><Text size="xs" c="dimmed">#{number(o.id)} · {dateTime(o.created_at)}</Text><Text fw={600} truncate>{o.device}</Text>{o.attributes?.serial_number&&<Text size="xs" c="dimmed" truncate>{o.attributes.serial_number}</Text>}<Text c="dimmed" size="sm" truncate>{o.issue}</Text></Box><Stack gap={4} align="end"><Status value={o.status} labels={meta.statuses}/><Text fw={600} className="money">{rub(o.total)}</Text></Stack><IconArrowRight size={17}/></Group></UnstyledButton>)}{!data.orders.length&&<Center py="xl"><Text c="dimmed">Нет обращений</Text></Center>}<Box className="sheet-footer"><Pager offset={offset} total={data.total} setOffset={O}/></Box></Paper></Stack>}</Load>;
}
