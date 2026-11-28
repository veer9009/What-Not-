import { useRef, useState } from 'react';
import { Star } from 'lucide-react';
import { api, errorMessage } from '../api/client';
import { useResource } from '../state/useResource';
import { ErrorNotice, Loading } from './ApiStates';
type Feedback={rating:number;comment:string};
const load=()=>api<Feedback|null>('/sellers/me/business/platform-feedback');
export function SellerPlatformFeedback(){
 const resource=useResource(load);
 return <section className="panel seller-platform-feedback"><h2>Rate your experience with What Not?</h2><p className="seller-muted">Private feedback for the platform team, separate from customer reviews. Please omit personal or payment information.</p>{resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:<FeedbackForm key={resource.data?JSON.stringify(resource.data):'new'} initial={resource.data??null}/>}</section>;
}
function FeedbackForm({initial}:{initial:Feedback|null}){
 const [rating,setRating]=useState(initial?.rating??0),[comment,setComment]=useState(initial?.comment??''),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');const pending=useRef(false);
 return <form className="product-form" onSubmit={async e=>{e.preventDefault();if(pending.current||!rating)return;pending.current=true;setBusy(true);setMessage('');setError('');try{await api('/sellers/me/business/platform-feedback',{method:'PUT',body:{rating,comment}});setMessage('Thank you. Your private platform feedback is saved.');}catch(reason){setError(errorMessage(reason));}finally{pending.current=false;setBusy(false);}}}><fieldset disabled={busy} className="seller-feedback-stars"><legend>Your platform rating</legend>{[1,2,3,4,5].map(n=><label key={n}><input type="radio" name="platform-rating" required value={n} checked={rating===n} onChange={()=>setRating(n)}/><span className={rating>=n?'is-selected':''}><Star size={24} fill={rating>=n?'currentColor':'none'} aria-hidden="true"/><span className="sr-only">{n} {n===1?'star':'stars'}</span></span></label>)}</fieldset><label>Feedback (optional)<textarea maxLength={2000} value={comment} disabled={busy} onChange={e=>setComment(e.target.value)}/></label>{error&&<p role="alert">{error}</p>}{message&&<p role="status">{message}</p>}<button className="btn btn-primary" disabled={busy||!rating}>{busy?'Saving feedback…':initial?'Update feedback':'Submit feedback'}</button></form>;
}
