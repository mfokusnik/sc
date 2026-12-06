import React,{useState} from 'react';
import {Avatar,Alert,Badge,Box,Button,Checkbox,FileButton,Group,Modal,Paper,Stack,Text,TextInput,Textarea,Title} from '@mantine/core';
import {IconCamera,IconTrash,IconEdit} from '@tabler/icons-react';
import {useQueryClient} from '@tanstack/react-query';
import {api} from './api.js';
import {Heading,Load,useAction,useData,notify} from './shared.jsx';
import {confirmDialog} from './dialogs.jsx';

export function StaffAvatar({person,size=40}){
 const src=person?.avatar_version?'/api/staff-profiles/'+person.id+'/avatar?v='+encodeURIComponent(person.avatar_version):null;
 return <Avatar src={src} color="brand" radius="xl" size={size} alt="">{(person?.name||'?').trim().slice(0,1).toUpperCase()}</Avatar>;
}
function Duties({profile,catalog}){
 return <Stack gap="xs">{profile.suggested&&<Alert color="blue" title="Стартовый пример">Предложено по рабочим ролям. Руководитель может уточнить обязанности.</Alert>}{profile.position&&<Text fw={600}>{profile.position}</Text>}{profile.duties.length?<Stack gap={4}>{profile.duties.map(d=><Text key={d} size="sm">• {catalog[d]||d}</Text>)}</Stack>:<Text c="dimmed" size="sm">Обязанности не указаны</Text>}{profile.duty_note&&<Text size="sm" style={{whiteSpace:'pre-wrap'}}>{profile.duty_note}</Text>}</Stack>;
}
export function MyProfile({query,close}){
 const action=useAction(),qc=useQueryClient();
 const save=r=>{qc.setQueryData(['my-profile',r.profile.id],r);notify('Фото профиля обновлено')};
 const upload=file=>{if(!file)return;if(file.size>5*1024*1024){notify('Фото не должно превышать 5 МБ',true);return}const fd=new FormData();fd.append('file',file);action.run(()=>api('/staff-profiles/me/avatar','PUT',fd),save)};
 return <Modal opened onClose={()=>{if(!action.busy)close()}} title="Мой профиль" centered size="md" closeOnClickOutside={false}><Load query={query}>{({profile,catalog})=><Stack gap="md"><Group wrap="nowrap"><StaffAvatar person={profile} size={76}/><Box miw={0}><Title order={4}>{profile.name}</Title>{profile.position&&<Text size="sm" c="dimmed">{profile.position}</Text>}</Box></Group><Group><FileButton onChange={upload} accept="image/jpeg,image/png,image/webp">{props=><Button {...props} leftSection={<IconCamera size={17}/>} loading={action.busy} disabled={action.busy}>Выбрать фото</Button>}</FileButton>{profile.avatar_version&&<Button variant="subtle" color="red" leftSection={<IconTrash size={17}/>} disabled={action.busy} onClick={async()=>{if(await confirmDialog('Удалить фото профиля?'))action.run(()=>api('/staff-profiles/me/avatar','DELETE'),save)}}>Удалить фото</Button>}</Group><Text c="dimmed" size="xs">JPEG, PNG или WebP, до 5 МБ. Фото видно коллегам внутри SC.</Text><Paper withBorder p="md"><Stack gap="sm"><Title order={5}>Мои рабочие обязанности</Title><Duties profile={profile} catalog={catalog}/><Text size="xs" c="dimmed">Рабочая памятка, а не юридическая должностная инструкция. Изменяется руководителем.</Text></Stack></Paper><Button variant="default" disabled={action.busy} onClick={close}>Закрыть</Button></Stack>}</Load></Modal>;
}
function DutyEditor({person,catalog,close}){
 const [position,P]=useState(person.position),[duties,D]=useState(person.duties),[note,N]=useState(person.duty_note),action=useAction();
 const dirty=position!==person.position||note!==person.duty_note||JSON.stringify(duties)!==JSON.stringify(person.duties);
 const cancel=async()=>{if(!action.busy&&(!dirty||await confirmDialog('Закрыть без сохранения обязанностей?')))close()};
 return <Modal opened onClose={cancel} title={'Обязанности · '+person.name} size="lg" centered closeOnClickOutside={false}><form onSubmit={e=>{e.preventDefault();action.run(()=>api('/staff-profiles/'+person.id+'/duties','PUT',{position,duties,duty_note:note}),close)}}><Stack><TextInput label="Рабочая должность" description="Например, инженер-приёмщик или специалист по заправке" maxLength={160} value={position} onChange={e=>P(e.currentTarget.value)}/><Text size="sm" c="dimmed">Можно выбрать несколько обязанностей одновременно. Эти отметки не меняют доступ к разделам и начисления.</Text><Checkbox.Group label="Рабочие обязанности" value={duties} onChange={D}><Stack gap="xs" mt="xs">{Object.entries(catalog).map(([id,label])=><Checkbox key={id} value={id} label={label}/>)}</Stack></Checkbox.Group><Textarea label="Дополнительные обязанности и договорённости" autosize minRows={3} maxLength={4000} value={note} onChange={e=>N(e.currentTarget.value)}/><Group justify="flex-end"><Button variant="default" onClick={cancel}>Отмена</Button><Button type="submit" loading={action.busy}>Сохранить</Button></Group></Stack></form></Modal>;
}
export function StaffProfiles(){
 const q=useData(['staff-profiles'],'/staff-profiles'),[edit,E]=useState(null),[search,S]=useState('');
 return <Stack><Heading title="Должности и обязанности" sub="Рабочие памятки сотрудников · не меняют права доступа"/><TextInput label="Поиск сотрудника" value={search} onChange={e=>S(e.currentTarget.value)}/><Load query={q}>{data=><><Paper withBorder className="workspace-sheet">{data.items.filter(p=>(p.name+' '+p.position).toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())).map(p=><Box className="directory-row" key={p.id}><Group align="start" wrap="nowrap"><StaffAvatar person={p}/><Box flex={1} miw={0}><Group gap="xs"><Text fw={650}>{p.name}</Text>{!p.active&&<Badge color="gray">Вход отключён</Badge>}</Group><Duties profile={p} catalog={data.catalog}/></Box><Button variant="light" size="xs" leftSection={<IconEdit size={15}/>} onClick={()=>E(p)}>Изменить</Button></Group></Box>)}{!data.items.length&&<Text p="md" c="dimmed">Сотрудников пока нет</Text>}{data.items.length>0&&!data.items.some(p=>(p.name+' '+p.position).toLocaleLowerCase().includes(search.trim().toLocaleLowerCase()))&&<Text p="md" c="dimmed">Ничего не найдено</Text>}</Paper>{edit&&<DutyEditor person={edit} catalog={data.catalog} close={()=>E(null)}/>}</>}</Load></Stack>;
}
