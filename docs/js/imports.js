import {assert,indexBundle,MAX_BYTES} from './model.js';
// Strict JSON parser: reject duplicate object keys (including escaped equivalents), excessive nesting and non-finite numbers.
export function strictJSON(text,limit=MAX_BYTES){
 assert(new TextEncoder().encode(text).length<=limit,'JSON exceeds size limit');let pos=0;
 const token=/-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|[{}\[\]:,]/y;
 function next(){while(pos<text.length&&' \t\r\n'.includes(text[pos]))pos++;if(text[pos]==='"'){const start=pos++;while(pos<text.length){const c=text[pos++];if(c==='"')return text.slice(start,pos);if(c==='\\')pos++}throw Error('Unterminated JSON string')}token.lastIndex=pos;const m=token.exec(text);assert(m,'Malformed JSON at character '+pos);pos=token.lastIndex;return m[0]}
 function value(t,depth){assert(depth<=80,'JSON nesting exceeds 80');if(t==='{'){const keys=new Set();let k=next();if(k==='}')return;while(true){assert(k[0]==='"','Expected object key');const key=JSON.parse(k);assert(!keys.has(key),'Duplicate JSON key: '+key);keys.add(key);assert(next()===':','Expected colon');value(next(),depth+1);const sep=next();if(sep==='}')return;assert(sep===',','Expected comma');k=next()}}else if(t==='['){let item=next();if(item===']')return;while(true){value(item,depth+1);const sep=next();if(sep===']')return;assert(sep===',','Expected comma');item=next()}}else{assert(!['}',']',':',','].includes(t),'Expected JSON value');if(/^-?\d/.test(t))assert(Number.isFinite(Number(t)),'Non-finite number')}}
 value(next(),0);assert(!text.slice(pos).trim(),'Trailing JSON data');return JSON.parse(text)
}
function imageDimensions(bytes,mime){const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),n=bytes.length;let w,h;
 const ascii=(i,k)=>String.fromCharCode(...bytes.slice(i,i+k));
 if(mime==='image/png'){assert(n>=33&&ascii(12,4)==='IHDR','Invalid PNG header');w=v.getUint32(16);h=v.getUint32(20);let i=8,ended=false;while(i+12<=n){const len=v.getUint32(i),type=ascii(i+4,4);assert(i+12+len<=n,'Truncated PNG chunk');assert(type!=='acTL','Animated PNG not supported');i+=12+len;if(type==='IEND'){ended=true;break}}assert(ended,'Missing PNG end');}
 else if(mime==='image/jpeg'){let i=2;while(i+4<n){assert(bytes[i++]===255,'Invalid JPEG marker');while(bytes[i]===255)i++;const m=bytes[i++];if(m===0xda||m===0xd9)break;if(m===0x01||m>=0xd0&&m<=0xd7)continue;const len=v.getUint16(i);assert(len>=2&&i+len<=n,'Truncated JPEG segment');if([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(m)){assert(len>=7,'Invalid JPEG dimensions');h=v.getUint16(i+3);w=v.getUint16(i+5);break}i+=len}}
 else{assert(n>=30&&v.getUint32(4,true)+8<=n,'Truncated WebP');const kind=ascii(12,4);if(kind==='VP8X'){assert(!(bytes[20]&2),'Animated WebP not supported');w=1+bytes[24]+(bytes[25]<<8)+(bytes[26]<<16);h=1+bytes[27]+(bytes[28]<<8)+(bytes[29]<<16)}else if(kind==='VP8L'){assert(bytes[20]===47,'Invalid lossless WebP');const bits=v.getUint32(21,true);w=(bits&0x3fff)+1;h=((bits>>>14)&0x3fff)+1}else if(kind==='VP8 '){assert(ascii(23,3)==='\x9d\x01\x2a','Invalid WebP frame');w=v.getUint16(26,true)&0x3fff;h=v.getUint16(28,true)&0x3fff}}
 assert(w>0&&h>0&&w<=4096&&h<=4096,'Invalid or oversized image dimensions');return [w,h]
}
export async function validateImport(bundle,schema){
 assert(new TextEncoder().encode(JSON.stringify(bundle,null,2)+'\n').length<=MAX_BYTES,'Portable bundle exceeds 20 MiB');const model=indexBundle(bundle,schema);
 for(const a of model.assets.values()){
  const raw=atob(a.base64);assert(raw.length<=2*1024*1024&&btoa(raw)===a.base64,'Noncanonical or oversized base64');const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0)),[w,h]=imageDimensions(bytes,a.mime_type);const blob=new Blob([bytes],{type:a.mime_type});
  if(typeof createImageBitmap==='function'){const img=await createImageBitmap(blob);try{assert(img.width===w&&img.height===h,'Image dimensions mismatch')}finally{img.close()}}
  else{const url=URL.createObjectURL(blob);try{const img=new Image();img.src=url;await img.decode();assert(img.naturalWidth===w&&img.naturalHeight===h,'Image dimensions mismatch')}finally{URL.revokeObjectURL(url)}}
 }
 return model;
}
