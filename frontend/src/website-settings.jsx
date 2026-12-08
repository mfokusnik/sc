import React,{useEffect,useState} from 'react';
import {Alert,Button,Group,MultiSelect,Paper,Stack,Switch,Text,Textarea,TextInput} from '@mantine/core';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {api,rub} from './api.js';

export function WebsiteSettings({dirty}){
 const q=useData(['website-settings'],'/website-settings');
 return <Stack maw={900}><Heading title="Сайт сервисного центра"/><Load query={q}>{data=><Editor data={data} dirty={dirty}/>}</Load></Stack>;
}
function Editor({data,dirty}){
 const [v,V]=useState(()=>({...data.settings,price_ids:data.settings.price_ids.filter(id=>data.prices.some(p=>p.id===id)),categories:data.settings.categories.filter(id=>data.categories.some(p=>p.key===id))})),[saved,S]=useState(()=>JSON.stringify(data.settings)),action=useAction();
 const changed=JSON.stringify(v)!==saved;
 useEffect(()=>{dirty.current=changed;return()=>{dirty.current=false}},[changed,dirty]);
 const patch=x=>V(old=>({...old,...x}));
 return <Stack>
 <Paper withBorder p="md"><Stack><Group justify="space-between"><Text fw={650}>Публичная страница</Text>{data.origin&&<Button component="a" href={data.origin} target="_blank" rel="noopener noreferrer" variant="light">Открыть сайт</Button>}</Group><Text size="sm" c="dimmed">Название, логотип, адрес и телефон берутся из настроек организации. Пустые дополнительные поля не показываются.</Text><TextInput label="Главный заголовок" placeholder="Ремонт и обслуживание техники" value={v.headline} maxLength={160} onChange={e=>patch({headline:e.currentTarget.value})} disabled={action.busy}/><Textarea label="О сервисном центре" value={v.description} maxLength={1000} minRows={3} onChange={e=>patch({description:e.currentTarget.value})} disabled={action.busy}/><Textarea label="Режим работы" value={v.hours} maxLength={300} minRows={2} onChange={e=>patch({hours:e.currentTarget.value})} disabled={action.busy}/></Stack></Paper>
 <Paper withBorder p="md"><Stack><Text fw={650}>Услуги и цены</Text><MultiSelect label="Категории услуг на сайте" searchable data={data.categories.map(r=>({value:r.key,label:r.label}))} value={v.categories} onChange={categories=>patch({categories})} disabled={action.busy}/><MultiSelect label="Публичные позиции прайса" description="Публикуйте только проверенные клиентские цены. Остальной прайс и себестоимость скрыты." searchable limit={50} maxValues={300} data={data.prices.map(p=>({value:String(p.id),label:p.title+(p.model?' · '+p.model:'')+' · '+rub(p.price)}))} value={v.price_ids.map(String)} onChange={ids=>patch({price_ids:ids.map(Number)})} disabled={action.busy}/></Stack></Paper>
 <Paper withBorder p="md"><Stack><Text fw={650}>Проверка ремонта</Text>{!data.origin&&<Alert color="orange">Администратору сервера нужно настроить SC_SITE_ORIGIN. Без этого ссылки не выдаются.</Alert>}<Switch label="Разрешить клиентам проверять статус" checked={v.tracking} disabled={(!data.origin&&!v.tracking)||action.busy} onChange={e=>patch({tracking:e.currentTarget.checked})}/><Text size="xs" c="dimmed">После проверки по квитанции клиент может сохранить ремонт на устройстве. Для кабинета с паролем и восстановления используется подтверждённая почта.</Text>{!data.mail_configured&&<Alert color="yellow">SMTP не настроен. Проверка статуса и сохранение ремонтов на устройстве работают, регистрация по почте недоступна. Настройте раздел «Почта» и SMTP_PASSWORD в окружении.</Alert>}</Stack></Paper>
 <Group><Button disabled={!changed} loading={action.busy} onClick={()=>action.run(()=>api('/website-settings','PUT',v),r=>{V(r.settings);S(JSON.stringify(r.settings));notify('Настройки сайта сохранены')})}>Сохранить</Button></Group></Stack>;
}
