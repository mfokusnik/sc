import React,{useEffect,useMemo,useState} from 'react';
import {Alert,Badge,Button,Divider,FileButton,Group,MultiSelect,Paper,SegmentedControl,Stack,Switch,Text,Textarea,TextInput} from '@mantine/core';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {api,rub} from './api.js';
import {Infrastructure} from './infrastructure.jsx';

const DEFAULT_HEADLINE='Ремонт техники и обслуживание оргтехники';
const DEFAULT_DESCRIPTION='Диагностируем компьютеры, ноутбуки, смартфоны, принтеры и другую технику. Объясняем, что требует ремонта, согласуем стоимость и только после этого приступаем к работе.';

function normalize(data,settings=data.settings){
 const activePriceIds=new Set(data.prices.map(item=>item.id));
 const activeCategoryKeys=new Set(data.categories.map(item=>item.key));
 return {
  ...settings,
  price_mode:settings.price_mode||'selected',
  price_ids:(settings.price_ids||[]).filter(id=>activePriceIds.has(id)),
  excluded_price_ids:(settings.excluded_price_ids||[]).filter(id=>activePriceIds.has(id)),
  categories:(settings.categories||[]).filter(key=>activeCategoryKeys.has(key)),
 };
}

export function WebsiteSettings({dirty}){
 const q=useData(['website-settings'],'/website-settings');
 return <Stack maw={1040}><Heading title="Сайт сервисного центра"/><Infrastructure/><Load query={q}>{data=><Editor data={data} dirty={dirty}/>}</Load></Stack>;
}

function Editor({data,dirty}){
 const initial=useMemo(()=>normalize(data),[data]);
 const [v,V]=useState(initial);
 const [saved,S]=useState(()=>JSON.stringify(initial));
 const [publishedOrigin,PO]=useState(data.origin);
 const action=useAction();
 const branding=useData(['branding'],'/branding');
 useEffect(()=>{
  if(data.managed_proxy){
   const public_url=data.settings.public_url||'';
   V(old=>({...old,public_url}));
   S(old=>JSON.stringify({...JSON.parse(old),public_url}));
   PO(data.origin);
  }
 },[data.managed_proxy,data.settings.public_url,data.origin]);
 const changed=JSON.stringify(v)!==saved;
 const categoryOptions=data.categories.map(row=>({value:row.key,label:row.label}));
 const categoryLabels=Object.fromEntries(data.categories.map(row=>[row.key,row.label]));
 const priceOptions=data.prices.map(item=>({
  value:String(item.id),
  label:[item.title,item.model&&!item.title.toLocaleLowerCase('ru-RU').includes(item.model.toLocaleLowerCase('ru-RU'))?item.model:'',categoryLabels[item.category]||'',rub(item.price)].filter(Boolean).join(' · '),
 }));
 const publishedCount=data.prices.filter(item=>v.categories.includes(item.category)&&(
  v.price_mode==='all'?!v.excluded_price_ids.includes(item.id):v.price_ids.includes(item.id)
 )).length;
 useEffect(()=>{dirty.current=changed;return()=>{dirty.current=false}},[changed,dirty]);
 const patch=values=>V(old=>({...old,...values}));
 const restoreRecommended=()=>{
  patch({
   headline:DEFAULT_HEADLINE,
   description:DEFAULT_DESCRIPTION,
   price_mode:'all',
   price_ids:[],
   excluded_price_ids:[],
   categories:data.categories.map(row=>row.key),
  });
 };
 const save=()=>action.run(()=>api('/website-settings','PUT',v),result=>{
  const next=normalize(data,result.settings);
  V(next);
  S(JSON.stringify(next));
  PO(result.origin);
  notify('Сайт и публикация прайса сохранены');
 });

 return <Stack gap="lg">
  <Paper withBorder radius="lg" p="lg">
   <Stack gap="md">
    <Group justify="space-between" align="center">
     <div><Text fw={750} size="lg">Публичная страница</Text><Text size="sm" c="dimmed">Готовый сайт сервисного центра — без ручной сборки блоков.</Text></div>
     <Group gap="xs">
      <Badge color={publishedOrigin?"green":"gray"} variant="light">{publishedOrigin?"Отдельный сайт · порт 9233":"Сайт не опубликован"}</Badge>
      {publishedOrigin&&<Button component="a" href={publishedOrigin} target="_blank" rel="noopener noreferrer" variant="light">Открыть сайт ↗</Button>}
     </Group>
    </Group>
    <Text size="sm" c="dimmed">{data.managed_proxy?"Публичный адрес сайта задаётся в разделе «Сервер и домены».":"Сайт работает отдельно на порту 9233. При необходимости укажите его публичный адрес ниже."} Название, логотип, фирменный цвет, телефон и адрес берутся из настроек организации.</Text>
    <TextInput label="Публичный адрес сайта" description={data.managed_proxy?'Адрес задаётся в разделе «Сервер и домены».':'Необязательно. Адрес для клиентов: '+publishedOrigin} placeholder="Определяется автоматически" value={v.public_url||''} maxLength={300} onChange={event=>patch({public_url:event.currentTarget.value})} disabled={action.busy||data.managed_proxy}/>
    <Divider/>
    <Text fw={700}>Первый экран</Text>
    <TextInput label="Заголовок" description="Крупная надпись на первом экране сайта." value={v.headline} maxLength={160} onChange={event=>patch({headline:event.currentTarget.value})} disabled={action.busy}/>
    <Textarea label="Короткое описание" description="Несколько предложений о том, чем занимается сервисный центр." value={v.description} maxLength={1000} minRows={3} autosize onChange={event=>patch({description:event.currentTarget.value})} disabled={action.busy}/>
    <Textarea label="Режим работы" description="Показывается в контактах. Оставьте пустым, если график пока не указан." value={v.hours} maxLength={300} minRows={2} autosize onChange={event=>patch({hours:event.currentTarget.value})} disabled={action.busy}/>
   </Stack>
  </Paper>

  <Paper withBorder radius="lg" p="lg">
   <Stack gap="md">
    <div><Text fw={750} size="lg">SEO и продвижение</Text><Text size="sm" c="dimmed">Настройки поисковой выдачи, фавикона и карточки ссылки. Пустые поля заполняются автоматически из названия, описания и опубликованных услуг.</Text></div>
    <Group align="center">
     <img src={'/favicon.ico?v='+(branding.data?.icon||'default')} alt="Фавикон" width={48} height={48} style={{objectFit:'contain'}}/>
     <FileButton accept="image/png,image/jpeg,image/webp" onChange={file=>{if(file){const form=new FormData();form.append('file',file);action.run(()=>api('/settings/icon','PUT',form),()=>notify('Логотип и фавикон обновлены'))}}}>{props=><Button {...props} variant="light" disabled={action.busy}>Загрузить логотип / фавикон</Button>}</FileButton>
     <Text size="xs" c="dimmed">Общий логотип организации и публичного сайта.</Text>
    </Group>
    <TextInput label="Город / населённый пункт" description="Для локального поиска; указывайте фактическое место работы." value={v.seo_city||''} maxLength={100} onChange={e=>patch({seo_city:e.currentTarget.value})}/>
    <TextInput label="SEO-заголовок (title)" placeholder={data.seo_effective?.title} value={v.seo_title||''} maxLength={160} onChange={e=>patch({seo_title:e.currentTarget.value})}/>
    <Textarea label="SEO-описание (description)" placeholder={data.seo_effective?.description} value={v.seo_description||''} maxLength={320} autosize minRows={2} onChange={e=>patch({seo_description:e.currentTarget.value})}/>
    <Textarea label="Ключевые слова" placeholder={data.seo_effective?.keywords} description="Через запятую. Google не использует этот метатег для ранжирования; важнее реальные тексты и услуги сайта." value={v.seo_keywords||''} maxLength={500} autosize minRows={2} onChange={e=>patch({seo_keywords:e.currentTarget.value})}/>
    <SegmentedControl fullWidth value={v.seo_image||'hero'} onChange={seo_image=>patch({seo_image})} data={[{value:'hero',label:'Баннер для соцсетей'},{value:'logo',label:'Логотип для соцсетей'}]}/>
    <Switch label="Разрешить индексацию главной страницы" description="Клиентский кабинет и страницы проверки заявок не индексируются независимо от этой настройки." checked={v.seo_index!==false} onChange={e=>patch({seo_index:e.currentTarget.checked})}/>
    <Divider/>
    <Text fw={650}>Подтверждение сайта в поисковых системах</Text>
    <TextInput label="Google Search Console" description="Только значение content метатега google-site-verification." value={v.seo_google_verification||''} maxLength={200} onChange={e=>patch({seo_google_verification:e.currentTarget.value})}/>
    <TextInput label="Яндекс Вебмастер" description="Только значение content метатега yandex-verification." value={v.seo_yandex_verification||''} maxLength={200} onChange={e=>patch({seo_yandex_verification:e.currentTarget.value})}/>
    {publishedOrigin&&<Group gap="xs"><Button component="a" variant="subtle" href={publishedOrigin+'/sitemap.xml'} target="_blank" rel="noopener noreferrer">Sitemap.xml</Button><Button component="a" variant="subtle" href={publishedOrigin+'/robots.txt'} target="_blank" rel="noopener noreferrer">Robots.txt</Button><Button component="a" variant="subtle" href={publishedOrigin+'/social-image.jpg'} target="_blank" rel="noopener noreferrer">Превью ссылки</Button></Group>}
   </Stack>
  </Paper>

  <Paper withBorder radius="lg" p="lg">
   <Stack gap="md">
    <Group justify="space-between" align="center">
     <div><Text fw={750} size="lg">Каталог техники</Text><Text size="sm" c="dimmed">Все действующие направления уже включены.</Text></div>
     <Badge color="green" variant="light">{v.categories.length} из {data.categories.length}</Badge>
    </Group>
    <MultiSelect
     label="Показывать на сайте"
     description="Уберите только те категории, с которыми сервисный центр не работает. Новые категории можно будет включить здесь."
     searchable
     clearable
     data={categoryOptions}
     value={v.categories}
     onChange={categories=>patch({categories})}
     disabled={action.busy}
    />
    <Group justify="flex-end">
     <Button size="xs" variant="subtle" onClick={()=>patch({categories:data.categories.map(row=>row.key)})} disabled={action.busy||v.categories.length===data.categories.length}>Показать все категории</Button>
    </Group>
   </Stack>
  </Paper>

  <Paper withBorder radius="lg" p="lg">
   <Stack gap="md">
    <Group justify="space-between" align="center">
     <div><Text fw={750} size="lg">Прайс-лист на сайте</Text><Text size="sm" c="dimmed">Не нужно собирать публикацию вручную — по умолчанию показываются все актуальные тарифы.</Text></div>
     <Badge color="green" variant="light">{publishedCount} позиций</Badge>
    </Group>
    <SegmentedControl
     fullWidth
     value={v.price_mode}
     onChange={price_mode=>patch({price_mode,price_ids:price_mode==='all'?[]:v.price_ids,excluded_price_ids:price_mode==='selected'?[]:v.excluded_price_ids})}
     data={[
      {label:'Весь прайс',value:'all'},
      {label:'Только выбранные позиции',value:'selected'},
     ]}
     disabled={action.busy}
    />
    {v.price_mode==='all'
     ? <MultiSelect
        label="Исключить отдельные позиции"
        description="Все остальные активные позиции с установленной ценой публикуются автоматически. Новые тарифы тоже появятся на сайте. Себестоимость, закупочные цены и зарплатные ставки не передаются."
        searchable
        clearable
        limit={100}
        maxValues={300}
        data={priceOptions}
        value={v.excluded_price_ids.map(String)}
        onChange={ids=>patch({excluded_price_ids:ids.map(Number)})}
        disabled={action.busy}
       />
     : <MultiSelect
        label="Публиковать только эти позиции"
        description="Используйте этот режим, если хотите вручную сформировать отдельный короткий прайс."
        searchable
        clearable
        limit={100}
        maxValues={300}
        data={priceOptions}
        value={v.price_ids.map(String)}
        onChange={ids=>patch({price_ids:ids.map(Number)})}
        disabled={action.busy}
       />
    }
    <Text size="xs" c="dimmed">На сайт попадают только активные позиции с ненулевой ценой. Для отдельных исторических ориентиров сайт показывает соответствующую пометку. Изменение прайса не меняет суммы уже созданных заявок.</Text>
    <Group justify="flex-end">
     <Button size="xs" variant="subtle" onClick={()=>patch({price_mode:'all',price_ids:[],excluded_price_ids:[]})} disabled={action.busy||v.price_mode==='all'&&v.excluded_price_ids.length===0}>Показывать весь прайс</Button>
    </Group>
   </Stack>
  </Paper>

  <Paper withBorder radius="lg" p="lg">
   <Stack gap="md">
    <div><Text fw={750} size="lg">Клиентский кабинет</Text><Text size="sm" c="dimmed">Проверка статуса ремонта и сохранение обращений клиента.</Text></div>
    <Switch
     label="Разрешить проверку ремонта по квитанции"
     description="После включения ссылка и QR появятся на новых квитанциях. Клиент сможет проверить этап ремонта по коду и телефону."
     checked={v.tracking}
     disabled={action.busy}
     onChange={event=>patch({tracking:event.currentTarget.checked})}
    />
    {!data.mail_configured&&v.tracking&&<Alert color="yellow">Проверка по квитанции и сохранение на этом устройстве доступны. Регистрация по почте и восстановление пароля заработают после настройки SMTP.</Alert>}
   </Stack>
  </Paper>

  <Group justify="space-between" align="center">
   <Button variant="subtle" color="gray" onClick={restoreRecommended} disabled={action.busy}>Вернуть рекомендуемые настройки</Button>
   <Button loading={action.busy} disabled={!changed} onClick={save}>Сохранить сайт</Button>
  </Group>
 </Stack>;
}
