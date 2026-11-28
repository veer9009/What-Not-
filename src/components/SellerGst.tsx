import { useEffect, useState } from 'react';
import { CheckCircle, XCircle, LoaderCircle, ShieldAlert } from 'lucide-react';
import { sellerBusinessApi, type GstResult } from '../api/sellerBusiness';
import { validGstin } from '../utils/gstin';
import { errorMessage } from '../api/client';
import { useSellerBusiness } from '../state/SellerBusinessContext';
export function SellerGst(){
 const context=useSellerBusiness(),initial=context.business?.gst;const hasProfile=Boolean(context.business?.updated_at);
 const [gstin,setGstin]=useState(initial?.gstin??''),[result,setResult]=useState<GstResult|undefined>(initial),[dirty,setDirty]=useState(false),[loading,setLoading]=useState(false),[retry,setRetry]=useState(0);
 useEffect(()=>{
  if(!dirty||gstin.length!==15||!validGstin(gstin)||!hasProfile)return;
  const controller=new AbortController();
  const timer=window.setTimeout(()=>{setLoading(true);setResult(undefined);sellerBusinessApi.verifyGst(gstin,controller.signal).then(v=>{if(!controller.signal.aborted){setResult(v);setLoading(false);setDirty(false);}},e=>{if(!controller.signal.aborted){setResult({status:'UNAVAILABLE',message:errorMessage(e)});setLoading(false);setDirty(false);}}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});},700);
  return()=>{window.clearTimeout(timer);controller.abort();};
 },[gstin,dirty,retry,hasProfile]);
 const invalid=gstin.length===15&&!validGstin(gstin);
 const genuine=result?.gstin===gstin&&result.status==='ACTIVE'&&result.source==='LIVE';
 return <section className="panel seller-gst-section"><h2>GST registration (optional)</h2><p>Local selling does not require GST setup in this application. Registry verification, ownership and eligibility are separate checks.</p><label className="seller-gstin-field">GSTIN<input value={gstin} maxLength={15} autoComplete="off" disabled={!context.business?.updated_at} onChange={e=>{setGstin(e.target.value.toUpperCase().replace(/\s/g,''));setDirty(true);setResult(undefined);setLoading(false);}}/></label>{loading?<p className="seller-gst-state" role="status"><LoaderCircle className="seller-spin" size={18} aria-hidden="true"/>Verifying GST registration…</p>:invalid||result?.status==='INVALID'||result?.status==='INACTIVE'?<p className="gst-invalid" role="status"><XCircle size={18} aria-hidden="true"/>{invalid?'Invalid GSTIN structure or checksum':result?.status==='INACTIVE'?'Inactive GST registration':'Invalid GST registration'}</p>:genuine?<p className="gst-verified" role="status"><CheckCircle size={18} aria-hidden="true"/>Active GST registration verified by live provider</p>:result?.status==='TEST_ACTIVE'?<p role="status">TEST ONLY — simulated response. No genuine verification or nationwide access.</p>:result?.status==='UNAVAILABLE'?<p className="seller-gst-state is-unavailable" role="status"><ShieldAlert size={18} aria-hidden="true"/>Verification unavailable. {result.message}</p>:<p>Enter a complete GSTIN to check its registration. Format validity alone is not verification.</p>}
 {result&&<dl className="seller-business-facts"><dt>Registered business name</dt><dd>{result.registered_name??'Not verified'}</dd><dt>Registered state</dt><dd>{result.registered_state??'Not verified'}</dd><dt>Registration status</dt><dd>{result.status??'Not checked'}</dd><dt>Last successful verification</dt><dd>{result.verified_at?new Date(result.verified_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}):'Not verified'}</dd><dt>Ownership</dt><dd>{result.ownership_status??'Not approved'}</dd><dt>Eligibility</dt><dd>{result.eligibility_status??'Not approved'}</dd></dl>}
 <button className="btn btn-outline" disabled={loading||!validGstin(gstin)||!context.business?.updated_at} onClick={()=>{setDirty(true);setRetry(v=>v+1);}}>Retry verification</button><p>Active registration alone does not establish ownership or authorize interstate selling or shipping.</p></section>;
}
