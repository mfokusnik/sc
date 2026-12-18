// Stable route keys, permission-driven primary and secondary navigation.
export const workRoutes=['overview','orders','clients','showcase','sales','parts','my-wages','messages'];
export const adminRoutes=['settings','website','equipment-catalog','device-library','internal-tags','intake-settings','print-templates','status-settings','journal-layout','operations','prices','rules','wage-policy','users','staff-profiles','mail','import','backup'];
export const managerRoutes=['reports','daily-report','wages','staff-access','staff-profiles','prices','rules','wage-policy','intake-settings','print-templates','status-settings','journal-layout'];
export const routePermission={messages:null,overview:'orders',orders:'orders',mine:'orders',accepted:'orders',clients:'orders',showcase:'orders',sales:'orders',parts:null,'my-wages':'own_wages',reports:'reports','daily-report':'reports',wages:'wages','staff-access':'staff_access','staff-profiles':'staff_profiles',prices:'pricing',rules:'pricing','wage-policy':'wages',settings:'settings',website:'settings','equipment-catalog':'settings','device-library':'settings','internal-tags':'settings','intake-settings':'settings','print-templates':'forms','status-settings':'settings','journal-layout':'forms',operations:'settings',users:'users',mail:'settings',import:'settings',backup:'settings',intake:'intake',cartridges:'intake',order:'orders',client:'orders',scan:'orders',guide:null,'mobile-home':null};
export function mayOpen(page,has){
 if(page==='administration')return has('settings');
 if(page==='management')return managerRoutes.some(p=>mayOpen(p,has));
 if(!Object.hasOwn(routePermission,page))return false;
 if(page==='print-templates')return has('settings')||has('forms');
 if(page==='intake-settings'||page==='status-settings'||page==='journal-layout')return has('settings')||has('forms');
 if(page==='parts')return has('orders')||has('buy');
 return !routePermission[page]||has(routePermission[page]);
}
export function navLayout(has){
 return {work:workRoutes.filter(p=>mayOpen(p,has)),admin:has('settings')?adminRoutes.filter(p=>mayOpen(p,has)):[],manager:managerRoutes.filter(p=>mayOpen(p,has)&&(!has('settings')||!adminRoutes.includes(p)))};
}
export function sectionFor(page,layout){
 if(page==='administration'||layout.admin.includes(page))return 'administration';
 if(page==='management'||layout.manager.includes(page))return 'management';
 return ['mine','accepted'].includes(page)?'orders':page;
}

// Pinned items have their own order; remaining items follow the personal menu order.
// New or newly permitted routes are appended, and revoked permissions are ignored.
export function personalMenu(allowed,pinned=[],menuOrder=[]){
 const visible=new Set(allowed),primary=[...new Set(pinned||[])].filter(p=>visible.has(p));
 const ordered=[...new Set([...(menuOrder||[]),...allowed])].filter(p=>visible.has(p));
 return {primary,remaining:ordered.filter(p=>!primary.includes(p))};
}
