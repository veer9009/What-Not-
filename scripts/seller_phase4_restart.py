from pathlib import Path
import json,os,socket,subprocess,sys
root=Path(__file__).resolve().parents[1]
with socket.socket() as probe:
    assert probe.connect_ex(('127.0.0.1',8000))!=0,'Backend port still in use; do not start duplicate'
folder=root/'docs/security/evidence/seller-local-2026-11-28'
with (folder/'backend.stdout.log').open('ab') as out,(folder/'backend.stderr.log').open('ab') as err:
    process=subprocess.Popen([sys.executable,str(root/'scripts/seller_local_server.py')],cwd=root,stdout=out,stderr=err,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
path=folder/'processes.json';data=json.loads(path.read_text());data['backend']=process.pid;path.write_text(json.dumps(data,indent=2))
print(json.dumps(dict(local_backend_started=process.pid,frontend_preserved=data.get('frontend'))))
