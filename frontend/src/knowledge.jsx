import React,{useState} from 'react';
import ReactMarkdown from 'react-markdown';
import {Anchor,Badge,Box,Button,Group,Modal,Paper,ScrollArea,Stack,Text,TextInput,Title,UnstyledButton} from '@mantine/core';
import {useMediaQuery} from '@mantine/hooks';
import {IconBook,IconSearch,IconExternalLink} from '@tabler/icons-react';
import {Heading,Load,useData} from './shared.jsx';
import {number} from './api.js';

export function RepairReference({category,device,symptom,exclude,openOrder}){
 const [opened,O]=useState(false),[model,M]=useState(''),[issue,I]=useState(''),[search,S]=useState(null);
 const mobile=useMediaQuery('(max-width:47.99em)');
 const start=()=>{M(device||'');I(symptom||'');S({category,device:device||'',symptom:symptom||'',...(exclude?{exclude}: {})});O(true)};
 const q=useData(['knowledge',search],'/knowledge?'+new URLSearchParams(search||{}),opened&&!!search);
 return <><Button type="button" variant="subtle" size="compact-sm" leftSection={<IconBook size={16}/>} onClick={start} style={{alignSelf:'flex-start'}}>Диагностика и похожие ремонты</Button><Modal opened={opened} onClose={()=>O(false)} title="Диагностика и похожие ремонты" closeButtonProps={{"aria-label":"Закрыть справочник"}} size="xl" fullScreen={mobile} scrollAreaComponent={ScrollArea.Autosize}><Stack gap="md">
 <form onSubmit={e=>{e.preventDefault();S({category,device:model,symptom:issue,...(exclude?{exclude}: {})})}}><Stack gap="xs"><TextInput label="Модель оборудования" value={model} onChange={e=>M(e.currentTarget.value)}/><TextInput label="Симптом / код ошибки" value={issue} onChange={e=>I(e.currentTarget.value)}/><Button type="submit" leftSection={<IconSearch size={17}/>} loading={q.isFetching}>Найти</Button></Stack></form>
 {opened&&search&&<Load query={q}>{data=><Stack gap="md">
  {!!data.symptom_groups?.length&&<Group gap={4} wrap="wrap"><Text size="xs" c="dimmed">Группы симптомов для поиска:</Text>{data.symptom_groups.map(g=><Badge key={g.key} variant="light" color="gray" tt="none">{g.label}</Badge>)}</Group>}
  {data.references.length>0&&<><Title order={4}>С чего начать проверку</Title>{data.references.map(r=><Paper key={r.title} withBorder p="sm"><Stack gap="xs"><Text fw={650}>{r.title}</Text>{r.checks.map((c,i)=><Text key={i} size="sm">{i+1}. {c}</Text>)}{r.sources.map(s=><Anchor key={s.url} href={s.url} target="_blank" rel="noopener noreferrer" size="xs">{s.title} <IconExternalLink size={12}/></Anchor>)}</Stack></Paper>)}</>}
  {data.history_summary&&<Paper withBorder p="sm"><Stack gap="xs"><Title order={4}>Опыт сервисного центра</Title><Text size="sm" c="dimmed">{data.history_summary.sample_size} {data.history_summary.limited?'последних ':''}завершённых заявок с одинаковым описанием симптома{data.history_summary.exact_model?' и моделью':' в этой категории'}. Только записанные работы, не вероятность причины неисправности.</Text>{data.history_summary.works.map(w=><Group key={w.title} justify="space-between" wrap="wrap"><Text size="sm">{w.title}</Text><Badge variant="light" color="gray" tt="none">{w.orders} из {data.history_summary.sample_size}</Badge></Group>)}{!data.history_summary.works.length&&<Text size="sm" c="dimmed">Повторяющихся позиций работ пока нет.</Text>}</Stack></Paper>}
  <Title order={4}>Из завершённых ремонтов</Title>{data.cases.map(c=><Paper key={c.id} withBorder p="sm"><Stack gap={5}><Group justify="space-between" wrap="wrap"><Text fw={650}>{c.device}</Text>{openOrder?<Anchor component="button" type="button" onClick={()=>{O(false);openOrder(c.id)}}>#{c.number||number(c.id)}</Anchor>:<Text size="xs" c="dimmed">#{c.number||number(c.id)}</Text>}</Group><Text size="sm" c="dimmed">{c.issue}</Text><Text size="sm" className="preserve">{c.diagnosis}</Text>{c.works.length>0&&<Group gap={4} wrap="wrap">{c.works.map((w,i)=><Badge key={i} variant="light" color="gray" tt="none">{w.title} × {w.qty}</Badge>)}</Group>}</Stack></Paper>)}
  {!data.cases.length&&<Text size="sm" c="dimmed">Похожие завершённые ремонты не найдены.</Text>}{!data.references.length&&<Text size="sm" c="dimmed">Нет справочной карточки для этого симптома.</Text>}
 </Stack>}</Load>}</Stack></Modal></>
}

export function GuidePage(){
 const q=useData(['staff-guide'],'/guide'),[filter,F]=useState('');
 return <Stack gap="md" maw={1020}><Heading title="Руководство сотрудника"/><TextInput aria-label="Поиск по руководству" placeholder="Найти в руководстве" leftSection={<IconSearch size={17}/>} value={filter} onChange={e=>F(e.currentTarget.value)}/><Load query={q}>{data=>{
  const sections=data.markdown.split(/(?=^## )/m).filter(s=>s.trim());
  const matched=sections.filter(s=>!filter.trim()||s.toLocaleLowerCase('ru').includes(filter.trim().toLocaleLowerCase('ru')));
  return <Stack gap="sm">{matched.map((s,i)=><Paper key={i} withBorder p={{base:'md',sm:'lg'}} className="staff-guide-section"><ReactMarkdown>{s}</ReactMarkdown></Paper>)}{!matched.length&&<Text c="dimmed">Ничего не найдено</Text>}</Stack>
 }}</Load></Stack>
}
