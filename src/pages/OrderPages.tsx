import { SellerOrderList } from '../components/SellerOrderList';
import { SellerOrderStats } from '../components/SellerOrderStats';
import { useCallback, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { DashboardShell, EmptyState, PageTop } from '../components/Shared';
import { ErrorNotice, Loading } from '../components/ApiStates';
import { OrderTracking, orderStatusLabels } from '../components/OrderTracking';
import { ordersApi } from '../api/orders';
import { errorMessage } from '../api/client';
import type { Fulfillment, OrderStatus } from '../api/types';
import { useResource } from '../state/useResource';
import { useAuth } from '../state/AuthContext';
import { supportUrl } from '../utils/support';
import { deliveryDirections } from '../location/directions';
import { OrderPaymentPanel, OrderReceipt } from '../components/OrderPaymentPanel';
import type { PaymentRecord } from '../api/payments';

// Suggestions for UX only. Every attempted transition is authorized by the service.
const sellerActions: Partial<Record<OrderStatus, [OrderStatus, string][]>> = {
  PLACED: [['ACCEPTED', 'Accept order'], ['CANCELLED', 'Cancel order'], ['REJECTED', 'Reject order']],
  ACCEPTED: [['PREPARING', 'Start preparing'], ['CANCELLED', 'Cancel order']],
  PREPARING: [['OUT_FOR_DELIVERY', 'Out for delivery']],
  OUT_FOR_DELIVERY: [['DELIVERED', 'Mark delivered']],
};
function statusLabel(status: OrderStatus, _role: 'buyer' | 'seller') {
  return orderStatusLabels[status];
}

export function OrderHistoryPage() {
  const { user } = useAuth();
  const role = user!.role.toLowerCase() as 'buyer' | 'seller';
  const [offset,setOffset]=useState(0);
  const load=useCallback(()=>ordersApi.list(offset),[offset]);
  const resource = useResource(load);
  return <DashboardShell role={role}>
    <PageTop eyebrow="Order history" title={role === 'buyer' ? 'Your orders' : 'Incoming orders'} action={<Link className="btn btn-outline" to={`/${role}/payments`}>View payments</Link>}/>
    {role==='seller'&&<SellerOrderStats/>}<p className={role==='seller'?'seller-muted':'approval-help'}>Newest first, 50 per page. COD is payable to the seller at delivery. Prepaid UPI remains disabled pending approvals; What Not? does not collect funds.</p>
    {resource.loading ? <Loading/> : resource.error ? <ErrorNotice message={resource.error} retry={() => void resource.reload()}/> : role==='seller'?<SellerOrderList key={offset} rows={resource.data??[]}/>:resource.data?.length ?
      <div className="resource-list">{resource.data.map(order => <article className="panel" key={order.id}>
        <h2>Order #{order.id}</h2><p>{statusLabel(order.status, role)}</p><p>₹{order.total}</p>
        <Link className="text-link" to={`/${role}/orders/${order.id}`}>View order {order.id}</Link>
      </article>)}</div> : <section><EmptyState title="No orders yet" description={role==='buyer'?'There are no orders on this page. Add nearby products to your cart to place an order.':'New customer orders will appear here. Keep your products active and in stock.'}/><Link className="btn btn-primary" to={role==='buyer'?'/buyer':'/seller'}>{role==='buyer'?'Explore nearby products':'Manage products'}</Link></section>}
    {(role!=='seller'||offset>0||(resource.data?.length??0)>=50)&&<div className="form-actions"><button className="btn btn-outline" disabled={offset===0||resource.loading} onClick={()=>setOffset(Math.max(0,offset-50))}>Previous orders</button><button className="btn btn-outline" disabled={resource.loading||(resource.data?.length??0)<50} onClick={()=>setOffset(offset+50)}>More orders</button></div>}
  </DashboardShell>;
}

export function OrderDetailsPage() {
  const { id } = useParams();
  return <OrderDetails key={id} id={id}/>;
}
function OrderDetails({ id }: { id: string | undefined }) {
  const { user } = useAuth();
  const role = user!.role.toLowerCase() as 'buyer' | 'seller';
  const loader = useCallback(() => ordersApi.get(id ?? ''), [id]);
  const resource = useResource(loader);
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [fulfillment,setFulfillment]=useState<Fulfillment|null>(null);
  const [payment,setPayment]=useState<PaymentRecord|null>(null);

  async function loadFulfillment(){
    if(pending.current||!id)return;
    pending.current=true;setBusy(true);setError('');
    try{setFulfillment(await ordersApi.fulfillment(id));}catch(reason){setError(errorMessage(reason));}
    finally{pending.current=false;setBusy(false);}
  }

  async function confirmLocation(){
    if(pending.current||!id||!fulfillment?.delivery_location)return;
    pending.current=true;setBusy(true);setError('');
    try{setFulfillment(await ordersApi.confirmDeliveryLocation(id,fulfillment.delivery_location));}
    catch(reason){setError(errorMessage(reason));}
    finally{pending.current=false;setBusy(false);}
  }

  async function transition(status: OrderStatus) {
    if (pending.current || !id) return;
    pending.current = true;
    setBusy(true); setError(''); setNotice('');
    try {
      await ordersApi.transition(id, status);
      setFulfillment(null);
      const refreshed = await resource.reload();
      setNotice(refreshed ? 'Order updated.' : 'Order updated. Refresh to see its current status.');
    } catch (reason) {
      setError(errorMessage(reason));
    } finally {
      pending.current = false; setBusy(false);
    }
  }

  const order = resource.data;
  const actions: [OrderStatus, string][] = order ? role === 'seller' ? sellerActions[order.status] ?? [] :
    ['PLACED', 'ACCEPTED'].includes(order.status) ? [['CANCELLED', 'Cancel order']] : [] : [];
  return <DashboardShell role={role}>
    <PageTop eyebrow="Order details" title={`Order #${id}`}/>
    <Link className="text-link" to={`/${role}/orders`}>Back to orders</Link>
    {error && <ErrorNotice message={error}/>}
    {notice && <p className="success-note" role="status">{notice}</p>}
    {resource.loading ? <Loading/> : resource.error ? <ErrorNotice message={resource.error} retry={() => void resource.reload()}/> : order &&
      <section className="panel order-details">
        <p className="order-status">{statusLabel(order.status, role)}</p>
        {role === 'buyer' && <OrderTracking status={order.status}/>}
        {role === 'buyer' && order.status === 'DELIVERED' && <section className="delivery-confirmation" aria-label="Confirm receipt">
          <h2>Have you received your order?</h2>
          <p>Seller has marked this order delivered. Confirm receipt or record a delivery problem.</p>
          <div className="delivery-actions">
            <button className="btn btn-primary" disabled={busy} onClick={() => void transition('COMPLETED')}>Yes, I received it</button>
            <button className="btn btn-outline" disabled={busy} onClick={() => void transition('DELIVERY_DISPUTED')}>Report not received</button>
          </div>
          <p className="approval-help">Reporting a problem pauses automatic completion and records a dispute for investigation.</p>
        </section>}
        {order.status==='DELIVERED'&&order.confirmation_deadline&&<p>Confirmation deadline: {new Date(order.confirmation_deadline).toLocaleString()}. Without a dispute, this order is eligible for automatic completion after that time.</p>}
        {((role==='seller'&&['ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','DELIVERY_DISPUTED'].includes(order.status))||
          (role==='buyer'&&['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY'].includes(order.status)))&&
          <section aria-label="Delivery details">
            <button className="btn btn-outline" disabled={busy} onClick={()=>void loadFulfillment()}>{role==='seller'?'View delivery details':'Review delivery location'}</button>
            {fulfillment&&<>
              <address>{fulfillment.recipient_name}<br/>{fulfillment.phone}<br/>{fulfillment.address_line1}{fulfillment.address_line2&&<><br/>{fulfillment.address_line2}</>}<br/>{fulfillment.city}, {fulfillment.state} {fulfillment.pincode}</address>
              {role==='seller'?(fulfillment.delivery_location_confirmed&&deliveryDirections(fulfillment.delivery_location)?
                <><a className="btn btn-primary" href={deliveryDirections(fulfillment.delivery_location)!} target="_blank" rel="noopener noreferrer">Navigate to Buyer</a><p className="approval-help">Opens Google Maps with the buyer-confirmed destination.</p></>:
                <p>Buyer-confirmed delivery coordinates are unavailable. Use the postal address and arrange delivery with the buyer.</p>):
                <><p>Check that the postal address above matches the delivery location you saved using GPS. This screen cannot show or verify that point. Confirming shares it with the assigned seller during eligible fulfillment states for Google Maps navigation. No device location is collected here.</p>
                  {deliveryDirections(fulfillment.delivery_location)?<>
                    <p>Your saved address has a delivery location available.</p>
                    {fulfillment.delivery_location_confirmed?<p role="status">Delivery location confirmed for this order.</p>:
                      <button className="btn btn-primary" disabled={busy} onClick={()=>void confirmLocation()}>Confirm delivery location for seller navigation</button>}
                    <p>If this point is incorrect, contact the seller before delivery. Historical delivery fields cannot be edited; use a replacement address for future orders.</p>
                  </>:<p>No valid coordinates are available. Arrange delivery using the postal address.</p>}
                </>}
            </>}
          </section>}
        {order.items.map(item => <article key={item.product_id}><h3>{item.name}</h3><p>{item.quantity} × ₹{item.unit_price}</p></article>)}
        <p>Subtotal: ₹{order.subtotal}</p><p>Delivery fee: ₹{order.delivery_fee}</p><p><b>Total: ₹{order.total}</b></p>
        <OrderPaymentPanel key={`${order.id}-${order.status}`} orderId={order.id} role={role} onLoaded={setPayment}/>
        {payment&&<OrderReceipt order={order} payment={payment}/>}
        <div className="form-actions">{actions.map(([status, label]) => <button className="btn btn-primary" disabled={busy} key={status} onClick={() => void transition(status)}>{label}</button>)}</div>
        {role === 'buyer' && <div className="order-support"><a className="text-link" href={supportUrl(order.id)} target="_blank" rel="noreferrer">Need help with this order?</a><p>Chat with What Not Support on WhatsApp.</p></div>}
      </section>}
  </DashboardShell>;
}
export function BuyerProfilePage() {
  const { user } = useAuth();
  return <DashboardShell role="buyer"><PageTop eyebrow="Authenticated identity" title="Your profile"/><section className="panel"><h2>{user!.name}</h2><p>{user!.email}</p><p>Role: {user!.role}</p><p>Profile editing is not supported by the current API.</p><Link className="text-link" to="/buyer/addresses">Manage addresses</Link></section></DashboardShell>;
}
