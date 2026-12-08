import {HintIcon} from './ui-actions.jsx';
import React,{useState,useMemo,useEffect,useRef,useId} from 'react';
import ReactMarkdown from 'react-markdown';
import staffGuide from '../../app/static/staff-guide.md?raw';
import {Anchor,Badge,Box,Button,Group,Modal,Paper,ScrollArea,Stack,Text,TextInput,Title,UnstyledButton,SimpleGrid,SegmentedControl} from '@mantine/core';
import {useMediaQuery} from '@mantine/hooks';
import {IconBook,IconSearch,IconExternalLink,IconArrowRight,IconArrowLeft,IconChevronRight,IconX} from '@tabler/icons-react';
import {Heading,Load,useData} from './shared.jsx';
import {number} from './api.js';
import {parseGuide,searchGuide,isRelevant,guideExcerpt,helpTopics,articleAnchor} from './guide-model.js';
import {GuideVisual} from './guide-visuals.jsx';

export function RepairReference({category,device,symptom,exclude,openOrder}){
 const [opened,O]=useState(false),[model,M]=useState(''),[issue,I]=useState(''),[search,S]=useState(null);
 const mobile=useMediaQuery('(max-width:47.99em)');
 const start=()=>{M(device||'');I(symptom||'');S({category,device:device||'',symptom:symptom||'',...(exclude?{exclude}: {})});O(true)};
 const q=useData(['knowledge',search],'/knowledge?'+new URLSearchParams(search||{}),opened&&!!search);
 return <><Button type="button" variant="subtle" size="compact-sm" leftSection={<IconBook size={16}/>} onClick={start} style={{alignSelf:'flex-start'}}>Диагностика и похожие ремонты</Button><Modal opened={opened} onClose={()=>O(false)} title="Диагностика и похожие ремонты" closeButtonProps={{"aria-label":"Закрыть справочник"}} size="xl" fullScreen={mobile} scrollAreaComponent={ScrollArea.Autosize}><Stack gap="md">
 <form onSubmit={e=>{e.preventDefault();S({category,device:model,symptom:issue,...(exclude?{exclude}: {})})}}><Stack gap="xs"><TextInput label="Модель оборудования" value={model} onChange={e=>M(e.currentTarget.value)}/><TextInput label="Симптом / код ошибки" value={issue} onChange={e=>I(e.currentTarget.value)}/><Button type="submit" leftSection={<IconSearch size={17}/>} loading={q.isFetching}>Найти</Button></Stack></form>
 {opened&&search&&<Load query={q}>{data=><Stack gap="md">
  {!!data.symptom_groups?.length&&<Group gap={4} wrap="wrap"><Text size="xs" c="dimmed">Группы симптомов для поиска:</Text>{data.symptom_groups.map(g=><Badge key={g.key} variant="light" color="gray" tt="none">{g.label}</Badge>)}</Group>}
  {data.references.length>0&&<><Title order={4}>С чего начать проверку</Title>{data.references.map(r=><Paper key={r.title} withBorder p="sm"><Stack gap="xs"><Text fw={650}>{r.title}</Text>{r.checks.map((c,i)=><Text key={i} size="sm">{i+1}. {c}</Text>)}{r.sources.map(s=><Anchor key={s.url} href={s.url} target="_blank" rel="noopener noreferrer" size="xs">{s.title} <IconExternalLink size={12}/></Anchor>)}</Stack></Paper>)}</>}
  {data.history_summary&&<Paper withBorder p="sm"><Stack gap="xs"><Title order={4}>Опыт сервисного центра</Title><Text size="sm" c="dimmed">{data.history_summary.sample_size} {data.history_summary.limited?'последних ':''}завершённых заявок с одинаковым описанием симптома{data.history_summary.exact_model?' и моделью':' в этой категории'}. Только записанные работы, не вероятность причины неисправности.</Text>{data.history_summary.works.map(w=><Group key={w.title} justify="space-between" wrap="wrap"><Text size="sm">{w.title}</Text><Badge variant="light" color="gray" tt="none">{w.orders} из {data.history_summary.sample_size}</Badge></Group>)}{!data.history_summary.works.length&&<Text size="sm" c="dimmed">Повторяющихся позиций работ пока нет.</Text>}</Stack></Paper>}
  <Title order={4}>Из завершённых ремонтов</Title>{data.cases.map(c=><Paper key={c.id} withBorder p="sm"><Stack gap={5}><Group justify="space-between" wrap="wrap"><Text fw={650}>{c.device}</Text>{openOrder?<Anchor component="button" type="button" onClick={()=>{O(false);openOrder(c.id)}}>#{c.number||number(c.id)}</Anchor>:<Text size="xs" c="dimmed">#{c.number||number(c.id)}</Text>}</Group><Text size="sm" c="dimmed">{c.issue}</Text><Text size="sm" className="preserve">{c.diagnosis}</Text>{c.works.length>0&&<Group gap={4} wrap="wrap">{c.works.map((w,i)=><Badge key={i} variant="light" color="gray" tt="none">{w.title} × {w.qty}</Badge>)}</Group>}</Stack></Paper>)}
  {!data.cases.length&&<Text size="sm" c="dimmed">Похожие завершённые ремонты не найдены.</Text>}{!data.references.length&&<Text size="sm" c="dimmed">Нет справочной карточки для этого симптома.</Text>}
 </Stack>}</Load>}</Stack></Modal></>
}

const routeNames={overview:'Обзор',intake:'Приём техники',cartridges:'Приём картриджей',orders:'Заявки',mine:'Мои ремонты',parts:'Закупки',showcase:'Витрина','my-wages':'Мои начисления',reports:'Отчёты',prices:'Прайс-лист','intake-settings':'Приёмка и хранение','status-settings':'Статусы заявок',operations:'Правила и архив',backup:'Резервные копии','equipment-catalog':'Категории оборудования','staff-profiles':'Должности и обязанности',users:'Сотрудники',rules:'Коммерческая политика',wages:'Расчёты с сотрудниками','journal-layout':'Таблица заявок','print-templates':'Бланки и печать','wage-policy':'Зарплата и премирование',messages:'Личные сообщения',settings:'Организация',website:'Сайт сервисного центра','device-library':'Справочник техники','daily-report':'Ежедневный отчёт',sales:'Продажи',mail:'Почта',import:'Импорт Excel','staff-access':'Доступ сотрудников'};

export function GuidePage({has=()=>true,go=()=>{},canOpen=()=>false,initialArticle,contextPage,compact=false}){
 return <GuideLibrary markdown={staffGuide} has={has} go={go} canOpen={canOpen} initialArticle={initialArticle} contextPage={contextPage} compact={compact}/>;
}
function GuideLibrary({markdown,has,go,canOpen,initialArticle,contextPage,compact}){
 const articles=useMemo(()=>parseGuide(markdown),[markdown]);
 const [filter,F]=useState(''),[scope,S]=useState(()=>initialArticle&&!articles.some(a=>a.id===initialArticle&&isRelevant(a,has))?'all':'relevant'),[selected,A]=useState(initialArticle||''),[menu,M]=useState(false);const uniqueId=useId();
 const top=useRef(null),searchRef=useRef(null),bodyRef=useRef(null);
 const relevant=useMemo(()=>articles.filter(a=>isRelevant(a,has)),[articles,has]),visible=scope==='all'?articles:relevant;
 const current=visible.find(a=>a.id===selected);
 const matches=useMemo(()=>searchGuide(visible,filter),[visible,filter]);
 const searching=!!filter.trim();
 const groups=[...new Set(visible.map(a=>a.group))];
 const choose=id=>{if(id&&!visible.some(a=>a.id===id))S('all');A(id);F('');M(false);requestAnimationFrame(()=>{top.current?.scrollIntoView({block:'start'});top.current?.focus({preventScroll:true})})};
 const home=()=>choose('');
 useEffect(()=>{if(initialArticle){if(!relevant.some(a=>a.id===initialArticle))S('all');A(initialArticle);F('');M(false)}},[initialArticle,relevant]);
 const index=current?visible.findIndex(a=>a.id===current.id):-1;
 const jump=id=>{const element=document.getElementById(uniqueId+'-'+id);element?.scrollIntoView({block:'start'});element?.focus({preventScroll:true})};
 const headingId=(title)=>current?.headings.find(h=>h.title===title)?.id;
 const markdownComponents={
  h3:({node,children,...props})=>{const title=node?.children?.map(n=>n.value||'').join('')||String(children);return <h3 id={uniqueId+'-'+headingId(title)} tabIndex={-1} {...props}>{children}</h3>},
  blockquote:({children})=><aside className="guide-note" aria-label="Важно">{children}</aside>,
  a:({href,children})=>{let target;try{const anchor=decodeURIComponent(href||'').slice(1);if(href?.startsWith('#'))target=articles.find(a=>a.id===anchor||articleAnchor(a.title)===anchor)}catch{}return target?<Anchor component="button" type="button" className="guide-crosslink" onClick={()=>choose(target.id)}>{children}</Anchor>:<Anchor href={href}>{children}</Anchor>}
 };
 const suggestions=helpTopics(contextPage,visible);const related=current?helpTopics(current.route,visible).filter(a=>a.id!==current.id).slice(0,3):[];
 const nav=<nav aria-label="Темы документации" className="guide-nav"><UnstyledButton className="guide-nav-home" data-active={!current&&!searching||undefined} onClick={home}><IconBook size={17}/><span>Все статьи</span></UnstyledButton>{groups.map(group=><Box key={group} className="guide-nav-group"><Text className="guide-nav-label">{group}</Text>{visible.filter(a=>a.group===group).map(a=><UnstyledButton key={a.id} className="guide-nav-item" data-active={a.id===current?.id||undefined} aria-current={a.id===current?.id?'page':undefined} onClick={()=>choose(a.id)}>{a.title}</UnstyledButton>)}</Box>)}</nav>;
 const articleCard=a=><UnstyledButton key={a.id} className="guide-topic" onClick={()=>choose(a.id)}><Box flex={1} miw={0}><Text fw={650} size="sm">{a.title}</Text><Text size="xs" c="dimmed" mt={4}>{a.summary}</Text></Box><IconChevronRight size={17}/></UnstyledButton>;
 return <Box className={'guide-root'+(compact?' guide-compact':'')} ref={top} tabIndex={-1}>
  {!compact&&<Heading title="Руководство сотрудника"/>}
  <div className="guide-searchbar"><TextInput ref={searchRef} aria-label="Поиск по руководству" placeholder="Что случилось? Например: ошибся в IMEI" data-autofocus={compact||undefined} leftSection={<IconSearch size={19}/>} rightSection={filter?<HintIcon aria-label="Очистить поиск" variant="subtle" color="gray" onClick={()=>{F('');searchRef.current?.focus()}}><IconX size={17}/></HintIcon>:null} value={filter} onChange={e=>F(e.currentTarget.value)} size="md" flex={1}/><SegmentedControl aria-label="Область справочника" value={scope} onChange={v=>{S(v);A('')}} data={[{value:'relevant',label:'Для моей роли'},{value:'all',label:'Все темы'}]}/></div>
  <div className="guide-layout">
   <Box className="guide-sidebar"><Button className="guide-mobile-nav" variant="default" fullWidth onClick={()=>M(v=>!v)} aria-expanded={menu} rightSection={<IconChevronRight size={16}/>}>{menu?'Скрыть оглавление':'Оглавление'}</Button><Box className="guide-nav-wrap" data-open={menu||undefined}>{nav}</Box></Box>
   <Box className="guide-main" ref={bodyRef}>
    {searching?<Stack gap="sm"><Group justify="space-between"><Title order={3}>Результаты поиска</Title><Text size="sm" c="dimmed">{matches.length} статей</Text></Group>{matches.length?matches.map(a=><UnstyledButton key={a.id} className="guide-result" onClick={()=>choose(a.id)}><Box flex={1} miw={0}><Text size="xs" c="dimmed">{a.group}</Text><Title order={4}>{a.title}</Title><Text size="sm" c="dimmed" mt={6}>{guideExcerpt(a,filter)}</Text></Box><IconChevronRight size={19}/></UnstyledButton>):<Paper withBorder p="lg"><Text fw={600}>Ничего не найдено</Text><Text size="sm" c="dimmed" mt={4}>Попробуйте коротко описать проблему или выберите «Все темы». Если программа показала сообщение об ошибке, вставьте его в поиск.</Text></Paper>}</Stack>
    :current?<article className="guide-article"><Group className="guide-breadcrumb" gap={6}><Anchor component="button" onClick={home} size="sm">Все статьи</Anchor><IconChevronRight size={13}/><Text size="sm" c="dimmed">{current.group}</Text></Group><Title order={2} className="guide-article-title">{current.title}</Title><Text className="guide-intro">{current.summary}</Text>
     {!compact&&canOpen(current.route)&&routeNames[current.route]&&<Button size="sm" variant="light" rightSection={<IconArrowRight size={16}/>} onClick={()=>go(current.route)}>Открыть: {routeNames[current.route]}</Button>}
     {current.headings.length>1&&<Box className="guide-article-toc"><Text size="xs" fw={650} c="dimmed">В этой статье</Text>{current.headings.map(h=><Anchor key={h.id} component="button" onClick={()=>jump(h.id)} size="sm">{h.title}</Anchor>)}</Box>}
     <GuideVisual kind={current.visual}/><Box className="guide-prose"><ReactMarkdown components={markdownComponents}>{current.body}</ReactMarkdown></Box>
     {related.length>0&&<Box className="guide-related"><Title order={3} mb="xs">Связанные вопросы</Title><Stack gap="xs">{related.map(articleCard)}</Stack></Box>}
     <Group className="guide-article-footer" justify="space-between" align="stretch">{index>0?<UnstyledButton className="guide-neighbor" onClick={()=>choose(visible[index-1].id)}><IconArrowLeft size={17}/><Box><Text size="xs" c="dimmed">Предыдущая статья</Text><Text size="sm" fw={600}>{visible[index-1].title}</Text></Box></UnstyledButton>:<span/>}{index<visible.length-1&&<UnstyledButton className="guide-neighbor next" onClick={()=>choose(visible[index+1].id)}><Box><Text size="xs" c="dimmed">Следующая статья</Text><Text size="sm" fw={600}>{visible[index+1].title}</Text></Box><IconArrowRight size={17}/></UnstyledButton>}</Group></article>
    :<Stack gap="xl"><Paper className="guide-welcome" withBorder p={{base:'md',sm:'xl'}}><Group align="start" wrap="nowrap"><Box className="guide-welcome-icon"><IconBook size={27}/></Box><Box miw={0}><Title order={2}>Справочник SC</Title><Text size="sm" c="dimmed" mt={6}>Рабочие сценарии, примеры интерфейса и пояснения к расчётам. Выберите задачу или найдите нужное действие через поиск.</Text></Box></Group></Paper>{contextPage&&suggestions.length>0&&<Box><Title order={3} mb="sm">Помощь в текущем разделе</Title><SimpleGrid cols={{base:1,sm:2}} spacing="xs">{suggestions.map(articleCard)}</SimpleGrid></Box>}<Box><Title order={3} mb="sm">Частые задачи</Title><SimpleGrid cols={{base:1,sm:2}} spacing="xs">{['save-error','correct-facts','undo-payment','missing-order','connection','missing-wage','forms','purchases'].map(id=>visible.find(a=>a.id===id)).filter(Boolean).slice(0,6).map(articleCard)}</SimpleGrid></Box>{groups.map(group=><Box key={group}><Group justify="space-between" mb="xs"><Title order={3}>{group}</Title><Text size="xs" c="dimmed">{visible.filter(a=>a.group===group).length}</Text></Group><SimpleGrid cols={{base:1,sm:2}} spacing="xs">{visible.filter(a=>a.group===group).map(articleCard)}</SimpleGrid></Box>)}</Stack>}
   </Box>
  </div>
 </Box>;
}

export function ContextHelp({opened,onClose,page,has,initialArticle}){
 const mobile=useMediaQuery('(max-width:47.99em)');
 return <Modal opened={opened} onClose={onClose} title={initialArticle?'Помощь по ошибке':'Помощь по текущему разделу'} closeButtonProps={{'aria-label':'Закрыть помощь'}} size="xl" fullScreen={mobile} zIndex={700} scrollAreaComponent={ScrollArea.Autosize} closeOnClickOutside={false}>
  <Text size="sm" c="dimmed" mb="sm">Рабочее окно остаётся открытым. Закройте помощь, чтобы продолжить работу.</Text>
  {opened&&<GuidePage has={has} contextPage={page} initialArticle={initialArticle} compact/>}
 </Modal>;
}

export function LoginHelp({article,onClose}){
 const mobile=useMediaQuery('(max-width:47.99em)');
 const [selected,S]=useState(article==='connection'?'connection':'login-help');
 const publicArticles=useMemo(()=>parseGuide(staffGuide).filter(a=>['login-help','connection'].includes(a.id)),[]);
 const current=publicArticles.find(a=>a.id===selected);
 return <Modal opened onClose={onClose} title="Помощь со входом" closeButtonProps={{'aria-label':'Закрыть помощь'}} size="lg" fullScreen={mobile} zIndex={750} closeOnClickOutside={false}>
  <Stack gap="sm"><SegmentedControl value={selected} onChange={S} data={[{value:'login-help',label:'Вход и пароль'},{value:'connection',label:'Нет связи'}]}/>
  <Title order={3}>{current?.title}</Title><Box className="guide-prose"><ReactMarkdown>{current?.body||''}</ReactMarkdown></Box>
  <Button variant="default" onClick={onClose}>Вернуться ко входу</Button></Stack>
 </Modal>;
}
