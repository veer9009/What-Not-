import { useEffect } from 'react';
/** Scoped to a dirty seller form; no router or global form architecture changes. */
export function useSellerUnsavedChanges(dirty:boolean){
 useEffect(()=>{if(!dirty)return;
 const unload=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue='';};
 const navigate=(e:MouseEvent)=>{const link=(e.target as Element)?.closest?.('a[href]');if(!link||e.defaultPrevented)return;const href=link.getAttribute('href');if(!href||href.startsWith('#')||link.getAttribute('target')==='_blank')return;if(!window.confirm('You have unsaved changes. Leave this page?')){e.preventDefault();e.stopPropagation();}};
 window.addEventListener('beforeunload',unload);document.addEventListener('click',navigate,true);
 return()=>{window.removeEventListener('beforeunload',unload);document.removeEventListener('click',navigate,true);};
 },[dirty]);
}
