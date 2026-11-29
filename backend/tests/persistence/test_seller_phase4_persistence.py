from uuid import uuid4
from app.models import User
from test_authentication import auth_client
from test_authorization import bearer

def test_platform_feedback_private_upsert_ownership_and_admin_access(auth_client,db,records):
    a=records['seller_user'];suffix=uuid4().hex[:24]
    b=User(name='Synthetic B',email=f'b-{suffix}@example.com',phone='b-'+suffix,role='SELLER',password_hash='unused-synthetic',is_active=True)
    admin=User(name='Synthetic reviewer',email=f'a-{suffix}@example.com',phone='a-'+suffix,role='ADMIN',password_hash='unused-synthetic',is_active=True)
    db.add_all([b,admin]);db.flush()
    path='/api/v1/sellers/me/business/platform-feedback'
    ha,hb= bearer(a.id),bearer(b.id)
    assert auth_client.get(path,headers=ha).json() is None
    result=auth_client.put(path,headers=ha,json={'rating':4,'comment':'Synthetic platform feedback'})
    assert result.status_code==200 and result.json()['rating']==4
    assert auth_client.get(path,headers=hb).json() is None
    assert auth_client.put(path,headers=hb,json={'rating':5,'user_id':a.id}).status_code==422
    assert auth_client.put(path,headers=ha,json={'rating':0}).status_code==422
    assert auth_client.put(path,headers=ha,json={'rating':True}).status_code==422
    assert auth_client.put(path,headers=ha,json={'rating':3,'comment':'Updated synthetic feedback'}).status_code==200
    assert auth_client.get(path,headers=ha).json()['rating']==3
    assert auth_client.get(path+'/review',headers=ha).status_code==403
    from synthetic_admin_mfa import synthetic_admin_session
    review=auth_client.get(path+'/review',headers=synthetic_admin_session(auth_client,db,admin))
    assert review.status_code==200 and any(row['user_id']==str(a.id) for row in review.json())
    assert auth_client.put(path,headers=bearer(records['buyer'].id),json={'rating':5}).status_code==403

def test_registered_account_contact_is_private_and_matches_authentication(auth_client,db,records):
    seller=records['seller_user'];path='/api/v1/sellers/me/business/account'
    data=auth_client.get(path,headers=bearer(seller.id)).json()
    assert data['email']==seller.email and data['phone']==seller.phone
    assert data['email_verified']==(seller.email_verified_at is not None)
    assert auth_client.get(path,headers=bearer(records['buyer'].id)).status_code==403
    assert auth_client.get(path).status_code==401
