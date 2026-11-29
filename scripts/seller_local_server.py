"""Loopback seller readiness server using the migrated local application database.

Only process-local admission for three clearly synthetic accounts is added.
Existing .env, beta admission, RBAC, CSRF and other users are preserved.
"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.core.config import Settings
from app.main import create_app
from sqlalchemy.engine import make_url
import psycopg
import uvicorn

settings=Settings()
url=make_url(settings.database_url.get_secret_value())
assert settings.environment=='development' and url.host in {'127.0.0.1','localhost','::1'} and (url.port or 5432)==5432 and url.database=='whatnot_app_dev' and not url.query
assert settings.email_provider=='disabled' and not settings.recovery_delivery_enabled and not settings.prepaid_upi_enabled
assert settings.gst_provider=='disabled' and settings.image_storage=='local'
with psycopg.connect(host='127.0.0.1',port=5432,dbname=url.database,user=url.username,password=url.password,options='-c default_transaction_read_only=on',connect_timeout=5) as connection:
    assert connection.execute('SELECT current_database(),host(inet_server_addr()),inet_server_port()').fetchone()==('whatnot_app_dev','127.0.0.1',5432)
    from app.db.schema import EXPECTED_REVISION
    assert connection.execute('SELECT version_num FROM alembic_version').fetchall()==[(EXPECTED_REVISION,)]
if not settings.seller_only_beta_enabled:
    settings.beta_allowed_emails=sorted(set(settings.beta_allowed_emails)|{'seller-local-20261128@example.com','buyer-local-20261128@example.com','seller-browser-20261128@example.com'})
settings.cors_origins=sorted(set(settings.cors_origins)|{'http://127.0.0.1:5173','http://localhost:5173'})
app=create_app(settings)
if __name__=='__main__':
    uvicorn.run(app,host='127.0.0.1',port=8000,access_log=False,log_level='warning')
