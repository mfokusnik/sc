import React,{useEffect,useState} from 'react';
import {Alert,Button,Group,Paper,Stack,Text,Title} from '@mantine/core';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {MoveList} from './personal-workspace.jsx';
import {requiredColumns} from './journal-layout.js';
import {api} from './api.js';
import {useQueryClient} from '@tanstack/react-query';

export function JournalLayoutSettings({dirty}){
 const q=useData(['journal-layout'],'/journal-layout');
 return <Load query={q}>{data=><Editor data={data} dirty={dirty}/>}</Load>;
}
function Editor({data,dirty}){
 const [draft,D]=useState(data.columns),[reset,R]=useState(false);
 const action=useAction(),qc=useQueryClient();
 const changed=reset||JSON.stringify(draft)!==JSON.stringify(data.columns);
 useEffect(()=>{dirty.current=changed;return()=>{dirty.current=false}},[changed,dirty]);
 const save=()=>action.run(()=>api('/journal-layout','PUT',{columns:reset?null:draft}),r=>{qc.setQueryData(['journal-layout'],r);qc.setQueryData(['meta'],m=>m?{...m,journal_layout:r}:m);D(r.columns);R(false);dirty.current=false;notify('Общий вид журнала сохранён')});
 return <Stack maw={900}><Heading title="Таблица заявок" sub="Общий вид журнала для сотрудников"/>
 <Text size="sm">Выберите колонки и порядок отображения. Сотрудники с личной настройкой таблицы сохранят свой вид. Дополнительные поля создаются в разделе «Приёмка и хранение»; здесь их можно вынести в отдельные колонки.</Text>
 <Paper withBorder p="md"><Stack gap="xs"><Title order={4}>Предпросмотр заголовков</Title><Group gap={5} wrap="wrap">{draft.map(k=><Paper key={k} withBorder p={8}><Text size="xs" fw={600}>{data.choices[k]||k}</Text></Paper>)}</Group></Stack></Paper>
 <MoveList title="Видимые колонки и порядок" values={draft.filter(k=>Object.hasOwn(data.choices,k))} choices={data.choices} required={requiredColumns} searchable onChange={v=>{if(v.length<=80){D(v);R(false)}}}/>
 {reset&&<Alert color="blue">После сохранения будет восстановлен стандартный вид, включая общую колонку дополнительных полей.</Alert>}
 <Group justify="space-between"><Button variant="default" onClick={()=>{D(data.standard);R(true)}}>Стандартный вид</Button><Button loading={action.busy} disabled={!changed} onClick={save}>Сохранить общий вид</Button></Group></Stack>;
}
