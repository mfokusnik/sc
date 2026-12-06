import React,{forwardRef} from 'react';
import {ActionIcon,Tooltip} from '@mantine/core';

// A consistent icon-only control. Tooltip is rendered above drawers/modals,
// and Menu.Target/Indicator can still pass their ref and event props to the button.
export const HintIcon=forwardRef(function HintIcon({'aria-label':label,hint,children,...props},ref){
 const text=hint||label;
 const button=<ActionIcon {...props} aria-label={label} ref={ref}>{children}</ActionIcon>;
 return text?<Tooltip label={text}>{button}</Tooltip>:button;
});
