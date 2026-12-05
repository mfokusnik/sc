import {confirmDialog} from './dialogs.jsx';
import React,{useEffect,useState,useRef,useCallback} from 'react';
import {ActionIcon,Alert,AppShell,Avatar,Box,Burger,Button,Center,Checkbox,Select,FileInput,Group,Loader,Menu,Modal,Drawer,NavLink,Paper,PasswordInput,ScrollArea,Stack,Text,TextInput,Title,Tooltip,UnstyledButton,Kbd,Divider,useMantineColorScheme} from '@mantine/core';
import {useDisclosure,useHotkeys,useDebouncedValue,useReducedMotion,useMediaQuery} from '@mantine/hooks';
import {IconListDetails,IconPlus,IconTruck,IconReceipt,IconAdjustments,IconChartBar,IconBuilding,IconUsers,IconLogout,IconSunMoon,IconTool,IconSearch,IconChevronDown,IconArrowUpRight,IconMaximize,IconMinimize,IconX,IconArrowRight,IconLayoutDashboard,IconArrowLeft,IconDeviceDesktop,IconPackage,IconPrinter,IconFileImport} from '@tabler/icons-react';
import {useQueryClient} from '@tanstack/react-query';
import {api,setCsrf,roleNames,number} from './api.js';
import {useData,useAction,Load,Status,notify} from './shared.jsx';
import {Orders,Intake,Order,Scan} from './orders.jsx';
import {Parts,Prices,Rules,Settings,Users,PurchaseOrderContext} from './management.jsx';
import {Clients,ClientDetail} from './clients.jsx';
import {Overview} from './overview.jsx';
import {ImportPage} from './import.jsx';
import {Analytics} from './analytics.jsx';
import {GuidePage} from './knowledge.jsx';
import {Inbox} from './collaboration.jsx';
import {SalesList} from './sales.jsx';
import {MyWages,StaffWages,DailyReport} from './wages.jsx';
import {StaffAccess,MailSettings,Recovery} from './access.jsx';
import {Operations,WagePolicy} from './operations.jsx';
import {IntakeSettings} from './intake-settings.jsx';
import {CartridgeIntake,Showcase} from './frontdesk.jsx';
import {loadPreferences,savePreferences} from './preferences.js';
import {navLayout,mayOpen,sectionFor} from './navigation.js';
import {SettingsCenter} from './settings-center.jsx';
import {StatusSettings} from './status-settings.jsx';
import {PersonalWorkspace} from './personal-workspace.jsx';

const groups=[
 ['Рабочее пространство',[
  ['overview','Обзор','orders',IconLayoutDashboard],['orders','Заявки','orders',IconListDetails],['mine','Мои ремонты','orders',IconTool],['accepted','Принятые мной','orders',IconListDetails],['my-wages','Мои начисления','own_wages',IconReceipt],['clients','Клиенты','orders',IconUsers],['showcase','Витрина','orders',IconPackage],['sales','Продажи','orders',IconReceipt],['parts','Закупки',null,IconTruck]]],
 ['Управление',[
  ['prices','Прайс-лист','pricing',IconReceipt],['rules','Коммерческая политика','pricing',IconAdjustments],['reports','Отчёты','reports',IconChartBar],['daily-report','Ежедневная отчётность','reports',IconChartBar],['wages','Расчёты с сотрудниками','wages',IconReceipt],['wage-policy','Правила вознаграждения','wages',IconAdjustments],['staff-access','Доступ инженеров','wages',IconUsers]]],
 ['Настройки',[
  ['settings','Организация','settings',IconBuilding],['operations','Правила и архив','settings',IconAdjustments],['status-settings','Статусы заявок','settings',IconListDetails],['intake-settings','Приёмка и хранение','settings',IconPackage],['import','Импорт Excel','settings',IconFileImport],['users','Сотрудники','users',IconUsers],['mail','Почта','settings',IconAdjustments]]]
];
const routeItems=Object.fromEntries(groups.flatMap(g=>g[1]).map(x=>[x[0],x]));
const hubItems={administration:['administration','Настройки','settings',IconAdjustments],management:['management','Управление',null,IconChartBar]};
export function App({brand}){
 const qc=useQueryClient();const session=useData(['session'],'/me');
 if(session.isPending)return <Center h="100dvh"><Loader/></Center>;
 if(session.isError&&session.error.status!==401)return <Center h="100dvh"><Alert color="red">{session.error.message}<Button onClick={()=>session.refetch()}>Повторить</Button></Alert></Center>;
 if(!session.data||session.isError)return <SetupGate brand={brand} onLogin={async()=>{qc.removeQueries({predicate:q=>q.queryKey[0]!=='session'});const fresh=await api('/me');setCsrf(fresh.csrf);qc.setQueryData(['session'],fresh)}}/>;
 setCsrf(session.data.csrf);return <WorkspaceLoader key={session.data.user.id} session={session.data} brand={brand}/>;
}
function Brand({brand}){return <Box className="brand-mark">{brand?.icon?<img src={'/favicon.ico?v='+brand.icon} alt=""/>:<IconTool size={20} stroke={2}/>}</Box>}
function SetupGate({onLogin,brand}){
 const q=useData(['setup-status'],'/setup/status');
 if(q.isPending)return <Center h="100dvh"><Loader/></Center>;
 if(q.isError)return <Center h="100dvh"><Alert color="red">Не удалось проверить состояние установки.<Button ml="sm" onClick={()=>q.refetch()}>Повторить</Button></Alert></Center>;
 return q.data.required?<FirstSetup brand={brand} seed={q.data.seed} onLogin={onLogin} refresh={()=>q.refetch()}/>:<Login brand={brand} onLogin={onLogin}/>;
}
function FirstSetup({brand,seed:serverSeed,onLogin,refresh}){
 const [restore,R]=useState(false),[completed,CS]=useState(null),[file,F]=useState(null),[uploaded,U]=useState(null);
 const inspect=useAction(),seed=file?uploaded:serverSeed;
 const chooseFile=v=>{F(v);U(null);R(false);CS(null);if(v){const fd=new FormData();fd.append('file',v);inspect.run(()=>api('/setup/seed/inspect','POST',fd),r=>{U(r);R(true)})}};
 const [login,L]=useState(''),[password,P]=useState(''),[confirm,C]=useState(''),[error,E]=useState('');
 const {busy,run}=useAction();
 const submit=e=>{e.preventDefault();E('');if(password!==confirm){E('Пароли не совпадают');return}
  const config={login,password,restore:restore&&!!seed?.available,seed_token:restore?seed?.token:null,completed_status:completed||'ready'};
  run(async()=>{try{if(config.restore&&file){const fd=new FormData();fd.append('file',file);fd.append('config',JSON.stringify(config));return await api('/setup/seed/restore','POST',fd)}return await api('/setup','POST',config)}catch(err){if(err.status===409)await refresh();throw err}},onLogin)};
 return <Center className="login-page" mih="100dvh" p="md"><Paper className="login-paper" withBorder p={{base:'lg',sm:'xl'}} w="100%" maw={460}><form onSubmit={submit}><Stack gap="md">
 <Group wrap="nowrap"><Brand brand={brand}/><Title order={2} size="h3">Первичная настройка</Title></Group>
 <Text size="sm" c="dimmed">Создайте учётную запись администратора.</Text>
 <TextInput label="Логин" aria-label="Логин" autoComplete="username" required maxLength={80} value={login} onChange={e=>L(e.currentTarget.value)}/>
 <PasswordInput label="Пароль" aria-label="Пароль" autoComplete="new-password" required minLength={12} maxLength={256} description="Не менее 12 символов" value={password} onChange={e=>P(e.currentTarget.value)}/>
 <PasswordInput label="Повторите пароль" aria-label="Повторите пароль" autoComplete="new-password" required value={confirm} error={error||undefined} onChange={e=>{C(e.currentTarget.value);E('')}}/>
 <FileInput label="Готовая база из Excel" description={serverSeed?.available?'На сервере найдена база. При необходимости можно выбрать другую книгу.':'Выберите готовую книгу восстановления или начните с чистой базы.'} placeholder="Выбрать .xlsx" accept=".xlsx" clearable value={file} onChange={chooseFile} disabled={busy||inspect.busy}/>
 {inspect.busy&&<Text size="sm" c="dimmed">Проверяем структуру книги…</Text>}
 {file&&!uploaded&&!inspect.busy&&<Alert color="orange">Файл не прошёл проверку. Выберите другой или очистите поле.</Alert>}
 {seed?.available&&<Paper withBorder p="sm"><Stack gap="xs"><Checkbox label="Восстановить старую базу" checked={restore} disabled={busy||inspect.busy} onChange={e=>R(e.currentTarget.checked)}/><Text size="sm" c="dimmed">{seed.repairs} ремонтов · {seed.refills} заправок · {seed.clients} клиентских записей · {seed.staff} сотрудников</Text>{restore&&<><Select label={'Статус «Выполнен» ('+seed.completed+')'} data={[{value:'ready',label:'Готово к выдаче'},{value:'issued',label:'Выдано'}]} placeholder="Выберите статус" value={completed} onChange={CS} allowDeselect={false}/><Text size="xs" c="dimmed">Сотрудники без доступа. Исторические оплаты без даты и зарплаты не начисляются. Спорные клиенты сохраняются отдельно.</Text></>}</Stack></Paper>}
 {seed&&!seed.available&&<Alert color="orange">{seed.error}. Можно начать с чистой базы или исправить файл на сервере.</Alert>}
 <Button size="md" type="submit" loading={busy} disabled={inspect.busy||!!(file&&!uploaded)||!!(restore&&seed?.available&&!completed)}>{restore&&seed?.available?'Создать администратора и восстановить':'Создать администратора'}</Button>
 </Stack></form></Paper></Center>
}
function Login({onLogin,brand}){
 const [login,L]=useState(''),[password,P]=useState(''),[recover,RC]=useState(false);const {busy,run}=useAction();const mail=useData(['recovery-status'],'/recovery/status');
 return <Center className="login-page" mih="100dvh" p="md"><Paper className="login-paper" withBorder p={{base:'lg',sm:'xl'}} w="100%" maw={400}><form onSubmit={e=>{e.preventDefault();run(()=>api('/login','POST',{login,password}),onLogin)}}><Stack gap="lg"><Group wrap="nowrap"><Brand brand={brand}/><Title order={2} size="h3" style={{overflowWrap:'anywhere'}}>{brand?.name||'Сервисный центр'}</Title></Group><TextInput label="Логин" aria-label="Логин" autoComplete="username" required value={login} onChange={e=>L(e.currentTarget.value)}/><PasswordInput label="Пароль" aria-label="Пароль" autoComplete="current-password" required value={password} onChange={e=>P(e.currentTarget.value)}/><Button size="md" type="submit" loading={busy}>Войти</Button>{mail.data?.enabled&&<Button type="button" variant="subtle" onClick={()=>RC(true)}>Забыли пароль?</Button>}</Stack></form>{recover&&<Recovery initialLogin={login} close={()=>RC(false)}/>}</Paper></Center>;
}
function WorkspaceLoader({session,brand}){
 const q=useData(['personal-workspace',session.user.id],'/workspace');
 return <Load query={q}>{personal=><Workspace session={session} brand={brand} personal={personal}/>}</Load>
}
function Workspace({session,brand,personal}){
 const qc=useQueryClient(),has=useCallback(p=>session.permissions.includes(p),[session]);
 const scan=new URLSearchParams(location.search).get('scan');
 const settings=personal.preferences;
 const [route,R]=useState({page:scan&&has('orders')?'scan':settings.home&&mayOpen(settings.home,has)?settings.home:has('reports')?'overview':has('orders')?'orders':'parts',id:scan});
 const [customize,CW]=useState(false);
 const track=useCallback((kind,value)=>{if(settings.learning)api('/workspace/activity','POST',{kind,value}).catch(()=>{})},[settings.learning]);
 const small=useMediaQuery('(max-width:47.99em)');
 const [overlay,V]=useState(null),[drawerOpen,DO]=useState(false),[wide,W]=useState(false);
 const sequence=useRef(0),dirty=useRef(false),overlayDirty=useRef(false);
 const [mobile,mobileActions]=useDisclosure(false),[search,searchActions]=useDisclosure(false);
 const {setColorScheme}=useMantineColorScheme(),reduce=useReducedMotion(),[prefs,SP]=useState(()=>loadPreferences(window.localStorage,session.user.id)),meta=useData(['meta'],'/meta'),action=useAction();
 useEffect(()=>{setColorScheme(prefs.theme);savePreferences(window.localStorage,session.user.id,prefs)},[prefs,session.user.id,setColorScheme]);
 const setTheme=theme=>SP(p=>({...p,theme}));
 const toggleSidebar=()=>SP(p=>({...p,sidebar:!p.sidebar}));
 const canLeave=async()=>!(dirty.current||overlayDirty.current)||await confirmDialog({title:'Несохранённые изменения',message:'Продолжить без сохранения?',confirmLabel:'Не сохранять',color:'orange'});
 const close=async()=>{if(overlayDirty.current&&!await confirmDialog({title:'Несохранённые изменения',message:'Закрыть без сохранения?',confirmLabel:'Не сохранять',color:'orange'}))return;overlayDirty.current=false;DO(false)};
 const putOverlay=(page,id,extra={})=>{V({...extra,page,id,key:++sequence.current});DO(true);W(false);searchActions.close();mobileActions.close()};
 const go=async(page,id)=>{if(!mayOpen(page,has))return;if(['intake','cartridges','order','client'].includes(page)){if(dirty.current){notify('Сначала сохраните или отмените изменения на текущей странице',true);return}if(!await canLeave())return;overlayDirty.current=false;if(['intake','cartridges'].includes(page))track('action',page);putOverlay(page,id);return}if(!await canLeave())return;dirty.current=false;overlayDirty.current=false;searchActions.close();mobileActions.close();DO(false);V(null);if(page!==route.page&&personal.allowed.includes(page))track('nav',page);R({page,id})};
 const openOrder=id=>go('order',id),openClient=id=>go('client',id);
 const openPurchaseRepair=async id=>{if(!await canLeave())return;overlayDirty.current=false;putOverlay(has('orders')?'order':'purchase-context',id,{initialTab:'parts'})};
 const openNotification=async n=>{if(!await canLeave())return false;dirty.current=false;overlayDirty.current=false;putOverlay(has('orders')?'order':'purchase-context',n.order_id,{initialTab:n.part_id?'parts':'work'});return true};
 const linked=async(page,id,extra={})=>{if(!await canLeave())return;overlayDirty.current=false;putOverlay(page,id,{back:overlay?{page:overlay.page,id:overlay.id,client:overlay.client,source:overlay.source,initialTab:overlay.initialTab,back:overlay.back}:null,...extra})};
 const back=async()=>{if(!overlay?.back||!await canLeave())return;overlayDirty.current=false;const b=overlay.back;putOverlay(b.page,b.id,b)};
 useHotkeys([['mod+alt+n',()=>has('intake')&&go('intake')],['mod+alt+l',()=>has('orders')&&go('orders')],['mod+k',()=>has('orders')&&searchActions.open()]]);
 useEffect(()=>{let stopped=false,socket,timer;function connect(){socket=new WebSocket(`${location.protocol==='https:'?'wss:':'ws:'}//${location.host}/ws`);socket.onopen=()=>{qc.invalidateQueries({predicate:q=>q.queryKey[0]!=='session'})};socket.onmessage=e=>{try{const msg=JSON.parse(e.data);if(msg.type==='changed')qc.invalidateQueries({predicate:q=>q.queryKey[0]!=='session'});if(msg.type==='inbox')qc.invalidateQueries({queryKey:['inbox']})}catch{}};socket.onclose=e=>{if(!stopped){if(e.code===1008)qc.invalidateQueries({queryKey:['session']});timer=setTimeout(connect,3000)}}}connect();return()=>{stopped=true;clearTimeout(timer);socket?.close()}},[qc]);
 useEffect(()=>{const h=e=>{if(dirty.current||overlayDirty.current){e.preventDefault();e.returnValue=''}};window.addEventListener('beforeunload',h);return()=>window.removeEventListener('beforeunload',h)},[]);
 const signOut=async()=>{if(!await canLeave())return;action.run(()=>api('/logout','POST'),async()=>{setCsrf('');qc.setQueryData(['session'],null);qc.removeQueries({predicate:q=>q.queryKey[0]!=='session'})})};
 const page=route.page,layout=navLayout(has),section=sectionFor(page,layout),title=(routeItems[page]||hubItems[page])?.[1]||(page==='guide'?'Руководство':'Документ');
 const primary=settings.pinned.filter(p=>layout.work.includes(p)).map(p=>routeItems[p]);const remaining=layout.work.filter(p=>!settings.pinned.includes(p)).map(p=>routeItems[p]);const hubs=[...(layout.manager.length?[hubItems.management]:[]),...(layout.admin.length?[hubItems.administration]:[])];const allowedGroups=[['Работа',[...primary,...remaining]],['',hubs]].filter(([,items])=>items.length);const parent=section!==page&&['administration','management'].includes(section)?section:null;
 const drawerTitle=overlay?.page==='cartridges'?'Приём на заправку':overlay?.page==='intake'?'Приём техники':overlay?.page==='client'?'Клиент':'Заявка';
 return <AppShell className="app-shell" navbar={{width:216,breakpoint:'sm',collapsed:{mobile:!mobile,desktop:!prefs.sidebar}}} header={{height:56}} padding={0} transitionDuration={reduce?0:180}>
  <AppShell.Header className="topbar"><Group h="100%" px={{base:10,sm:16}} justify="space-between" wrap="nowrap"><Group gap={8} wrap="nowrap" style={{minWidth:0}}><Burger opened={mobile} onClick={mobileActions.toggle} hiddenFrom="sm" size="sm" aria-label="Меню"/><Tooltip label={prefs.sidebar?'Скрыть меню':'Показать меню'}><ActionIcon visibleFrom="sm" variant="subtle" color="gray" aria-label={prefs.sidebar?'Скрыть меню':'Показать меню'} onClick={toggleSidebar}><IconListDetails size={20}/></ActionIcon></Tooltip><Group gap={8} wrap="nowrap" style={{minWidth:0}}><Brand brand={brand}/><Text fw={750} truncate style={{minWidth:0}}>{brand?.name||meta.data?.organization||'Сервисный центр'}</Text></Group>{!prefs.sidebar&&<Box visibleFrom="sm"><Menu><Menu.Target><Button variant="subtle" color="gray" rightSection={<IconChevronDown size={14}/>}>{title}</Button></Menu.Target><Menu.Dropdown>{allowedGroups.flatMap(([label,items])=>items.map(([p,t,perm,Icon])=><Menu.Item key={p} leftSection={<Icon size={16}/>} onClick={()=>go(p)}>{t}</Menu.Item>))}</Menu.Dropdown></Menu></Box>}</Group><Group gap={6} wrap="nowrap"><Inbox userId={session.user.id} openTarget={openNotification}/>{has('orders')&&<Tooltip label="Поиск · Ctrl K"><ActionIcon variant="subtle" color="gray" aria-label="Поиск" onClick={searchActions.open}><IconSearch size={20}/></ActionIcon></Tooltip>}{has('intake')&&!prefs.sidebar&&<Menu><Menu.Target><Button visibleFrom="sm" size="xs" leftSection={<IconPlus size={15}/>} rightSection={<IconChevronDown size={14}/>}>Приём</Button></Menu.Target><Menu.Dropdown>{settings.quick_actions.map(p=><Menu.Item key={p} onClick={()=>go(p)}>{p==='intake'?'Ремонт техники':'Заправка картриджей'}</Menu.Item>)}</Menu.Dropdown></Menu>}<Menu position="bottom-end" width={220}><Menu.Target><ActionIcon variant="subtle" color="gray" aria-label="Тема"><IconSunMoon size={20}/></ActionIcon></Menu.Target><Menu.Dropdown>{[['light','Светлая'],['dark','Тёмная'],['auto','Системная']].map(([value,label])=><Menu.Item key={value} onClick={()=>setTheme(value)} rightSection={prefs.theme===value?'✓':null}>{label}</Menu.Item>)}</Menu.Dropdown></Menu><Menu position="bottom-end" width={230}><Menu.Target><UnstyledButton aria-label="Профиль" className="top-profile"><Avatar color="teal" radius="xl" size={32}>{session.user.name.slice(0,1).toUpperCase()}</Avatar></UnstyledButton></Menu.Target><Menu.Dropdown><Menu.Label>{session.user.name}</Menu.Label><Menu.Item leftSection={<IconAdjustments size={16}/>} onClick={()=>{mobileActions.close();CW(true)}}>Моё рабочее пространство</Menu.Item>{layout.admin.length>0&&<Menu.Item leftSection={<IconAdjustments size={16}/>} onClick={()=>go('administration')}>Настройки</Menu.Item>}<Menu.Item onClick={()=>go('guide')}>Руководство сотрудника</Menu.Item><Menu.Divider/><Menu.Item leftSection={<IconLogout size={16}/>} onClick={signOut} disabled={action.busy}>Выйти</Menu.Item></Menu.Dropdown></Menu></Group></Group></AppShell.Header>
  <AppShell.Navbar className="sidebar" px={10} py={14}><AppShell.Section grow component={ScrollArea}><Stack gap={14}>
   {has('intake')&&<Stack gap={6}>{settings.quick_actions.map((p,i)=><Button key={p} fullWidth variant={i===0?'filled':'light'} leftSection={p==='intake'?<IconPlus size={19}/>:<IconPrinter size={19}/>} onClick={()=>go(p)}>{p==='intake'?'Приём техники':'Приём картриджей'}</Button>)}</Stack>}
   {has('orders')&&<UnstyledButton className="search-trigger" onClick={searchActions.open}><Group gap={9} wrap="nowrap"><IconSearch size={17} stroke={1.7}/><Text size="sm" flex={1}>Быстрый поиск</Text><Kbd>Ctrl K</Kbd></Group></UnstyledButton>}
   <Stack gap={2}>{primary.map(([p,t,perm,Icon])=><NavLink key={p} label={t} leftSection={<Icon size={19} stroke={1.7}/>} active={section===p} onClick={()=>go(p)} className="nav-item"/>)}{remaining.length>0&&<Menu position="bottom-start" width={200}><Menu.Target><Button variant="subtle" color="gray" justify="space-between" rightSection={<IconChevronDown size={15}/>}>Ещё</Button></Menu.Target><Menu.Dropdown>{remaining.map(([p,t,perm,Icon])=><Menu.Item key={p} leftSection={<Icon size={16}/>} onClick={()=>go(p)}>{t}</Menu.Item>)}</Menu.Dropdown></Menu>}</Stack>
  </Stack></AppShell.Section>{hubs.length>0&&<AppShell.Section className="sidebar-secondary"><Stack gap={2}>{hubs.map(([p,t,perm,Icon])=><NavLink key={p} label={t} leftSection={<Icon size={19} stroke={1.7}/>} active={section===p} onClick={()=>go(p)} className="nav-item"/>)}</Stack></AppShell.Section>}</AppShell.Navbar>
  <AppShell.Main className="main-surface"><Box className="workspace"><Load query={meta}>{m=><Box key={`${page}:${route.id??''}`} className="page-enter">
   {parent&&<Button className="settings-back" variant="subtle" color="gray" size="compact-sm" leftSection={<IconArrowLeft size={16}/>} onClick={()=>go(parent)}>{hubItems[parent][1]}</Button>}{page==='administration'&&layout.admin.length>0&&<SettingsCenter kind="administration" allowed={layout.admin} items={routeItems} go={go}/>} {page==='management'&&layout.manager.length>0&&<SettingsCenter kind="management" allowed={layout.manager} items={routeItems} go={go}/>} {page==='status-settings'&&has('settings')&&<StatusSettings dirty={dirty}/>} {page==='overview'&&<Overview meta={m} go={go} openOrder={openOrder} has={has}/>}
   {['orders','mine','accepted'].includes(page)&&<Orders key={page} initialQueue={page==='orders'&&typeof route.id==='string'&&route.id.startsWith('control:')?route.id.slice(8):''} initialAssignment={page==='orders'?(typeof route.id==='string'&&route.id.startsWith('control:')?'':settings.assignment==='all'?'':settings.assignment):page} preferences={settings} track={track} meta={m} openOrder={openOrder} openClient={openClient} go={go} has={has}/>}
   {page==='clients'&&<Clients openClient={openClient}/>} {page==='showcase'&&<Showcase has={has} openSales={()=>go('sales')}/>} {page==='sales'&&<SalesList openClient={openClient}/>}
   {page==='parts'&&<Parts meta={m} has={has} openOrder={openPurchaseRepair}/>}
   {page==='prices'&&<Prices meta={m}/>}{page==='rules'&&<Rules meta={m}/>}{page==='settings'&&<Settings dirty={dirty}/>}{page==='users'&&<Users/>}{page==='staff-access'&&<StaffAccess/>}{page==='mail'&&<MailSettings/>}{page==='operations'&&<Operations meta={m}/>} {page==='intake-settings'&&<IntakeSettings meta={m} dirty={dirty}/>}{page==='wage-policy'&&<WagePolicy meta={m} dirty={dirty}/>}{page==='import'&&<ImportPage dirty={dirty}/>} {page==='reports'&&<Analytics meta={m} openOrder={openOrder}/>} {page==='my-wages'&&<MyWages go={go} openOrder={openOrder}/>} {page==='wages'&&<StaffWages openOrder={openOrder}/>} {page==='daily-report'&&<DailyReport today={m.today} openOrder={openOrder}/>} {page==='guide'&&<GuidePage/>}{page==='scan'&&<Scan id={route.id} meta={m} openOrder={openOrder}/>}
  </Box>}</Load></Box></AppShell.Main>
  {has('intake')&&!mobile&&<Box hiddenFrom="sm" className="mobile-dock"><UnstyledButton aria-label="Журнал заявок" data-active={page==='orders'||undefined} onClick={()=>go('orders')}><IconListDetails size={21}/><Text size="xs">Заявки</Text></UnstyledButton>{settings.quick_actions.map(p=><UnstyledButton key={p} aria-label={p==='intake'?'Приём техники':'Приём картриджей'} onClick={()=>go(p)}>{p==='intake'?<IconPlus size={21}/>:<IconPrinter size={21}/>}<Text size="xs">{p==='intake'?'Ремонт':'Заправка'}</Text></UnstyledButton>)}<UnstyledButton aria-label="Витрина" data-active={page==='showcase'||undefined} onClick={()=>go('showcase')}><IconPackage size={21}/><Text size="xs">Витрина</Text></UnstyledButton></Box>}
  <Drawer opened={drawerOpen} onClose={close} position="right" size={small||wide?'100%':overlay?.page==='client'?780:overlay?.page==='cartridges'?820:overlay?.page==='intake'?1080:1140} withCloseButton={false} closeOnClickOutside={false} transitionProps={{duration:reduce?0:240,timingFunction:'cubic-bezier(.2,.8,.2,1)'}} classNames={{body:'work-drawer-body',header:'work-drawer-header',content:'work-drawer-content'}} title={<Group gap={10} wrap="nowrap">{overlay?.back&&<ActionIcon variant="subtle" color="gray" aria-label="К предыдущей записи" onClick={back}><IconArrowLeft size={19}/></ActionIcon>}<Text size="sm" c="dimmed" visibleFrom="sm">{title} /</Text><Text size="sm" fw={650}>{drawerTitle}</Text><Group className="drawer-tools" gap={4}><Tooltip label={wide?'Свернуть':'Развернуть'}><ActionIcon color="gray" variant="subtle" aria-label={wide?'Свернуть':'Развернуть'} onClick={()=>W(x=>!x)} visibleFrom="sm">{wide?<IconMinimize size={19}/>:<IconMaximize size={19}/>}</ActionIcon></Tooltip><Tooltip label="Закрыть"><ActionIcon color="gray" variant="subtle" aria-label="Закрыть" onClick={close}><IconX size={21}/></ActionIcon></Tooltip></Group></Group>}>
   {overlay&&meta.data&&<Box key={`${overlay.page}:${overlay.id??''}:${overlay.key}`} className="drawer-workspace">{overlay.page==='purchase-context'?<PurchaseOrderContext id={overlay.id} meta={meta.data} has={has}/>:overlay.page==='cartridges'?<CartridgeIntake preferences={settings} track={track} initialClient={overlay.client} dirty={overlayDirty} openOrder={id=>{overlayDirty.current=false;putOverlay('order',id)}}/>:overlay.page==='intake'?<Intake nextIntake={()=>{overlayDirty.current=false;putOverlay('intake',null)}} preferences={settings} track={track} meta={meta.data} initialClient={overlay.client} source={overlay.source} openOrder={id=>{overlayDirty.current=false;putOverlay('order',id,{back:overlay.back})}} dirty={overlayDirty}/>:overlay.page==='client'?<ClientDetail id={overlay.id} meta={meta.data} openOrder={id=>linked('order',id)} back={overlay.back?back:null} accept={client=>linked('intake',null,{client})} has={has}/>:<Order preferences={settings} track={track} id={overlay.id} initialTab={overlay.initialTab} meta={meta.data} go={p=>p==='orders'?close():go(p)} openClient={id=>linked('client',id)} openRelated={id=>linked('order',id)} startReturn={source=>linked('intake',null,{client:source.client,source})} has={has} dirty={overlayDirty}/>}</Box>}
  </Drawer>
  {customize&&meta.data&&<PersonalWorkspace data={personal} meta={meta.data} has={has} close={()=>CW(false)} onSaved={r=>{qc.setQueryData(['personal-workspace',session.user.id],r);notify('Рабочее пространство сохранено')}}/>}
  {search&&meta.data&&<SearchDialog meta={meta.data} close={searchActions.close} openOrder={openOrder} openClient={openClient}/>}
 </AppShell>;
}
function SearchDialog({meta,close,openOrder,openClient}){
 const [value,S]=useState(''),[q]=useDebouncedValue(value.trim(),220),[active,A]=useState(0);
 const enabled=q.length>=2||/^\d$/.test(q),orders=useData(['global-search',q],`/orders?q=${encodeURIComponent(q)}&limit=12`,enabled),clients=useData(['global-clients',q],`/clients?q=${encodeURIComponent(q)}`,enabled);
 const current=q===value.trim()&&enabled,rows=current?[...(orders.data||[]).map(o=>({kind:'order',id:o.id,label:`#${o.number||number(o.id)} · ${o.device}`,sub:[o.client.name,o.client.phone,o.attributes?.serial_number].filter(Boolean).join(' · '),status:o.status,archived:o.archived})),...(clients.data||[]).slice(0,8).map(c=>({kind:'client',id:c.id,label:c.name,sub:c.phone}))]:[];
 const open=item=>item&&(item.kind==='order'?openOrder(item.id):openClient(item.id));
 const chosen=Math.min(active,Math.max(0,rows.length-1));
 const results=useRef(null);useEffect(()=>{results.current?.querySelector('[data-selected="true"]')?.scrollIntoView({block:'nearest'})},[chosen,q]);
 return <Modal opened onClose={close} title="Быстрый поиск" size="lg" fullScreen={useMediaQuery('(max-width:47.99em)')} centered zIndex={400}><Stack gap="sm"><TextInput data-autofocus aria-label="Быстрый поиск" placeholder="Номер заявки, имя, телефон, серийный номер" leftSection={<IconSearch size={18}/>} value={value} onChange={e=>{S(e.currentTarget.value);A(0)}} onKeyDown={e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();A(Math.max(0,Math.min(rows.length-1,chosen+(e.key==='ArrowDown'?1:-1))))}else if(e.key==='Enter'&&rows.length){e.preventDefault();open(rows[chosen])}}}/>{current&&<Box className="global-results" ref={results}>{rows.map((item,i)=><React.Fragment key={`${item.kind}:${item.id}`}>{(i===0||rows[i-1].kind!==item.kind)&&<Text c="dimmed" size="xs" fw={600} px={8} py={5}>{item.kind==='order'?'Заявки':'Клиенты'}</Text>}<UnstyledButton className="search-result" data-selected={i===chosen} onMouseEnter={()=>A(i)} onClick={()=>open(item)}><Group justify="space-between" wrap="nowrap"><Box style={{minWidth:0}} flex={1}><Text fw={600} size="sm" truncate>{item.label}</Text><Text c="dimmed" size="xs" truncate>{item.sub}</Text></Box>{item.status&&<Stack gap={2}><Status value={item.status} labels={meta.statuses}/>{item.archived&&<Text size="xs" c="dimmed">Архив</Text>}</Stack>}<IconArrowUpRight size={15}/></Group></UnstyledButton></React.Fragment>)}{rows.length>0&&(orders.isError||clients.isError)&&<Alert color="orange">Часть результатов недоступна. Повторите поиск.</Alert>}{!rows.length&&(orders.isPending||clients.isPending?<Center py="md"><Loader size="sm"/></Center>:orders.isError||clients.isError?<Alert color="red">Не удалось выполнить поиск</Alert>:<Text c="dimmed" size="sm" py="md" ta="center">Ничего не найдено</Text>)}</Box>}</Stack></Modal>;
}
