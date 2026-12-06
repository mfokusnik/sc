import React,{useEffect,useState} from 'react';
import {ActionIcon,Alert,Avatar,Badge,Box,Button,Group,Menu,Paper,SimpleGrid,Stack,Text,Title,UnstyledButton} from '@mantine/core';
import {IconArrowRight,IconBookmark,IconCheck,IconChevronRight,IconClock,IconDeviceDesktop,IconHome,IconListDetails,IconLogout,IconNotebook,IconPackage,IconPlus,IconPrinter,IconSearch,IconShoppingCart,IconSunMoon,IconTruck,IconTool} from '@tabler/icons-react';
import {Inbox} from './collaboration.jsx';
import {StaffAvatar} from './staff-profiles.jsx';
import {MessagesShortcut,BalanceShortcut} from './header-shortcuts.jsx';
import {Load,useData} from './shared.jsx';
import {mobileActions} from './mobile-model.js';
import {number,rub} from './api.js';

function useOnline(){
 const [online,O]=useState(()=>navigator.onLine);
 useEffect(()=>{const change=()=>O(navigator.onLine);window.addEventListener('online',change);window.addEventListener('offline',change);return()=>{window.removeEventListener('online',change);window.removeEventListener('offline',change)}},[]);
 return online;
}
export function MobileHeader({messagesUnread=0,balanceQuery,openPreferences,openProfile,profile,session,brand,has,go,openDesk,openNotification,signOut,onFullSite,setTheme,theme}){
 return <Group h="100%" px={12} justify="space-between" wrap="nowrap" className="sc-pocket-header"><UnstyledButton onClick={()=>go('mobile-home')} className="pocket-brand" aria-label="SC Mobile — главная"><Box className="brand-mark">{brand?.icon?<img src={'/favicon.ico?v='+brand.icon} alt=""/>:<IconTool size={20}/>}</Box><Box miw={0}><Text fw={750} size="sm" truncate>SC Mobile</Text><Text size="xs" c="dimmed" truncate>{brand?.name||'Сервисный центр'}</Text></Box></UnstyledButton><Group wrap="nowrap" gap={6}><Inbox userId={session.user.id} openTarget={openNotification}/><MessagesShortcut unread={messagesUnread} onClick={()=>go('messages')}/>{balanceQuery&&<BalanceShortcut query={balanceQuery} onClick={()=>go('my-wages')}/>}<Menu position="bottom-end" width={230}><Menu.Target><UnstyledButton className="top-profile" aria-label="Профиль" title="Профиль сотрудника"><StaffAvatar person={{...session.user,avatar_version:profile?.avatar_version}} size={34}/></UnstyledButton></Menu.Target><Menu.Dropdown><Menu.Label>{session.user.name}</Menu.Label><Menu.Item onClick={openProfile}>Мой профиль</Menu.Item><Menu.Item onClick={openPreferences}>Моё рабочее пространство</Menu.Item>{has('orders')&&<Menu.Item leftSection={<IconBookmark size={17}/>} onClick={()=>openDesk('bookmarks')}>Закладки</Menu.Item>}<Menu.Item leftSection={<IconNotebook size={17}/>} onClick={()=>openDesk('notes')}>Личный блокнот</Menu.Item><Menu.Divider/><Menu.Label>Тема</Menu.Label>{[['light','Светлая'],['dark','Тёмная']].map(([v,label])=><Menu.Item key={v} leftSection={<IconSunMoon size={16}/>} onClick={()=>setTheme(v)} rightSection={theme===v?'✓':null}>{label}</Menu.Item>)}<Menu.Divider/><Menu.Item leftSection={<IconDeviceDesktop size={17}/>} onClick={onFullSite}>Полный SC</Menu.Item><Menu.Item leftSection={<IconLogout size={17}/>} onClick={signOut}>Выйти</Menu.Item></Menu.Dropdown></Menu></Group></Group>;
}
function Tile({Icon,label,count,onClick,sub}){
 return <UnstyledButton className="pocket-tile" onClick={onClick}><Group justify="space-between" wrap="nowrap"><Icon size={23}/>{count!=null&&<Text fw={750} size="xl" className="money">{count}</Text>}</Group><Text fw={650} size="sm">{label}</Text>{sub&&<Text size="xs" c="dimmed">{sub}</Text>}</UnstyledButton>;
}
export function MobileHome({session,has,go,openDesk,openSearch}){
 const rights=mobileActions(has),online=useOnline();
 const parts=useData(['purchase-overview'],'/parts/overview',rights.buy);
 const bookmarks=useData(['personal-bookmarks',session.user.id],'/personal/bookmarks',rights.orders);

 return <Stack gap="md" className="pocket-home">
  <Box><Text size="sm" c="dimmed">Рабочее пространство</Text><Title order={2} size="h3">{session.user.name}</Title><Text size="xs" c="dimmed">Быстрые действия без лишних разделов</Text></Box>
  {!online&&<Alert color="orange" title="Нет подключения">Проверьте связь с сервером. Изменения не отправляются в офлайн-режиме.</Alert>}
  {rights.buy&&<Load query={parts}>{p=>{return <Stack gap="sm"><Title order={3} size="h4">Закупки</Title><SimpleGrid cols={2} spacing="xs"><Tile Icon={IconShoppingCart} label="К покупке" count={p.approved} onClick={()=>go('parts','ready-to-buy')}/><Tile Icon={IconClock} label="На согласовании" count={p.requested} onClick={()=>go('parts','approval-needed')} sub="Включая аналоги"/><Tile Icon={IconPackage} label="Заказано" count={p.ordered} onClick={()=>go('parts','ordered')}/><Tile Icon={IconTruck} label="К доставке" count={p.purchased} onClick={()=>go('parts','purchased')}/></SimpleGrid><Button fullWidth variant="light" rightSection={<IconArrowRight size={17}/>} onClick={()=>go('parts','active')}>Все текущие закупки</Button>{!!p.priority.length&&<><Title order={4} size="h5">Дольше всего ждут покупки</Title><Paper withBorder className="pocket-list">{p.priority.map(row=><UnstyledButton key={row.id} className="pocket-part" onClick={()=>go('parts','part:'+row.id)}><Box miw={0} flex={1}><Text fw={650} size="sm" className="preserve">{row.title} × {row.qty}</Text><Text size="xs" c="dimmed">#{number(row.order_id)} · {row.device}</Text><Text size="sm" fw={600}>{rub(row.estimated)}</Text></Box><IconChevronRight size={19}/></UnstyledButton>)}</Paper></>}</Stack>}}</Load>}
  {rights.orders&&<Title order={3} size="h4">Личное</Title>}<SimpleGrid cols={2} spacing="xs">{rights.orders&&<Tile Icon={IconBookmark} label="Закладки" count={bookmarks.data?.length} onClick={()=>openDesk('bookmarks')}/>}{rights.orders&&<Tile Icon={IconSearch} label="Найти заявку" onClick={openSearch}/>}</SimpleGrid>
  {rights.orders&&<><Title order={3} size="h4">Заявки</Title><SimpleGrid cols={2} spacing="xs"><Tile Icon={IconTool} label="Мои ремонты" onClick={()=>go('mine')}/><Tile Icon={IconListDetails} label="Журнал" onClick={()=>go('orders')}/>{rights.intake&&<><Tile Icon={IconPlus} label="Приём техники" onClick={()=>go('intake')}/><Tile Icon={IconPrinter} label="Приём картриджей" onClick={()=>go('cartridges')}/></>}{!rights.buy&&<Tile Icon={IconTruck} label="Запчасти" onClick={()=>go('parts')}/>}</SimpleGrid></>}

 </Stack>;
}
export function MobileDock({page,has,go,openDesk,openSearch}){
 const rights=mobileActions(has);
 const entries=[{key:'mobile-home',label:'Главная',Icon:IconHome,click:()=>go('mobile-home')},...(rights.parts?[{key:'parts',label:'Закупки',Icon:IconShoppingCart,click:()=>go('parts')}]:[]),...(rights.orders?[{key:'search',label:'Поиск',Icon:IconSearch,click:openSearch},{key:'bookmarks',label:'Закладки',Icon:IconBookmark,click:()=>openDesk('bookmarks')}]:[]),{key:'notes',label:'Блокнот',Icon:IconNotebook,click:()=>openDesk('notes')}];
 return <Box component="nav" aria-label="SC Mobile" className="pocket-dock">{entries.map(({key,label,Icon,click})=><UnstyledButton key={key} aria-label={label} aria-current={page===key?'page':undefined} onClick={click} data-active={page===key||undefined}><Icon size={22}/><Text size="xs">{label}</Text></UnstyledButton>)}</Box>;
}
