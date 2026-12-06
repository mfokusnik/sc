import React,{useState} from 'react';
import {Badge,Button,Group,Modal,Select,Stack,Text,TextInput,Textarea,Divider} from '@mantine/core';
import {IconPlus} from '@tabler/icons-react';
import {rub,cents,dateTime} from './api.js';
import {confirmDialog} from './dialogs.jsx';

const kinds={receipt:'Платёж',refund:'Возврат',correction:'Исправление'};
const methods={cash:'Наличные',card:'Карта',transfer:'Перевод',unspecified:'Не указан'};
export function OrderPayments({order:o,disabled,busy,call,confirmIssue}){
 const [mode,M]=useState(null),[amount,A]=useState(''),[method,H]=useState('unspecified'),[note,N]=useState('');
 const p=o.payment||{received:o.paid_total||0,remaining:o.has_estimate?Math.max(0,o.total-(o.paid_total||0)):null,overpayment:0};
 const open=k=>{M(k);A(k==='receipt'&&p.remaining>0?String(p.remaining/100):'');H('unspecified');N('')};
 let value=null;try{value=cents(amount)}catch{}
 const valid=Number.isSafeInteger(value)&&value>0&&(mode==='receipt'?(p.remaining===null||value<=p.remaining):value<=p.received&&!!note.trim());
 const path='/orders/'+o.id;
 const full=async issue=>{const amount=p.remaining||0;if(await confirmDialog({title:issue?'Оплата и выдача':'Подтверждение оплаты',message:amount?'Получено '+rub(amount)+(issue?' и техника выдана?':'?'):(issue?'Подтвердить полную оплату и выдачу без нового платежа?':'Подтвердить полную оплату без нового платежа?'),confirmLabel:issue?'Оплачено и выдано':'Подтвердить'}))call(path+'/payment','PATCH',{paid:true,issue})};
 return <Stack gap="xs">
 <Group justify="space-between"><Text size="sm">Стоимость</Text><Text fw={650}>{o.has_estimate?rub(o.total):'Уточняется'}</Text></Group>
 {p.historical?<Badge variant="light" color="teal">Оплачено ранее</Badge>:<>
 <Group justify="space-between"><Text size="sm">Получено</Text><Text fw={650}>{rub(p.received)}</Text></Group>
 <Group justify="space-between"><Text size="sm">Остаток к оплате</Text><Text fw={700} c={p.remaining>0?'orange':'teal'}>{p.remaining===null?'Уточняется':rub(p.remaining)}</Text></Group>
 {p.overpayment>0&&<Text size="sm" c="orange">Переплата: {rub(p.overpayment)}</Text>}
 {o.paid_at&&<Badge color="teal" variant="light">Оплачено</Badge>}
 {!o.paid_at&&o.status!=='cancelled'&&<>{(p.remaining===null||p.remaining>0)&&<Button leftSection={<IconPlus size={16}/>} variant="light" disabled={disabled||busy} onClick={()=>open('receipt')}>Принять платёж</Button>}{o.total>0&&!p.overpayment&&<Button disabled={disabled||busy} onClick={()=>full(false)}>{p.remaining===0?'Подтвердить полную оплату':'Оплатить остаток'}</Button>}</>}
 {p.received>0&&<Group grow><Button size="xs" variant="default" disabled={disabled||busy} onClick={()=>open('refund')}>Возврат</Button><Button size="xs" variant="default" disabled={disabled||busy} onClick={()=>open('correction')}>Исправить платёж</Button></Group>}
 {!!o.payments?.length&&<><Divider label="Платежи"/>{o.payments.map((x,i)=><Group key={x.id??i} justify="space-between" align="start" wrap="nowrap"><Stack gap={1}><Text size="sm">{kinds[x.kind]||x.kind}</Text><Text size="xs" c="dimmed">{dateTime(x.created_at)}{x.actor?' · '+x.actor:''}{x.method!=='unspecified'?' · '+methods[x.method]:''}</Text>{x.note&&<Text size="xs" style={{overflowWrap:'anywhere'}}>{x.note}</Text>}</Stack><Text size="sm" fw={650} c={x.amount<0?'orange':undefined}>{rub(x.amount)}</Text></Group>)}</>}
 {o.status==='ready'&&!o.paid_at&&o.total>0&&!p.overpayment&&<Button disabled={disabled||busy||o.warranty_decision==='pending'} onClick={()=>full(true)}>Оплачено и выдано</Button>}
 </>}
 {o.status==='ready'&&<Button variant="default" disabled={disabled||busy||o.warranty_decision==='pending'} onClick={async()=>{if(await confirmIssue())call(path,'PATCH',{status:'issued'})}}>{o.category==='cartridge'?'Выдать картридж':'Выдать технику'}</Button>}
 {o.issued_on&&<Text size="sm" c="dimmed">Выдано {o.issued_on.split('-').reverse().join('.')}</Text>}
 {mode&&<Modal opened onClose={()=>M(null)} title={{receipt:'Принять платёж',refund:'Возврат клиенту',correction:'Исправить ошибочную запись'}[mode]} centered zIndex={1600}><Stack><TextInput label="Сумма, ₽" inputMode="decimal" value={amount} onChange={e=>A(e.currentTarget.value)}/><Select label="Способ оплаты" data={Object.entries(methods).map(([value,label])=>({value,label}))} value={method} onChange={v=>H(v||'unspecified')} allowDeselect={false}/><Textarea label={mode==='receipt'?'Комментарий':'Причина'} required={mode!=='receipt'} value={note} maxLength={1000} onChange={e=>N(e.currentTarget.value)}/>{mode!=='receipt'&&<Text size="xs" c="dimmed">{mode==='refund'?'Фиксируйте только фактически возвращённые деньги.':'Это исправление учёта, не возврат через банк.'}</Text>}<Button disabled={!valid||disabled} loading={busy} onClick={()=>call(path+'/payments','POST',{kind:mode,amount:value,method,note},()=>M(null))}>Сохранить</Button></Stack></Modal>}
 </Stack>
}
