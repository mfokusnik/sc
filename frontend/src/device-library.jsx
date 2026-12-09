import React from 'react';
import {Anchor,Badge,Box,Group,Paper,Stack,Switch,Text} from '@mantine/core';
import {Heading,Load,useData,useAction} from './shared.jsx';
import {api} from './api.js';

export function DeviceLibrarySettings(){
 const action=useAction(),settings=useData(['device-library-settings'],'/device-library/settings');
 return <Stack gap="md" maw={820}>
  <Heading title="Каталог моделей" sub="Подсказки при вводе модели на приёмке"/>
  <Load query={settings}>{r=><Stack gap="md">
   <Paper withBorder p="md">
    <Switch
     label="Использовать каталог для автодополнения моделей"
     description="Добавляет найденные названия моделей в подсказки поля «Модель / описание» при приёмке. Не показывает инженеру ремонтные сведения и не подбирает совместимые детали."
     checked={r.enabled}
     disabled={action.busy}
     onChange={e=>action.run(()=>api('/device-library/settings','PUT',{enabled:e.currentTarget.checked}))}
    />
   </Paper>
   <Paper withBorder p="md"><Stack gap="md">
    <Text fw={650}>Источники каталога</Text>
    {r.sources.map(s=><Box key={s.key}>
     <Group justify="space-between" wrap="wrap">
      <Anchor href={s.url} target="_blank" rel="noopener noreferrer" size="sm" fw={600}>{s.name}</Anchor>
      <Badge variant="light" color={s.available?'teal':'gray'}>{s.available?s.count.toLocaleString('ru-RU')+' записей':'Не установлен'}</Badge>
     </Group>
     <Text size="xs" c="dimmed">{s.key==='foomatic'?'Принтеры и МФУ: технология печати, разрешение, языки печати и драйверы.':s.key==='techapi'?'Смартфоны, планшеты, ноутбуки и мониторы: общие параметры из записей, отмеченных источником как проверенные.':'Android-устройства: названия моделей и заводские идентификаторы; аппаратные сведения доступны лишь для небольшой части записей.'}</Text>
     {s.available&&<Text size="xs" c="dimmed">Записей с техническими данными: {s.technical_count?.toLocaleString('ru-RU')??'—'} из {s.count.toLocaleString('ru-RU')}.</Text>}
     <Text size="xs" c="dimmed">{s.license}</Text>
    </Box>)}
    <Text size="sm" c="dimmed">Это каталог названий и общих характеристик, а не ремонтная база. В нём нет гарантированно точных номеров системных плат и ревизий, моделей установленных матриц, распиновок, схем, boardview или подтверждённой совместимости запчастей. SC не должен использовать эти сведения для выбора деталей или ремонтных решений. Каталоги хранятся локально и обновляются вместе с образом Docker.</Text>
   </Stack></Paper>
  </Stack>}</Load>
 </Stack>;
}
