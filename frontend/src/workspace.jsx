import React,{useEffect,useState,useRef,useCallback} from 'react';
import {ActionIcon,Alert,AppShell,Avatar,Box,Burger,Button,Center,Group,Loader,Menu,Modal,Drawer,NavLink,Paper,PasswordInput,ScrollArea,Stack,Text,TextInput,Title,Tooltip,UnstyledButton,Kbd,Divider,useMantineColorScheme} from '@mantine/core';
import {useDisclosure,useHotkeys,useDebouncedValue,useReducedMotion} from '@mantine/hooks';
import {IconListDetails,IconPlus,IconTruck,IconReceipt,IconAdjustments,IconChartBar,IconBuilding,IconUsers,IconLogout,IconSunMoon,IconTool,IconSearch,IconChevronDown,IconArrowUpRight,IconMaximize,IconMinimize,IconX,IconArrowRight,IconLayoutDashboard,IconArrowLeft,IconDeviceDesktop} from '@tabler/icons-react';
import {useQueryClient} from '@tanstack/react-query';
import {api,setCsrf,roleNames,number} from './api.js';
import {useData,useAction,Load,Status,notify} from './shared.jsx';
import {Orders,Intake,Order,Scan} from './orders.jsx';
import {Parts,Prices,Rules,Settings,Users,Reports} from './management.jsx';
import {Clients,ClientDetail} from './clients.jsx';
import {Overview} from './overview.jsx';

const groups=[
 ['Рабочее пространство',[
  ['overview','Обзор','orders',IconLayoutDashboard],['orders','Заявки','orders',IconListDetails],['clients','Клиенты','orders',IconUsers],['parts','Закупки',null,IconTruck]]],
 ['Управление',[
  ['prices','Прайс-лист','pricing',IconReceipt],['rules','Коммерческая политика','pricing',IconAdjustments],['reports','Отчёты','reports',IconChartBar]]],
 ['Настройки',[
  ['settings','Организация','settings',IconBuilding],['users','Сотрудники','users',IconUsers]]]
];
export function App({brand}){
 const qc=useQueryClient();const session=useData(['session'],'/me');
 if(session.isPending)return <Center h="100dvh"><Loader/></Center>;
 if(session.isError&&session.error.status!==401)return <Center h="100dvh"><Alert color="red">{session.error.message}<Button onClick={()=>session.refetch()}>Повторить</Button></Alert></Center>;
 if(!session.data||session.isError)return <Login brand={brand} onLogin={async()=>{qc.removeQueries({predicate:q=>q.queryKey[0]!=='session'});const fresh=await api('/me');setCsrf(fresh.csrf);qc.setQueryData(['session'],fresh)}}/>;
 setCsrf(session.data.csrf);return <Workspace key={session.data.user.id} session={session.data} brand={brand}/>;
}
function Brand({brand}){return <Box className="brand-mark">{brand?.icon?<img src={'/favicon.ico?v='+brand.icon} alt=""/>:<IconTool size={20} stroke={2}/>}</Box>}
function Login({onLogin,brand}){
 const [login,L]=useState(''),[password,P]=useState('');const {busy,run}=useAction();
 return <Center className="login-page" mih="100dvh" p="md"><Paper className="login-paper" withBorder p={{base:'lg',sm:'xl'}} w="100%" maw={400}><form onSubmit={e=>{e.preventDefault();run(()=>api('/login','POST',{login,password}),onLogin)}}><Stack gap="lg"><Group wrap="nowrap"><Brand brand={brand}/><Title order={2} size="h3" style={{overflowWrap:'anywhere'}}>{brand?.name||'Сервисный центр'}</Title></Group><TextInput label="Логин" autoComplete="username" required value={login} onChange={e=>L(e.currentTarget.value)}/><PasswordInput label="Пароль" autoComplete="current-password" required value={password} onChange={e=>P(e.currentTarget.value)}/><Button size="md" type="submit" loading={busy}>Войти</Button></Stack></form></Paper></Center>;
}
function Workspace({session,brand}){
 const qc=useQueryClient(),has=useCallback(p=>session.permissions.includes(p),[session]);
 const scan=new URLSearchParams(location.search).get('scan');
 const [route,R]=useState({page:scan&&has('orders')?'scan':has('reports')?'overview':has('orders')?'orders':'parts',id:scan});
 const [overlay,V]=useState(null),[drawerOpen,DO]=useState(false),[wide,W]=useState(false);
 const sequence=useRef(0),dirty=useRef(false),overlayDirty=useRef(false);
 const [mobile,mobileActions]=useDisclosure(false),[search,searchActions]=useDisclosure(false);
 const {toggleColorScheme}=useMantineColorScheme(),reduce=useReducedMotion(),meta=useData(['meta'],'/meta'),action=useAction();
 const canLeave=()=>!(dirty.current||overlayDirty.current)||window.confirm('Есть несохранённые изменения. Продолжить без сохранения?');
 const close=()=>{if(overlayDirty.current&&!window.confirm('Закрыть без сохранения?'))return;overlayDirty.current=false;DO(false)};
 const putOverlay=(page,id,extra={})=>{V({...extra,page,id,key:++sequence.current});DO(true);W(false);searchActions.close();mobileActions.close()};
 const go=(page,id)=>{if(['intake','order','client'].includes(page)){if(dirty.current){notify('Сначала сохраните или отмените изменения на текущей странице',true);return}if(!canLeave())return;overlayDirty.current=false;putOverlay(page,id);return}if(!canLeave())return;dirty.current=false;overlayDirty.current=false;searchActions.close();mobileActions.close();DO(false);V(null);R({page,id})};
 const openOrder=id=>go('order',id),openClient=id=>go('client',id);
 const linked=(page,id,extra={})=>{if(!canLeave())return;overlayDirty.current=false;putOverlay(page,id,{back:overlay?{page:overlay.page,id:overlay.id,client:overlay.client,back:overlay.back}:null,...extra})};
 const back=()=>{if(!overlay?.back||!canLeave())return;overlayDirty.current=false;const b=overlay.back;putOverlay(b.page,b.id,b)};
 useHotkeys([['mod+alt+n',()=>has('intake')&&go('intake')],['mod+alt+l',()=>has('orders')&&go('orders')],['mod+k',()=>has('orders')&&!drawerOpen&&searchActions.open()]]);
 useEffect(()=>{let stopped=false,socket,timer;function connect(){socket=new WebSocket(`${location.protocol==='https:'?'wss:':'ws:'}//${location.host}/ws`);socket.onopen=()=>{qc.invalidateQueries({predicate:q=>q.queryKey[0]!=='session'})};socket.onmessage=e=>{try{if(JSON.parse(e.data).type==='changed')qc.invalidateQueries({predicate:q=>q.queryKey[0]!=='session'})}catch{}};socket.onclose=e=>{if(!stopped){if(e.code===1008)qc.invalidateQueries({queryKey:['session']});timer=setTimeout(connect,3000)}}}connect();return()=>{stopped=true;clearTimeout(timer);socket?.close()}},[qc]);
 useEffect(()=>{const h=e=>{if(dirty.current||overlayDirty.current){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',h);return()=>window.removeEventListener('beforeunload',h)},[]);
 const signOut=()=>{if(!canLeave())return;action.run(()=>api('/logout','POST'),async()=>{setCsrf('');qc.setQueryData(['session'],null);qc.removeQueries({predicate:q=>q.queryKey[0]!=='session'})})};
 const page=route.page,title=groups.flatMap(g=>g[1]).find(x=>x[0]===page)?.[1]||'Документ';
 const drawerTitle=overlay?.page==='intake'?'Приём техники':overlay?.page==='client'?'Клиент':`Заявка #${number(overlay?.id??0)}`;
 return <AppShell className="app-shell" navbar={{width:248,breakpoint:'sm',collapsed:{mobile:!mobile}}} header={{height:56}} padding={0} transitionDuration={reduce?0:180}>
  <AppShell.Header className="topbar"><Group h="100%" px={{base:12,sm:20}} justify="space-between" wrap="nowrap"><Group gap={12} wrap="nowrap" style={{minWidth:0}}><Burger opened={mobile} onClick={mobileActions.toggle} hiddenFrom="sm" size="sm" aria-label="Меню"/><Group gap={9} wrap="nowrap" style={{minWidth:0}}><Brand brand={brand}/><Text fw={750} truncate style={{minWidth:0}}>{brand?.name||meta.data?.organization||'Сервисный центр'}</Text></Group></Group><Group gap={12} wrap="nowrap"><Tooltip label="Переключить тему"><ActionIcon variant="subtle" color="gray" aria-label="Тема" onClick={toggleColorScheme}><IconSunMoon size={20}/></ActionIcon></Tooltip></Group></Group></AppShell.Header>
  <AppShell.Navbar className="sidebar" px={14} py={18}><AppShell.Section grow component={ScrollArea}><Stack gap={22}>
   {has('intake')&&<Button fullWidth leftSection={<IconPlus size={19}/>} onClick={()=>go('intake')} justify="space-between" rightSection={<Kbd className="nav-shortcut">⌃ Alt N</Kbd>}>Приём техники</Button>}
   {has('orders')&&<UnstyledButton className="search-trigger" onClick={searchActions.open}><Group gap={9} wrap="nowrap"><IconSearch size={17} stroke={1.7}/><Text size="sm" flex={1}>Быстрый поиск</Text><Kbd>Ctrl K</Kbd></Group></UnstyledButton>}
   {groups.map(([label,items])=>{const allowed=items.filter(([p,t,perm])=>perm?has(perm):has('orders')||has('buy'));return allowed.length>0&&<Stack key={label} gap={4}><Text className="nav-section" size="xs" fw={600}>{label}</Text>{allowed.map(([p,t,perm,Icon])=><NavLink key={p} label={t} leftSection={<Icon size={19} stroke={1.7}/>} active={page===p} onClick={()=>go(p)} className="nav-item"/>)}</Stack>})}
  </Stack></AppShell.Section><AppShell.Section><Divider mb={10}/><Menu position="top-start" width={220}><Menu.Target><UnstyledButton className="profile"><Group gap={9} wrap="nowrap"><Avatar color="teal" radius="xl" size={34}>{session.user.name.slice(0,1).toUpperCase()}</Avatar><Box style={{minWidth:0}} flex={1}><Text fw={600} size="sm" truncate>{session.user.name}</Text><Text c="dimmed" size="xs" truncate>{session.user.roles.map(x=>roleNames[x]).join(', ')}</Text></Box><IconChevronDown size={15}/></Group></UnstyledButton></Menu.Target><Menu.Dropdown><Menu.Item leftSection={<IconSunMoon size={16}/>} onClick={toggleColorScheme}>Сменить тему</Menu.Item><Menu.Item leftSection={<IconLogout size={16}/>} onClick={signOut} disabled={action.busy}>Выйти</Menu.Item></Menu.Dropdown></Menu></AppShell.Section></AppShell.Navbar>
  <AppShell.Main className="main-surface"><Box className="workspace"><Load query={meta}>{m=><Box key={`${page}:${route.id??''}`} className="page-enter">
   {page==='overview'&&<Overview meta={m} go={go} openOrder={openOrder} has={has}/>}
   {page==='orders'&&<Orders meta={m} openOrder={openOrder} go={go} has={has}/>}
   {page==='clients'&&<Clients openClient={openClient}/>}
   {page==='parts'&&<Parts meta={m} has={has} openOrder={openOrder}/>}
   {page==='prices'&&<Prices meta={m}/>}{page==='rules'&&<Rules meta={m}/>}{page==='settings'&&<Settings dirty={dirty}/>}{page==='users'&&<Users/>}{page==='reports'&&<Reports meta={m}/>}{page==='scan'&&<Scan id={route.id} meta={m} openOrder={openOrder}/>}
  </Box>}</Load></Box></AppShell.Main>
  <Drawer opened={drawerOpen} onClose={close} position="right" size={wide?'100%':overlay?.page==='client'?780:overlay?.page==='intake'?1080:1140} withCloseButton={false} closeOnClickOutside={false} transitionProps={{duration:reduce?0:240,timingFunction:'cubic-bezier(.2,.8,.2,1)'}} classNames={{body:'work-drawer-body',header:'work-drawer-header',content:'work-drawer-content'}} title={<Group gap={10} wrap="nowrap">{overlay?.back&&<ActionIcon variant="subtle" color="gray" aria-label="К предыдущей записи" onClick={back}><IconArrowLeft size={19}/></ActionIcon>}<Text size="sm" c="dimmed" visibleFrom="sm">{title} /</Text><Text size="sm" fw={650}>{drawerTitle}</Text><Group className="drawer-tools" gap={4}><Tooltip label={wide?'Свернуть':'Развернуть'}><ActionIcon color="gray" variant="subtle" aria-label={wide?'Свернуть':'Развернуть'} onClick={()=>W(x=>!x)} visibleFrom="sm">{wide?<IconMinimize size={19}/>:<IconMaximize size={19}/>}</ActionIcon></Tooltip><Tooltip label="Закрыть"><ActionIcon color="gray" variant="subtle" aria-label="Закрыть" onClick={close}><IconX size={21}/></ActionIcon></Tooltip></Group></Group>}>
   {overlay&&meta.data&&<Box key={`${overlay.page}:${overlay.id??''}:${overlay.key}`} className="drawer-workspace">{overlay.page==='intake'?<Intake meta={meta.data} initialClient={overlay.client} openOrder={id=>{overlayDirty.current=false;putOverlay('order',id,{back:overlay.back})}} dirty={overlayDirty}/>:overlay.page==='client'?<ClientDetail id={overlay.id} meta={meta.data} openOrder={id=>linked('order',id)} back={overlay.back?back:null} accept={client=>linked('intake',null,{client})} has={has}/>:<Order id={overlay.id} meta={meta.data} go={p=>p==='orders'?close():go(p)} openClient={id=>linked('client',id)} has={has} dirty={overlayDirty}/>}</Box>}
  </Drawer>
  {search&&meta.data&&<SearchDialog meta={meta.data} close={searchActions.close} openOrder={openOrder}/>}
 </AppShell>;
}
function SearchDialog({meta,close,openOrder}){
 const [value,S]=useState(''),[q]=useDebouncedValue(value,240);const results=useData(['global-search',q],`/orders?q=${encodeURIComponent(q)}&limit=12`,q.trim().length>0);const rows=q===value?results.data||[]:[];
 return <Modal opened onClose={close} title="Быстрый поиск" size="lg" centered><Stack gap="sm"><TextInput data-autofocus aria-label="Быстрый поиск" placeholder="Номер, телефон, имя или устройство" leftSection={<IconSearch size={18}/>} value={value} onChange={e=>S(e.currentTarget.value)} onKeyDown={e=>{if(e.key==='Enter'&&rows.length===1)openOrder(rows[0].id)}}/>{value.trim()&&<Load query={results}>{()=>rows.length?<Stack gap={3}>{rows.map(o=><UnstyledButton className="search-result" key={o.id} onClick={()=>openOrder(o.id)}><Group justify="space-between" wrap="nowrap"><Box style={{minWidth:0}}><Text fw={600} size="sm" truncate>#{number(o.id)} · {o.device}</Text><Text c="dimmed" size="xs" truncate>{o.client.name} · {o.issue}</Text></Box><Status value={o.status} labels={meta.statuses}/><IconArrowUpRight size={15}/></Group></UnstyledButton>)}</Stack>:<Text c="dimmed" size="sm">{q===value?'Ничего не найдено':'Поиск…'}</Text>}</Load>}</Stack></Modal>;
}
