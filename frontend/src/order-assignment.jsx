import React from 'react';
import {Button,Group,Select,Stack,Text} from '@mantine/core';
import {useData} from './shared.jsx';

export function IntakeAssignee({uid,value,onChange,busy=false,batch=false}){
 const q=useData(['assignees'],'/assignees');
 const rows=q.data||[];
 const own=rows.some(u=>u.id===uid);
 return <Stack gap={4}><Group align="end" wrap="wrap" gap="xs">
 <Select style={{flex:1,minWidth:180}} label={batch?'Исполнитель всей партии (необязательно)':'Исполнитель (необязательно)'} placeholder={q.isPending?'Загрузка сотрудников…':'Не назначен'} data={rows.map(u=>({value:String(u.id),label:u.name+(u.id===uid?' · Вы':'')}))} value={value} clearable searchable disabled={busy||q.isPending} onChange={onChange}/>
 {own&&<Button type="button" variant="light" disabled={busy||value===String(uid)} onClick={()=>onChange(String(uid))}>Назначить себя</Button>}
 </Group><Text size="xs" c="dimmed">{q.isError?'Список сотрудников недоступен. Можно принять без исполнителя.':batch?'Можно оставить пустым и распределить картриджи позже.':'Можно принять без назначения: заявка будет видна в очереди «Без исполнителя».'}</Text></Stack>;
}
