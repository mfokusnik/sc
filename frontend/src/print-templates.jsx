import React,{useState,useEffect,useRef} from 'react';
import {Alert,Box,Button,Checkbox,Group,Modal,NumberInput,Paper,Select,SegmentedControl,SimpleGrid,Stack,Switch,Text,TextInput,Textarea,Title} from '@mantine/core';
import {IconArrowUp,IconArrowDown,IconCopy,IconPrinter} from '@tabler/icons-react';
import {useDebouncedValue,useElementSize} from '@mantine/hooks';
import {useQuery} from '@tanstack/react-query';
import {api} from './api.js';
import {Heading,Load,useData,useAction} from './shared.jsx';
import {HintIcon} from './ui-actions.jsx';
import {confirmDialog} from './dialogs.jsx';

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
 const free=t.kind==='free',nameRef=useRef(null),focusNew=useRef(false);
 const [newKind,NK]=useState('free'),[tab,Tab]=useState('appearance'),[newBlock,NB]=useState(null);
 const blockInput=useRef(null);
 useEffect(()=>{if(focusNew.current){focusNew.current=false;nameRef.current?.focus()}},[selected,tab]);
 useEffect(()=>{if(newBlock&&blockInput.current){blockInput.current.focus({preventScroll:true});blockInput.current.scrollIntoView({block:'nearest'});NB(null)}},[newBlock]);
 const changed=JSON.stringify(templates)!==JSON.stringify(saved);
 useEffect(()=>{dirty.current=changed;return()=>{dirty.current=false}},[dirty,changed]);
 const patch=v=>{if(!action.busy)S(old=>old.map(x=>x.key===t.key?{...x,...v}:x))};
 const field=(i,v)=>patch({fields:t.fields.map((f,j)=>j===i?{...f,...v}:f)});
 const add=x=>{Tab('appearance');focusNew.current=true;S(old=>[x,...old]);K(x.key)};
 const copy=()=>add({...clone(t),key:key(),name:(t.name+' · копия').slice(0,100)});
 const create=()=>{if(templates.length>=40||action.busy)return;
  const blank=newKind==='free';
  add({key:key(),kind:newKind,name:blank?'Новый бланк':'Новый '+data.kinds[newKind].toLocaleLowerCase(),title:'',body:'',text_align:'left',paper:'A4',orientation:'portrait',margin:12,font:11,number_size:22,title_size:16,columns:blank?1:2,compact:false,show_qr:!blank,active:true,fields:blank?[]:Object.keys(data.fields).map(key=>({key,visible:true,wide:['issue','extras'].includes(key),size:11,label:''})),blocks:[]})};
 const baseKinds=Object.keys(data.kinds).filter(k=>k!=='free');
 const removable=t.kind==='free'||!t.active||templates.some(x=>x.key!==t.key&&x.kind===t.kind&&x.active);
 const remove=async()=>{if(!removable||action.busy)return;if(!await confirmDialog({title:'Удалить шаблон?',message:'«'+t.name+'» будет удалён после сохранения. Данные заявок и ранее созданные документы не удаляются. Вернуть можно кнопкой «Отменить» до сохранения.',confirmLabel:'Удалить',color:'red'}))return;
  const next=templates.filter(x=>x.key!==t.key);S(next);K(next[0].key)};
 const save=()=>action.run(()=>api('/print-templates/settings','PUT',{templates}),r=>{S(clone(r.templates));B(clone(r.templates))});
 const valid=templates.every(x=>x.name.trim()&&x.fields.every(f=>Number.isInteger(f.size)&&f.size>=8&&f.size<=20)&&sizes.every(([k,_,min,max])=>Number.isInteger(x[k])&&x[k]>=min&&x[k]<=max))&&templates.every(x=>(x.blocks||[]).every(b=>Number.isInteger(b.size)&&b.size>=8&&b.size<=20))&&baseKinds.every(k=>templates.some(x=>x.kind===k&&x.active));
 const config=JSON.stringify(t),[previewConfig]=useDebouncedValue(config,500);
 const previewQuery=useQuery({queryKey:['print-draft-preview',previewConfig],queryFn:({signal})=>api('/print-templates/preview','POST',JSON.parse(previewConfig),signal),enabled:valid&&!action.busy,retry:false,staleTime:60000,gcTime:60000,refetchOnWindowFocus:false});
 const {ref:previewRef,width:previewWidth}=useElementSize();
 const previewLayout=JSON.parse(previewConfig),mm=96/25.4;
 const [pw,ph]=(previewLayout.paper==='A5'?[148,210]:[210,297])[previewLayout.orientation==='landscape'?'reverse':'slice']().map(v=>Math.ceil(v*mm));
 const scale=Math.min(1,previewWidth?previewWidth/pw:0.5);
 const preview='/print/saved-template-preview/'+encodeURIComponent(t.key);
 const isSaved=saved.some(x=>x.key===t.key&&JSON.stringify(x)===JSON.stringify(t));
 const canPrintFree=free&&t.active&&isSaved;
 const printFree='/print/free-template/'+encodeURIComponent(t.key)+'?auto=1';
 const positions=[['top','После заголовка, перед данными клиента'],['after-fields','После данных оборудования'],['after-cost','После работ и сумм / перед условиями'],['before-signatures','Перед подписями'],['bottom','После подписей']];
 const blocks=t.blocks||[];
 const blockPatch=(k,v)=>patch({blocks:blocks.map(b=>b.key===k?{...b,...v}:b)});
 const addBlock=()=>{const id=key();patch({blocks:[{key:id,position:'before-signatures',title:'',text:'',align:'left',size:t.font,bold:false,border:false},...blocks]});NB(id)};
 return <Stack gap="md"><Heading title="Бланки и печать" sub="Общие шаблоны для разовых вариантов печати"/>
 <Group align="end" wrap="wrap"><Select label="Создать с нуля" value={newKind} data={Object.entries(data.kinds).map(([value,label])=>({value,label}))} allowDeselect={false} onChange={v=>v&&NK(v)}/><Button onClick={create} disabled={templates.length>=40||action.busy}>Создать</Button><Button loading={action.busy} disabled={!changed||!valid} onClick={save}>Сохранить бланки</Button></Group><Group align="end" wrap="wrap"><Select flex={1} miw={220} label="Шаблон" value={t.key} data={templates.map(x=>({value:x.key,label:x.name+(x.active?'':' · отключён')}))} onChange={v=>{if(v){K(v);Tab('appearance')}}} allowDeselect={false}/><Button leftSection={<IconCopy size={16}/>} variant="default" onClick={copy} disabled={templates.length>=40||action.busy}>Копировать</Button><Button variant="subtle" color="red" onClick={remove} disabled={!removable||action.busy}>Удалить</Button><Button component="a" href={isSaved?preview:undefined} target="_blank" rel="noopener noreferrer" variant="light" disabled={!isSaved}>Открыть сохранённый бланк</Button>{free&&<Button component="a" href={canPrintFree?printFree:undefined} target="_blank" rel="noopener noreferrer" disabled={!canPrintFree} leftSection={<IconPrinter size={16}/>}>Печать</Button>}</Group>
 <Text size="sm" c="dimmed">{free?'Свободный документ без данных заявки.':'Стандартный документ: добавляйте свои надписи, сохраняя обязательные поля и суммы.'} Несохранённые изменения видны в образце справа.</Text><SimpleGrid cols={{base:1,lg:2}}><Stack gap="md"><SegmentedControl value={free?'appearance':tab} onChange={Tab} data={free?[{value:'appearance',label:'Бланк и текст'}]:[{value:'appearance',label:'Оформление'},{value:'text',label:'Свой текст'},{value:'fields',label:'Поля заявки'}]}/>{(free||tab==='appearance')&&<Paper withBorder p="md"><Stack><Title order={4}>Оформление</Title><TextInput ref={nameRef} label="Название шаблона" value={t.name} maxLength={100} onChange={e=>patch({name:e.currentTarget.value})}/><TextInput label="Заголовок на бланке" placeholder={data.kinds[t.kind]} value={t.title} maxLength={100} onChange={e=>patch({title:e.currentTarget.value})}/>{free&&<><Textarea label="Собственный текст" description="Можно оставить пустые строки для заполнения от руки. HTML не требуется." value={t.body} maxLength={6000} minRows={8} autosize onChange={e=>patch({body:e.currentTarget.value})}/><Select label="Выравнивание текста" value={t.text_align} data={[{value:'left',label:'Слева'},{value:'center',label:'По центру'},{value:'right',label:'Справа'}]} allowDeselect={false} onChange={v=>patch({text_align:v})}/></>}<SimpleGrid cols={2}><Text size="sm" c="dimmed">Тип: {data.kinds[t.kind]}</Text><Select label="Бумага" value={t.paper} data={['A4','A5']} allowDeselect={false} onChange={v=>patch({paper:v})}/><Select label="Ориентация" value={t.orientation} data={[{value:'portrait',label:'Книжная'},{value:'landscape',label:'Альбомная'}]} allowDeselect={false} onChange={v=>patch({orientation:v})}/>{!free&&<Select label="Колонки" value={String(t.columns)} data={['1','2']} allowDeselect={false} onChange={v=>patch({columns:Number(v)})}/>} {sizes.filter(([k])=>!free||k!=='number_size').map(([k,label,min,max])=><NumberInput key={k} label={label} min={min} max={max} allowDecimal={false} value={t[k]} onChange={v=>patch({[k]:v})}/>)}</SimpleGrid>{!free&&<><Switch label="Компактные отступы" checked={t.compact} onChange={e=>patch({compact:e.currentTarget.checked})}/><Switch label="Служебный QR-код" checked={t.show_qr} onChange={e=>patch({show_qr:e.currentTarget.checked})}/>{t.kind==='intake'&&<Switch label="Ссылка и QR для клиента" checked={t.show_customer_tracking!==false} onChange={e=>patch({show_customer_tracking:e.currentTarget.checked})}/>}</>}<Switch label="Доступен для печати" disabled={action.busy||!free&&t.active&&!templates.some(x=>x.key!==t.key&&x.kind===t.kind&&x.active)} checked={t.active} onChange={e=>patch({active:e.currentTarget.checked})}/><Text size="xs" c="dimmed">{free?'Свободный бланк не связан с заявкой. Для печати сохраните его.':'Суммы, условия обслуживания и подписи сохраняются. Длинные документы могут занимать несколько страниц.'}</Text></Stack></Paper>}
 {!free&&tab==='text'&&<Paper withBorder p="md"><Stack gap="sm"><Title order={4}>Собственные текстовые блоки</Title><Text size="sm" c="dimmed">Акции, поздравления, пояснения или строки для заполнения от руки. Место и оформление выбираются для каждого блока.</Text><Button variant="light" disabled={blocks.length>=8||action.busy} onClick={addBlock}>Добавить текстовый блок</Button>{blocks.map((b,i)=><Paper withBorder p="sm" key={b.key}><Stack gap="xs"><Group justify="space-between"><Text fw={600} size="sm">Блок {i+1}</Text><Group gap={4}><HintIcon aria-label="Блок выше" disabled={!i||action.busy} onClick={()=>patch({blocks:moved(blocks,i,-1)})}><IconArrowUp size={16}/></HintIcon><HintIcon aria-label="Блок ниже" disabled={i===blocks.length-1||action.busy} onClick={()=>patch({blocks:moved(blocks,i,1)})}><IconArrowDown size={16}/></HintIcon><Button size="compact-xs" variant="subtle" color="red" disabled={action.busy} onClick={()=>patch({blocks:blocks.filter(x=>x.key!==b.key)})}>Удалить</Button></Group></Group><Select label="Место на бланке" value={b.position} data={positions.map(([value,label])=>({value,label}))} allowDeselect={false} onChange={position=>blockPatch(b.key,{position})}/><TextInput label="Заголовок блока (необязательно)" value={b.title} maxLength={100} onChange={e=>blockPatch(b.key,{title:e.currentTarget.value})}/><Textarea ref={newBlock===b.key?blockInput:undefined} label="Текст" value={b.text} maxLength={1500} minRows={3} autosize onChange={e=>blockPatch(b.key,{text:e.currentTarget.value})}/><Group align="end" grow><Select label="Выравнивание" value={b.align} allowDeselect={false} data={[{value:'left',label:'Слева'},{value:'center',label:'По центру'},{value:'right',label:'Справа'}]} onChange={align=>blockPatch(b.key,{align})}/><NumberInput label="Шрифт, пт" value={b.size} min={8} max={20} allowDecimal={false} onChange={size=>blockPatch(b.key,{size})}/></Group><Group><Checkbox label="Жирный" checked={b.bold} onChange={e=>blockPatch(b.key,{bold:e.currentTarget.checked})}/><Checkbox label="Рамка" checked={b.border} onChange={e=>blockPatch(b.key,{border:e.currentTarget.checked})}/></Group></Stack></Paper>)}</Stack></Paper>}
 {!free&&tab==='fields'&&<Paper withBorder p="md"><Stack gap="xs"><Title order={4}>Поля и порядок</Title>{t.fields.map((f,i)=><Paper withBorder p="xs" key={f.key}><Group justify="space-between" wrap="nowrap"><Checkbox label={data.fields[f.key]} checked={f.visible} disabled={required.has(f.key)} onChange={e=>field(i,{visible:e.currentTarget.checked})}/><Group gap={2} wrap="nowrap"><HintIcon aria-label="Выше" hint="Переместить выше" disabled={!i} onClick={()=>patch({fields:moved(t.fields,i,-1)})}><IconArrowUp size={16}/></HintIcon><HintIcon aria-label="Ниже" hint="Переместить ниже" disabled={i===t.fields.length-1} onClick={()=>patch({fields:moved(t.fields,i,1)})}><IconArrowDown size={16}/></HintIcon></Group></Group>{f.visible&&<Group align="end" gap={6} wrap="wrap"><TextInput flex={1} miw={110} size="xs" placeholder={data.fields[f.key]} label="Подпись поля" value={f.label} maxLength={100} onChange={e=>field(i,{label:e.currentTarget.value})} disabled={f.key==='extras'}/><NumberInput w={90} size="xs" label="Шрифт, пт" min={8} max={20} allowDecimal={false} value={f.size} onChange={v=>field(i,{size:v})}/><Checkbox size="xs" mb={7} label="На всю строку" checked={f.wide} onChange={e=>field(i,{wide:e.currentTarget.checked})}/></Group>}</Paper>)}</Stack></Paper>}
 </Stack><Paper className="sc-print-preview" withBorder p="md"><Stack gap="xs"><Group justify="space-between"><Title order={4}>Образец бланка</Title><Text size="xs" c="dimmed">{t.paper} · {t.orientation==='landscape'?'альбомный':'книжный'}</Text></Group><Box ref={previewRef} style={{border:'1px solid var(--sc-line)',background:'#fff',borderRadius:6,overflow:'hidden'}}>{!valid?<Text p="md" size="sm" c="dark">Проверьте настройки для предпросмотра.</Text>:previewQuery.isError?<Box p="md"><Text c="dark" size="sm">Не удалось обновить образец.</Text><Text c="dark" size="xs">{previewQuery.error?.message}</Text><Button size="xs" onClick={()=>previewQuery.refetch()}>Повторить</Button></Box>:previewQuery.data?<Box style={{height:Math.ceil(ph*scale),overflow:'hidden'}}><iframe title="Предпросмотр бланка на вымышленных данных" sandbox="" srcDoc={previewQuery.data.html} style={{display:'block',width:pw,height:ph,border:0,transform:'scale('+scale+')',transformOrigin:'top left'}}/></Box>:<Text p="md" size="sm" c="dark">Обновляем образец…</Text>}</Box><Text size="xs" c="dimmed">{free?'После сохранения откройте бланк для печати или PDF через браузер.':'Сохраните бланк, чтобы открыть полноразмерный образец в отдельной вкладке.'}</Text></Stack></Paper>
 </SimpleGrid>
 {!valid&&<Alert color="orange">Проверьте названия и размеры шрифтов, оставьте хотя бы один доступный бланк каждого стандартного типа.</Alert>}{!removable&&<Text size="xs" c="dimmed">Последний доступный бланк этого типа нельзя удалить. Создайте или включите другой.</Text>}<Group justify="end"><Button variant="default" disabled={!changed||action.busy} onClick={()=>{S(clone(saved));if(!saved.some(x=>x.key===selected))K(saved[0].key)}}>Отменить</Button><Button loading={action.busy} disabled={!changed||!valid} onClick={save}>Сохранить бланки</Button></Group></Stack>
}
