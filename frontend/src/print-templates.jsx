import React,{useState,useEffect} from 'react';
import {Alert,Box,Button,Checkbox,Group,Modal,NumberInput,Paper,Select,SimpleGrid,Stack,Switch,Text,TextInput,Title} from '@mantine/core';
import {IconArrowUp,IconArrowDown,IconCopy,IconPrinter} from '@tabler/icons-react';
import {useDebouncedValue,useElementSize} from '@mantine/hooks';
import {api} from './api.js';
import {Heading,Load,useData,useAction} from './shared.jsx';
import {HintIcon} from './ui-actions.jsx';

const useTemplates=()=>useData(['print-templates'],'/print-templates');
const available=(data,kind)=>(data?.templates||[]).filter(t=>t.active&&t.kind===kind);
const selectData=(rows,original=false)=>[...(original?[{value:'original',label:'Исходное оформление (A4)'}]:[]),...rows.map(t=>({value:t.key,label:t.name+(t.name.includes(t.paper)?'':' · '+t.paper)+(t.orientation==='landscape'?' · альбомный':'')}))];
const printUrl=(path,key,auto=false)=>path+'?'+new URLSearchParams({...key&&key!=='original'?{template:key}:{},...auto?{auto:'1'}:{}});

export function PrintTemplateSelect({kind='intake',value,onChange}){
 const q=useTemplates(),rows=available(q.data,kind);
 useEffect(()=>{if(rows.length&&!rows.some(t=>t.key===value))onChange(rows[0].key)},[q.data,kind,value,onChange]);
 if(q.isError)return <Text size="xs" c="dimmed">Шаблоны можно выбрать после сохранения заявки.</Text>;
 return <Select label="Бланк для печати" data={selectData(rows)} value={rows.some(t=>t.key===value)?value:null} onChange={v=>v&&onChange(v)} allowDeselect={false} disabled={!rows.length} placeholder={q.isPending?'Загрузка…':'Выберите бланк'}/>;
}

export function PrintButton({path,kind='intake',preferred,label='Печать',size='sm',variant='default'}){
 const [opened,O]=useState(false),[key,K]=useState(''),q=useTemplates(),rows=available(q.data,kind);
 const open=()=>{K(rows.some(t=>t.key===preferred)?preferred:rows[0]?.key||'original');O(true)};
 const valid=key==='original'||rows.some(t=>t.key===key),selected=valid?key:'original';
 return <><Button type="button" size={size} variant={variant} leftSection={<IconPrinter size={16}/>} loading={q.isPending} onClick={open}>{label}</Button>
 {opened&&<Modal opened onClose={()=>O(false)} title="Печать документа" centered size="sm" zIndex={1600}><Stack>
 <Select label="Бланк" value={selected} onChange={v=>v&&K(v)} data={selectData(rows,true)} allowDeselect={false}/>
 {q.isError&&<Text size="xs" c="dimmed">Шаблоны недоступны. Можно распечатать оформленный документ.</Text>}
 <Text size="xs" c="dimmed">Выбор действует только для этой печати.</Text>
 <Group grow><Button component="a" href={printUrl(path,selected)} target="_blank" rel="noopener noreferrer" variant="default">Предпросмотр</Button><Button component="a" href={printUrl(path,selected,true)} target="_blank" rel="noopener noreferrer" onClick={()=>O(false)}>Печать</Button></Group></Stack></Modal>}</>;
}

const clone=x=>JSON.parse(JSON.stringify(x));
const key=()=>Array.from(crypto.getRandomValues(new Uint8Array(12)),n=>n.toString(16).padStart(2,'0')).join('');
const required=new Set(['client','device','issue']);
const moved=(xs,i,delta)=>{const a=[...xs];[a[i],a[i+delta]]=[a[i+delta],a[i]];return a};
const sizes=[['margin','Поля страницы, мм',5,20],['font','Основной текст, пт',8,16],['title_size','Заголовок, пт',10,26],['number_size','Номер заявки, пт',12,38]];
export function PrintTemplatesSettings({dirty}){
 const q=useData(['print-template-settings'],'/print-templates/settings');
 return <Load query={q}>{data=><TemplateEditor data={data} dirty={dirty}/>}</Load>
}
function TemplateEditor({data,dirty}){
 const action=useAction(),[templates,S]=useState(()=>clone(data.templates)),[saved,B]=useState(()=>clone(data.templates)),[selected,K]=useState(data.templates[0].key);
 const t=templates.find(x=>x.key===selected)||templates[0];
 const changed=JSON.stringify(templates)!==JSON.stringify(saved);
 useEffect(()=>{dirty.current=changed;return()=>{dirty.current=false}},[dirty,changed]);
 const patch=v=>S(old=>old.map(x=>x.key===t.key?{...x,...v}:x));
 const field=(i,v)=>patch({fields:t.fields.map((f,j)=>j===i?{...f,...v}:f)});
 const copy=()=>{const x={...clone(t),key:key(),name:(t.name+' · копия').slice(0,100)};S(old=>[...old,x]);K(x.key)};
 const valid=templates.every(x=>x.name.trim()&&x.fields.every(f=>Number.isInteger(f.size)&&f.size>=8&&f.size<=20)&&sizes.every(([k,_,min,max])=>Number.isInteger(x[k])&&x[k]>=min&&x[k]<=max))&&Object.keys(data.kinds).every(k=>templates.some(x=>x.kind===k&&x.active));
 const config=JSON.stringify(t),[previewConfig]=useDebouncedValue(config,400);
 const {ref:previewRef,width:previewWidth}=useElementSize();
 const previewLayout=JSON.parse(previewConfig),mm=96/25.4;
 const [pw,ph]=(previewLayout.paper==='A5'?[148,210]:[210,297])[previewLayout.orientation==='landscape'?'reverse':'slice']().map(v=>Math.ceil(v*mm));
 const scale=Math.min(1,previewWidth?previewWidth/pw:0.5);
 const preview='/print/template-preview?'+new URLSearchParams({config});
 const embedded='/print/template-preview?'+new URLSearchParams({config:previewConfig,embedded:'1'});
 return <Stack gap="md"><Heading title="Бланки и печать" sub="Общие шаблоны для разовых вариантов печати"/>
 <Group align="end" wrap="wrap"><Select flex={1} miw={220} label="Шаблон" value={t.key} data={templates.map(x=>({value:x.key,label:x.name+(x.active?'':' · отключён')}))} onChange={v=>v&&K(v)} allowDeselect={false}/><Button leftSection={<IconCopy size={16}/>} variant="default" onClick={copy} disabled={templates.length>=40||action.busy}>Копировать</Button><Button component="a" href={preview} target="_blank" rel="noopener noreferrer" variant="light" disabled={!valid} leftSection={<IconPrinter size={16}/>}>Предпросмотр</Button></Group>
 <SimpleGrid cols={{base:1,lg:2}}><Stack gap="md"><Paper withBorder p="md"><Stack><Title order={4}>Оформление</Title><TextInput label="Название шаблона" value={t.name} maxLength={100} onChange={e=>patch({name:e.currentTarget.value})}/><TextInput label="Заголовок на бланке" placeholder={data.kinds[t.kind]} value={t.title} maxLength={100} onChange={e=>patch({title:e.currentTarget.value})}/><SimpleGrid cols={2}><Select label="Документ" value={t.kind} data={Object.entries(data.kinds).map(([value,label])=>({value,label}))} allowDeselect={false} onChange={v=>patch({kind:v})}/><Select label="Бумага" value={t.paper} data={['A4','A5']} allowDeselect={false} onChange={v=>patch({paper:v})}/><Select label="Ориентация" value={t.orientation} data={[{value:'portrait',label:'Книжная'},{value:'landscape',label:'Альбомная'}]} allowDeselect={false} onChange={v=>patch({orientation:v})}/><Select label="Колонки" value={String(t.columns)} data={['1','2']} allowDeselect={false} onChange={v=>patch({columns:Number(v)})}/>{sizes.map(([k,label,min,max])=><NumberInput key={k} label={label} min={min} max={max} allowDecimal={false} value={t[k]} onChange={v=>patch({[k]:v})}/>)}</SimpleGrid><Switch label="Компактные отступы" checked={t.compact} onChange={e=>patch({compact:e.currentTarget.checked})}/><Switch label="QR-код заявки" checked={t.show_qr} onChange={e=>patch({show_qr:e.currentTarget.checked})}/><Switch label="Доступен для печати" checked={t.active} onChange={e=>patch({active:e.currentTarget.checked})}/><Text size="xs" c="dimmed">Суммы, условия обслуживания и подписи сохраняются. Длинные документы могут занимать несколько страниц.</Text></Stack></Paper><Paper withBorder p="md"><Stack gap="xs"><Group justify="space-between"><Title order={4}>Образец бланка</Title><Text size="xs" c="dimmed">{t.paper} · {t.orientation==='landscape'?'альбомный':'книжный'}</Text></Group><Box ref={previewRef} style={{border:'1px solid var(--sc-line)',background:'#fff',borderRadius:6,overflow:'hidden'}}>{valid?<Box style={{height:Math.ceil(ph*scale),overflow:'hidden'}}><iframe title="Предпросмотр бланка на вымышленных данных" sandbox="" src={embedded} style={{display:'block',width:pw,height:ph,border:0,transform:'scale('+scale+')',transformOrigin:'top left'}}/></Box>:<Text p="md" size="sm" c="dark">Проверьте настройки для предпросмотра.</Text>}</Box><Text size="xs" c="dimmed">Для проверки реальных размеров откройте предпросмотр в отдельной вкладке.</Text></Stack></Paper></Stack>
 <Paper withBorder p="md"><Stack gap="xs"><Title order={4}>Поля и порядок</Title>{t.fields.map((f,i)=><Paper withBorder p="xs" key={f.key}><Group justify="space-between" wrap="nowrap"><Checkbox label={data.fields[f.key]} checked={f.visible} disabled={required.has(f.key)} onChange={e=>field(i,{visible:e.currentTarget.checked})}/><Group gap={2} wrap="nowrap"><HintIcon aria-label="Выше" hint="Переместить выше" disabled={!i} onClick={()=>patch({fields:moved(t.fields,i,-1)})}><IconArrowUp size={16}/></HintIcon><HintIcon aria-label="Ниже" hint="Переместить ниже" disabled={i===t.fields.length-1} onClick={()=>patch({fields:moved(t.fields,i,1)})}><IconArrowDown size={16}/></HintIcon></Group></Group>{f.visible&&<Group align="end" gap={6} wrap="wrap"><TextInput flex={1} miw={110} size="xs" placeholder={data.fields[f.key]} label="Подпись поля" value={f.label} maxLength={100} onChange={e=>field(i,{label:e.currentTarget.value})} disabled={f.key==='extras'}/><NumberInput w={90} size="xs" label="Шрифт, пт" min={8} max={20} allowDecimal={false} value={f.size} onChange={v=>field(i,{size:v})}/><Checkbox size="xs" mb={7} label="На всю строку" checked={f.wide} onChange={e=>field(i,{wide:e.currentTarget.checked})}/></Group>}</Paper>)}</Stack></Paper></SimpleGrid>
 {!valid&&<Alert color="orange">Проверьте размеры и оставьте хотя бы один доступный бланк каждого типа.</Alert>}<Group justify="end"><Button variant="default" disabled={!changed||action.busy} onClick={()=>S(clone(saved))}>Отменить</Button><Button loading={action.busy} disabled={!changed||!valid} onClick={()=>action.run(()=>api('/print-templates/settings','PUT',{templates}),r=>{S(clone(r.templates));B(clone(r.templates))})}>Сохранить бланки</Button></Group></Stack>
}
