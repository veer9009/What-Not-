export type Wallpaper={image:Blob;position:number;blur:number;opacity:number};
export function validWallpaper(file:File){return ['image/jpeg','image/png','image/webp'].includes(file.type)&&file.size>0&&file.size<=5*1024*1024;}
function database(){return new Promise<IDBDatabase>((resolve,reject)=>{const r=indexedDB.open('whatnot-seller-wallpaper',1);r.onupgradeneeded=()=>r.result.createObjectStore('preferences');r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(Error('Local wallpaper storage unavailable.'));});}
export async function wallpaperStore(owner:string,value?:Wallpaper|null):Promise<Wallpaper|null>{
 if(!owner)throw Error('Sign in to use personal wallpaper.');
 const db=await database();try{return await new Promise<Wallpaper|null>((resolve,reject)=>{const tx=db.transaction('preferences',value===undefined?'readonly':'readwrite'),store=tx.objectStore('preferences'),key='seller:'+owner;
 const request=value===undefined?store.get(key):value===null?store.delete(key):store.put(value,key);let result:Wallpaper|null=null;
 request.onsuccess=()=>{result=value===undefined?request.result??null:value??null;};tx.oncomplete=()=>resolve(result);tx.onerror=()=>reject(Error('Could not save wallpaper on this device.'));tx.onabort=()=>reject(Error('Local wallpaper storage unavailable.'));});}finally{db.close();}
}
