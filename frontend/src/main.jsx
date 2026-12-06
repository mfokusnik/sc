import React,{useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import {MantineProvider,createTheme} from '@mantine/core';
import {Notifications} from '@mantine/notifications';
import {QueryClient,QueryClientProvider,QueryCache,useQuery} from '@tanstack/react-query';
import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';
import '@mantine/charts/styles.css';
import './styles.css';
import {App} from './workspace.jsx';
import {isCompactPath} from './mobile-model.js';
import {ConfirmHost} from './dialogs.jsx';
import {ApiError,api,setBusinessTimezone} from './api.js';
import {palette} from './brand-theme.js';
import {RecoveryBoundary} from './recovery-boundary.jsx';
import {shouldRetryRead,retryDelay} from './recovery-model.js';
const queryClient=new QueryClient({queryCache:new QueryCache({onError:(error,query)=>{if(error.status===401&&query.queryKey[0]!=='session'){queryClient.removeQueries({predicate:q=>q.queryKey[0]!=='session'});queryClient.setQueryData(['session'],null)}}}),defaultOptions:{queries:{retry:shouldRetryRead,retryDelay,staleTime:10000,refetchOnWindowFocus:true},mutations:{retry:false}}});
const makeTheme=accent=>createTheme({colors:{brand:palette(accent)},primaryColor:'brand',primaryShade:{light:8,dark:8},defaultRadius:'sm',fontSizes:{xs:'12px',sm:'13px',md:'14px',lg:'16px',xl:'20px'},fontFamily:'system-ui, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',components:{Tooltip:{defaultProps:{withinPortal:true,zIndex:3000,openDelay:200,closeDelay:80,events:{hover:true,focus:true,touch:false}}},Button:{defaultProps:{size:'sm'}},TextInput:{defaultProps:{size:'sm'}},Select:{defaultProps:{size:'sm'}},Textarea:{defaultProps:{size:'sm'}},Paper:{defaultProps:{radius:'md'}}}});
function BrandedApp(){
 const {data:brand}=useQuery({queryKey:['branding'],queryFn:()=>api('/branding')});
 const color=brand?.accent||'teal';
 setBusinessTimezone(brand?.timezone);
 useEffect(()=>{document.title=isCompactPath(location.pathname)?'SC Mobile · '+(brand?.name||'Сервисный центр'):brand?.name||'Сервисный центр';document.documentElement.dataset.brandColor=color;const icon=document.querySelector('link[rel="icon"]');if(icon)icon.href='/favicon.ico?v='+(brand?.icon||'default')},[brand,color]);
 const theme=React.useMemo(()=>makeTheme(color),[color]);
 return <MantineProvider theme={theme} defaultColorScheme="light"><Notifications position="bottom-right" limit={3} zIndex={2600}/><App brand={brand}/><ConfirmHost/></MantineProvider>;
}
// Optional network-only service worker. Unsupported or insecure LAN contexts keep working in the browser.
if(isCompactPath(location.pathname)&&window.isSecureContext&&'serviceWorker' in navigator){
 navigator.serviceWorker.register('/mobile-sw.js',{scope:'/mobile'}).catch(()=>{});
}
createRoot(document.getElementById('root')).render(<RecoveryBoundary scope="application" onRetry={()=>queryClient.invalidateQueries({refetchType:'active'})}><QueryClientProvider client={queryClient}><BrandedApp/></QueryClientProvider></RecoveryBoundary>);
