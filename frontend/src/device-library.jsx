import React,{useState} from 'react';
import {Anchor,Badge,Box,Button,Group,Modal,Paper,SimpleGrid,Stack,Switch,Text,Title} from '@mantine/core';
import {IconBook2} from '@tabler/icons-react';
import {useQuery} from '@tanstack/react-query';
import {api} from './api.js';
import {Heading,Load,useData,useAction} from './shared.jsx';

const identityKey=value=>String(value||'').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
const technical=r=>Object.keys(r.specs||{}).some(key=>!['Производитель','Дата выпуска','Год выпуска'].includes(key));
const modelCodes=r=>{
 const seen=new Set([identityKey(r.name)]);
 return (r.identifiers||r.aliases||[]).filter(value=>{const key=identityKey(value);if(!key||seen.has(key))return false;seen.add(key);return true});
};

export function DeviceLibraryCard({category,model}){
 const [opened,O]=useState(false);
 const q=useQuery({queryKey:['device-library-lookup',category,model],queryFn:({signal})=>api('/device-library/lookup?'+new URLSearchParams({category,q:model}),'GET',undefined,signal),enabled:!!model&&model.trim().length>=2,staleTime:30000});
 const items=q.data?.enabled?q.data.items:[];
 if(!items?.length)return null;
 const single=items.length===1&&!q.data.more,first=items[0],possible=items.some(r=>r.match_kind==='possible');
 const summary=possible?'Возможное совпадение. Сверьте модель.':single?(Object.entries(first.specs).filter(([k])=>k!=='Производитель').slice(0,3).map(([k,v])=>k+': '+v).join(' · ')||'Известны только название и идентификаторы модели.'):'Найдено несколько вариантов. Сверьте модель.';
 return <><Paper withBorder p="xs"><Group justify="space-between" align="start" wrap="wrap" gap={6}><Box flex={1} miw={0}><Text fw={650} size="sm">{single&&!possible?first.name:'Информация о технике'}</Text>{summary&&<Text size="xs" c="dimmed">{summary}</Text>}</Box><Button type="button" variant="subtle" size="compact-sm" leftSection={<IconBook2 size={16}/>} onClick={()=>O(true)}>{items.some(technical)?'Характеристики':'Сведения о модели'}</Button></Group></Paper>
 {opened&&<Modal opened onClose={()=>O(false)} title="Информация о технике" size="lg" zIndex={1500}><Stack>{possible&&<Text size="sm" c="dimmed">В описании есть дополнительные сведения. Сверьте модель и её модификацию.</Text>}{!single&&<Text size="sm" c="dimmed">Несколько вариантов модели. Сверьте заводской артикул.{q.data.more?' Показано до 6 вариантов.':''}</Text>}{items.map(r=><Paper withBorder p="md" key={r.id}><Stack gap="sm"><Title order={4}>{r.name}</Title>{!technical(r)&&<Text size="sm" c="dimmed">В установленном каталоге нет аппаратных характеристик этой модели. Не используйте идентификатор как подтверждение комплектации.</Text>}<SimpleGrid cols={{base:1,sm:2}}>{Object.entries(r.specs).map(([k,v])=><Box key={k}><Text size="xs" c="dimmed">{k}</Text><Text size="sm">{v}</Text></Box>)}</SimpleGrid>{modelCodes(r).length>0&&<Box><Text size="xs" c="dimmed">Идентификаторы модели</Text><Text size="sm">{modelCodes(r).slice(0,12).join(' · ')}{modelCodes(r).length>12?' …':''}</Text></Box>}{r.upstream_verified&&<Text size="xs" c="dimmed">Data from TechAPI · сведения о заводской комплектации. Сверьте модификацию; совместимость запчастей не подтверждается.</Text>}{r.source_urls?.length>0&&<Anchor href={r.source_urls[0]} target="_blank" rel="noopener noreferrer" size="xs">Источник характеристик</Anchor>}{r.manufacturer_url&&<Anchor href={r.manufacturer_url} target="_blank" rel="noopener noreferrer" size="sm">Сайт производителя</Anchor>}</Stack></Paper>)}</Stack></Modal>}</>;
}
export function DeviceLibrarySettings(){
 const action=useAction(),settings=useData(['device-library-settings'],'/device-library/settings');
 return <Stack gap="md" maw={820}><Heading title="Справочник техники" sub="Готовые локальные каталоги"/>
 <Load query={settings}>{r=><Stack gap="md"><Paper withBorder p="md"><Switch label="Включить справочник техники" description="Показывать сведения о модели и доступные характеристики при приёмке и в существующих заявках." checked={r.enabled} disabled={action.busy} onChange={e=>action.run(()=>api('/device-library/settings','PUT',{enabled:e.currentTarget.checked}))}/></Paper><Paper withBorder p="md"><Stack gap="md"><Title order={4}>Источники данных</Title>{r.sources.map(s=><Box key={s.key}><Group justify="space-between" wrap="wrap"><Anchor href={s.url} target="_blank" rel="noopener noreferrer" size="sm" fw={600}>{s.name}</Anchor><Badge variant="light" color={s.available?'teal':'gray'}>{s.available?s.count.toLocaleString('ru-RU')+' записей':'Не установлен'}</Badge></Group><Text size="xs" c="dimmed">{s.key==='foomatic'?'Принтеры и МФУ: технология, разрешение, языки печати, драйверы.':s.key==='techapi'?'Смартфоны, планшеты, ноутбуки и мониторы: аппаратные параметры из записей, помеченных источником как проверенные.':'Android-устройства: модель, артикулы, процессор и память, если известны.'}</Text>{s.available&&<Text size="xs" c="dimmed">Записей с техническими данными: {s.technical_count?.toLocaleString('ru-RU')??'—'} из {s.count.toLocaleString('ru-RU')}. Остальные помогают определить модель.</Text>}<Text size="xs" c="dimmed">{s.license}</Text></Box>)}<Text size="sm" c="dimmed">Данные поставляются с образом Docker. В процессе работы SC не скачивает информацию, не обращается к внешним API и не передаёт номера устройств. Обновление пакетов выполняется при обновлении версии SC.</Text></Stack></Paper></Stack>}</Load></Stack>;
}
