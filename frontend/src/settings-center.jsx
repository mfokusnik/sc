import React,{useState} from 'react';
import {Box,Group,Paper,SimpleGrid,Stack,Text,TextInput,Title,UnstyledButton} from '@mantine/core';
import {IconSearch,IconChevronRight} from '@tabler/icons-react';
import {Heading} from './shared.jsx';
export const descriptions={
 'internal-tags':'Справочные теги клиентов и заявок, иконки и отображение',
 'equipment-catalog':'Категории, иконки, порядок и доступность при приёмке',
 'device-library':'Готовые каталоги моделей, характеристики и включение модуля',
 website:'Публичный сайт, SEO, фавикон, услуги, цены и проверка ремонта',
 settings:'Логотип, фирменная палитра, реквизиты, часовой пояс, условия приёма',
 'intake-settings':'Поля, диагностика, частые неисправности, комплектация и места хранения',
 'print-templates':'Свободные и стандартные бланки, свой текст, оформление и печать',
 'status-settings':'Названия этапов, назначение и количество заявок',
 'journal-layout':'Видимые колонки, порядок и дополнительные поля журнала',
 operations:'Новая серия номеров, архив, повторные звонки и контроль сроков',
 prices:'Услуги, цены, запчасти и тарифы заправки',
 rules:'Акции, скидки, комплекты и коммерческие условия',
 'wage-policy':'Сдельные ставки, оклады, месячные планы, премии и начисления',
 users:'Учётные записи, роли и разрешения',
 'staff-profiles':'Рабочие профили, должности и обязанности сотрудников',
 mail:'SMTP, тестовая отправка и восстановление паролей',
 import:'Расширенный импорт: сопоставление полей Excel и история Service Desk',
 backup:'Резервные копии PostgreSQL, расписание и история выполнения',
 reports:'Динамика ремонтов, нагрузка и показатели',
 'daily-report':'Поступления, расходы и выплаты по дням',
 wages:'Балансы, начисления и запросы на выплату',
 'staff-access':'Логины, пароли и восстановление доступа инженеров'
};
const sections={
 administration:[['Рабочие процессы',['equipment-catalog','internal-tags','intake-settings','print-templates','status-settings','journal-layout','operations']],['Услуги и расчёты',['prices','rules','wage-policy']],['Организация и доступ',['settings','website','users','staff-profiles','mail']],['Данные',['device-library','import','backup']]],
 management:[['Рабочие процессы',['intake-settings','print-templates','status-settings','journal-layout']],['Результаты работы',['reports','daily-report']],['Сотрудники',['wages','staff-profiles','staff-access','wage-policy']],['Прайс и коммерция',['prices','rules']]]
};
export function SettingsCenter({kind,allowed,items,go}){
 const [search,S]=useState('');const q=search.trim().toLocaleLowerCase();
 const groups=sections[kind].map(([label,ids])=>[label,ids.filter(p=>allowed.includes(p)&&(!q||(items[p][1]+' '+descriptions[p]).toLocaleLowerCase().includes(q)))]).filter(([,ids])=>ids.length);
 return <Stack gap="lg" maw={1100}><Heading title={kind==='administration'?'Настройки':'Управление'}/><TextInput aria-label="Поиск раздела" placeholder="Найти настройку или раздел" leftSection={<IconSearch size={18}/>} value={search} onChange={e=>S(e.currentTarget.value)} maw={420}/>{groups.map(([label,ids])=><Stack key={label} gap={8}><Title order={4} className="settings-group-title">{label}</Title><SimpleGrid cols={{base:1,sm:2}} spacing={8}>{ids.map(p=>{const [,name,,Icon]=items[p];return <UnstyledButton key={p} type="button" className="settings-entry" onClick={()=>go(p)}><Group wrap="nowrap" gap={12}><Box className="settings-entry-icon"><Icon size={21} stroke={1.7}/></Box><Box flex={1} style={{minWidth:0}}><Text fw={650} size="sm">{name}</Text><Text size="xs" c="dimmed">{descriptions[p]}</Text></Box><IconChevronRight size={16}/></Group></UnstyledButton>})}</SimpleGrid></Stack>)}{!groups.length&&<Paper p="lg" withBorder><Text c="dimmed">Раздел не найден</Text></Paper>}</Stack>
}
