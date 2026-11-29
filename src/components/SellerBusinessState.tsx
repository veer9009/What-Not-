import {useState} from 'react';
import {useSellerBusiness} from '../state/SellerBusinessContext';
import {sellerBusinessApi} from '../api/sellerBusiness';
import {errorMessage} from '../api/client';
import {ErrorNotice} from './ApiStates';

export function SellerBusinessState(){
 const {business,accept}=useSellerBusiness();
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 if(!business?.review)return null;
 const paused=business.paused===true;
 const cannotReactivate=paused&&business.review.status!=='APPROVED';
 async function change(){
  if(busy||!business?.review)return;setBusy(true);setError('');
  try{accept(await sellerBusinessApi.setPaused(!paused,business.review.version));}
  catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}
 }
 return <section className="panel" aria-label="Business availability"><h2>Business availability</h2>
 <p>{paused?'Business paused. New selling and publication are blocked.':'Business is not paused. Business and listing approvals still apply.'} Existing orders and accepted work remain available for fulfillment and resolution.</p>
 {cannotReactivate&&<p>Current business approval is required before reactivation.</p>}
 <button className="btn btn-outline" disabled={busy||cannotReactivate} onClick={()=>void change()}>{paused?'Reactivate business':'Pause business'}</button>
 {error&&<ErrorNotice message={error}/>}</section>;
}
