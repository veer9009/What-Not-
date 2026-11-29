"""Real additive migration and metadata constraints in an isolated schema."""
import pytest
from alembic import command
from sqlalchemy import create_engine,text,inspect
from sqlalchemy.exc import DBAPIError
from conftest import migration_config

TABLES=('seller_document_profiles','seller_document_heads','seller_documents','document_blob_intents','document_audit_events','manual_gst_reviews')

def test_0023_preserves_existing_records_and_sequence_and_creates_no_evidence(fresh_database_url):
 engine=create_engine(fresh_database_url,hide_parameters=True)
 try:
  command.upgrade(migration_config(fresh_database_url),'0022')
  with engine.begin() as c:
   c.execute(text("INSERT INTO users(name,email,phone,password_hash,role) VALUES ('Synthetic owner','synthetic-migration@example.test','synthetic-only','unused','SELLER')"))
   users=c.execute(text('SELECT * FROM users')).all()
   sequence=c.execute(text('SELECT last_value,is_called FROM users_id_seq')).one()
   tables=set(inspect(c).get_table_names())
  command.upgrade(migration_config(fresh_database_url),'0023')
  with engine.connect() as c:
   assert c.execute(text('SELECT * FROM users')).all()==users
   assert c.execute(text('SELECT last_value,is_called FROM users_id_seq')).one()==sequence
   assert set(inspect(c).get_table_names())-tables==set(TABLES)
   for table in TABLES:assert c.execute(text('SELECT count(*) FROM '+table)).scalar()==0
   assert {'uq_document_current','ix_document_owner_state'} <= {i['name'] for i in inspect(c).get_indexes('seller_documents')}
   assert len(inspect(c).get_check_constraints('seller_documents'))>=10
   assert len(inspect(c).get_foreign_keys('seller_documents'))==2
   c.execute(text("INSERT INTO document_audit_events(owner_id,action,outcome) SELECT id,'SYNTHETIC','SUCCESS' FROM users"))
   for operation in ('UPDATE document_audit_events SET outcome=outcome','DELETE FROM document_audit_events','TRUNCATE document_audit_events'):
    with pytest.raises(DBAPIError),c.begin_nested():c.execute(text(operation))
 finally:engine.dispose()
