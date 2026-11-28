import { Wallet,History,Settings } from 'lucide-react';
import { Link } from 'react-router-dom';
export function SellerPaymentTabs({active}:{active:string}){
 return <nav className="seller-payment-tabs" aria-label="Payments sections">{[['overview','Overview'],['history','Payment History'],['settings','Payment Settings']].map(([tab,label])=><Link key={tab} className="btn btn-outline" aria-current={tab===active?'page':undefined} to={`/seller/payments?tab=${tab}`}>{tab==='overview'?<Wallet size={16} aria-hidden="true"/>:tab==='history'?<History size={16} aria-hidden="true"/>:<Settings size={16} aria-hidden="true"/>}{label}</Link>)}</nav>;
}
