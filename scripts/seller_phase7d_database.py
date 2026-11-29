"""Local-only 0022 -> 0023 backup, actual restore rehearsal and additive upgrade."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, importlib.util, json, sys
from sqlalchemy.engine import URL
from sqlalchemy import create_engine, text
from psycopg import sql
import socket
from alembic import command
import seller_local_database_readiness as safety

EXPECTED_OLD_TABLES = 39
EXPECTED_POST_TABLES = 45
DOCUMENT_TABLES = ('seller_document_profiles','seller_document_heads','seller_documents','document_blob_intents','document_audit_events','manual_gst_reviews')

def assert_document_empty(connection):
    for table in DOCUMENT_TABLES:
        assert connection.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(table))).fetchone()[0] == 0

def save(path,data):path.write_text(json.dumps(data,indent=2,default=str),encoding='utf-8')
def no_local_writers():
    for port in (8000,5173):
        with socket.socket() as probe:
            assert probe.connect_ex(('127.0.0.1',port))!=0,'Application server is active; stop rather than interrupt it'

def prepare():
    no_local_writers()
    url=safety.target();assert safety.revision(url)==[('0022',)]
    migration=safety.BACKEND/'alembic/versions/0023_seller_documents.py'
    columns,before,sequences,states=safety.snapshot(url)
    assert len(columns)==EXPECTED_OLD_TABLES
    from app.core.config import Settings
    assert not Settings().document_security.collection_enabled
    folder=Path.home()/'WhatNot-Local-Backups'/('seller-phase7d-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    assert safety.ROOT not in folder.resolve().parents
    folder.mkdir(parents=True,exist_ok=False)
    path=folder/'verification.json';backup=folder/'whatnot_app_dev_before_0023.dump'
    data=dict(database='whatnot_app_dev',from_revision='0022',to_revision='0023',backup=str(backup),columns=columns,before=before,sequences=sequences,sequence_states=states,migration_sha256=hashlib.sha256(migration.read_bytes()).hexdigest(),gates_passed=False)
    save(path,data)
    safety.tool('pg_dump',url,['--format=custom','--no-owner','--no-acl','--file',backup],readonly=True)
    assert backup.stat().st_size>100
    data['backup_sha256']=hashlib.sha256(backup.read_bytes()).hexdigest()
    import subprocess,shutil
    listing=subprocess.run([shutil.which('pg_restore'),'--list',str(backup)],capture_output=True,timeout=30)
    assert listing.returncode==0 and b'alembic_version' in listing.stdout
    data['archive_readable']=True;save(path,data)
    spec=importlib.util.spec_from_file_location('phase4_restore',safety.BACKEND/'tests/persistence/conftest.py')
    fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
    owned=fixture.isolated_cluster.__wrapped__()
    try:
        cluster=next(owned)
        isolated=URL.create('postgresql+psycopg',username=cluster['user'],password=cluster['password'],host='127.0.0.1',port=cluster['port'],database='postgres')
        assert isolated.port!=5432
        safety.tool('pg_restore',isolated,['--exit-on-error','--single-transaction','--no-owner','--no-acl',backup])
        assert safety.revision(isolated)==[('0022',)]
        assert safety.snapshot(isolated,columns,sequences)[1::2]==(before,states)
        data['restore_verified']=True;save(path,data)
        command.upgrade(safety.alembic_config(isolated),'0023')
        assert safety.revision(isolated)==[('0023',)]
        assert safety.snapshot(isolated,columns,sequences)[1::2]==(before,states)
        with safety.connect(isolated) as connection:
            assert_document_empty(connection)
            assert len(safety.snapshot(isolated)[0])==EXPECTED_POST_TABLES
        data['isolated_migration_verified']=True
        with safety.connect(isolated) as connection:
            assert_document_empty(connection)
    finally:owned.close()
    assert safety.snapshot(url,columns,sequences)[1::2]==(before,states)
    data['gates_passed']=True;save(path,data)
    print(json.dumps(dict(report=str(path),backup=str(backup),gates='PASSED',counts={k:v['count'] for k,v in before.items()})))

def locked_snapshot(raw,columns,sequences):
    result={}
    for table,names in columns.items():
        rows=raw.execute(sql.SQL('SELECT {} FROM public.{}').format(sql.SQL(',').join(map(sql.Identifier,names)),sql.Identifier(table))).fetchall()
        encoded=sorted(json.dumps(row,default=str,sort_keys=True) for row in rows)
        result[table]={'count':len(rows),'sha256':hashlib.sha256('\n'.join(encoded).encode()).hexdigest()}
    states={name:raw.execute(sql.SQL('SELECT last_value,is_called FROM public.{}').format(sql.Identifier(name))).fetchone() for name in sequences}
    return result,json.loads(json.dumps(states))

def apply(path):
    no_local_writers()
    data=json.loads(path.read_text(encoding='utf-8'));url=safety.target()
    from app.core.config import Settings
    assert not Settings().document_security.collection_enabled
    assert path.resolve().parent.name.startswith('seller-phase7d-')
    assert data['gates_passed'] and data['restore_verified'] and data['isolated_migration_verified']
    assert hashlib.sha256(Path(data['backup']).read_bytes()).hexdigest()==data['backup_sha256']
    assert hashlib.sha256((safety.BACKEND/'alembic/versions/0023_seller_documents.py').read_bytes()).hexdigest()==data['migration_sha256']
    engine=create_engine(url,hide_parameters=True,connect_args={'options':'-c TimeZone=UTC -c statement_timeout=30000 -c lock_timeout=5000'})
    try:
        with engine.begin() as connection:
            raw=connection.connection.driver_connection
            assert raw.execute('SELECT current_database(),host(inet_server_addr()),inet_server_port()').fetchone()==('whatnot_app_dev','127.0.0.1',5432)
            tables=sorted(set(data['columns'])|{'alembic_version'})
            raw.execute(sql.SQL('LOCK TABLE {} IN ACCESS EXCLUSIVE MODE').format(sql.SQL(',').join(sql.Identifier('public',name) for name in tables)))
            assert raw.execute('SELECT version_num FROM public.alembic_version').fetchall()==[('0022',)]
            assert locked_snapshot(raw,data['columns'],data['sequences'])==(data['before'],data['sequence_states'])
            config=safety.alembic_config(url);config.attributes['connection']=connection
            command.upgrade(config,'0023')
            assert raw.execute('SELECT version_num FROM public.alembic_version').fetchall()==[('0023',)]
            assert locked_snapshot(raw,data['columns'],data['sequences'])==(data['before'],data['sequence_states'])
            assert_document_empty(raw)
            assert len(data['columns'])==EXPECTED_OLD_TABLES
    finally:engine.dispose()
    data.update(local_migrated=True,existing_records_preserved=True,final_revision='0023');save(path,data)
    print(json.dumps(dict(local_migrated=True,existing_records_preserved=True,revision='0023',report=str(path))))

if __name__=='__main__':
    try:prepare() if sys.argv[1]=='prepare' else apply(Path(sys.argv[2]))
    except BaseException as error:
        print(json.dumps(dict(STOP='Migration safety gate failed; private details suppressed',type=type(error).__name__)))
        sys.exit(1)
