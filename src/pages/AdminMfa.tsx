import { useEffect, useRef, useState, type FormEvent } from 'react';
import qrcode from 'qrcode-generator';
import { authApi } from '../api/auth';
import { cancelPendingAuth, errorMessage, getAccessToken, getAuthOperation, abandonMfaSession, setAccessToken, type MfaChallenge } from '../api/client';
import { ErrorNotice, Field } from '../components/ApiStates';

function manualSecret(uri:string) {
 try { const value=new URL(uri).searchParams.get('secret');return value && /^[A-Z2-7]+=*$/i.test(value)?value:''; } catch { return ''; }
}
function LocalQr({uri}:{uri:string}) {
 const qr=qrcode(0,'M');qr.addData(uri);qr.make();const size=qr.getModuleCount();
 return <svg role="img" aria-label="Authenticator QR code" viewBox={`-4 -4 ${size+8} ${size+8}`} width="220" height="220"><rect x="-4" y="-4" width={size+8} height={size+8} fill="white"/>{Array.from({length:size},(_,row)=>Array.from({length:size},(_,col)=>qr.isDark(row,col)?<rect key={`${row}-${col}`} x={col} y={row} width="1" height="1"/>:null))}</svg>;
}
export function AdminMfa({initial,onCancel,onComplete,preserveSession=false}:{initial:MfaChallenge;onCancel:()=>void;onComplete:(accepted:()=>void)=>Promise<void>;preserveSession?:boolean}) {
 const [replacement,setReplacement]=useState(false);const [challenge,setChallenge]=useState(initial.challenge);const [enrollment,setEnrollment]=useState(initial.enrollment_required);const [uri,setUri]=useState('');const [code,setCode]=useState('');const [method,setMethod]=useState<'totp'|'recovery'>('totp');const [codes,setCodes]=useState<string[]>([]);const [error,setError]=useState('');const [busy,setBusy]=useState(false);
 const pendingOperation=useRef<number|null>(null);
 function abandon(){const owned=pendingOperation.current!==null&&!!getAccessToken()&&getAuthOperation()===pendingOperation.current;pendingOperation.current=null;cancelPendingAuth();if(owned)void abandonMfaSession().catch(()=>{});}
 useEffect(()=>()=>{abandon();},[]);
 async function finish(){await onComplete(()=>{pendingOperation.current=null;});pendingOperation.current=null;}
 async function start(){setBusy(true);setError('');try{const result=await authApi.enrollMfa(challenge);setUri(result.setup_uri);}catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}}
 async function submit(event:FormEvent){event.preventDefault();if(busy)return;const submitted=code;setCode('');setBusy(true);setError('');try{
  if(enrollment){const result=await authApi.confirmMfa(challenge,submitted);setUri('');setChallenge('');pendingOperation.current=getAccessToken()?getAuthOperation():null;setCodes(result.recovery_codes);}
  else {const result=await authApi.verifyMfa(challenge,submitted,method);if('recovery_required' in result){setChallenge(result.challenge);setReplacement(true);setEnrollment(true);setMethod('totp');}else{pendingOperation.current=getAccessToken()?getAuthOperation():null;setChallenge('');await finish();}}
 }catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}}
 function cancel(){abandon();setChallenge('');setUri('');setCode('');setCodes([]);if(!preserveSession)setAccessToken(null);onCancel();}
 if(codes.length)return <section><h2>Save your recovery codes</h2><p>These codes are shown once. Store them securely.</p><ul>{codes.map((item,index)=><li key={index}><code>{item}</code></li>)}</ul><button className="btn btn-primary" onClick={()=>{setCodes([]);void finish().catch(()=>onCancel());}}>Continue</button></section>;
 return <section><h2>Administrator verification</h2><p>Each authenticator code can be used once. Wait for the next code before another sign-in or verification.</p>{enrollment&&!uri?<><p>{replacement?'Start enrollment to replace your authenticator.':'Initial enrollment requires authorization by an operator for this sign-in. Contact your operator, then start enrollment.'}</p>{!replacement&&<><p>Share this enrollment request code only with your authorized operator through your agreed secure channel:</p><p><code>{challenge}</code></p></>}<button type="button" disabled={busy} onClick={()=>void start()}>Start enrollment</button></>:<form onSubmit={submit}>{uri&&<><p>Scan this code with your authenticator, or enter the secret manually.</p><LocalQr uri={uri}/>{manualSecret(uri)&&<><p>Manual setup secret:</p><p><code>{manualSecret(uri)}</code></p><p>Issuer: WHAT NOT?; time-based code, 6 digits, 30 seconds.</p></>}</>}{!enrollment&&!preserveSession&&<label>Verification method<select value={method} onChange={event=>setMethod(event.target.value as 'totp'|'recovery')}><option value="totp">Authenticator code</option><option value="recovery">Recovery code</option></select></label>}<Field name="mfa-code" label={method==='recovery'?'Recovery code':'Authenticator code'} value={code} onChange={setCode} maxLength={128}/><button className="btn btn-primary" disabled={busy}>Verify</button></form>}{error&&<ErrorNotice message={error}/>}<button type="button" onClick={cancel}>Cancel</button></section>;
}
