import React,{useEffect,useState} from 'react';
import {ActionIcon,Anchor,Box,Button,Group,Modal,Text,Tooltip,UnstyledButton} from '@mantine/core';
import {IconChevronLeft,IconChevronRight,IconX,IconLink,IconPlus} from '@tabler/icons-react';
import {useMediaQuery} from '@mantine/hooks';
import {refKey} from './chat-model.js';
const photoUrl=id=>'/api/messages/photo/'+id;

function DraftThumb({file,onRemove,disabled}){
 const [url,U]=useState('');
 useEffect(()=>{const next=URL.createObjectURL(file);U(next);return()=>URL.revokeObjectURL(next)},[file]);
 return <div className="sc-chat-photo-thumb">{url&&<img src={url} alt={file.name||'Фото'}/>}<Tooltip label="Убрать фото"><ActionIcon className="sc-chat-photo-remove" variant="filled" color="dark" radius="xl" aria-label={'Убрать '+(file.name||'фото')} disabled={disabled} onClick={onRemove}><IconX size={15}/></ActionIcon></Tooltip></div>;
}
export function PhotoDraft({files,onRemove,disabled}){
 return <div className="sc-chat-photo-draft" aria-label="Фото перед отправкой">{files.map((file,i)=><DraftThumb key={i+':'+file.name+':'+file.size} file={file} disabled={disabled} onRemove={()=>onRemove(i)}/>)}</div>;
}
export function MessagePhotos({ids=[],gallery,onOpen,onClose}){
 const mobile=useMediaQuery('(max-width:47.99em)');
 if(!gallery)return <div className="sc-chat-photo-grid" data-single={ids.length===1||undefined}>{ids.map((id,i)=><UnstyledButton key={id} aria-label={'Открыть фото '+(i+1)} className="sc-chat-photo" onClick={()=>onOpen(id)}><img src={photoUrl(id)} alt={'Фото '+(i+1)} loading="lazy"/></UnstyledButton>)}</div>;
 const index=gallery.ids.indexOf(gallery.id),prev=()=>onOpen(gallery.ids[Math.max(0,index-1)]),next=()=>onOpen(gallery.ids[Math.min(gallery.ids.length-1,index+1)]);
 return <Modal opened onClose={onClose} title={'Фото '+(index+1)+' из '+gallery.ids.length} size="xl" fullScreen={mobile} centered zIndex={1700} onKeyDown={e=>{if(e.key==='ArrowLeft')prev();if(e.key==='ArrowRight')next()}}>
 <div className="sc-chat-gallery"><img src={photoUrl(gallery.id)} alt={'Фото '+(index+1)}/></div><Group justify="space-between" mt="sm" wrap="nowrap"><Tooltip label="Предыдущее фото"><ActionIcon size="xl" variant="default" aria-label="Предыдущее фото" disabled={index<=0} onClick={prev}><IconChevronLeft/></ActionIcon></Tooltip><Anchor href={photoUrl(gallery.id)} download={'sc-photo-'+gallery.id} size="sm">Скачать фото</Anchor><Tooltip label="Следующее фото"><ActionIcon size="xl" variant="default" aria-label="Следующее фото" disabled={index>=gallery.ids.length-1} onClick={next}><IconChevronRight/></ActionIcon></Tooltip></Group></Modal>
}
export function DetectedRecords({groups,existing=[],onSelect,onOpen,disabled}){
 const attached=new Set(existing.map(refKey));
 const available=groups.map(g=>({...g,matches:g.matches.filter(r=>!attached.has(refKey(r)))})).filter(g=>g.matches.length);
 if(!available.length)return null;
 return <div className={'sc-chat-detected'+(onSelect?' sc-chat-detected-draft':'')}><Group gap={5}><IconLink size={15}/><Text size="xs" fw={650}>{onSelect?'Найдено по тексту · добавить ссылку':'Найдено по тексту'}</Text></Group>{available.map(g=><Box key={g.token}><Text size="xs" c="dimmed">{g.token}{g.ambiguous?' · несколько совпадений':''}{g.more?' · показано до 5':''}</Text>{g.matches.map(r=><Button key={refKey(r)} fullWidth size="xs" variant="subtle" justify="flex-start" disabled={disabled} leftSection={onSelect?<IconPlus size={15}/>:<IconLink size={15}/>} className="sc-chat-detected-link" onClick={()=>onSelect?onSelect(r):onOpen(r)}><span>{r.label} · {r.reason}</span></Button>)}</Box>)}</div>
}
