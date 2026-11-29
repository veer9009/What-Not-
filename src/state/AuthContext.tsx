import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { authApi } from '../api/auth';
import { ApiError, accessExpiresAt, bindAccessIdentity, cancelPendingAuth, errorMessage, getAccessToken, onTokenChanged, onUnauthorized, setAccessToken } from '../api/client';
import type { MfaChallenge } from '../api/client';
import type { Role, User } from '../api/types';
export const roleHome = (role: Role) => `/${role.toLowerCase()}`;
interface AuthState { user: User | null; loading: boolean; error: string; sessionKey: number; login: (email: string,password: string) => Promise<User | MfaChallenge>; completeLogin: (accepted?:()=>void) => Promise<User>; logout: () => Promise<void> }
const Context = createContext<AuthState | null>(null);
function identity(user: User) { if (!user || !['BUYER','SELLER','ADMIN'].includes(user.role)) throw new ApiError(0,'The API returned an invalid account. Please sign in again.'); return user; }
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user,setUser]=useState<User|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [sessionKey,setSessionKey]=useState(0);
  const [deadline,setDeadline]=useState<number|null>(accessExpiresAt());
  const operation=useRef(0);
  const loginInFlight=useRef(false);
  function clear(message='') { operation.current++; setAccessToken(null); setDeadline(null); setUser(null); setLoading(false); setError(message); setSessionKey(k=>k+1); }
  useEffect(() => {
    let active=true; const ticket=operation.current;
    const stop=onUnauthorized(()=>clear('Your session expired or is invalid. Please sign in again.'));
    const changed=onTokenChanged(()=>setDeadline(accessExpiresAt()));
    const restoration=getAccessToken()?authApi.me():authApi.refresh().then(result=>result.user);
    restoration.then(result=>{if(active&&ticket===operation.current){const current=identity(result);bindAccessIdentity(current);setUser(current);setLoading(false);}})
      .catch(reason=>{if(active&&ticket===operation.current){setLoading(false);if(!(reason instanceof ApiError && reason.status===401))setError(errorMessage(reason));}});
    return ()=>{active=false;operation.current++;if(loginInFlight.current)cancelPendingAuth();stop();changed();};
  },[]);
  useEffect(()=>{
    if (!deadline) return;
    let active=true; let timer:number;
    const refresh=()=>{window.clearTimeout(timer);void authApi.refresh().catch(()=>{if(active&&accessExpiresAt()!==null){window.clearTimeout(timer);timer=window.setTimeout(refresh,30000);}});};
    const renew=()=>{ const expiry=accessExpiresAt(); if(expiry!==null && expiry<=Date.now()+30000) refresh(); };
    const resume=()=>{if(document.visibilityState!=='hidden')renew();};
    timer=window.setTimeout(refresh,Math.max(50,deadline-Date.now()-30000));
    window.addEventListener('focus',resume);document.addEventListener('visibilitychange',resume);
    return ()=>{active=false;window.clearTimeout(timer);window.removeEventListener('focus',resume);document.removeEventListener('visibilitychange',resume);};
  },[deadline]);
  async function login(email:string,password:string) {
    clear(); const ticket=operation.current; setLoading(true); loginInFlight.current=true;
    try {
      const result = await authApi.login(email,password);
      if ('mfa_required' in result) { if(ticket!==operation.current)throw new ApiError(0,'Your session changed. Please try again.'); setLoading(false); return result; }
      if(ticket!==operation.current)throw new ApiError(0,'Your session changed. Please try again.');
      const current=identity(await authApi.me());
      if(ticket!==operation.current)throw new ApiError(0,'Your session changed. Please try again.');
      bindAccessIdentity(current);setUser(current); setLoading(false); setSessionKey(k=>k+1); return current;
    } catch(reason) { if(ticket===operation.current)clear(errorMessage(reason)); throw reason; }
    finally {loginInFlight.current=false;}
  }
  async function completeLogin(accepted?:()=>void) {
    const ticket=operation.current;
    try { const current=identity(await authApi.me()); if(ticket!==operation.current)throw new ApiError(0,'Your session changed. Please try again.'); accepted?.();bindAccessIdentity(current);setUser(current);if(!user||user.id!==current.id||user.role!==current.role||current.role!=='ADMIN')setSessionKey(k=>k+1);return current; }
    catch(reason){if(ticket===operation.current){clear(errorMessage(reason));void authApi.logout().catch(()=>{});}throw reason;}
  }
  async function logout() {
    clear();const ticket=operation.current;
    try { await authApi.logout(); }
    catch { if(ticket===operation.current)setError('Server sign-out could not be confirmed. The session may restore after reload; reconnect and sign out again.'); }
  }
  return <Context.Provider value={{user,loading,error,sessionKey,login,completeLogin,logout}}>{children}</Context.Provider>;
}
export function useAuth() { const value=useContext(Context); if(!value)throw new Error('AuthProvider is required'); return value; }
