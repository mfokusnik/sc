import React from 'react';
import {Anchor,Badge,Box,Group,Paper,Stack,Switch,Text} from '@mantine/core';
import {IconCpu} from '@tabler/icons-react';
import {useQuery} from '@tanstack/react-query';
import {api} from './api.js';
import {Heading,Load,useData,useAction} from './shared.jsx';

export function DeviceLibraryCard({category,model}){
 const q=useQuery({queryKey:['device-library-lookup',category,model],queryFn:({signal})=>api('/device-library/lookup?'+new URLSearchParams({category,q:model}),'GET',undefined,signal),enabled:!!model&&model.trim().length>=2,staleTime:30000});
 const facts=q.data?.enabled?q.data.repair_facts||[]:[];
 if(!facts.length)return null;
 return <Paper withBorder p="sm" className="device-tech-context" role="note" aria-label="Техническая справка по модели">
  <Group align="flex-start" gap="sm" wrap="nowrap">
   <IconCpu size={19} stroke={1.7} style={{flexShrink:0,marginTop:2}}/>
   <Box style={{minWidth:0}}>
    <Text fw={650} size="sm">Техническая справка</Text>
    <Text size="sm" mt={3}>{facts.map(f=>f.label+': '+f.value).join(' · ')}</Text>
   </Box>
  </Group>
 </Paper>;
}

export function DeviceLibrarySettings(){
 const action=useAction(),settings=useData(['device-library-settings'],'/device-library/settings');
 return <Stack gap="md" maw={820}><Heading title="Справочник техники" sub="Автоматическая техническая справка в заявках"/>
 <Load query={settings}>{r=><Stack gap="md"><Paper withBorder p="md"><Switch label="Показывать техническую справку инженеру" description="Включено по умолчанию. В заявке появляется автоматически, только если модель определена достаточно точно и в каталоге есть полезные технические сведения. Ничего открывать или искать не нужно." checked={r.enabled} disabled={action.busy} onChange={e=>action.run(()=>api('/device-library/settings','PUT',{enabled:e.currentTarget.checked}))}/></Paper><Paper withBorder p="md"><Stack gap="md"><Text fw={650}>Локальные источники</Text>{r.sources.map(s=><Box key={s.key}><Group justify="space-between" wrap="wrap"><Anchor href={s.url} target="_blank" rel="noopener noreferrer" size="sm" fw={600}>{s.name}</Anchor><Badge variant="light" color={s.available?'teal':'gray'}>{s.available?s.count.toLocaleString('ru-RU')+' записей':'Не установлен'}</Badge></Group><Text size="xs" c="dimmed">{s.key==='foomatic'?'Принтеры и МФУ: технология, разрешение, языки печати, драйверы.':s.key==='techapi'?'Смартфоны, планшеты, ноутбуки и мониторы: технические параметры из записей с отметкой verified.':'Android-устройства: модель, заводские коды и доступные аппаратные параметры.'}</Text>{s.available&&<Text size="xs" c="dimmed">Записей с техническими данными: {s.technical_count?.toLocaleString('ru-RU')??'—'} из {s.count.toLocaleString('ru-RU')}.</Text>}<Text size="xs" c="dimmed">{s.license}</Text></Box>)}<Text size="sm" c="dimmed">Данные поставляются с образом Docker. Во время работы SC обращается только к локальным файлам. Если для модели нет надёжного совпадения или полезных сведений, техническая справка не занимает место в заявке.</Text></Stack></Paper></Stack>}</Load></Stack>;
}
