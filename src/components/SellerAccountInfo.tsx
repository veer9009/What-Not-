import { api } from '../api/client';
import { useResource } from '../state/useResource';
import { ErrorNotice, Loading } from './ApiStates';
import { useSellerBusiness } from '../state/SellerBusinessContext';
type Account={name:string;email:string;phone:string|null;email_verified:boolean;phone_verified:boolean};
const load=()=>api<Account>('/sellers/me/business/account');
export function SellerAccountInfo(){
 const resource=useResource(load),{business}=useSellerBusiness();
 return <section className="panel seller-account-info"><h2>Account Information</h2><p className="seller-muted">Private registered details. Business contact details are managed separately below.</p>{resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:resource.data&&<dl className="seller-business-facts"><dt>Account holder</dt><dd>{resource.data.name}</dd><dt>Registered email</dt><dd>{resource.data.email}</dd><dt>Email verification</dt><dd>{resource.data.email_verified?'Verified':'Not verified'}</dd><dt>Registered mobile</dt><dd>{resource.data.phone||'Not provided'}</dd><dt>Mobile verification</dt><dd>{resource.data.phone_verified?'Verified':'Not verified'}</dd><dt>Seller verification</dt><dd>{business?.is_verified?'Approved':'Not approved'}</dd></dl>}<details><summary>Account security</summary><p>Use Log out to end this session. Password recovery requires configured delivery and is unavailable on this local installation. Password changes, session management and MFA settings are not currently supported.</p></details></section>;
}
