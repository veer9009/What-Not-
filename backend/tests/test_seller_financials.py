from datetime import datetime,timezone
from decimal import Decimal
from types import SimpleNamespace as Row
from app.services.seller_financials import collection_totals

def test_confirmed_pending_cancelled_and_unrecorded_are_distinct():
    now=datetime.now(timezone.utc)
    rows=[(Row(total_amount=Decimal('0.10'),status='COMPLETED'),Row(status='SELLER_CONFIRMED',method='COD',confirmed_at=now)),
          (Row(total_amount=Decimal('0.20'),status='CANCELLED'),Row(status='SELLER_CONFIRMED',method='COD',confirmed_at=now)),
          (Row(total_amount=Decimal('10.00'),status='PLACED'),Row(status='PENDING',method='COD',confirmed_at=None)),
          (Row(total_amount=Decimal('20.00'),status='CANCELLED'),Row(status='PENDING',method='COD',confirmed_at=None)),
          (Row(total_amount=Decimal('30.00'),status='PLACED'),None)]
    result=collection_totals(rows)
    assert result['confirmed_collections']=='0.30'
    assert result['pending_collections']=='10.00' and result['pending_count']==1
    assert result['unrecorded_count']==1 and result['order_count']==5
    assert result['periods']['lifetime']=='0.30'
    assert result['platform_commission']=='0.00' and result['refunds_supported'] is False
