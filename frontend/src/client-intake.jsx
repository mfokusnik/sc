import React,{useEffect,useState} from 'react';
import {ActionIcon,Box,Group,Loader,SimpleGrid,Stack,Text,TextInput,UnstyledButton} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {IconCheck,IconUser} from '@tabler/icons-react';
import {useData} from './shared.jsx';

export const phoneDigits=value=>String(value||'').replace(/\D/g,'').replace(/^8(?=\d{10}$)/,'7');

export function ClientFields({name,phone,selected,onValues,onSelect,readOnly=false,allowSelectedWithoutContact=false,autofocus=true,nameError,phoneError}){
 const [field,F]=useState('phone');
 const [q]=useDebouncedValue(phone.trim(),180),[n]=useDebouncedValue(name.trim(),250);
 const complete=phoneDigits(phone).length>=10&&phoneDigits(phone).length<=20;
 const phoneSearch=useData(['intake-phone',q,n],'/clients/phone-match?'+new URLSearchParams({q,name:n}),!readOnly&&!selected&&complete&&q===phone.trim());
 const nameSearch=useData(['intake-name',n],'/clients/name-match?q='+encodeURIComponent(n),!readOnly&&!selected&&field==='name'&&n.length>=3&&n===name.trim()&&!complete);
 const matches=!selected&&complete&&q===phone.trim()&&n===name.trim()?phoneSearch.data?.items||[]:!selected&&field==='name'&&n===name.trim()&&!complete?nameSearch.data||[]:[];
 const exact=!selected&&complete&&q===phone.trim()&&phoneSearch.data?.complete&&!phoneSearch.data.multiple&&matches.length===1;
 useEffect(()=>{if(!readOnly&&field==='phone'&&exact&&!name.trim())onSelect(matches[0])},[exact,field,name,phone,selected,readOnly]);
 const changePhone=v=>{
  const same=phoneDigits(v)===phoneDigits(phone);
  F('phone');onValues({phone:v,name:selected&&!same?'':name},same?selected:null)
 };
 const changeName=v=>{F('name');onValues({name:v,phone},null)};
 const pick=c=>{F('phone');onSelect(c)};
 return <Stack gap={6}>
  <SimpleGrid cols={{base:1,sm:2}} spacing="sm">
   <TextInput label="Телефон" aria-label="Телефон" autoComplete="tel" inputMode="tel" data-autofocus={autofocus&&!readOnly?true:undefined} readOnly={readOnly} required={!(allowSelectedWithoutContact&&selected)} value={phone} error={phoneError} onChange={e=>changePhone(e.currentTarget.value)} rightSection={selected?<IconCheck size={17} color="var(--mantine-color-teal-6)"/>:complete&&(q!==phone.trim()||phoneSearch.isFetching)?<Loader size="xs"/>:null}/>
   <TextInput label="Клиент" aria-label="Клиент" autoComplete="off" readOnly={readOnly} required={!(allowSelectedWithoutContact&&selected)} value={name} error={nameError} onChange={e=>changeName(e.currentTarget.value)} rightSection={selected?<IconUser size={16} color="var(--mantine-color-teal-6)"/>:null}/>
  </SimpleGrid>
  {selected?<Text size="xs" c="teal">Клиент найден в базе</Text>:matches.length>0?<Box className="client-match-list" role="group" aria-label="Найденные клиенты">
   {complete&&phoneSearch.data?.multiple&&<Text size="xs" p="xs">Этот номер указан у нескольких клиентов. Уточните имя или выберите по последней технике.</Text>}
   {matches.map(c=><UnstyledButton key={c.id} type="button" className="client-match" onClick={()=>pick(c)}><Group justify="space-between" wrap="wrap"><Text fw={600} size="sm">{c.name}</Text><Text c="dimmed" size="xs">{c.phone}</Text></Group>{c.last_device&&<Text size="xs" c="dimmed">Последняя техника · {c.last_device}</Text>}</UnstyledButton>)}
   {phoneSearch.data?.more&&<Text size="xs" p="xs" c="dimmed">Показаны первые 8 совпадений. Введите имя клиента для уточнения.</Text>}
  </Box>:null}
 </Stack>
}
