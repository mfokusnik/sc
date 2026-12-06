import React,{useState} from 'react';
import {Autocomplete,Box,Button,Group,Loader,Popover,ScrollArea,Stack,Text,TextInput,Textarea,UnstyledButton} from '@mantine/core';
import {useDebouncedValue} from '@mantine/hooks';
import {useQuery} from '@tanstack/react-query';
import {IconDeviceLaptop,IconChevronDown} from '@tabler/icons-react';
import {api,dateTime} from './api.js';
import {Load,Status} from './shared.jsx';
import {DeviceLibraryCard} from './device-library.jsx';

export function ModelInput({category,value,onChange,error,readOnly,onModelCommit,autofocus=false,libraryEnabled=false}){
 const [focused,F]=useState(false),[term]=useDebouncedValue(value.trim(),180);
 const current=value.trim(),stable=term===current;
 const q=useQuery({queryKey:['intake-models',category,term,libraryEnabled],queryFn:({signal})=>api('/intake/models?'+new URLSearchParams({category,q:term}),'GET',undefined,signal),enabled:!readOnly&&focused&&stable&&term.length!==1,staleTime:30000});
 const data=focused&&stable?(q.data||[]):[];
 const counts=new Map(data.map(x=>[x.value,x.source==='library'?'Справочник':x.uses+' заяв.']));
 return <Stack gap={4}><Autocomplete label="Модель / описание" aria-label="Модель / описание" required maxLength={240} data-autofocus={autofocus&&!readOnly?true:undefined} autoComplete="off" readOnly={readOnly} value={value} error={error} data={data.map(x=>x.value)} filter={({options})=>options} limit={8} maxDropdownHeight={300} comboboxProps={{withinPortal:true,zIndex:1000}} onFocus={()=>F(true)} onBlur={()=>{F(false);onModelCommit?.(value)}} onChange={onChange} onOptionSubmit={v=>onModelCommit?.(v)} rightSection={focused&&(!stable||q.isFetching)?<Loader size="xs"/>:null} renderOption={({option})=><Group justify="space-between" wrap="nowrap" w="100%"><Text size="sm" style={{overflowWrap:'anywhere'}}>{option.value}</Text><Text size="xs" c="dimmed" style={{whiteSpace:'nowrap'}}>{counts.get(option.value)}</Text></Group>}/>{libraryEnabled&&!focused&&<DeviceLibraryCard category={category} model={current}/>}</Stack>;
}

export function useIntakePhrases(category,device,defaults){
 const q=useQuery({queryKey:['intake-phrases',category,device],queryFn:({signal})=>api('/intake/phrases?'+new URLSearchParams({category,device}),'GET',undefined,signal),enabled:!!device.trim(),staleTime:60000});
 return q.data||defaults||{};
}

export function QuickText({label,value,onChange,phrases=[],required=false,error,minRows=1,maxLength=2000}){
 const [expanded,E]=useState(false),[search,S]=useState('');
 const filled=!!value.trim(),existing=new Set(value.split(';').map(x=>x.trim().toLocaleLowerCase()));
 const shown=phrases.filter(x=>x.trim()&&!existing.has(x.trim().toLocaleLowerCase()));
 const visible=shown.slice(0,3);
 const matching=shown.filter(x=>x.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()));
 const pick=x=>{const next=filled?value.trimEnd().replace(/;\s*$/,'')+'; '+x:x;if(next.length<=maxLength){onChange(next);E(false);S('')}};
 return <Stack gap={5}><Textarea label={label} aria-label={label} required={required} autosize minRows={minRows} maxLength={maxLength} value={value} error={error} onChange={e=>onChange(e.currentTarget.value)}/>
 {shown.length>0&&<Group gap={5} className="intake-quick-phrases" aria-label={'Быстрый ввод: '+label}>
 {!filled&&visible.map(x=><Button key={x} size="compact-sm" type="button" variant="default" onClick={()=>pick(x)}>{x}</Button>)}
 {(filled||shown.length>3)&&<Popover opened={expanded} onChange={v=>{E(v);if(!v)S('')}} position="bottom-start" width={300} withinPortal zIndex={1000} shadow="md" trapFocus><Popover.Target><Button type="button" size="compact-sm" variant="subtle" color="gray" rightSection={<IconChevronDown size={12}/>} onClick={()=>E(v=>!v)}>{filled?'Добавить фразу':'Ещё'}</Button></Popover.Target><Popover.Dropdown className="quick-phrase-menu"><Stack gap={6}><TextInput data-autofocus aria-label={'Поиск фразы: '+label} placeholder="Найти фразу" value={search} onChange={e=>S(e.currentTarget.value)}/><ScrollArea.Autosize mah={230}><Stack gap={2}>{matching.map(x=><UnstyledButton key={x} type="button" className="quick-phrase-option" onClick={()=>pick(x)}>{x}</UnstyledButton>)}{!matching.length&&<Text size="sm" c="dimmed" p="xs">Нет совпадений</Text>}</Stack></ScrollArea.Autosize></Stack></Popover.Dropdown></Popover>}
 </Group>}</Stack>;
}

export function RecentClientDevices({clientId,meta,onSelect}){
 const [all,A]=useState(false);
 const q=useQuery({queryKey:['intake-client-devices',clientId],queryFn:({signal})=>api('/intake/client-devices/'+clientId,'GET',undefined,signal),enabled:!!clientId,staleTime:30000});
 const rows=q.data||[];
 if(!rows.length)return null;
 return <Box className="intake-client-devices"><Group justify="space-between" mb={4}><Text size="xs" fw={650} c="dimmed">Ранее принимали от клиента</Text>{rows.length>3&&<Button type="button" size="compact-xs" variant="subtle" color="gray" onClick={()=>A(!all)}>{all?'Свернуть':'Все '+rows.length}</Button>}</Group><Stack gap={4}>{rows.slice(0,all?6:3).map((r,i)=><UnstyledButton type="button" key={i} className="intake-device-choice" onClick={()=>onSelect(r)}><Group wrap="nowrap" gap={8}><IconDeviceLaptop size={17} stroke={1.6}/><Box style={{minWidth:0}}><Text size="sm" fw={550} truncate>{r.device}</Text><Text size="xs" c="dimmed">{meta.categories[r.category]||r.category}{r.serial_number?' · S/N '+r.serial_number:''}</Text></Box></Group></UnstyledButton>)}</Stack></Box>;
}


// Explicit lookup, not a live scan of history on every keystroke.
export function DeviceHistory({category,serial,exclude,meta,onModel,openOrder}){
 const current=(serial||'').trim();
 const [requested,R]=useState(null);
 const active=!!requested&&requested.category===category&&requested.serial_number===current&&requested.exclude===exclude;
 const q=useQuery({queryKey:['device-history',requested],queryFn:({signal})=>api('/intake/device-history','POST',requested,signal),enabled:active,staleTime:0});
 if(current.length<5)return null;
 const search=()=>{if(active)q.refetch();else R({category,serial_number:current,exclude})};
 return <Stack gap={5}><Button type="button" variant="subtle" size="compact-sm" style={{alignSelf:'flex-start'}} onClick={search} loading={active&&q.isFetching}>История по серийному номеру</Button>
 {active&&<Load query={q}>{data=><Box className="intake-client-devices"><Stack gap="xs">
 <Group justify="space-between"><Text size="sm" fw={650}>Совпадения по номеру</Text><Button type="button" variant="subtle" color="gray" size="compact-xs" onClick={()=>R(null)}>Скрыть</Button></Group>
 {!data.usable?<Text size="xs" c="dimmed">Укажите полный серийный номер, не условное обозначение.</Text>:!data.items.length?<Text size="xs" c="dimmed">Точных совпадений нет.</Text>:<>
 <Text size="xs" c="dimmed">Сверьте модель и наклейку: одинаковые номера не доказывают, что это один аппарат. Клиент и гарантия автоматически не переносятся.{data.limited?' Показаны последние 20 записей.':''}</Text>
 {data.items.map(r=><Box key={r.id} className="intake-device-choice"><Stack gap={3}><Group justify="space-between" wrap="wrap"><Text size="sm" fw={600}>#{r.number} · {r.device||'Модель не указана'}</Text><Status value={r.status} labels={meta.statuses}/></Group><Text size="xs" c="dimmed">{r.created_at?dateTime(r.created_at):'Дата неизвестна'}{r.archived?' · Архив':''}</Text>
 {r.works.map((w,i)=><Text key={i} size="xs">{w.title}{w.warranty_until?' · срок до '+w.warranty_until.split('-').reverse().join('.'):''}</Text>)}
 <Group gap="xs">{onModel&&r.device&&<Button type="button" size="compact-xs" variant="light" onClick={()=>onModel(r.device)}>Использовать модель</Button>}{openOrder&&<Button type="button" size="compact-xs" variant="subtle" onClick={()=>openOrder(r.id)}>Открыть заявку</Button>}</Group></Stack></Box>)}
 </>}
 </Stack></Box>}</Load>}</Stack>;
}


// Upload only on an explicit action; candidates are never applied automatically.
export function LabelReader({onModel,onSerial}){
 const available=useQuery({queryKey:['label-reader-available'],queryFn:({signal})=>api('/intake/label-reader','GET',undefined,signal),staleTime:300000});
 const [result,R]=useState(null),[busy,B]=useState(false),[error,E]=useState('');
 const input=React.useRef(null),camera=React.useRef(null),gate=React.useRef(false),mounted=React.useRef(true);
 React.useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[]);
 if(!available.data?.available)return null;
 const read=async file=>{if(!file||gate.current)return;gate.current=true;B(true);R(null);E('');try{
   if(file.size>6*1024*1024)throw Error('Фотография должна быть не больше 6 МБ');
   const body=new FormData();body.append('file',file);const data=await api('/intake/label-reader','POST',body);
   if(mounted.current)R(data);
 }catch(e){if(mounted.current)E(e.message)}finally{gate.current=false;if(mounted.current)B(false)}};
 return <Stack gap={5}><input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={e=>{const file=e.currentTarget.files?.[0];e.currentTarget.value='';read(file)}}/>
 <input ref={camera} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" hidden onChange={e=>{const file=e.currentTarget.files?.[0];e.currentTarget.value='';read(file)}}/>
 <Group className="label-reader-actions" gap={4}><Button type="button" variant="light" size="sm" hiddenFrom="sm" loading={busy} onClick={()=>camera.current?.click()}>Снять наклейку</Button><Button type="button" variant="subtle" size="compact-sm" loading={busy} onClick={()=>input.current?.click()}>Прочитать наклейку с фото</Button></Group>
 {error&&<Text size="xs" c="red" role="alert">{error}</Text>}
 {result&&<Box className="intake-client-devices"><Stack gap={5}><Group justify="space-between"><Text size="xs" fw={650}>Распознано на наклейке</Text><Button type="button" variant="subtle" size="compact-xs" onClick={()=>R(null)}>Скрыть</Button></Group>
 <Text size="xs" c="dimmed">Сверьте значения с наклейкой. Фото не сохраняется, поля не меняются без вашего выбора.</Text>
 {result.models.map(v=><Button type="button" variant="light" size="compact-sm" key={'m:'+v} onClick={()=>onModel(v)}>Модель: {v}</Button>)}
 {result.serials.map(v=><Button type="button" variant="light" size="compact-sm" key={'s:'+v} onClick={()=>onSerial(v)}>S/N: {v}</Button>)}
 {!!result.codes?.length&&<><Text size="xs" c="dimmed">Штрихкоды: выбирайте только код, который действительно обозначает серийный номер.</Text>{result.codes.map(c=><Button type="button" variant="default" size="compact-sm" key={'b:'+c.value} onClick={()=>onSerial(c.value)}>Код: {c.value} ({c.format})</Button>)}</>}
 {result.warning&&<Text size="xs" c="orange">{result.warning}</Text>}
 {!result.models.length&&!result.serials.length&&!result.codes?.length&&<Text size="xs">Не найдены поля Model/S/N или подходящие коды. Снимите наклейку крупнее и без бликов.</Text>}</Stack></Box>}</Stack>
}
