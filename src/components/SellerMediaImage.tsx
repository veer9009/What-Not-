import { useRef, useState } from 'react';
import { sellerBusinessApi } from '../api/sellerBusiness';
import { useSellerBusiness } from '../state/SellerBusinessContext';
export function SellerMediaImage({src,alt,className}:{src:string;alt:string;className?:string}){
 const context=useSellerBusiness(),attempted=useRef(false),[failed,setFailed]=useState(false);
 async function refresh(){if(attempted.current){setFailed(true);return;}attempted.current=true;try{context.accept(await sellerBusinessApi.get());}catch{setFailed(true);}}
 return failed?<span className="seller-media-unavailable" role="status">{alt} unavailable. Refresh this page to retry.</span>:<img src={src} alt={alt} className={className} referrerPolicy="no-referrer" onError={()=>void refresh()}/>;
}
