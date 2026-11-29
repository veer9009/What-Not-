"""Migration rehearsal in a generated, identity-guarded test schema only."""
import json
from alembic import command
from sqlalchemy import create_engine, text
from conftest import migration_config


def test_0021_upgrade_preserves_submitted_and_draft_records_without_approval(fresh_database_url):
    engine=create_engine(fresh_database_url,hide_parameters=True)
    try:
        command.upgrade(migration_config(fresh_database_url),'0020')
        with engine.begin() as c:
            for i,submitted in ((1,True),(2,False)):
                c.execute(text("INSERT INTO users(id,name,email,phone,password_hash,role) VALUES (:id,'Synthetic migration',:email,:phone,'synthetic-unused','SELLER')"),
                    {'id':i,'email':f'migration{i}@example.com','phone':f'synthetic-migration-{i}'})
                c.execute(text("INSERT INTO seller_businesses(user_id,details,gst,media,availability) VALUES (:id,CAST(:details AS json),'{}','{}','{}')"),
                    {'id':i,'details':json.dumps({'business_name':f'Synthetic {i}','submit_for_review':submitted})})
            before=c.execute(text('SELECT user_id,details,gst,media,availability,created_at,updated_at FROM seller_businesses ORDER BY user_id')).all()
            users=c.execute(text('SELECT * FROM users ORDER BY id')).all()
        command.upgrade(migration_config(fresh_database_url),'0021')
        with engine.connect() as c:
            assert c.execute(text('SELECT user_id,details,gst,media,availability,created_at,updated_at FROM seller_businesses ORDER BY user_id')).all()==before
            assert c.execute(text('SELECT * FROM users ORDER BY id')).all()==users
            assert c.execute(text('SELECT review_status FROM seller_businesses ORDER BY user_id')).scalars().all()==['PENDING_REVIEW','DRAFT']
            assert c.execute(text("SELECT count(*) FROM seller_businesses WHERE review_status='APPROVED' OR reviewer_id IS NOT NULL")).scalar()==0
            assert c.execute(text('SELECT count(*) FROM business_review_events')).scalar()==0
            assert c.execute(text("SELECT column_default FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='orders' AND column_name='business_approval_required'")).scalar()=='true'
    finally:
        engine.dispose()
