"""Start exactly one loopback API and Vite pair; keep logs/PIDs in ignored evidence."""
from pathlib import Path
import json
import os
import shutil
import socket
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'docs/security/evidence/seller-local-2026-11-28'
for port in (8000,5173):
    with socket.socket() as probe:
        assert probe.connect_ex(('127.0.0.1',port))!=0,f'Port {port} already in use; do not start duplicates'
folder.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,VITE_API_BASE_URL='/api/v1')
flags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0
processes={}
for name,args in [('backend',[sys.executable,str(ROOT/'scripts/seller_local_server.py')]),('frontend',[shutil.which('node'),str(ROOT/'node_modules/vite/bin/vite.js'),'--config','vite.config.ts','--host','127.0.0.1','--port','5173','--strictPort'])]:
    with (folder/(name+'.stdout.log')).open('ab') as out,(folder/(name+'.stderr.log')).open('ab') as err:
        process=subprocess.Popen(args,cwd=ROOT,env=env,stdout=out,stderr=err,stdin=subprocess.DEVNULL,creationflags=flags)
    processes[name]=process.pid
(folder/'processes.json').write_text(json.dumps(processes,indent=2),encoding='utf-8')
print(json.dumps(processes))
