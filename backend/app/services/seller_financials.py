from decimal import Decimal
from datetime import datetime,timezone
from sqlalchemy import select
from app.models import Order,SellerProfile
from app.models.payment import OrderPayment
from app.services.seller_business import period_start
from app.services.users import require_user

def collection_totals(rows,now=None):
    periods={p:Decimal('0.00') for p in ('week','month','year','lifetime')}
    confirmed=pending=Decimal('0.00');pending_count=unrecorded=0
    starts={p:period_start(p,now) for p in periods}
    for order,payment in rows:
        amount=Decimal(order.total_amount)
        if payment is None:unrecorded+=1
        elif payment.status=='SELLER_CONFIRMED':
            confirmed+=amount
            for period,start in starts.items():
                if start is None or (payment.confirmed_at and payment.confirmed_at>=start):periods[period]+=amount
        elif order.status not in {'CANCELLED','REJECTED'}:
            pending+=amount;pending_count+=1
    return dict(order_count=len(rows),confirmed_collections=format(confirmed,'.2f'),pending_collections=format(pending,'.2f'),pending_count=pending_count,unrecorded_count=unrecorded,periods={p:format(v,'.2f') for p,v in periods.items()},currency='INR',platform_commission='0.00',refunds_supported=False,scope='PRODUCT_ORDER_COLLECTIONS',timezone='Asia/Kolkata')

def financials(session,actor):
    require_user(session,actor,role='SELLER')
    rows=session.execute(select(Order,OrderPayment).join(SellerProfile,Order.seller_id==SellerProfile.id).outerjoin(OrderPayment,OrderPayment.order_id==Order.id).where(SellerProfile.user_id==actor)).all()
    return collection_totals(rows)
