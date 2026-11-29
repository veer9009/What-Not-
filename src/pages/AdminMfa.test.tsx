import { getAccessToken, setAccessToken, refreshSession } from '../api/client';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { AdminMfa } from './AdminMfa';
import { authApi } from '../api/auth';
it('offers operator-authorized enrollment and renders its QR locally',async()=>{
 vi.spyOn(authApi,'enrollMfa').mockResolvedValue({setup_uri:'otpauth://totp/test?secret=TEST',expires_in:300});
 render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:true}} onCancel={()=>{}} onComplete={async()=>{}}/>);
 expect(screen.getByText(/Initial enrollment requires authorization/i)).toBeInTheDocument();
 await userEvent.click(screen.getByRole('button',{name:/start enrollment/i}));
 expect(await screen.findByRole('img',{name:/authenticator qr/i})).toBeInTheDocument();
 expect(localStorage.length).toBe(0);expect(sessionStorage.length).toBe(0);
});

it('shows recovery codes only after enrollment confirmation',async()=>{
 vi.spyOn(authApi,'enrollMfa').mockResolvedValue({setup_uri:'otpauth://totp/test?secret=TEST',expires_in:300});
 vi.spyOn(authApi,'confirmMfa').mockResolvedValue({access_token:'token',token_type:'bearer',expires_in:900,user:{id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'} as never,recovery_codes:['recovery-code']});
 const complete=vi.fn(async()=>{});
 render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:true}} onCancel={()=>{}} onComplete={complete}/>);
 await userEvent.click(screen.getByRole('button',{name:/start enrollment/i}));
 await userEvent.type(await screen.findByLabelText('Authenticator code'),'123456');
 await userEvent.click(screen.getByRole('button',{name:'Verify'}));
 expect(await screen.findByText('recovery-code')).toBeInTheDocument();expect(complete).not.toHaveBeenCalled();
 await userEvent.click(screen.getByRole('button',{name:'Continue'}));expect(screen.queryByText('recovery-code')).not.toBeInTheDocument();expect(complete).toHaveBeenCalledOnce();
});
it('sends a recovery proof to replacement enrollment without completing sign-in',async()=>{
 vi.spyOn(authApi,'verifyMfa').mockResolvedValue({recovery_required:true,challenge:'replacement',enrollment_required:true});
 const complete=vi.fn(async()=>{});
 render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:false}} onCancel={()=>{}} onComplete={complete}/>);
 await userEvent.selectOptions(screen.getByLabelText('Verification method'),'recovery');
 await userEvent.type(screen.getByLabelText('Recovery code'),'recovery');await userEvent.click(screen.getByRole('button',{name:'Verify'}));
 expect(await screen.findByText(/replace your authenticator/i)).toBeInTheDocument();expect(complete).not.toHaveBeenCalled();
});

it('shows the enrollment request to the operator and removes it when setup begins',async()=>{
 vi.spyOn(authApi,'enrollMfa').mockResolvedValue({setup_uri:'otpauth://totp/test?secret=JBSWY3DPEHPK3PXP&issuer=WhatNot',expires_in:300});
 render(<AdminMfa initial={{mfa_required:true,challenge:'operator-request-code',enrollment_required:true}} onCancel={()=>{}} onComplete={async()=>{}}/>);
 expect(screen.getByText('operator-request-code')).toBeInTheDocument();
 expect(screen.getByText(/secure channel/i)).toBeInTheDocument();
 await userEvent.click(screen.getByRole('button',{name:/start enrollment/i}));
 expect(screen.queryByText('operator-request-code')).not.toBeInTheDocument();
 expect(await screen.findByText('JBSWY3DPEHPK3PXP')).toBeInTheDocument();
 expect(localStorage.length).toBe(0);expect(sessionStorage.length).toBe(0);
});

it('revokes an issued login session when cancelled during account completion',async()=>{
 const fetcher=vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response(null,{status:204}));
 vi.spyOn(authApi,'verifyMfa').mockImplementation(async()=>{setAccessToken('synthetic-pending-token');return {access_token:'synthetic-pending-token',token_type:'bearer',expires_in:900,user:{id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'}};});
 let finish!:()=>void;const completion=new Promise<void>(resolve=>{finish=resolve;});const complete=vi.fn(()=>completion);
 const view=render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:false}} onCancel={()=>{}} onComplete={complete}/>);
 await userEvent.type(screen.getByLabelText('Authenticator code'),'123456');await userEvent.click(screen.getByRole('button',{name:'Verify'}));
 await waitFor(()=>expect(complete).toHaveBeenCalled());
 await userEvent.click(screen.getByRole('button',{name:'Cancel'}));
 expect(getAccessToken()).toBeNull();
 await waitFor(()=>expect(fetcher.mock.calls.some(([url])=>String(url).endsWith('/auth/logout'))).toBe(true));
 finish();view.unmount();fetcher.mockRestore();
});
it('revokes an issued login session if its screen unmounts before handoff',async()=>{
 const fetcher=vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response(null,{status:204}));
 vi.spyOn(authApi,'verifyMfa').mockImplementation(async()=>{setAccessToken('synthetic-unmounted-token');return {access_token:'synthetic-unmounted-token',token_type:'bearer',expires_in:900,user:{id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'}};});
 let finish!:()=>void;const completion=new Promise<void>(resolve=>{finish=resolve;});const complete=vi.fn(()=>completion);
 const view=render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:false}} onCancel={()=>{}} onComplete={complete}/>);
 await userEvent.type(screen.getByLabelText('Authenticator code'),'123456');await userEvent.click(screen.getByRole('button',{name:'Verify'}));
 await waitFor(()=>expect(complete).toHaveBeenCalled());view.unmount();
 expect(getAccessToken()).toBeNull();
 await waitFor(()=>expect(fetcher.mock.calls.some(([url])=>String(url).endsWith('/auth/logout'))).toBe(true));
 finish();fetcher.mockRestore();
});

it('revokes an unaccepted enrollment family after automatic bearer refresh',async()=>{
 const user={id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'} as const;
 const fetcher=vi.spyOn(globalThis,'fetch').mockImplementation(async url=>String(url).endsWith('/auth/refresh')?new Response(JSON.stringify({access_token:'synthetic-refreshed-token',token_type:'bearer',expires_in:30,user}),{status:200,headers:{'Content-Type':'application/json'}}):new Response(null,{status:204}));
 vi.spyOn(authApi,'enrollMfa').mockResolvedValue({setup_uri:'otpauth://totp/test?secret=TEST',expires_in:300});
 vi.spyOn(authApi,'confirmMfa').mockImplementation(async()=>{setAccessToken('synthetic-enrollment-token');return {access_token:'synthetic-enrollment-token',token_type:'bearer',expires_in:900,user,recovery_codes:['synthetic-code']};});
 const view=render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:true}} onCancel={()=>{}} onComplete={async()=>{}}/>);
 await userEvent.click(screen.getByRole('button',{name:/start enrollment/i}));await userEvent.type(await screen.findByLabelText('Authenticator code'),'123456');await userEvent.click(screen.getByRole('button',{name:'Verify'}));await screen.findByText('synthetic-code');
 await refreshSession();expect(getAccessToken()).toBe('synthetic-refreshed-token');view.unmount();expect(getAccessToken()).toBeNull();await waitFor(()=>expect(fetcher.mock.calls.some(([url])=>String(url).endsWith('/auth/logout'))).toBe(true));fetcher.mockRestore();
});

it('does not revoke a different authentication operation on stale screen cleanup',async()=>{
 const fetcher=vi.spyOn(globalThis,'fetch').mockResolvedValue(new Response(null,{status:204}));
 vi.spyOn(authApi,'verifyMfa').mockImplementation(async()=>{setAccessToken('synthetic-pending');return {access_token:'synthetic-pending',token_type:'bearer',expires_in:900,user:{id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'}};});
 let finish!:()=>void;const complete=vi.fn(()=>new Promise<void>(resolve=>{finish=resolve;}));
 const view=render(<AdminMfa initial={{mfa_required:true,challenge:'opaque',enrollment_required:false}} onCancel={()=>{}} onComplete={complete}/>);
 await userEvent.type(screen.getByLabelText('Authenticator code'),'123456');await userEvent.click(screen.getByRole('button',{name:'Verify'}));await waitFor(()=>expect(complete).toHaveBeenCalled());
 setAccessToken('synthetic-different-operation');view.unmount();expect(getAccessToken()).toBe('synthetic-different-operation');expect(fetcher.mock.calls.some(([url])=>String(url).endsWith('/auth/logout'))).toBe(false);finish();fetcher.mockRestore();
});
