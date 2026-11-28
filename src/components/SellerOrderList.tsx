import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShoppingBag,ArrowUpRight } from 'lucide-react';
import type { Order } from '../api/types';
import { SellerEmpty,SellerFilters,SellerStatus } from './SellerUI';
import { sellerMoney } from '../utils/sellerMoney';
const options=[{value:'ALL',label:'All orders'},{value:'ACTIVE',label:'Active'},{value:'DELIVERED',label:'Delivered'},{value:'CANCELLED',label:'Cancelled'}];
export function SellerOrderList({rows}:{rows:Order[]}){
 const [filter,setFilter]=useState('ALL');
 const filtered=rows.filter(r=>filter==='ALL'||(filter==='DELIVERED'?['DELIVERED','COMPLETED'].includes(r.status):filter==='CANCELLED'?['CANCELLED','REJECTED'].includes(r.status):!['DELIVERED','COMPLETED','CANCELLED','REJECTED'].includes(r.status)));
 return <section className="seller-section"><div className="seller-toolbar"><SellerFilters label="Order status on this page" value={filter} options={options} onChange={setFilter}/><span className="seller-muted">Newest first · filters this page</span></div>{filtered.length?<div className="seller-order-table" role="table" aria-label="Seller orders"><div className="seller-order-table-head" role="row"><span role="columnheader">Order</span><span role="columnheader">Items</span><span role="columnheader">Status</span><span role="columnheader">Amount</span><span role="columnheader">Details</span></div>{filtered.map(order=><article className="seller-order-row" role="row" key={order.id}><div role="cell"><h2>Order #{order.id}</h2></div><div role="cell" className="seller-order-items">{order.items.length?order.items.map(i=>`${i.name} × ${i.quantity}`).join(', '):'Order details available'}</div><div role="cell"><SellerStatus status={order.status} label={order.status==='REJECTED'?'Rejected':undefined}/></div><div role="cell" className="seller-order-amount">{sellerMoney(order.total)}</div><div role="cell"><Link className="text-link" to={`/seller/orders/${order.id}`} aria-label={`View order ${order.id}`}>View order <ArrowUpRight size={15} aria-hidden="true"/></Link></div></article>)}</div>:<SellerEmpty icon={ShoppingBag} title={rows.length?'No matching orders on this page':'No orders yet'}>{rows.length?'Choose another status to see orders on this page.':'New customer orders will appear here.'}</SellerEmpty>}</section>;
}
