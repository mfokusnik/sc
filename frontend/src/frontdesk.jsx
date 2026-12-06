import {HintIcon} from './ui-actions.jsx';
import {IntakeAssignee} from './order-assignment.jsx';
import {confirmDialog} from './dialogs.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {Alert,Autocomplete,Badge,Box,Button,Checkbox,Drawer,Group,NumberInput,Paper,Select,SimpleGrid,Stack,Table,Text,TextInput,Textarea,Title,UnstyledButton,Anchor} from '@mantine/core';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {IconPlus,IconTrash,IconPrinter,IconSearch,IconChevronLeft,IconChevronRight,IconPackage,IconCheck} from '@tabler/icons-react';
import {api,cents,rub,number} from './api.js';
import {Heading,Load,useData,useAction,notify} from './shared.jsx';
import {ClientFields} from './client-intake.jsx';
import {SaleEditor} from './sales.jsx';
import {BookmarkToggle} from './personal-desk.jsx';
import {DeviceLibraryCard} from './device-library.jsx';
import {PrintButton,PrintTemplateSelect} from './print-templates.jsx';
import {ExtraIntakeFields,fieldDefaults,intakePolicy,equipmentOptions,retainFieldValues} from './intake-settings.jsx';

const cleanModel=v=>v.trim().replace(/\s+/g,' ').replace(/[ ,.;]+$/g,'');
const newRow=(id,fields)=>({id,model:'',equipment_type:'',quantity:1,service_id:null,price:'',price_override:false,extras:[],note:'',extra_fields:fieldDefaults(fields)});
function RefillRow({row,change,remove,removable,meta,autofocus=false}){
 const policy=intakePolicy(meta,'cartridge',row.equipment_type);
 const model=cleanModel(row.model),[q]=useDebouncedValue(model,180);
 const tariff=useData(['refill-tariff',q],'/prices?category=cartridge&q='+encodeURIComponent(q),q.length>=2);
 const choices=q===model?tariff.data||[]:[];
 const pending=model.length>=2&&(q!==model||tariff.isFetching)&&!row.price_override&&!row.tariffDismissed;
 useEffect(()=>{if(!!row.lookupPending!==pending)change({lookupPending:pending})},[pending,row.lookupPending]);
 const models=useData(['refill-models',q,!!meta.device_library_enabled],'/intake/models?category=cartridge&q='+encodeURIComponent(q));
 const suggestions=q===model?(models.data||[]).map(x=>x.value):[];
 const exact=choices.filter(p=>p.model_match&&p.active&&p.line_kind!=='part');
 const drum=/(?:^|\s)DR[- ]?\d|(?:^|\s)CF(?:219|232)A(?:\s|$)/i.test(model);
 useEffect(()=>{if(exact.length===1&&!row.service_id&&!row.price.trim()&&!row.price_override&&!row.tariffDismissed){const p=exact[0];change({service_id:p.id,service_title:p.title,tariff_price:p.price,price:String(p.price/100),price_override:false})}},[exact.length,exact[0]?.id,exact[0]?.price,model,row.service_id,row.price,row.tariffDismissed]);
 const data=choices.filter(p=>p.line_kind!=='part'||p.id===row.service_id).map(p=>({value:String(p.id),label:[p.title,p.model&&p.model!==p.title?p.model:null,rub(p.price)].filter(Boolean).join(' · ')}));
 if(row.service_id&&!data.some(x=>x.value===String(row.service_id)))data.push({value:String(row.service_id),label:row.service_title+' · '+rub(row.tariff_price)});
 return <Paper withBorder p="sm" className="refill-row"><Stack gap="xs">
  {equipmentOptions(policy).length>0&&<Select label="Вид картриджа" clearable data={equipmentOptions(policy)} value={row.equipment_type||null} onChange={v=>{const type=v||'';change({equipment_type:type,extra_fields:retainFieldValues(intakePolicy(meta,'cartridge',type).fields,row.extra_fields)})}}/>}{(policy.templates||[]).some(t=>t.active!==false)&&<Select label="Шаблон заправки" value={null} data={policy.templates.filter(t=>t.active!==false).map(t=>({value:t.key,label:t.label}))} onChange={v=>{const t=policy.templates.find(x=>x.key===v);if(t)change({...(t.device?{model:t.device,service_id:null,service_title:null,tariff_price:null,price:'',price_override:false,tariffDismissed:false}:{}),...(t.issue?{note:t.issue.slice(0,1000)}:{})})}}/>}<Group wrap="nowrap" align="end"><Autocomplete flex={1} label="Модель картриджа" data-autofocus={autofocus?true:undefined} required value={row.model} maxLength={240} data={suggestions} filter={({options})=>options} onChange={v=>change({model:v,...(cleanModel(v)===model?{}:{service_id:null,service_title:null,tariff_price:null,price:'',price_override:false,tariffDismissed:false})})} onBlur={()=>{if(row.model!==model)change({model})}} placeholder="Выберите или введите модель"/><NumberInput w={82} label="Кол-во" min={1} max={20} allowDecimal={false} value={row.quantity} onChange={v=>change({quantity:v})}/>{removable&&<HintIcon aria-label="Удалить картридж" variant="subtle" color="red" size="lg" onClick={remove}><IconTrash size={18}/></HintIcon>}</Group>
  {meta.device_library_enabled&&q===model&&<DeviceLibraryCard category="cartridge" model={q}/>}
  <SimpleGrid cols={{base:1,sm:2}} spacing="xs"><Select label="Услуга из прайса" placeholder="Выбрать тариф" searchable clearable disabled={model.length<2} nothingFoundMessage={tariff.isFetching||q!==model?'Загрузка…':'Тариф не найден — укажите цену вручную'} data={data} value={row.service_id?String(row.service_id):null} onChange={v=>{const p=choices.find(x=>String(x.id)===v);change(p?{service_id:p.id,service_title:p.title,tariff_price:p.price,price:String(p.price/100),price_override:false}:{service_id:null,service_title:null,tariff_price:null,price:'',price_override:false,tariffDismissed:true})}}/><TextInput label="Цена за шт., ₽" inputMode="decimal" placeholder="Уточняется" description={row.service_id?'Прайс: '+rub(row.tariff_price)+' · цену можно изменить':undefined} value={row.price} onChange={e=>change({price:e.currentTarget.value,price_override:true,lookupPending:false})}/></SimpleGrid>{q===model&&!tariff.isFetching&&model.length>=2&&!row.service_id&&<Text size="xs" c="dimmed">{drum?'Это обозначение драм-юнита / фотобарабана. Уточните вид расходника и требуемое обслуживание.':exact.length===0?'Точного тарифа нет. Уточните цену или оставьте её незаполненной.':'Выберите подходящий тариф или укажите цену вручную.'}</Text>}
  <RefillExtras extras={row.extras} onChange={extras=>change({extras})}/>
  <TextInput label="Примечание" placeholder="При необходимости" maxLength={1000} value={row.note} onChange={e=>change({note:e.currentTarget.value})}/><ExtraIntakeFields fields={policy.fields} values={row.extra_fields} onChange={(k,v)=>change({extra_fields:{...row.extra_fields,[k]:v}})}/>
 </Stack></Paper>
}

function RefillExtras({extras,onChange}){
 const [open,O]=useState(false),[search,S]=useState(''),[term]=useDebouncedValue(search.trim(),220);
 const query=useData(['refill-extras',term],'/prices?category=cartridge&q='+encodeURIComponent(term),open&&term.length>=2&&term===search.trim());
 const update=(i,v)=>onChange(extras.map((x,j)=>j===i?{...x,...v}:x));
 const add=()=>{O(true);onChange([...extras,{price_item_id:null,title:'',qty:1,price:'',line_kind:'part'}])};
 const choose=p=>{onChange([...extras,{price_item_id:p.id,title:p.title,qty:1,price:String(p.price/100),line_kind:p.line_kind}]);S('')};
 return <Stack gap="xs"><Group justify="space-between"><Text fw={600} size="sm">Дополнительные работы и материалы</Text><Button type="button" size="compact-sm" variant="light" leftSection={<IconPlus size={15}/>} onClick={()=>O(v=>!v)}>{open?'Свернуть поиск':'Добавить'}</Button></Group>
 {open&&<Stack gap="xs"><TextInput label="Поиск в прайсе" placeholder="Ракель, фотобарабан, чип…" value={search} onChange={e=>S(e.currentTarget.value)}/>{term===search.trim()&&term.length>=2&&<>{query.isFetching?<Text size="xs" c="dimmed">Поиск…</Text>:(query.data||[]).slice(0,8).map(p=><Group key={p.id} justify="space-between" wrap="nowrap"><Text size="sm" style={{overflowWrap:'anywhere'}}>{p.title}{p.model?' · '+p.model:''} · {rub(p.price)}</Text><Button type="button" size="compact-xs" variant="light" disabled={extras.length>=20} onClick={()=>choose(p)}>Добавить</Button></Group>)}</>}<Button type="button" variant="default" size="xs" disabled={extras.length>=20} onClick={add}>Добавить вручную</Button></Stack>}
 {extras.map((x,i)=><Paper key={i} withBorder p="xs"><Stack gap="xs"><Group wrap="nowrap" align="end"><TextInput flex={1} label="Работа / материал" required value={x.title} readOnly={!!x.price_item_id} maxLength={200} onChange={e=>update(i,{title:e.currentTarget.value})}/><HintIcon aria-label="Удалить позицию" color="red" variant="subtle" onClick={()=>onChange(extras.filter((_,j)=>i!==j))}><IconTrash size={16}/></HintIcon></Group><SimpleGrid cols={{base:1,sm:3}} spacing="xs"><Select label="Тип" data={[{value:'part',label:'Материал'},{value:'labor',label:'Работа'},{value:'outsource',label:'Сторонняя услуга'},{value:'unclassified',label:'Без категории'}]} value={x.line_kind} allowDeselect={false} disabled={!!x.price_item_id} onChange={v=>v&&update(i,{line_kind:v})}/><NumberInput label="Кол-во на картридж" min={1} max={20} allowDecimal={false} value={x.qty} onChange={v=>update(i,{qty:v})}/><TextInput label="Цена за шт., ₽" inputMode="decimal" required value={x.price} onChange={e=>update(i,{price:e.currentTarget.value})}/></SimpleGrid></Stack></Paper>)}
 {extras.length>0&&<Text size="xs" c="dimmed">Позиции относятся к каждому картриджу этой строки.</Text>}</Stack>
}
export function CartridgeIntake({meta={},initialClient,dirty,openOrder,uid,preferences={},track=()=>{}}){
 const fields=intakePolicy(meta,'cartridge').fields;
 const first=useRef(null);const observe=kind=>{if(!first.current&&!initialClient){first.current=kind;track('intake',kind)}};
 const [name,N]=useState(initialClient?.name||''),[phone,P]=useState(initialClient?.phone||''),[selected,S]=useState(initialClient||null);
 const [rows,R]=useState([newRow(1,fields)]),[receipt,RE]=useState(null),[printTemplate,PT]=useState(''),[assignee,AS]=useState(null);const serial=useRef(1),action=useAction();
 const mark=()=>{dirty.current=true};
 useEffect(()=>()=>{dirty.current=false},[dirty]);
 const change=(id,patch)=>{mark();R(old=>old.map(r=>r.id===id?{...r,...patch}:r))};
 const units=rows.reduce((a,r)=>a+(Number.isInteger(r.quantity)?r.quantity:0),0);
 let total=0,unknown=0,validPrices=true;
 for(const r of rows){try{const qty=Number.isInteger(r.quantity)?r.quantity:0;if(!r.price.trim())unknown++;else total+=cents(r.price)*qty;for(const x of r.extras){if(!x.title.trim()||!Number.isInteger(x.qty)||x.qty<1||x.qty>20)validPrices=false;total+=cents(x.price)*x.qty*qty}}catch{validPrices=false}}
 const save=e=>{e.preventDefault();action.run(()=>api('/cartridge-intake','POST',{client_id:selected?.id??null,name,phone,assignee_id:assignee?Number(assignee):null,rows:rows.map(r=>({model:cleanModel(r.model),equipment_type:r.equipment_type,quantity:r.quantity,service_id:r.service_id,price:r.price.trim()?cents(r.price):null,price_override:r.price_override,extras:r.extras.map(x=>({...x,price:cents(x.price)})),note:r.note,extra_fields:r.extra_fields}))}),r=>{dirty.current=false;RE(r)})};
 if(receipt)return <Stack gap="md"><Heading title="Картриджи приняты" sub={receipt.client.name}/><PrintButton path={'/print/cartridges/'+receipt.batch_id} preferred={printTemplate} label="Печать квитанций" variant="filled"/><Paper withBorder>{receipt.orders.map(o=><Group key={o.id} className="directory-row" wrap="wrap" justify="space-between"><Box><Anchor component="button" onClick={()=>openOrder(o.id)}>#{o.number||number(o.id)} · {o.device}</Anchor><Text c="dimmed" size="xs">{o.service} · {o.assignee_name||'Без исполнителя'}</Text></Box><Group gap={5}><Text fw={600}>{o.price===null?(o.known_price?rub(o.known_price)+' + уточняется':'Уточняется'):rub(o.price)}</Text><BookmarkToggle orderId={o.id}/></Group></Group>)}</Paper><Button variant="light" onClick={()=>{first.current=null;RE(null);PT('');AS(null);N('');P('');S(null);R([newRow(++serial.current,fields)]);dirty.current=false}}>Следующий приём</Button></Stack>;
 const clientSection=<Paper key="client" withBorder p="md" onChangeCapture={()=>observe("client")}><Stack gap="xs"><ClientFields autofocus={preferences.intake_first!=='device'} allowSelectedWithoutContact name={name} phone={phone} selected={selected} onValues={(v,c)=>{mark();S(c);N(v.name);P(v.phone)}} onSelect={c=>{mark();S(c);N(c.name);P(c.phone)}}/></Stack></Paper>;
 const deviceSection=<Stack key="device" gap="xs" onChangeCapture={()=>observe("device")}><Text size="sm" c="dimmed">Для одинаковых моделей измените количество, для разных добавьте строку. На каждый картридж будет отдельная заявка.</Text>
  <Stack gap="xs">{rows.map((r,i)=><RefillRow key={r.id} autofocus={i===0&&preferences.intake_first==='device'} row={r} meta={meta} change={patch=>change(r.id,patch)} removable={rows.length>1} remove={()=>{mark();R(old=>old.filter(x=>x.id!==r.id))}}/>)}</Stack>
  <Button type="button" variant="light" leftSection={<IconPlus size={18}/>} disabled={rows.length>=20||units>=20} onClick={()=>{mark();R(old=>[...old,newRow(++serial.current,fields)])}}>Добавить картридж</Button></Stack>;
 return <form className="refill-form" onSubmit={save}><Stack gap="md">
  <Heading title="Приём на заправку"/>
  {(preferences.intake_first==="device")?[deviceSection,clientSection]:[clientSection,deviceSection]}
  <IntakeAssignee uid={uid} value={assignee} onChange={v=>{mark();AS(v)}} busy={action.busy} batch/>
  <PrintTemplateSelect value={printTemplate} onChange={PT}/><Group className="refill-footer" justify="space-between" align="center"><Box><Text size="xs" c="dimmed">{units} шт.</Text><Text fw={700} size="lg">{!validPrices?'—':unknown===rows.length&&!total?'Сумма уточняется':rub(total)}{validPrices&&unknown>0&&(unknown<rows.length||total>0)&&<Text span size="xs" c="dimmed"> + уточняется</Text>}</Text></Box><Button type="submit" loading={action.busy} disabled={!validPrices||units<1||units>20||rows.some(r=>r.lookupPending||!cleanModel(r.model)||!Number.isInteger(r.quantity)||r.quantity<1)} leftSection={<IconCheck size={18}/>}>Принять картриджи</Button></Group>
 </Stack></form>
}

const blank={title:'',category:'',sku:'',condition:'new',description:'',location:'',price:'',quantity:1,active:true};
const conditionNames={new:'Новый',used:'Б/у'};
function ProductEditor({item,close}){
 const [form,F]=useState(item.id?{...item,price:String(item.price/100)}:{...blank});
 const [dirty,D]=useState(false),action=useAction(),mobile=useMediaQuery('(max-width:47.99em)');
 const set=(k,v)=>{D(true);F(old=>({...old,[k]:v}))};
 const save=e=>{e.preventDefault();action.run(()=>{const {id,...v}=form;return api(id?'/showcase/'+id:'/showcase',id?'PUT':'POST',{...v,price:cents(v.price)})},close)};
 return <Drawer opened position="right" size={mobile?'100%':520} title={item.id?'Товар':'Новый товар'} closeOnClickOutside={false} onClose={async()=>{if(!dirty||await confirmDialog('Закрыть без сохранения?'))close()}}><form onSubmit={save}><Stack>
 <TextInput label="Название" required value={form.title} onChange={e=>set('title',e.currentTarget.value)}/><SimpleGrid cols={{base:1,sm:2}}><TextInput label="Категория" value={form.category} onChange={e=>set('category',e.currentTarget.value)}/><TextInput label="Артикул" value={form.sku} onChange={e=>set('sku',e.currentTarget.value)}/></SimpleGrid>
 <Select label="Состояние" data={Object.entries(conditionNames).map(([value,label])=>({value,label}))} allowDeselect={false} value={form.condition} onChange={v=>set('condition',v)}/><Textarea label="Характеристики и состояние" minRows={3} autosize value={form.description} onChange={e=>set('description',e.currentTarget.value)}/>
 <SimpleGrid cols={2}><TextInput label="Розничная цена, ₽" required inputMode="decimal" value={form.price} onChange={e=>set('price',e.currentTarget.value)}/><NumberInput label="В наличии, шт." min={0} max={100000} allowDecimal={false} required value={form.quantity} onChange={v=>set('quantity',v)}/></SimpleGrid>
 <TextInput label="Место хранения" value={form.location} onChange={e=>set('location',e.currentTarget.value)}/><Checkbox label="Показывать на витрине" checked={form.active} onChange={e=>set('active',e.currentTarget.checked)}/><Button type="submit" loading={action.busy} disabled={!Number.isInteger(form.quantity)||form.quantity<0}>Сохранить</Button>
 </Stack></form></Drawer>
}

export function Showcase({has,openSales}){
 const [value,V]=useState(''),[q]=useDebouncedValue(value.trim(),220),[condition,C]=useState(''),[availability,A]=useState('available'),[offset,O]=useState(0),[editing,E]=useState(null),[detail,DT]=useState(null),[selling,SELL]=useState(null);
 const manage=has('pricing'),mobile=useMediaQuery('(max-width:47.99em)');
 const query=useData(['showcase',q,condition,availability,offset],'/showcase?'+new URLSearchParams({q,condition,availability,offset:String(offset)}));
 const rows=query.data?.items||[],selected=rows.find(p=>p.id===detail);
 const open=p=>DT(p.id);
 return <Stack gap="md" className="showcase-page"><Heading title="Витрина"><Button variant="default" onClick={openSales}>Продажи</Button>{manage&&<Button leftSection={<IconPlus size={17}/>} onClick={()=>E({})}>Новый товар</Button>}</Heading>
 <Paper withBorder className="workspace-sheet"><Box className="showcase-toolbar"><TextInput aria-label="Поиск товаров" placeholder="Название, артикул, характеристики" leftSection={<IconSearch size={18}/>} value={value} onChange={e=>{V(e.currentTarget.value);O(0)}}/><Select aria-label="Состояние товара" data={[{value:'all',label:'Все товары'},{value:'new',label:'Новые'},{value:'used',label:'Б/у'}]} value={condition||'all'} allowDeselect={false} onChange={v=>{C(v==='all'?'':v);O(0)}}/><Select aria-label="Наличие товара" data={[{value:'available',label:'В наличии'},{value:'all',label:'Все остатки'},{value:'out',label:'Нет в наличии'},...(manage?[{value:'archived',label:'Архив'}]:[])]} value={availability} allowDeselect={false} onChange={v=>{A(v);O(0)}}/></Box>
 <Load query={query}>{data=><>{mobile?<Stack gap={0}>{data.items.map(p=><UnstyledButton key={p.id} className="showcase-card" onClick={()=>open(p)}><Group justify="space-between" wrap="nowrap" align="start"><Box style={{minWidth:0}} flex={1}><Text fw={650}>{p.title}</Text><Text size="xs" c="dimmed">{[p.category,p.sku].filter(Boolean).join(' · ')}</Text></Box><Text fw={750} className="money">{rub(p.price)}</Text></Group><Group gap={8} justify="space-between"><Group gap={6}><Badge variant="light" color="gray">{conditionNames[p.condition]}</Badge><Text size="sm" c={p.quantity?'teal':'dimmed'}>{p.quantity?p.quantity+' шт.':'Нет в наличии'}</Text></Group><Text size="xs" c="dimmed">{p.location}</Text></Group></UnstyledButton>)}</Stack>:<Table.ScrollContainer minWidth={570}><Table highlightOnHover verticalSpacing="sm"><Table.Thead><Table.Tr><Table.Th>Товар</Table.Th><Table.Th>Состояние</Table.Th><Table.Th>Наличие</Table.Th><Table.Th>Цена</Table.Th></Table.Tr></Table.Thead><Table.Tbody>{data.items.map(p=><Table.Tr key={p.id}><Table.Td><Anchor component="button" fw={600} onClick={()=>open(p)}>{p.title}</Anchor><Text size="xs" c="dimmed">{[p.category,p.sku,p.location].filter(Boolean).join(' · ')}</Text></Table.Td><Table.Td>{conditionNames[p.condition]}</Table.Td><Table.Td>{p.quantity} шт.</Table.Td><Table.Td fw={700} className="money">{rub(p.price)}</Table.Td></Table.Tr>)}</Table.Tbody></Table></Table.ScrollContainer>}{!data.items.length&&<Text c="dimmed" ta="center" py="xl">Товары не найдены</Text>}<Group className="sheet-footer" justify="space-between"><Text size="xs" c="dimmed">{data.total?offset+1:0}–{Math.min(offset+data.items.length,data.total)} из {data.total}</Text><Group gap={4}><HintIcon aria-label="Предыдущая страница" variant="default" disabled={!offset} onClick={()=>O(Math.max(0,offset-50))}><IconChevronLeft size={18}/></HintIcon><HintIcon aria-label="Следующая страница" variant="default" disabled={offset+50>=data.total} onClick={()=>O(offset+50)}><IconChevronRight size={18}/></HintIcon></Group></Group></>}</Load>
 </Paper>
 {selected&&<Drawer opened position="right" size={mobile?'100%':480} title="Товар" onClose={()=>DT(null)}><Stack gap="md"><Title order={3}>{selected.title}</Title><Title order={2}>{rub(selected.price)}</Title><Group><Badge variant="light" color="gray">{conditionNames[selected.condition]}</Badge><Text c={selected.quantity?'teal':'dimmed'}>{selected.quantity?'В наличии: '+selected.quantity+' шт.':'Нет в наличии'}</Text></Group>{selected.sku&&<Text size="sm">Артикул: {selected.sku}</Text>}{selected.location&&<Text size="sm">Место хранения: {selected.location}</Text>}{selected.description&&<Text className="preserve">{selected.description}</Text>}{selected.active&&selected.quantity>0&&<Button onClick={()=>{DT(null);SELL(selected)}}>Продать</Button>}{manage&&<Button variant="default" onClick={()=>{DT(null);E(selected)}}>Редактировать</Button>}</Stack></Drawer>}
 {editing&&<ProductEditor item={editing} close={()=>E(null)}/>} {selling&&<SaleEditor product={selling} close={()=>SELL(null)}/>}
 </Stack>
}
