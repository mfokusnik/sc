import React from 'react';
import {Box,Group,SimpleGrid,Text,Tooltip} from '@mantine/core';
import {IconFileImport} from '@tabler/icons-react';
import {HintIcon} from './ui-actions.jsx';
import {Panel} from './shared.jsx';
import {isImported,importDetails} from './import-model.js';

export function ImportMark({attributes,onClick,compact=false,inline=false}){
 if(!isImported(attributes))return null;
 const label='Импорт из прежней базы'+(attributes.legacy_number!=null&&attributes.legacy_number!==''?' · № '+attributes.legacy_number:'');
 if(inline)return <Tooltip label={label}><span role="img" aria-label={label} style={{display:'inline-flex',verticalAlign:'middle',marginInlineStart:3}}><IconFileImport size={14} stroke={1.7}/></span></Tooltip>;
 return <HintIcon aria-label={label} hint={label+(compact?' · открыть заявку':' · открыть историю')} color="gray" variant="subtle" size={compact?'sm':'lg'} onClick={onClick}><IconFileImport size={compact?16:19} stroke={1.7}/></HintIcon>;
}

export function ImportHistory({attributes}){
 if(!isImported(attributes))return null;
 const fields=importDetails(attributes);
 return <Box mb="md"><Panel title="Импорт из прежней базы">{fields.length>0?<SimpleGrid cols={{base:1,sm:2,lg:3}} spacing="sm">{fields.map(([label,value])=><Box key={label}><Text size="xs" c="dimmed">{label}</Text><Text size="sm" className="preserve">{value}</Text></Box>)}</SimpleGrid>:<Text size="sm" c="dimmed">Заявка перенесена из прежней базы.</Text>}</Panel></Box>;
}
