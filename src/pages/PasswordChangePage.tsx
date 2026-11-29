import { useState, type FormEvent } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { authApi } from '../api/auth';
import { errorMessage, type MfaChallenge } from '../api/client';
import { ErrorNotice, Field } from '../components/ApiStates';
import { useAuth } from '../state/AuthContext';
import { AdminMfa } from './AdminMfa';
export function PasswordChangePage(){
 const auth=useAuth();const [current,setCurrent]=useState('');const [password,setPassword]=useState('');const [reauthPassword,setReauthPassword]=useState('');const [challenge,setChallenge]=useState<MfaChallenge|null>(null);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [notice,setNotice]=useState('');
 if(auth.loading)return <p>Loading...</p>;if(!auth.user)return <Navigate to="/login" replace/>;
 async function submit(event:FormEvent){event.preventDefault();if(busy)return;const old=current,next=password;setCurrent('');setPassword('');setBusy(true);setError('');setNotice('');try{await authApi.changePassword(old,next);setNotice('Your password was changed.');}catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}}
 async function reauth(event:FormEvent){event.preventDefault();if(busy)return;const value=reauthPassword;setReauthPassword('');setBusy(true);setError('');try{setChallenge(await authApi.reauthMfa(value));}catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}}
 return <main id="main-content" tabIndex={-1} className="login-page"><div className="login-form-wrap"><Link to={`/${auth.user.role.toLowerCase()}`}>Back to workspace</Link>{challenge?<AdminMfa preserveSession initial={challenge} onCancel={()=>setChallenge(null)} onComplete={async(accepted)=>{await auth.completeLogin(accepted);setChallenge(null);setNotice('Verification complete.');}}/>:<><h1>Account security</h1><form onSubmit={submit}><h2>Change password</h2><Field name="current-password" label="Current password" type="password" value={current} onChange={setCurrent} maxLength={128}/><Field name="new-password" label="New password" type="password" value={password} onChange={setPassword} maxLength={128}/><p>Use 8–128 characters.</p><button className="btn btn-primary" disabled={busy}>Change password</button></form>{auth.user.role==='ADMIN'&&<form onSubmit={reauth}><h2>Refresh administrator verification</h2><p>Verify again when a sensitive action requires recent authentication.</p><Field name="reauth-password" label="Password for verification" type="password" value={reauthPassword} onChange={setReauthPassword} maxLength={128}/><button disabled={busy}>Continue verification</button></form>}</>}{error&&<ErrorNotice message={error}/ >}{notice&&<p role="status">{notice}</p>}</div></main>;
}
