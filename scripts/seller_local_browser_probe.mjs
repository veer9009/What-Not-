// Browser diagnostics only: fresh profiles, loopback debugger, no sandbox bypass.
import {spawn} from 'node:child_process';
import {mkdtemp,readFile,mkdir,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
const folder='docs/security/evidence/seller-local-2026-11-28';await mkdir(folder,{recursive:true});
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const results=[];
for(const [name,path] of [['edge','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'],['chrome','C:/Program Files/Google/Chrome/Application/chrome.exe']]){
 const profile=await mkdtemp(join(tmpdir(),'whatnot-local-'+name+'-'));
 let stderr='',exit=null,error=null;
 const browser=spawn(path,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0',`--user-data-dir=${profile}`,'about:blank'],{windowsHide:true,stdio:['ignore','ignore','pipe']});
 browser.stderr.on('data',b=>stderr+=b.toString());browser.on('error',e=>error=e.code);browser.on('exit',(code,signal)=>exit={code,signal});
 let port,success=false,reason;
 try{
  for(let i=0;i<150&&!exit&&!error;i++){try{port=Number((await readFile(join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0]);if(port)break;}catch{}await pause(100);}
  if(!port)throw Error('No debugger port published');
  const targets=await(await fetch(`http://127.0.0.1:${port}/json/list`,{signal:AbortSignal.timeout(5000)})).json();
  const socket=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('WebSocket open timeout')),5000);socket.onopen=()=>{clearTimeout(timer);resolve();};socket.onerror=()=>reject(Error('WebSocket connection failed'));});
  const reply=new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('Page.enable timeout')),5000);socket.onmessage=e=>{const m=JSON.parse(e.data);if(m.id===1){clearTimeout(timer);m.error?reject(Error(m.error.message)):resolve(m.result);}};socket.onclose=()=>reject(Error('Debugging connection closed'));});
  socket.send(JSON.stringify({id:1,method:'Page.enable'}));await reply;success=true;socket.close();
 }catch(e){reason=e.message;}
 browser.kill();await pause(300);
 const result={browser:name,success,reason,exit,error,stderr:stderr.slice(-4000),profile};results.push(result);console.log(JSON.stringify(result));
}
await writeFile(join(folder,'browser-probe.json'),JSON.stringify(results,null,2));
