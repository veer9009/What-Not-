import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { sellerBusinessApi, type BusinessView } from '../api/sellerBusiness';
import { errorMessage } from '../api/client';
type State={business:BusinessView|null;loading:boolean;error:string;reload:()=>Promise<void>;accept:(value:BusinessView)=>void};
const Context=createContext<State>({business:null,loading:false,error:'',reload:async()=>{},accept:()=>{}});
export function SellerBusinessProvider({owner,children}:{owner?:string;children:ReactNode}){
 const [business,setBusiness]=useState<BusinessView|null>(null),[loading,setLoading]=useState(false),[error,setError]=useState('');
 const reload=useCallback(async()=>{if(!owner)return;setLoading(true);setError('');try{setBusiness(await sellerBusinessApi.get());}catch(e){setError(errorMessage(e));}finally{setLoading(false);}},[owner]);
 useEffect(()=>{let active=true;setBusiness(null);setError('');if(!owner)return;setLoading(true);sellerBusinessApi.get().then(v=>{if(active)setBusiness(v);},e=>{if(active)setError(errorMessage(e));}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[owner]);
 return <Context.Provider value={{business,loading,error,reload,accept:setBusiness}}>{children}</Context.Provider>;
}
export const useSellerBusiness=()=>useContext(Context);
