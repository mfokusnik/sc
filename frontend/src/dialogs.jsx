import React,{useEffect,useRef,useState} from 'react';
import {Box,Button,Group,Modal,Stack,Text,Textarea,ThemeIcon} from '@mantine/core';
import {IconAlertTriangle,IconArchive,IconInfoCircle} from '@tabler/icons-react';

// One shared confirmation surface above nested drawers and modals.
// The promise resolves only from an explicit user decision; Escape cancels.
let receive=null;
export function confirmDialog(options){
 const opts=typeof options==='string'?{message:options}:options;
 return new Promise(resolve=>{if(!receive||!receive({...opts,resolve}))resolve(false)});
}
export function ConfirmHost(){
 const [request,Q]=useState(null),[reason,R]=useState(''),active=useRef(null);
 useEffect(()=>{const handler=r=>{if(active.current)return false;active.current=r;R('');Q(r);return true};receive=handler;return()=>{if(receive===handler)receive=null;active.current?.resolve(false);active.current=null}},[]);
 const finish=value=>{const r=active.current;if(!r)return;active.current=null;Q(null);R('');r.resolve(value)};
 const color=request?.color||'blue',Icon=request?.reason?IconArchive:color==='red'||color==='orange'?IconAlertTriangle:IconInfoCircle;
 return <Modal opened={!!request} onClose={()=>finish(false)} title={request?.title||'Подтвердите действие'} centered size="sm" zIndex={2400} closeOnClickOutside={false} classNames={{content:'sc-confirm',header:'sc-confirm-header',body:'sc-confirm-body'}} overlayProps={{backgroundOpacity:.35,blur:1}}>{request&&<form onSubmit={e=>{e.preventDefault();if(!request.reason||reason.trim())finish(request.reason?reason.trim():true)}}><Stack gap="md"><Group align="start" wrap="nowrap"><ThemeIcon size={38} radius="md" color={color} variant="light"><Icon size={21}/></ThemeIcon><Text size="sm" className="sc-confirm-message">{request.message}</Text></Group>{request.reason&&<Textarea label="Основание" placeholder="Укажите причину действия" required minRows={3} maxLength={1000} value={reason} onChange={e=>R(e.currentTarget.value)} data-autofocus/>}<Group justify="flex-end" className="sc-confirm-actions"><Button type="button" variant="default" data-autofocus={!request.reason||undefined} onClick={()=>finish(false)}>Отмена</Button><Button type="submit" color={color==='blue'?undefined:color} disabled={request.reason&&!reason.trim()}>{request.confirmLabel||'Подтвердить'}</Button></Group></Stack></form>}</Modal>
}
