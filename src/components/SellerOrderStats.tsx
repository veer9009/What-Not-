import { useCallback,useState } from 'react';
import { ShoppingBag,Clock3,CheckCircle2,CircleX } from 'lucide-react';
import { sellerBusinessApi } from '../api/sellerBusiness';
import { useResource } from '../state/useResource';
import { ErrorNotice,Loading } from './ApiStates';
import { SellerFilters,SellerStat } from './SellerUI';
const periods=[{value:'week',label:'Weekly'},{value:'month',label:'Monthly'},{value:'year',label:'Yearly'},{value:'lifetime',label:'Lifetime'}];
export function SellerOrderStats(){
 const [period,setPeriod]=useState('lifetime');const load=useCallback(()=>sellerBusinessApi.summary(period),[period]);const resource=useResource(load);
 return <section className="seller-order-summary" aria-label="Seller order statistics"><div className="seller-toolbar"><span className="seller-muted">Reporting period · IST</span><SellerFilters label="Reporting period (IST)" value={period} options={periods} onChange={setPeriod}/></div>{resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:resource.data&&<div className="seller-stats-grid"><SellerStat label="Total orders" value={resource.data.total} icon={ShoppingBag}/><SellerStat label="Active orders" value={resource.data.active} icon={Clock3}/><SellerStat label="Delivered orders" value={resource.data.delivered} icon={CheckCircle2}/><SellerStat label="Cancelled orders" value={resource.data.cancelled} icon={CircleX}/></div>}<p className="seller-muted">All owned orders by creation date. Delivered includes completed; cancelled includes rejected.</p></section>;
}
