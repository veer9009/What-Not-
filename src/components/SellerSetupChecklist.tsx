import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Circle } from 'lucide-react';
import { useResource } from '../state/useResource';
import { useSellerBusiness } from '../state/SellerBusinessContext';
import { creativeApi } from '../api/creative';
import { sellerBusinessApi } from '../api/sellerBusiness';
export function SellerSetupChecklist(){
 const {business}=useSellerBusiness();
 const load=useCallback(async()=>{const [summary,a,b]=await Promise.all([sellerBusinessApi.summary(),business?.capabilities.includes('SERVICE')?creativeApi.own(0,'CREATIVE'):Promise.resolve([]),business?.capabilities.includes('SERVICE')?creativeApi.own(0,'PROFESSIONAL'):Promise.resolve([])]);return summary.product_count>0||a.length>0||b.length>0;},[business?.capabilities.join(',')]);
 const listings=useResource(load);if(!business)return null;
 const items=[{label:'Business information',done:business.onboarding_complete,to:'/seller/profile'},{label:'Business location confirmed',done:Boolean(business.details.location_confirmed),to:'/seller/profile'},{label:'First product or service',done:listings.data===true,to:business.capabilities.includes('PRODUCT')?'/seller/products':'/seller/services'},{label:'Business approval',done:business.is_verified,to:'/seller/profile'}];
 const completed=items.filter(i=>i.done).length;
 return <details className="panel seller-setup-checklist" open={completed!==items.length}><summary>Business setup · {completed} of {items.length} completed</summary><ul>{items.map(i=><li key={i.label}>{i.done?<CheckCircle2 size={18} aria-hidden="true"/>:<Circle size={18} aria-hidden="true"/>}<span>{i.label}</span>{!i.done&&<Link to={i.to}>{i.label==='Business approval'?'View status':'Continue'}</Link>}</li>)}</ul>{listings.error&&<p role="status">Listing status unavailable. <button onClick={()=>void listings.reload()}>Retry</button></p>}<p className="seller-muted">Document requirements await an approved verification policy; document submission is not enabled.</p></details>;
}
