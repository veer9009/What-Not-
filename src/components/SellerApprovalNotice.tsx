import { Link } from 'react-router-dom';
import { useSellerBusiness } from '../state/SellerBusinessContext';

export function SellerApprovalNotice(){
 const {business}=useSellerBusiness();const review=business?.review;
 if(!review)return null;
 const labels={DRAFT:'Draft',PENDING_REVIEW:'Pending review',APPROVED:'Approved',REJECTED:'Rejected',SUSPENDED:'Suspended'};
 return <section className="panel seller-approval-notice" aria-label="Business approval status">
  <strong>Business approval: {labels[review.status]}</strong>
  <p>Business approval does not verify identity, GST or individual listings.</p>
  {business?.paused&&<p>Business is paused. New selling and publication are blocked; historical orders and accepted work remain available.</p>}
  {review.reason&&<p>{review.reason}</p>}
  {review.status!=='APPROVED'&&<p>You can edit your profile and prepare listings. Publication and new selling require business approval. Historical orders and accepted work remain available for fulfillment and resolution.</p>}
  {review.status==='PENDING_REVIEW'&&<p>Your application is awaiting an authorized review with fresh administrator verification.</p>}
  {review.status==='REJECTED'&&<Link className="text-link" to="/seller/profile">Correct and resubmit</Link>}
  {business?.seller_only_beta&&<p>Seller-only beta: New buyer transactions are disabled. Your owned history remains available.</p>}
 </section>;
}
