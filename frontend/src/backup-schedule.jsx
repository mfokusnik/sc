import React,{useState} from 'react';
import {Alert,Anchor,Button,Checkbox,Group,NumberInput,Paper,PasswordInput,Select,Stack,Text,TextInput} from '@mantine/core';
import {api,dateTime} from './api.js';
import {Load,Panel,useAction,useData} from './shared.jsx';
export function BackupSchedule(){
 const q=useData(['backup-schedule'],'/system/backup-schedule');
 return <Load query={q}>{d=><ScheduleForm data={d}/>}</Load>
}
function ScheduleForm({data:d}){
 const a=useAction(),[enabled,E]=useState(d.enabled),[frequency,F]=useState(d.frequency),[hour,H]=useState(d.hour),[minute,M]=useState(d.minute),[weekday,W]=useState(String(d.weekday)),[dates,D]=useState(d.month_days.join(', ')),[recipient,R]=useState(d.recipient),[password,P]=useState(''),[retain,RT]=useState(d.retain),[confirm,C]=useState(false);
 const days=dates.split(',').map(s=>Number(s.trim())),valid=Number.isInteger(hour)&&hour>=0&&hour<=23&&Number.isInteger(minute)&&minute>=0&&minute<=59&&Number.isInteger(retain)&&retain>=2&&retain<=90&&(frequency!=='monthly'||days.every(n=>Number.isInteger(n)&&n>=1&&n<=31))&&(!password||password.length>=16)&&(!recipient||confirm)&&(!enabled||d.available&&d.key_configured&&(d.password_configured||password.length>=16));
 const save=()=>a.run(()=>api('/system/backup-schedule','PUT',{enabled,frequency,hour,minute,weekday:Number(weekday),month_days:frequency==='monthly'?days:[1],recipient,password:password||null,retain,confirm_external:confirm}),()=>{P('');C(false)});
 return <Stack><Panel title="Автоматические зашифрованные копии">
 <Alert color="gray">Копии создаются в часовом поясе организации. Хранятся локально в отдельном томе; по желанию отправляются по SMTP. Пароль ZIP не уходит в письме. Не полагайтесь только на этот сервер или почту.</Alert>
 {!d.available&&<Alert color="orange">Нужен PostgreSQL с pg_dump.</Alert>}{!d.key_configured&&<Alert color="orange">Сначала задайте ключ SC_BACKUP_KEY в .env сервера. Он шифрует пароль архива в базе. Инструкция — docs/OPERATIONS.md.</Alert>}
 <Checkbox label="Включить расписание" checked={enabled} onChange={e=>E(e.currentTarget.checked)}/>
 <Select label="Периодичность" value={frequency} onChange={F} allowDeselect={false} data={[{value:'daily',label:'Ежедневно'},{value:'weekly',label:'Еженедельно'},{value:'monthly',label:'В выбранные дни месяца'}]}/>
 {frequency==='weekly'&&<Select label="День недели" value={weekday} onChange={W} allowDeselect={false} data={['Понедельник','Вторник','Среда','Четверг','Пятница','Суббота','Воскресенье'].map((label,i)=>({value:String(i),label}))}/>}
 {frequency==='monthly'&&<TextInput label="Дни месяца через запятую" value={dates} onChange={e=>D(e.currentTarget.value)} description="Например: 1, 15, 31. Если дня нет, используется последний день месяца."/>}
 <Group grow><NumberInput label="Час" value={hour} onChange={H} min={0} max={23} allowDecimal={false}/><NumberInput label="Минуты" value={minute} onChange={M} min={0} max={59} allowDecimal={false}/></Group>
 <NumberInput label="Сколько архивов хранить" min={2} max={90} value={retain} onChange={RT} allowDecimal={false}/>
 <PasswordInput label="Пароль ZIP (от 16 символов)" autoComplete="new-password" description={d.password_configured?'Пароль сохранён. Оставьте пустым, чтобы не менять.':'Придумайте уникальный длинный пароль и сохраните его отдельно.'} value={password} onChange={e=>P(e.currentTarget.value)}/>
 <TextInput type="email" label="Отправлять на почту (необязательно)" description={d.mail_configured?'SMTP настроен. Архивы больше 15 МиБ остаются локально.':'SMTP не настроен. Для отправки сначала настройте почту.'} value={recipient} onChange={e=>R(e.currentTarget.value)}/>
 {recipient&&<Checkbox label="Подтверждаю передачу зашифрованной базы с персональными данными на указанный адрес" checked={confirm} onChange={e=>C(e.currentTarget.checked)}/>}
 <Group><Button disabled={!valid} loading={a.busy} onClick={save}>Сохранить расписание</Button><Button variant="default" disabled={!d.available||!d.key_configured||!d.password_configured} loading={a.busy} onClick={()=>a.run(()=>api('/system/backup-schedule/run','POST'))}>Создать сейчас по сохранённым настройкам</Button></Group>
 <Text size="xs" c="dimmed">Если сервер выключен, выполняется одна последняя пропущенная копия после запуска. Ошибка фиксируется в истории; повтор вручную. Создание сейчас также отправляет письмо, если сохранён получатель.</Text>
 </Panel><Panel title="История резервного копирования">{d.runs.map(r=><Paper withBorder p="sm" key={r.id}><Group justify="space-between"><Text fw={600}>{dateTime(r.started_at)}</Text><Text size="sm">{({running:'Выполняется',saved:'Копия создана',failed:'Ошибка',interrupted:'Прервано'})[r.status]||r.status}</Text></Group><Text size="sm" c="dimmed">{r.filename} {r.size?Math.round(r.size/1024/1024*10)/10+' МиБ':''} · {({not_requested:'Без почты',sent:'Письмо отправлено',failed:'Ошибка отправки',too_large:'Слишком большой для почты',not_configured:'Почта не настроена'})[r.mail_status]||r.mail_status}</Text>{r.message&&<Text size="sm" c="orange">{r.message}</Text>}{r.filename&&<Anchor href={'/api/system/backup-schedule/files/'+r.id} size="sm">Скачать зашифрованную копию (если сохранена)</Anchor>}</Paper>)}{!d.runs.length&&<Text c="dimmed" size="sm">Копий по расписанию пока нет</Text>}</Panel></Stack>
}
