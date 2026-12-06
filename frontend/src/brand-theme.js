// Generate a safe ten-shade palette from a validated RGB color.
export const presets={teal:'#15966b',blue:'#228be6',indigo:'#5c7cfa',violet:'#7950f2',gray:'#626b78',orange:'#ff9d32'};
export const validHex=v=>typeof v==='string'&&/^#[0-9a-f]{6}$/i.test(v);
export const accentHex=v=>validHex(v)?v:presets[v]||presets.teal;
const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const hex=xs=>'#'+xs.map(x=>Math.round(x).toString(16).padStart(2,'0')).join('');
const blend=(a,b,t)=>hex(a.map((v,i)=>v*(1-t)+b[i]*t));
const luminance=h=>rgb(h).map(x=>{x/=255;return x<=0.04045?x/12.92:((x+0.055)/1.055)**2.4}).reduce((s,x,i)=>s+x*[0.2126,0.7152,0.0722][i],0);
export const contrast=(a,b)=>{const x=luminance(a),y=luminance(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)};
export function palette(value){
 const base=rgb(accentHex(value)),white=[255,255,255],black=[0,0,0];
 let solid=accentHex(value);
 for(let t=0;t<=1;t+=0.01){solid=blend(base,black,t);if(contrast(solid,'#ffffff')>=4.5)break}
 let onDark=accentHex(value);
 for(let t=0;t<=1;t+=0.01){onDark=blend(base,white,t);if(contrast(onDark,'#191b22')>=4.5)break}
 return [0.94,0.86,0.74,0.56,0.34].map(t=>blend(base,white,t)).concat([onDark,accentHex(value),blend(rgb(solid),white,0.12),solid,blend(rgb(solid),black,0.18)]);
}
