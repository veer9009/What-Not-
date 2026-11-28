import type { ReactNode } from 'react';
import { CheckCircle2, Clock3, CircleMinus, Star, type LucideIcon } from 'lucide-react';

/** Presentation primitives for the seller workspace only. */
export function SellerStatus({status,label}:{status:string;label?:string}){
 const approved=['APPROVED','VERIFIED','COMPLETED','DELIVERED'].includes(status);
 const pending=status==='PENDING';const Icon=approved?CheckCircle2:pending?Clock3:CircleMinus;
 const labels:Record<string,string>={APPROVED:'Approved',PENDING:'Pending review',REJECTED:'Changes requested',TAKEN_DOWN:'Taken down',VERIFIED:'Verified seller',UNVERIFIED:'Verification pending',INACTIVE:'Unavailable',OUT_OF_STOCK:'Out of stock',SCHEDULED:'Scheduled',COMPLETED:'Completed',DELIVERED:'Delivered',CANCELLED:'Cancelled',PLACED:'New order',ACCEPTED:'Accepted',PREPARING:'Preparing',OUT_FOR_DELIVERY:'Out for delivery',DELIVERY_DISPUTED:'Delivery disputed'};
 return <span className={`seller-status ${approved?'is-approved':pending?'is-pending':'is-neutral'}`}><Icon size={14} aria-hidden="true"/>{label??labels[status]??status}</span>;
}
export function SellerStat({label,value,icon:Icon}:{label:string;value:string|number;icon:LucideIcon}){
 return <article className="seller-stat"><span className="seller-stat-icon"><Icon size={21} strokeWidth={1.7} aria-hidden="true"/></span><div><p>{label}</p><strong>{value}</strong></div></article>;
}
export function SellerSection({title,action,children}:{title:string;action?:ReactNode;children:ReactNode}){
 return <section className="seller-section"><div className="seller-section-heading"><h2>{title}</h2>{action}</div>{children}</section>;
}

export function SellerFilters({label,value,options,onChange}:{label:string;value:string;options:readonly {value:string;label:string}[];onChange:(value:string)=>void}){
 return <div className="seller-filter-group" role="group" aria-label={label}>{options.map(o=><button type="button" key={o.value} aria-pressed={value===o.value} onClick={()=>onChange(o.value)}>{o.label}</button>)}</div>;
}
export function SellerStars({rating}:{rating:number}){
 return <span className="seller-rating-stars" role="img" aria-label={`${rating} out of 5 stars`}>{[1,2,3,4,5].map(n=><span key={n}><Star size={18} aria-hidden="true"/><span style={{width:`${Math.max(0,Math.min(1,rating-n+1))*100}%`}}><Star size={18} fill="currentColor" aria-hidden="true"/></span></span>)}</span>;
}
export function SellerEmpty({icon:Icon,title,children}:{icon:LucideIcon;title:string;children?:ReactNode}){
 return <div className="seller-empty-panel"><span className="seller-empty-icon"><Icon size={28} strokeWidth={1.5} aria-hidden="true"/></span><h3>{title}</h3>{children&&<p>{children}</p>}</div>;
}
