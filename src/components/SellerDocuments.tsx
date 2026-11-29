import { useEffect, useRef, useState } from 'react';
import { sellerDocumentsApi, type DocumentCategory, type DocumentMetadata, type EntityType } from '../api/sellerDocuments';
import { errorMessage } from '../api/client';
import { useResource } from '../state/useResource';
import { ErrorNotice, Loading } from './ApiStates';

export function SellerDocuments(){
 const resource=useResource(sellerDocumentsApi.summary),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const data=resource.data;
 async function classify(entity:EntityType){if(!data||busy)return;setBusy(true);setError('');try{await sellerDocumentsApi.classify(entity,data.classification_version);await resource.reload();}catch(e){setError(errorMessage(e));}finally{setBusy(false);}}
 return <section className="panel" id="seller-documents"><h2>Verification Documents</h2>
 <p>Document decisions are separate from business approval, GST checks, listing moderation and account activation. GST remains optional for eligible local selling.</p>
 <p>Do not send PAN, Aadhaar or business documents through enquiries, marketplace messages or other uploads.</p>
 {resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:data&&<>
 {!data.collection_enabled?<p role="status">Document submission is not enabled. {data.disabled_reason||'An approved document policy, privacy notice, private reviewer access and retention/deletion process are required.'}</p>:<>
 <label>Seller classification<select value={data.entity_type??''} disabled={busy} onChange={e=>void classify(e.target.value as EntityType)}><option disabled value="">Select classification</option><option value="INDIVIDUAL">Individual</option><option value="REGISTERED_BUSINESS">Registered business</option></select></label>
 <p>Changing classification supersedes current document versions and requires new submissions.</p>
 <p>Privacy notice: {data.policy.privacy_notice_reference} · {data.policy.privacy_notice_version}. Policy: {data.policy.version}</p>
 {data.entity_type&&data.policy.categories.filter(c=>c.allowed_for.includes(data.entity_type!)).map(category=><DocumentUpload key={`${category.id}:${data.head_versions[category.id]??0}`} category={category} entity={data.entity_type!} head={data.head_versions[category.id]??0} reload={resource.reload}/>)}
 </>}
 {error&&<ErrorNotice message={error}/>}
 <div className="resource-list">{data.documents.map(doc=><SellerDocumentVersion key={`${doc.id}:${doc.revision}`} doc={doc} reload={resource.reload}/>)}</div>
 {data.manual_gst&&<p>Manual GST evidence review: {data.manual_gst.outcome} · version {data.manual_gst.version}. This is not LIVE registry verification and does not confer nationwide eligibility.</p>}
 </>}
 </section>;
}
export function SellerDocumentsChecklist(){
 const resource=useResource(sellerDocumentsApi.summary),data=resource.data;
 return <div className="seller-muted">{resource.loading?<p>Document policy status loading.</p>:resource.error?<p>Document policy status unavailable. <button onClick={()=>void resource.reload()}>Retry document status</button></p>:data&&!data.collection_enabled?<p>Document requirements await an approved verification policy; document submission is not enabled.</p>:data&&<><p>Document policy {data.policy.version}: category decisions remain separate from business approval.</p><ul>{data.policy.categories.filter(c=>data.entity_type&&c.allowed_for.includes(data.entity_type)).map(c=><li key={c.id}>{c.label}: {data.documents.find(d=>d.is_current&&d.category===c.id)?.status.replaceAll('_',' ')??'NOT SUBMITTED'}</li>)}</ul></>}</div>;
}
function DocumentUpload({category,entity,head,reload}:{category:DocumentCategory;entity:EntityType;head:number;reload:()=>Promise<unknown>}){
 const [progress,setProgress]=useState<number|null>(null),[error,setError]=useState('');const controller=useRef<AbortController|null>(null);
 useEffect(()=>()=>controller.current?.abort(),[]);
 async function submit(file:File|undefined){if(!file||controller.current)return;setError('');if(!['image/jpeg','image/png'].includes(file.type)||!category.formats.some(f=>f===file.type||f.toLowerCase()===(file.type==='image/png'?'png':'jpeg')||f.toLowerCase()==='jpg'&&file.type==='image/jpeg')){setError('Choose a policy-approved JPEG or PNG. PDF is disabled.');return;}if(file.size>Math.min(category.max_bytes,5242880)){setError('This document exceeds the category size limit.');return;}const active=new AbortController();controller.current=active;setProgress(0);try{await sellerDocumentsApi.upload(category.id,head,file,setProgress,active.signal);await reload();}catch(e){if(!(e instanceof DOMException&&e.name==='AbortError'))setError(errorMessage(e));}finally{controller.current=null;setProgress(null);}}
 return <div className="panel"><h3>{category.label}</h3><p>{category.explanation}</p><p>{category.required_for.includes(entity)?'Required for this classification':'Optional for this classification'}. JPEG/PNG only as permitted by policy; PDF disabled. Maximum {Math.min(category.max_bytes,5242880)/1048576} MiB.</p><p>{head>0?`Replacement creates version ${head+1}; previous approval will not transfer.`:'No document submitted.'}</p><label>Upload {category.label}<input type="file" accept={category.formats.filter(f=>['image/jpeg','image/png'].includes(f)).join(',')||'image/jpeg,image/png'} disabled={progress!==null} onChange={e=>{const file=e.target.files?.[0];e.target.value='';void submit(file);}}/></label>{progress!==null&&<><progress aria-label={`Upload progress for ${category.label}`} max={100} value={progress}/><p role="status">{progress}% uploaded. Scanning must finish before review.</p><button type="button" onClick={()=>controller.current?.abort()}>Cancel upload</button></>}{error&&<ErrorNotice message={error}/>}</div>;
}
function SellerDocumentVersion({doc,reload}:{doc:DocumentMetadata;reload:()=>Promise<unknown>}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 async function action(download=false){if(busy)return;setBusy(true);setError('');try{if(download)await sellerDocumentsApi.download(doc.id);else{await sellerDocumentsApi.requestDeletion(doc.id,doc.revision);await reload();}}catch(e){setError(errorMessage(e));}finally{setBusy(false);}}
 const downloadable=doc.is_current&&doc.scan_status==='CLEAN'&&['PENDING_REVIEW','APPROVED','REJECTED'].includes(doc.status);
 return <article className="panel"><h3>{doc.category} · version {doc.version}{!doc.is_current?' · historical':''}</h3><p>Status: {doc.status.replaceAll('_',' ')} · Scan: {doc.scan_status.replaceAll('_',' ')}</p>{doc.reason&&<p>{doc.reason}</p>}{doc.expires_at&&<p>Expires: {doc.expires_at}</p>}{doc.legal_hold&&<p>Legal hold applies; physical deletion is blocked.</p>}{doc.deletion_requested_at&&<p>Deletion requested for this version. Reviewer authorization is required.</p>}{downloadable&&<button disabled={busy} onClick={()=>void action(true)}>Download attachment</button>}{!doc.deletion_requested_at&&!['DELETED','DELETION_PENDING'].includes(doc.status)&&<button disabled={busy} onClick={()=>void action()}>Request deletion of version {doc.version}</button>}{error&&<ErrorNotice message={error}/>}</article>;
}
