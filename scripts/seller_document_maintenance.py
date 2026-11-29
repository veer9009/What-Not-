"""Local guarded document maintenance; dry-run by default, one bounded page.

Persist next_offset and continue until null. Do not restart at zero each batch.
No real document collection or cloud storage operation is authorized here.
"""
import argparse
import json
import sys
from pathlib import Path

def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument('--confirm-database', required=True)
    result.add_argument('--apply', action='store_true')
    result.add_argument('--limit', type=int, default=20)
    result.add_argument('--offset', type=int, default=0)
    return result

def validate_target(settings, url, confirmation):
    if (url.get_backend_name() != 'postgresql' or url.host not in {'localhost','127.0.0.1','::1'}
            or (url.port or 5432) != 5432 or url.database != 'whatnot_app_dev'
            or url.query or confirmation != 'whatnot_app_dev'
            or settings.environment != 'development' or settings.prepaid_upi_enabled
            or settings.email_provider != 'disabled' or settings.recovery_delivery_enabled
            or settings.gst_provider != 'disabled' or settings.image_storage != 'local'
            or settings.document_security.storage != 'local' or not settings.document_security.ready()):
        raise ValueError('Approved local target, disabled providers and explicit document policy required')

def run_batch(coordinator, args):
    if not 1 <= args.limit <= 100 or not 0 <= args.offset <= 1000000:
        raise ValueError('Invalid bounded maintenance page')
    result = coordinator.cleanup(apply=args.apply, limit=args.limit, offset=args.offset)
    return {key: result[key] for key in ('dry_run','count','next_offset')}

def main():
    from sqlalchemy.engine import make_url
    from sqlalchemy import create_engine,text
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
    from app.core.config import Settings
    from app.services.seller_documents import DocumentCoordinator
    args=parser().parse_args();settings=Settings();url=make_url(settings.database_url.get_secret_value())
    validate_target(settings,url,args.confirm_database)
    engine=create_engine(url,hide_parameters=True,connect_args={'options':'-c lock_timeout=5000 -c statement_timeout=15000'})
    try:
        with engine.connect() as connection:
            assert connection.execute(text('SELECT current_database(),host(inet_server_addr()),inet_server_port()')).one()==('whatnot_app_dev','127.0.0.1',5432)
        print(json.dumps(run_batch(DocumentCoordinator(engine,settings),args)))
    finally:engine.dispose()

if __name__=='__main__':main()
