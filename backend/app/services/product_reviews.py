from fastapi import HTTPException
from sqlalchemy import select
from app.models import Order,OrderItem,Product,SellerProfile
from app.models.product_review import ProductReview
from app.schemas.creative import ReviewInput
from app.services.users import require_user
from app.services.operations import write_operation
class ProductReviewService:
    def __init__(self,session):self.session=session
    @write_operation
    def create(self,actor,order_id,product_id,data):
        data=ReviewInput.model_validate(data);require_user(self.session,actor,role='BUYER',lock=True)
        order=self.session.scalar(select(Order).where(Order.id==order_id,Order.buyer_id==actor).with_for_update())
        item=self.session.scalar(select(OrderItem).where(OrderItem.order_id==order_id,OrderItem.product_id==product_id))
        if not order or not item:raise HTTPException(404,'Owned product transaction not found')
        seller=self.session.get(SellerProfile,order.seller_id)
        if seller.user_id==actor or order.status!='COMPLETED':raise HTTPException(409,'A completed customer transaction is required')
        row=self.session.scalar(select(ProductReview).where(ProductReview.order_id==order_id,ProductReview.product_id==product_id))
        if row:
            if row.rating!=data.rating or row.text!=data.text:raise HTTPException(409,'This transaction has already been reviewed')
        else:
            row=ProductReview(buyer_id=actor,order_id=order_id,product_id=product_id,**data.model_dump());self.session.add(row);self.session.flush()
        return dict(id=str(row.id),rating=row.rating,text=row.text)
