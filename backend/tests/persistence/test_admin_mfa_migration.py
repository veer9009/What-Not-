import pytest
from sqlalchemy.exc import DBAPIError
from alembic import command
from sqlalchemy import create_engine,text
from conftest import migration_config

def test_0022_preserves_existing_accounts_sessions_and_never_enrolls_admins(fresh_database_url):
    engine=create_engine(fresh_database_url,hide_parameters=True)
    try:
        command.upgrade(migration_config(fresh_database_url),'0021')
        with engine.begin() as c:
            c.execute(text("INSERT INTO users(id,name,email,phone,password_hash,role) VALUES (1,'Synthetic admin','migration-admin@example.com','synthetic-admin','unused','ADMIN')"))
            c.execute(text("INSERT INTO auth_sessions(id,user_id,role,created_at,expires_at) VALUES ('0123456789abcdef0123456789abcdef',1,'ADMIN',now(),now()+interval '15 minutes')"))
            users=c.execute(text('SELECT * FROM users')).all();sessions=c.execute(text('SELECT * FROM auth_sessions')).all()
        command.upgrade(migration_config(fresh_database_url),'0022')
        with engine.connect() as c:
            assert c.execute(text('SELECT * FROM users')).all()==users
            assert c.execute(text('SELECT id,user_id,role,created_at,expires_at,revoked_at FROM auth_sessions')).all()==sessions
            assert c.execute(text('SELECT count(*) FROM auth_sessions WHERE mfa_verified_at IS NOT NULL OR primary_authenticated_at IS NOT NULL')).scalar()==0
            with pytest.raises(DBAPIError),c.begin_nested():
                c.execute(text("UPDATE auth_sessions SET primary_authenticated_at=now(),mfa_verified_at=now(),mfa_generation='synthetic-generation'"))
            for table in ('admin_mfa_credentials','admin_mfa_challenges','admin_mfa_recovery_codes'):
                assert c.execute(text('SELECT count(*) FROM '+table)).scalar()==0
    finally:engine.dispose()
