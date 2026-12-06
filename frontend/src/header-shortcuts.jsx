import React from 'react';
import {Button,Indicator,Text,Tooltip} from '@mantine/core';
import {IconMessageCircle,IconCreditCard} from '@tabler/icons-react';
import {HintIcon} from './ui-actions.jsx';
import {rub} from './api.js';

export function MessagesShortcut({unread=0,onClick}){
 const label='Личные сообщения'+(unread?' · непрочитанных '+unread:'');
 return <Indicator disabled={!unread} label={unread>99?'99+':unread} size={17} offset={3} color="red" className="sc-header-message"><HintIcon color="gray" variant="subtle" aria-label={label} onClick={onClick}><IconMessageCircle size={21} stroke={1.7}/></HintIcon></Indicator>;
}
export function BalanceShortcut({query,onClick}){
 const amount=query.data?.balance;
 if(!Number.isSafeInteger(amount))return <HintIcon color="gray" variant="subtle" aria-label="Мои начисления" onClick={onClick}><IconCreditCard size={19} stroke={1.7}/></HintIcon>;
 const label='Мой баланс: '+rub(amount)+(query.isError?' · не удалось обновить':'');
 return <Tooltip label={label}><Button type="button" variant="subtle" color="gray" size="compact-sm" className="sc-header-balance" leftSection={<IconCreditCard size={19} stroke={1.7}/>} aria-label={label} onClick={onClick}><Text span size="xs" fw={650} className="money" c={query.isError?'dimmed':amount<0?'orange':undefined}>{rub(amount)}</Text></Button></Tooltip>;
}
