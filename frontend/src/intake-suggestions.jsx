import React,{useState} from 'react';
import {Autocomplete,Box,Button,Group,Loader,Stack,Text,Textarea,UnstyledButton} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {useQuery} from '@tanstack/react-query';
import {IconDeviceLaptop,IconChevronDown} from '@tabler/icons-react';
import {api} from './api.js';

export function ModelInput({category,value,onChange,error,readOnly,onModelCommit}){
 const [focused,F]=useState(false),[term]=useDebouncedValue(value.trim(),180);
 const current=value.trim(),stable=term===current;
 const q=useQuery({queryKey:['intake-models',category,term],queryFn:({signal})=>api('/intake/models?'+new URLSearchParams({category,q:term}),'GET',undefined,signal),enabled:!readOnly&&focused&&stable&&term.length!==1,staleTime:30000});
 const data=focused&&stable?(q.data||[]):[];
 const counts=new Map(data.map(x=>[x.value,x.uses]));
 return <Autocomplete label="Модель / описание" aria-label="Модель / описание" required maxLength={240} autoComplete="off" readOnly={readOnly} value={value} error={error} data={data.map(x=>x.value)} filter={({options})=>options} limit={8} maxDropdownHeight={300} comboboxProps={{withinPortal:true,zIndex:1000}} onFocus={()=>F(true)} onBlur={()=>{F(false);onModelCommit?.(value)}} onChange={onChange} onOptionSubmit={v=>onModelCommit?.(v)} rightSection={focused&&(!stable||q.isFetching)?<Loader size="xs"/>:null} renderOption={({option})=><Group justify="space-between" wrap="nowrap" w="100%"><Text size="sm" style={{overflowWrap:'anywhere'}}>{option.value}</Text><Text size="xs" c="dimmed" style={{whiteSpace:'nowrap'}}>{counts.get(option.value)} заяв.</Text></Group>}/>;
}

export function useIntakePhrases(category,device,defaults){
 const q=useQuery({queryKey:['intake-phrases',category,device],queryFn:({signal})=>api('/intake/phrases?'+new URLSearchParams({category,device}),'GET',undefined,signal),enabled:!!device.trim(),staleTime:60000});
 return q.data||defaults||{};
}

export function QuickText({label,value,onChange,phrases=[],required=false,error,minRows=1,maxLength=2000}){
 const [expanded,E]=useState(false);
 const filled=!!value.trim();
 const existing=new Set(value.split(';').map(x=>x.trim().toLocaleLowerCase()));
 const shown=phrases.filter(x=>x.trim()&&!existing.has(x.trim().toLocaleLowerCase()));
 const visible=expanded?shown:shown.slice(0,3);
 const pick=x=>{const next=filled?value.trimEnd().replace(/;\s*$/,'')+'; '+x:x;if(next.length<=maxLength){onChange(next);E(false)}};
 // A second phrase appends only after an explicit click; never replace a draft.
 return <Stack gap={5}><Textarea label={label} aria-label={label} required={required} autosize minRows={minRows} maxLength={maxLength} value={value} error={error} onChange={e=>onChange(e.currentTarget.value)}/>
 {filled&&!expanded&&shown.length>0&&<Group gap={0}><Button type="button" size="compact-xs" variant="subtle" color="gray" onClick={()=>E(true)}>Добавить фразу</Button></Group>}{(!filled||expanded)&&visible.length>0&&<Group gap={5} className="intake-quick-phrases" aria-label={'Быстрый ввод: '+label}>{visible.map(x=><Button key={x} size="compact-sm" type="button" variant="default" onClick={()=>pick(x)}>{x}</Button>)}{(shown.length>3||expanded)&&<Button type="button" size="compact-sm" variant="subtle" color="gray" rightSection={<IconChevronDown size={12}/>} onClick={()=>E(!expanded)}>{expanded?'Свернуть':'Ещё'}</Button>}</Group>}</Stack>;
}

export function RecentClientDevices({clientId,meta,onSelect}){
 const [all,A]=useState(false);
 const q=useQuery({queryKey:['intake-client-devices',clientId],queryFn:({signal})=>api('/intake/client-devices/'+clientId,'GET',undefined,signal),enabled:!!clientId,staleTime:30000});
 const rows=q.data||[];
 if(!rows.length)return null;
 return <Box className="intake-client-devices"><Group justify="space-between" mb={4}><Text size="xs" fw={650} c="dimmed">Ранее принимали от клиента</Text>{rows.length>3&&<Button type="button" size="compact-xs" variant="subtle" color="gray" onClick={()=>A(!all)}>{all?'Свернуть':'Все '+rows.length}</Button>}</Group><Stack gap={4}>{rows.slice(0,all?6:3).map((r,i)=><UnstyledButton type="button" key={i} className="intake-device-choice" onClick={()=>onSelect(r)}><Group wrap="nowrap" gap={8}><IconDeviceLaptop size={17} stroke={1.6}/><Box style={{minWidth:0}}><Text size="sm" fw={550} truncate>{r.device}</Text><Text size="xs" c="dimmed">{meta.categories[r.category]||r.category}{r.serial_number?' · S/N '+r.serial_number:''}</Text></Box></Group></UnstyledButton>)}</Stack></Box>;
}
