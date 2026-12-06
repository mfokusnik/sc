import React,{useState} from 'react';
import {Alert,Button,Group,NumberInput,Paper,Select,SimpleGrid,Stack,Text,TextInput,Title} from '@mantine/core';
import {api,rub} from './api.js';
import {Load,Panel,useAction,useData} from './shared.jsx';

function uuid(){const a=crypto.getRandomValues(new Uint8Array(16));a[6]=a[6]&15|64;a[8]=a[8]&63|128;const s=Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');return [s.slice(0,8),s.slice(8,12),s.slice(12,16),s.slice(16,20),s.slice(20)].join('-')}
const int=(v,min=0)=>Number.isSafeInteger(v)&&v>=min;
export function RefillEconomics(){
 const [start,S]=useState(''),[end,E]=useState('');
 const q=useData(['refill-economics',start,end],'/refill-economics?'+new URLSearchParams({...start&&{start},...end&&{end}}));
 return <Stack><Title order={3}>Заправки · тонер и экономика</Title><Group grow><TextInput type="date" label="С даты" value={start} onChange={e=>S(e.currentTarget.value)}/><TextInput type="date" label="По дату" value={end} onChange={e=>E(e.currentTarget.value)}/></Group>
 <Load query={q}>{d=><Economics data={d}/>}</Load></Stack>
}
function Economics({data:d}){
 const action=useAction(),[title,T]=useState(''),[minimum,M]=useState(0),[material,Mat]=useState(null),[grams,G]=useState(''),[cost,C]=useState(''),[supplier,Sup]=useState(''),[note,N]=useState(''),[key,K]=useState(uuid),[mode,Mode]=useState('receipt');
 const [price,P]=useState(null),[normMat,NM]=useState(null),[normGrams,NG]=useState('');
 const mats=d.materials.map(m=>({value:String(m.id),label:m.title})),selected=d.norms.find(n=>String(n.id)===price),money=Math.round(Number(cost)*100);
 const reset=()=>{G('');C('');N('');Sup('');K(uuid())};
 const selectNorm=v=>{P(v);const n=d.norms.find(n=>String(n.id)===v);NM(n?.material_id?String(n.material_id):null);NG(n?.grams??'')};
 const metric=(label,v)=><Paper key={label} p="sm" withBorder><Text size="sm" c="dimmed">{label}</Text><Title order={3}>{v}</Title></Paper>;
 return <Stack>
 <Text size="sm" c="dimmed">Период {d.start} — {d.end}. Оплаты по картриджам и складские операции учитываются по разным датам. Остатки — на текущий момент.</Text>
 <SimpleGrid cols={{base:1,sm:2,lg:3}}>
 {metric('Оплаты клиентов · картриджи',rub(d.revenue))}{metric('Закупки тонера',rub(d.purchases))}{metric('Тонер списан за период',rub(d.used_cost))}{metric('Начисления по оплаченным заявкам',rub(d.accrued))}{metric('Остаток тонера в деньгах',rub(d.stock_cost))}{metric('Остаток выручки после тонера и начислений',d.covered_count?rub(d.contribution):'—')}
 </SimpleGrid>
 <Alert color="gray" title="Не чистая прибыль">Последний показатель рассчитан только по {d.covered_count} из {d.paid_count} оплаченных заявок с полной нормой и положительным начислением. Остальные расходы, аренда, налоги и детали не вычтены. Без полной себестоимости тонера: {d.missing_cost_count}; без положительного начисления: {d.missing_wage_count}. Закупки не вычитаются повторно из результата.</Alert>
 <Panel title="Результат по моделям"><Text size="sm" c="dimmed">Группировка по записанному названию модели. Из вклада вычтены тонер, начисления, себестоимость остальных строк и известный аутсорс; не чистая прибыль.</Text>{d.models.map(m=><Paper key={m.model} withBorder p="sm"><Text fw={650}>{m.model}</Text><Text size="sm">Оплаты: {rub(m.revenue)} · заявок {m.paid_count} · полных расчётов {m.covered_count}</Text><Text size="sm">Вклад: {m.covered_count?rub(m.contribution):'—'} · тонер {rub(m.toner)} · зарплата {rub(m.wages)} · прочее {rub(m.other_direct)}</Text></Paper>)}</Panel>
 <Panel title="Тонер на складе">{d.materials.map(m=><Paper key={m.id} withBorder p="sm"><Group justify="space-between"><Text fw={600}>{m.title}</Text><Text c={m.grams<=m.minimum?'orange':undefined}>{m.grams} г · {rub(m.stock_cost)}</Text></Group><Text size="xs" c="dimmed">Минимум {m.minimum} г · {m.grams?rub(Math.round(m.stock_cost/m.grams))+' / г':'Нет остатка'}</Text></Paper>)}
 <SimpleGrid cols={{base:1,sm:2}}><TextInput label="Название / марка тонера" value={title} onChange={e=>T(e.currentTarget.value)}/><NumberInput label="Минимальный остаток, г" value={minimum} onChange={M} min={0} allowDecimal={false}/></SimpleGrid>
 <Button disabled={!title.trim()||!int(minimum)} loading={action.busy} onClick={()=>action.run(()=>api('/refill-economics/materials','POST',{title,minimum}),()=>{T('');M(0)})}>Добавить тонер</Button></Panel>
 <Panel title="Поступление или ревизия">
 <Select label="Операция" data={[{value:'receipt',label:'Оплаченная закупка'},{value:'count',label:'Инвентаризация'}]} value={mode} allowDeselect={false} onChange={v=>{Mode(v);reset()}}/>
 <Select label="Тонер" data={mats} value={material} onChange={Mat} searchable/>
 <SimpleGrid cols={{base:1,sm:2}}><NumberInput label={mode==='receipt'?'Вес закупки, г':'Фактический остаток, г'} value={grams} onChange={G} min={0} allowDecimal={false}/><NumberInput label={mode==='receipt'?'Сумма закупки, ₽':'Стоимость добавленного остатка, ₽ (0 при уменьшении)'} value={cost} onChange={C} min={0} decimalScale={2}/></SimpleGrid>
 {mode==='receipt'&&<TextInput label="Поставщик" value={supplier} onChange={e=>Sup(e.currentTarget.value)}/>}
 <TextInput label={mode==='count'?'Причина ревизии (обязательно)':'Примечание'} value={note} onChange={e=>N(e.currentTarget.value)}/>
 <Button loading={action.busy} disabled={!material||!int(grams,mode==='receipt'?1:0)||!int(money,mode==='receipt'?1:0)||(mode==='count'&&!note.trim())} onClick={()=>action.run(()=>api('/refill-economics/'+(mode==='receipt'?'receipts':'counts'),'POST',{material_id:Number(material),grams,note,request_key:key,...(mode==='receipt'?{cost:money,supplier}:{added_cost:money})}),reset)}>Провести операцию</Button></Panel>
 <Panel title="Нормы по услугам прайса"><Text size="sm" c="dimmed">Укажите совместимый тонер и расход на одну заправку. При первом завершении заявки расход списывается автоматически. Возврат статуса сам по себе не возвращает использованный тонер.</Text>
 <Select label="Услуга" data={d.norms.map(n=>({value:String(n.id),label:n.title+(n.grams?' · '+n.grams+' г':' · без нормы')}))} searchable value={price} onChange={selectNorm}/>
 <Select label="Тонер" data={mats} searchable value={normMat} onChange={NM}/><NumberInput label="Расход на единицу, г" min={1} allowDecimal={false} value={normGrams} onChange={NG}/>
 <Group><Button disabled={!price||!normMat||!int(normGrams,1)} loading={action.busy} onClick={()=>action.run(()=>api('/refill-economics/norms/'+price,'PUT',{material_id:Number(normMat),grams:normGrams}))}>Сохранить норму</Button>{selected?.grams&&<Button variant="default" loading={action.busy} onClick={()=>action.run(()=>api('/refill-economics/norms/'+price,'DELETE'),()=>{NM(null);NG('')})}>Отключить норму</Button>}</Group></Panel>
 {!!d.exceptions.length&&<Panel title="Неучтённый расход · последние 100"><Text size="sm" c="dimmed">Нужно сверить остатки вручную. Прошлые списания не пересчитываются автоматически.</Text>{d.exceptions.map(e=><Text key={e.order_id} size="sm">Заявка #{e.order_id}: {e.details.map(x=>x.title+' — '+(x.problem==='missing_norm'?'нет нормы':'недостаточно тонера')).join('; ')}</Text>)}</Panel>}
 <Panel title="Последние складские операции за период">{d.movements.length?d.movements.map(m=><Paper key={m.id} p="xs" withBorder><Group justify="space-between"><Text size="sm">{d.materials.find(t=>t.id===m.material_id)?.title||m.material_id} · {({receipt:'Закупка',count:'Ревизия',usage:'Заправка'})[m.kind]}</Text><Text size="sm">{m.grams>0?'+':''}{m.grams} г · {rub(m.cost)}</Text></Group><Text size="xs" c="dimmed">{m.created_at?.slice(0,10)} {m.order_id?' · заявка #'+m.order_id:''} {m.supplier} {m.note}</Text></Paper>):<Text c="dimmed" size="sm">Нет операций</Text>}</Panel></Stack>
}
