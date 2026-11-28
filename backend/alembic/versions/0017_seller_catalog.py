"""Extend seller catalog without renaming legacy categories or deleting history."""
from alembic import op
import sqlalchemy as sa
revision='0017'
down_revision='0016'
branch_labels=None
depends_on=None

# Frozen category values: do not import application constants into migrations.
CREATIVE=('Video Editing','Travel Video Editing','Influencer Reel Editing','VFX','Photography','Videography','Graphic Design','Animation and VFX','Fashion Design','Logo and Branding Design','Advertisement Production','Promotional Video Production','Digital Marketing','Photography and Videography','Photo Editing','Decor Services','Other Services')
PROFESSIONAL=('Website Development','Mobile Application Development','Custom Software Development','Portfolio Development','E-commerce Development','CRM and ERP Solutions','AI and Automation','Cloud and DevOps','Software Maintenance','IT Consulting','Cybersecurity Services','API Development and Integration','Custom Application Development','Portfolio Website Development')
def upgrade():
    for table in ('products','creative_listings'):
        op.add_column(table,sa.Column('category_description',sa.String(1000),nullable=True))
        op.add_column(table,sa.Column('is_archived',sa.Boolean(),server_default=sa.false(),nullable=False))
    op.drop_constraint(op.f('ck_products_delivery_radius_km'),'products',type_='check')
    op.create_check_constraint('delivery_radius_km','products','delivery_radius_km BETWEEN 1 AND 50')
    op.drop_constraint(op.f('ck_creative_listings_category'),'creative_listings',type_='check')
    def quoted(values):return ','.join("'"+v.replace("'","''")+"'" for v in values)
    op.create_check_constraint('category','creative_listings',"(domain='CREATIVE' AND category IN ({})) OR (domain='PROFESSIONAL' AND category IN ({}))".format(quoted(CREATIVE),quoted(PROFESSIONAL)))
def downgrade():
    raise RuntimeError('Catalog history requires an explicit reviewed restore; automatic downgrade is disabled')
