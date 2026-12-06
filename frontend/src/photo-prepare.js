export const MAX_PHOTOS=5, MAX_SIZE=10*1024*1024, MAX_TOTAL=30*1024*1024;
const accepted=['image/jpeg','image/png','image/webp'];
export const photoInputTypes='image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif';
export async function preparePhoto(file){
 const supported=accepted.includes(file.type),heic=/\.hei[cf]$/i.test(file.name)||['image/heic','image/heif'].includes(file.type);
 if(!supported&&!heic)throw Error('Нужна фотография JPEG, PNG, WebP или HEIC');
 if(file.size>60*1024*1024)throw Error('Исходная фотография больше 60 МБ');
 const url=URL.createObjectURL(file);
 try{
  const image=new window.Image();image.src=url;
  try{await image.decode()}catch{throw Error(heic?'Этот браузер не открывает HEIC. Выберите JPEG или снимите фото камерой.':'Не удалось открыть фотографию')}
  const width=image.naturalWidth,height=image.naturalHeight;
  if(!width||!height)throw Error('Не удалось открыть фотографию');
  if(supported&&file.size<=MAX_SIZE&&width*height<=25_000_000)return file;
  const canvas=document.createElement('canvas'),scale=Math.min(1,3800/Math.max(width,height));
  canvas.width=Math.max(1,Math.round(width*scale));canvas.height=Math.max(1,Math.round(height*scale));
  const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);
  let blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.88));
  if(blob&&blob.size>MAX_SIZE)blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.7));
  if(!blob||blob.size>MAX_SIZE)throw Error('Не удалось уменьшить фотографию');
  return new File([blob],file.name.replace(/\.[^.]+$/,'')+'.jpg',{type:'image/jpeg',lastModified:file.lastModified});
 }finally{URL.revokeObjectURL(url)}
}
