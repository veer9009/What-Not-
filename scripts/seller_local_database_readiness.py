"""Owner-authorized local-only backup/restore rehearsal and guarded 0015->0019 upgrade.

Run from backend. Never prints connection credentials or application records.
The external backup/report is retained; the temporary restore cluster is disposable.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import socket

ROOT=Path(__file__).resolve().parents[1]
BACKEND=ROOT/'backend'
sys.path.insert(0,str(BACKEND))
from app.core.config import Settings
from sqlalchemy.engine import make_url, URL
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
import psycopg
from psycopg import sql

def target():
    settings=Settings()
    url=make_url(settings.database_url.get_secret_value())
    assert settings.environment=='development'
    assert url.drivername=='postgresql+psycopg' and url.host in {'localhost','127.0.0.1','::1'}
    assert (url.port or 5432)==5432 and url.database=='whatnot_app_dev' and not url.query
    assert not settings.prepaid_upi_enabled and settings.email_provider=='disabled' and not settings.recovery_delivery_enabled
    assert settings.image_storage=='local' and settings.gst_provider=='disabled'
    return url.set(host='127.0.0.1')

def connect(url,readonly=True):
    connection=psycopg.connect(host=url.host,port=url.port,dbname=url.database,user=url.username,password=url.password,
        connect_timeout=5,options='-c TimeZone=UTC -c statement_timeout=30000 -c lock_timeout=5000'+(' -c default_transaction_read_only=on' if readonly else ''))
    assert connection.execute('SELECT current_database(),host(inet_server_addr()),inet_server_port()').fetchone()==(url.database,'127.0.0.1',url.port)
    connection.commit()  # Identity SELECT must finish before a repeatable-read snapshot begins.
    return connection

def revision(url):
    with connect(url) as connection:return connection.execute('SELECT version_num FROM public.alembic_version').fetchall()

def snapshot(url,columns=None,sequences=None):
    with connect(url) as connection:
        connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
        if columns is None:
            columns={}
            for table,column in connection.execute("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='public' AND table_name<>'alembic_version' ORDER BY table_name,ordinal_position"):
                columns.setdefault(table,[]).append(column)
        result={}
        for table,names in columns.items():
            query=sql.SQL('SELECT {} FROM public.{}').format(sql.SQL(',').join(map(sql.Identifier,names)),sql.Identifier(table))
            rows=sorted(json.dumps(row,default=str,sort_keys=True) for row in connection.execute(query))
            result[table]={'count':len(rows),'sha256':hashlib.sha256('\n'.join(rows).encode()).hexdigest()}
        if sequences is None:sequences=[row[0] for row in connection.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='public' ORDER BY sequencename")]
        states={name:connection.execute(sql.SQL('SELECT last_value,is_called FROM public.{}').format(sql.Identifier(name))).fetchone() for name in sequences}
        return columns,result,sequences,json.loads(json.dumps(states))

def alembic_config(url):
    config=Config(str(BACKEND/'alembic.ini'));config.set_main_option('script_location',str(BACKEND/'alembic'));config.attributes['database_url']=url
    return config

def migration_files():
    config=alembic_config(target());directory=ScriptDirectory.from_config(config)
    assert directory.get_heads()==['0019']
    assert [(r.revision,r.down_revision) for r in directory.iterate_revisions('0019','0015')]==[('0019','0018'),('0018','0017'),('0017','0016'),('0016','0015')]
    return {Path(r.path).name:hashlib.sha256(Path(r.path).read_bytes()).hexdigest() for r in directory.iterate_revisions('0019','0015')}

def tool(binary,url,args,readonly=False):
    executable=shutil.which(binary);assert executable,'PostgreSQL utility unavailable'
    env=dict(os.environ,PGPASSWORD=url.password or '',PGOPTIONS='-c default_transaction_read_only=on' if readonly else '')
    env.pop('PGSERVICE',None);env.pop('PGSERVICEFILE',None)
    result=subprocess.run([executable,'-h',url.host,'-p',str(url.port),'-U',url.username,'-d',url.database,*map(str,args)],env=env,capture_output=True,timeout=180,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    assert result.returncode==0,f'{binary} failed; credentials and private output suppressed'
    return result.stdout

def compatibility(url):
    spec=importlib.util.spec_from_file_location('seller_catalog_migration',BACKEND/'alembic/versions/0017_seller_catalog.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with connect(url) as connection:
        assert connection.execute('SELECT count(*) FROM products WHERE delivery_radius_km NOT BETWEEN 1 AND 50').fetchone()[0]==0
        for domain,category in connection.execute('SELECT DISTINCT domain,category FROM creative_listings'):
            assert category in (module.CREATIVE if domain=='CREATIVE' else module.PROFESSIONAL if domain=='PROFESSIONAL' else ())
        assert connection.execute("SELECT count(*) FROM pg_constraint WHERE connamespace='public'::regnamespace AND NOT convalidated").fetchone()[0]==0

def save(path,report):path.write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')

def prepare():
    url=target();assert revision(url)==[('0015',)]
    for port in (8000,5173):
        with socket.socket() as probe:assert probe.connect_ex(('127.0.0.1',port))!=0,'Application port active; quiesce before backup'
    compatibility(url)
    parent=Path.home()/'WhatNot-Local-Backups'
    folder=parent/('seller-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    assert ROOT not in folder.resolve().parents
    folder.mkdir(parents=True,exist_ok=False)
    path=folder/'verification.json';backup=folder/'whatnot_app_dev_before_0019.dump'
    columns,before,sequences,states=snapshot(url)
    report={'database':'whatnot_app_dev','host':'127.0.0.1','port':5432,'from_revision':'0015','to_revision':'0019',
        'backup':str(backup),'migration_files':migration_files(),'columns':columns,'before':before,'sequences':sequences,'sequence_states':states,
        'backup_restored':False,'restore_migration_rehearsal':False,'local_application_migrated':False}
    save(path,report)
    tool('pg_dump',url,['--format=custom','--no-owner','--no-acl','--file',backup],readonly=True)
    assert backup.stat().st_size>100
    report['backup_sha256']=hashlib.sha256(backup.read_bytes()).hexdigest()
    listing=subprocess.run([shutil.which('pg_restore'),'--list',str(backup)],capture_output=True,timeout=30)
    assert listing.returncode==0 and b'alembic_version' in listing.stdout
    report['archive_readable']=True;save(path,report)
    print(json.dumps({'backup':str(backup),'archive_readable':True,'restore_rehearsal':'starting'}),flush=True)
    spec=importlib.util.spec_from_file_location('seller_restore_cluster',BACKEND/'tests/persistence/conftest.py')
    fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
    owned=fixtures.isolated_cluster.__wrapped__()
    try:
        cluster=next(owned)
        restore=URL.create('postgresql+psycopg',username=cluster['user'],password=cluster['password'],host='127.0.0.1',port=cluster['port'],database='postgres')
        assert restore.port!=5432 and restore.database!='whatnot_app_dev'
        tool('pg_restore',restore,['--exit-on-error','--single-transaction','--no-owner','--no-acl',backup])
        assert revision(restore)==[('0015',)]
        assert snapshot(restore,columns,sequences)[1::2]==(before,states)
        report['backup_restored']=True;save(path,report)
        command.upgrade(alembic_config(restore),'0019')
        assert revision(restore)==[('0019',)]
        assert snapshot(restore,columns,sequences)[1::2]==(before,states)
        compatibility(restore)
        report['restore_migration_rehearsal']=True;save(path,report)
    finally:owned.close()
    assert snapshot(url,columns,sequences)[1::2]==(before,states)
    report['all_pre_migration_gates_passed']=True;save(path,report)
    print(json.dumps({'verification_report':str(path),'backup_restored':True,'restore_migration_rehearsal':True,'pre_migration_gates':'PASSED','counts':{t:v['count'] for t,v in before.items()}}),flush=True)

def apply(path):
    report=json.loads(path.read_text(encoding='utf-8'));url=target()
    assert report.get('all_pre_migration_gates_passed') and report['backup_restored'] and report['restore_migration_rehearsal']
    assert not report['local_application_migrated']
    assert report['migration_files']==migration_files()
    assert hashlib.sha256(Path(report['backup']).read_bytes()).hexdigest()==report['backup_sha256']
    assert revision(url)==[('0015',)]
    assert snapshot(url,report['columns'],report['sequences'])[1::2]==(report['before'],report['sequence_states'])
    compatibility(url)
    command.upgrade(alembic_config(url),'0019')
    assert revision(url)==[('0019',)]
    after=snapshot(url,report['columns'],report['sequences'])
    assert after[1]==report['before'] and after[3]==report['sequence_states']
    compatibility(url)
    with connect(url) as connection:
        for table in ('seller_businesses','seller_bookings','product_reviews'):
            assert connection.execute(sql.SQL('SELECT count(*) FROM public.{}').format(sql.Identifier(table))).fetchone()[0]==0
        assert connection.execute('SELECT count(*) FROM products WHERE is_archived').fetchone()[0]==0
        assert connection.execute('SELECT count(*) FROM creative_listings WHERE is_archived').fetchone()[0]==0
    report.update(local_application_migrated=True,final_revision='0019',existing_rows_and_sequences_preserved=True,after=after[1])
    save(path,report)
    print(json.dumps({'local_application_migrated':True,'revision':'0019','existing_rows_and_sequences_preserved':True,'report':str(path)}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','apply']);parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    try:
        prepare() if args.mode=='prepare' else apply(args.report)
    except Exception as error:
        print(json.dumps({'STOP':'safety/verification gate failed','error_type':type(error).__name__,'message':str(error) if isinstance(error,AssertionError) else 'Private details suppressed'}),flush=True)
        sys.exit(1)
