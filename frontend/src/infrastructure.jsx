import React,{useState,useEffect} from 'react';
import {Alert,Badge,Button,Group,Paper,Select,SimpleGrid,Stack,Switch,Text,TextInput,Progress} from '@mantine/core';
import {Load,useAction,useData,notify} from './shared.jsx';
import {api} from './api.js';
const gb=n=>n==null?'—':(n/1073741824).toFixed(1)+' ГБ';
const percent=(total,free)=>total>0&&free!=null?Math.max(0,Math.min(100,100*(total-free)/total)):0;
export function Infrastructure(){
 const q=useData(['infrastructure'],'/infrastructure',true,{refetchInterval:30000});
 return <Load query={q}>{data=><Panel data={data} refresh={()=>q.refetch()}/>}</Load>;
}
function Panel({data,refresh}){
 const [v,V]=useState(data.settings),[dns,D]=useState(null);
 const [edited,E]=useState(false);
 const action=useAction();
 useEffect(()=>{if(!edited)V(data.settings)},[data.settings,edited]);
 const patch=x=>{V(old=>({...old,...x}));E(true);D(null)};
 const s=data.stats;
 return <Paper withBorder radius="lg" p="lg"><Stack gap="md">
 <Group justify="space-between"><div><Text fw={750} size="lg">Сервер и домены</Text><Text c="dimmed" size="sm">Маршрутизация, HTTPS и состояние установки</Text></div><Button variant="light" size="xs" onClick={refresh}>Обновить</Button></Group>
 <SimpleGrid cols={{base:1,sm:3}}>
 <Stack gap={4}><Text c="dimmed" size="xs">Диск тома резервных копий</Text><Text fw={650}>{gb(s.disk_total-s.disk_free)} / {gb(s.disk_total)}</Text><Progress value={percent(s.disk_total,s.disk_free)}/></Stack>
 <Stack gap={4}><Text c="dimmed" size="xs">Память (видимая ОС)</Text><Text fw={650}>{s.memory_total!=null?gb(s.memory_total-s.memory_available):'—'} / {gb(s.memory_total)}</Text><Progress value={percent(s.memory_total,s.memory_available)}/></Stack>
 <Stack gap={4}><Text c="dimmed" size="xs">Нагрузка ОС (1 / 5 / 15 мин)</Text><Text fw={650}>{s.load?.map(n=>n.toFixed(2)).join(' / ')||'—'}</Text><Text size="xs" c="dimmed">{s.cpu_count||'—'} логических CPU</Text></Stack>
 </SimpleGrid>
 <Group><Badge variant="light" color="green">SC · 9232</Badge><Badge variant="light" color={data.services?.site===true?'green':data.services?.site===false?'red':'gray'}>Сайт · 9233{data.services?.site===false?' · недоступен':''}</Badge><Badge variant="light" color="green">PostgreSQL доступен</Badge><Badge variant="light" color={data.proxy_ok?'green':'gray'}>{data.managed?(data.proxy_ok?'Caddy доступен':'Caddy недоступен'):'Локальный / внешний прокси'}</Badge></Group>
 {!data.managed?<Alert color="blue">Управление доменами включается при установке через compose.vps.yaml. В локальной установке настройка публичного URL ниже остаётся доступной.</Alert>:<>
 <Alert color="blue">Создайте A-записи доменов у регистратора. Caddy автоматически обслуживает HTTPS. Доступ для восстановления: SSH-туннель к 127.0.0.1:9232.</Alert>
 <Group align="end"><TextInput style={{flex:1}} label="Публичный IPv4 сервера" description="Адрес из панели VPS. Проверяется DNS; можно изменить вручную." value={v.ip} onChange={e=>patch({ip:e.currentTarget.value})}/><Button variant="light" loading={action.busy} onClick={()=>action.run(()=>api('/infrastructure/detect-ip','POST'),r=>patch({ip:r.ip}))}>Определить IP</Button></Group>
 <Select label="Публичный сайт" allowDeselect={false} value={v.site_mode} onChange={site_mode=>patch({site_mode})} data={[{value:'off',label:'Не публиковать'},{value:'domain',label:'Домен'},{value:'ip',label:'По IP, HTTPS :8443'}]}/>
 {v.site_mode==='domain'&&<><TextInput label="Домен сайта" placeholder="example.ru" value={v.site_domain} onChange={e=>patch({site_domain:e.currentTarget.value})}/><Switch label="Перенаправлять www на основной домен" checked={v.www} onChange={e=>patch({www:e.currentTarget.checked})}/></>}
 <Select label="Рабочая система" allowDeselect={false} value={v.staff_mode} onChange={staff_mode=>patch({staff_mode})} data={[{value:'private',label:'Только SSH-туннель / закрытый доступ'},{value:'domain',label:'Домен или поддомен'},{value:'ip',label:'По IP, HTTPS'}]}/>
 {v.staff_mode==='domain'&&<TextInput label="Домен SC" placeholder="sc.example.ru" value={v.staff_domain} onChange={e=>patch({staff_domain:e.currentTarget.value})}/>}
 {v.ip&&<Text size="xs" c="dimmed">DNS у регистратора: {[(v.site_mode==='domain'&&v.site_domain), (v.site_mode==='domain'&&v.www&&v.site_domain&&'www.'+v.site_domain),(v.staff_mode==='domain'&&v.staff_domain)].filter(Boolean).map(host=>host+' · A · '+v.ip).join(' / ')||'Для IP-режима записи не нужны'}</Text>}
 {dns?.map(r=><Group key={r.host} justify="space-between"><Text size="sm">{r.host} → {r.addresses.join(', ')||'запись не найдена'}</Text><Badge color={r.matches===true?'green':r.matches===false?'red':'gray'}>{r.matches===true?'Совпадает':r.matches===false?'Не совпадает':'IP не указан'}</Badge></Group>)}
 <Group><Button variant="light" loading={action.busy} onClick={()=>action.run(()=>api('/infrastructure/check','POST',v),r=>D(r.dns))}>Проверить DNS</Button><Button loading={action.busy} disabled={!data.proxy_ok||!edited} onClick={()=>action.run(()=>api('/infrastructure','PUT',v),r=>{V(r.settings);E(false);D(null);notify('Маршруты сохранены. Выпуск сертификатов может занять время.');refresh()})}>Применить маршруты</Button></Group>
 {Object.entries(data.urls).filter(([,url])=>url).map(([k,url])=><Group key={k} justify="space-between" wrap="wrap"><Text component="a" href={url} target="_blank" rel="noopener noreferrer" size="sm">{k==='site'?'Сайт':'SC'} · {url}</Text><Badge color={data.tls[k]?.ready?'green':'yellow'}>{data.tls[k]?.ready?'HTTPS готов':'Сертификат ожидается'}</Badge>{data.tls[k]?.expires&&<Text size="xs" c="dimmed">До {data.tls[k].expires}</Text>}</Group>)}
 </>}
 </Stack></Paper>
}
