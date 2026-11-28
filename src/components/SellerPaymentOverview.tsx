import { Wallet,CheckCircle2,Clock3,FileQuestion } from 'lucide-react';
import { api } from '../api/client';
import { useResource } from '../state/useResource';
import { SellerStat } from './SellerUI';
import { sellerMoney } from '../utils/sellerMoney';
import { Loading,ErrorNotice } from './ApiStates';
type Financials={order_count:number;confirmed_collections:string;pending_collections:string;pending_count:number;unrecorded_count:number;periods:Record<string,string>};
const load=()=>api<Financials>('/sellers/me/business/financials');
export function SellerPaymentOverview(){
 const resource=useResource(load);
 return <section className="seller-payment-overview"><div className="seller-section-heading"><h2>Recorded collections</h2><span className="seller-accounting-pill">Zero commission</span></div><p className="seller-muted">Product orders only. Seller-attested receipts, not bank-verified earnings.</p>{resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:resource.data&&<><div className="seller-stats-grid seller-financial-stats"><SellerStat label="Overall order count" value={resource.data.order_count} icon={Wallet}/><div className="seller-financial-confirmed"><SellerStat label="Confirmed collections" value={sellerMoney(resource.data.confirmed_collections)} icon={CheckCircle2}/></div><div className="seller-financial-pending"><SellerStat label="Pending collections" value={sellerMoney(resource.data.pending_collections)} icon={Clock3}/></div><SellerStat label="Method not recorded" value={resource.data.unrecorded_count} icon={FileQuestion}/></div><div className="panel"><div className="seller-section-heading"><h2>Collections by period</h2><span className="seller-muted">Confirmed in IST</span></div><dl className="seller-collection-periods">{Object.entries(resource.data.periods).map(([period,value])=><div key={period}><dt>{{week:'This week',month:'This month',year:'This year',lifetime:'Lifetime'}[period]??period}</dt><dd>{sellerMoney(value)}</dd></div>)}</dl></div><p className="seller-accounting-note">Gross confirmed collections include cancelled orders. Refunds are not recorded or deducted; net earnings are unavailable. Service earnings are excluded. No platform payouts or withdrawals.</p></>}</section>;
}
