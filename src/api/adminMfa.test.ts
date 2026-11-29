import { afterEach, expect, it, vi } from 'vitest';
import { authApi } from './auth';
import { getAccessToken, setAccessToken } from './client';
afterEach(()=>{setAccessToken(null);vi.unstubAllGlobals();});
it('does not create a token for an admin challenge', async () => {
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({mfa_required:true,challenge:'challenge',enrollment_required:true}))));
 expect(await authApi.login('admin@example.test','password')).toMatchObject({mfa_required:true});
 expect(getAccessToken()).toBeNull();
});

it('keeps a recovery response restricted until authenticator replacement',async()=>{
 const user={id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'};
 const fetcher=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({recovery_required:true,challenge:'replacement',enrollment_required:true}))).mockResolvedValueOnce(new Response(JSON.stringify({access_token:'verified',token_type:'bearer',expires_in:900,user,recovery_codes:['code']})));
 vi.stubGlobal('fetch',fetcher);
 expect(await authApi.verifyMfa('challenge','recovery','recovery')).toMatchObject({recovery_required:true});expect(getAccessToken()).toBeNull();
 await authApi.confirmMfa('replacement','123456');expect(getAccessToken()).toBe('verified');
 for(const [,options] of fetcher.mock.calls){expect(options.credentials).toBe('include');expect(new Headers(options.headers).get('X-WhatNot-CSRF')).toBe('1');}
});
it('replaces the access token after password change',async()=>{
 const user={id:'1',name:'Buyer',email:'buyer@example.test',role:'BUYER'};
 setAccessToken('old');vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({access_token:'replacement',token_type:'bearer',expires_in:900,user}))));
 await authApi.changePassword('old','new password');expect(getAccessToken()).toBe('replacement');
});

it('revokes a late MFA completion when the session changes',async()=>{
 let finish!:(value:Response)=>void;
 const fetcher=vi.fn((url:string)=>url.endsWith('/auth/mfa/verify')?new Promise<Response>(resolve=>{finish=resolve;}):Promise.resolve(new Response(null,{status:204})));
 vi.stubGlobal('fetch',fetcher);const verifying=authApi.verifyMfa('challenge','123456','totp').catch(error=>error);
 await vi.waitFor(()=>expect(finish).toBeTypeOf('function'));setAccessToken(null);
 finish(new Response(JSON.stringify({access_token:'late',token_type:'bearer',expires_in:900,user:{id:'1',name:'Admin',email:'admin@example.test',role:'ADMIN'}})));
 expect(await verifying).toMatchObject({status:0});expect(getAccessToken()).toBeNull();expect(fetcher.mock.calls.some(([url])=>url.endsWith('/auth/logout'))).toBe(true);
});
