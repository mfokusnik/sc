import {HintIcon} from './ui-actions.jsx';
import {confirmDialog} from './dialogs.jsx';
import React,{useState,useRef} from 'react';
import {Anchor,Badge,Box,Button,Checkbox,Drawer,Group,NumberInput,Paper,Select,SimpleGrid,Stack,Text,TextInput,Title,UnstyledButton} from '@mantine/core';
import {useDebouncedValue,useMediaQuery} from '@mantine/hooks';
import {IconPrinter,IconSearch,IconChevronLeft,IconChevronRight,IconArrowRight} from '@tabler/icons-react';
import {ClientFields} from './client-intake.jsx';
import {api,cents,rub,dateTime} from './api.js';
import {Heading,Load,useAction,useData} from './shared.jsx';
const uuid=()=>{const a=crypto.getRandomValues(new Uint8Array(16));a[6]=a[6]&15|64;a[8]=a[8]&63|128;const s=Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-')};
const dateLabel=x=>x?x.split('-').reverse().join('.'):'—';
function SaleDocument({sale,openClient}){
 const s=sale.snapshot;
 return <Stack gap="md"><Group justify="space-between"><Title order={3}>{sale.number}</Title><Badge color="teal" variant="light">Оплачено</Badge></Group><Text size="sm" c="dimmed">{dateLabel(sale.sold_on)} · {s.employee}</Text><Paper withBorder p="md"><Stack gap="xs"><Text fw={650}>{s.product.title}</Text><Text size="sm">{s.product.condition==='new'?'Новый':'Б/у'}{sale.serial?' · '+sale.serial:''}</Text><Text size="sm">{sale.quantity} × {rub(sale.unit_price)}</Text><Title order={3}>{rub(sale.total)}</Title><Text size="sm">Гарантия: {sale.warranty_months==null?'Срок не указан':sale.warranty_months+' мес., до '+dateLabel(sale.warranty_until)}</Text></Stack></Paper><Box><Text size="xs" c="dimmed">Покупатель</Text>{openClient?<Anchor component="button" onClick={()=>openClient(sale.client_id)}>{s.client.name}</Anchor>:<Text fw={600}>{s.client.name}</Text>}<Text size="sm">{s.client.phone}</Text></Box><Button component="a" href={'/print/sale/'+sale.id+'?auto=1'} target="_blank" rel="noopener" leftSection={<IconPrinter size={18}/>}>Печать документа</Button></Stack>
}
export function SaleEditor({product,close}){
 const [phone,P]=useState(''),[name,N]=useState(''),[selected,S]=useState(null),[qty,Q]=useState(1),[price,V]=useState(String(product.price/100)),[serial,SR]=useState(''),[warranty,W]=useState(''),[custom,C]=useState(1),[paid,PA]=useState(false),[result,R]=useState(null);
 const [requestKey]=useState(uuid);const action=useAction(),mobile=useMediaQuery('(max-width:47.99em)');
 const dirty=!!(phone||name||serial||qty!==1||price!==String(product.price/100)||warranty||paid);
 const dismiss=async()=>{if(result||!dirty||await confirmDialog('Закрыть без оформления продажи?'))close()};
 let total=null;try{total=cents(price)*qty}catch{}
 const term=warranty==='custom'?custom:warranty?Number(warranty):null;
 const submit=e=>{e.preventDefault();if(!paid)return;action.run(()=>api('/showcase/'+product.id+'/sales','POST',{version:product.version,request_key:requestKey,client_id:selected?.id??null,name,phone,quantity:qty,unit_price:cents(price),serial,warranty_months:term}),R)};
 return <Drawer opened position="right" size={mobile?'100%':520} title={result?'Продажа оформлена':'Продажа товара'} onClose={dismiss} closeOnClickOutside={false}>
 {result?<SaleDocument sale={result}/>:<form onSubmit={submit}><Stack gap="md"><Paper withBorder p="md"><Text fw={650}>{product.title}</Text><Text size="sm" c="dimmed">{product.condition==='new'?'Новый':'Б/у'} · в наличии {product.quantity} шт.</Text></Paper>
 <ClientFields name={name} phone={phone} selected={selected} onValues={(v,c)=>{N(v.name);P(v.phone);S(c)}} onSelect={c=>{S(c);N(c.name);P(c.phone)}}/>
 <SimpleGrid cols={2}><NumberInput label="Количество" min={1} max={Math.min(1000,product.quantity)} allowDecimal={false} value={qty} onChange={Q}/><TextInput label="Цена за единицу, ₽" inputMode="decimal" required value={price} onChange={e=>V(e.currentTarget.value)}/></SimpleGrid>
 <TextInput label="Серийный номер / IMEI" value={serial} maxLength={160} onChange={e=>{SR(e.currentTarget.value);if(e.currentTarget.value.trim())Q(1)}}/>
 <Select label="Гарантия" value={warranty||'none'} allowDeselect={false} data={[{value:'none',label:'Срок не указан'},...['1','3','6','12','18','24','36'].map(v=>({value:v,label:v+' мес.'})),{value:'custom',label:'Другой срок'}]} onChange={v=>W(v==='none'?'':v)}/>
 {warranty==='custom'&&<NumberInput label="Месяцев" min={1} max={1200} allowDecimal={false} value={custom} onChange={C}/>}
 <Group justify="space-between"><Text size="sm">Итого</Text><Title order={2}>{total===null?'—':rub(total)}</Title></Group>
 <Checkbox label="Клиент оплатил товар" checked={paid} onChange={e=>PA(e.currentTarget.checked)}/>
 <Button type="submit" loading={action.busy} disabled={!paid||total===null||!Number.isInteger(qty)||qty<1||qty>product.quantity||!!serial.trim()&&qty!==1||term!==null&&(!Number.isInteger(term)||term<1||term>1200)}>Оформить продажу</Button>
 </Stack></form>}</Drawer>
}
export function SalesList({clientId,openClient}){
 const [value,V]=useState(''),[offset,O]=useState(0),[selected,S]=useState(null),[q]=useDebouncedValue(value.trim(),230),mobile=useMediaQuery('(max-width:47.99em)');
 const query=useData(['sales',clientId,q,offset],'/sales?'+new URLSearchParams({q,offset:String(offset),...(clientId?{client_id:String(clientId)}:{})}));
 return <Stack gap="sm">{!clientId&&<Heading title="Продажи"/>}<Paper withBorder className="workspace-sheet"><Group className="sheet-toolbar" justify="space-between"><TextInput aria-label="Поиск продаж" placeholder="Номер документа, товар, серийный номер, телефон" leftSection={<IconSearch size={17}/>} value={value} onChange={e=>{V(e.currentTarget.value);O(0)}} style={{flex:1}}/>{clientId&&<Text fw={600}>Покупки</Text>}</Group>
 <Load query={query}>{data=><Stack gap={0}>{data.items.map(s=><UnstyledButton className="directory-row" key={s.id} onClick={()=>S(s)}><Group justify="space-between" wrap="nowrap"><Box flex={1} style={{minWidth:0}}><Text size="xs" c="dimmed">{s.number} · {dateLabel(s.sold_on)}</Text><Text fw={650}>{s.snapshot.product.title}</Text><Text size="xs" c="dimmed">{s.snapshot.client.name}{s.serial?' · '+s.serial:''}</Text><Text size="xs">{s.warranty_until?'Гарантия до '+dateLabel(s.warranty_until):'Срок гарантии не указан'}</Text></Box><Text fw={650} className="money">{rub(s.total)}</Text><IconArrowRight size={16}/></Group></UnstyledButton>)}{!data.items.length&&<Text ta="center" c="dimmed" p="lg" size="sm">Продаж не найдено</Text>}<Group className="sheet-footer" justify="space-between"><Text size="xs" c="dimmed">{data.total?offset+1:0}–{Math.min(offset+data.items.length,data.total)} из {data.total}</Text><Group gap={4}><HintIcon variant="default" aria-label="Предыдущая страница" disabled={!offset} onClick={()=>O(Math.max(0,offset-50))}><IconChevronLeft size={18}/></HintIcon><HintIcon variant="default" aria-label="Следующая страница" disabled={offset+50>=data.total} onClick={()=>O(offset+50)}><IconChevronRight size={18}/></HintIcon></Group></Group></Stack>}</Load></Paper>
 {selected&&<Drawer opened position="right" size={mobile?'100%':520} title="Документ продажи" onClose={()=>S(null)} zIndex={450}><SaleDocument sale={selected} openClient={openClient?id=>{S(null);openClient(id)}:undefined}/></Drawer>}</Stack>
}
