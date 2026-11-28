import { SellerPlatformFeedback } from '../components/SellerPlatformFeedback';
import { SellerWallpaperSettings } from '../components/SellerWallpaper';
import { useState } from 'react';
import { Camera } from 'lucide-react';
import { SellerBusinessMedia } from '../components/SellerBusinessMedia';
import { SellerMediaImage } from '../components/SellerMediaImage';
import { SellerSetupChecklist } from '../components/SellerSetupChecklist';
import { Link, Navigate, useLocation } from 'react-router-dom';
import { DashboardShell, PageTop } from '../components/Shared';
import { useAuth } from '../state/AuthContext';
import { useSellerBusiness } from '../state/SellerBusinessContext';
import { sellerBusinessApi } from '../api/sellerBusiness';
import { useResource } from '../state/useResource';
import { ErrorNotice,Loading } from '../components/ApiStates';
import { Package, ShoppingBag, Clock3, CheckCircle2, ArrowUpRight, Palette, Store, Wallet, Star } from 'lucide-react';
import { SellerStat, SellerStatus, SellerSection } from '../components/SellerUI';
import '../styles/seller-workspace.css';

export function SellerOverview(){
 const {hash}=useLocation();const {user}=useAuth();const context=useSellerBusiness();const summary=useResource(sellerBusinessApi.summary);const business=context.business;
 const [photoSlot,setPhotoSlot]=useState<'hero'|'profile'|'logo'|null>(null);
 if(hash==='#products')return <Navigate to="/seller/products" replace/>;
 const rating=summary.data?.reviews;const hasRating=Boolean(rating?.count&&rating.average);
 return <DashboardShell role="seller"><PageTop eyebrow="Your business at a glance" title="Overview"/>
  <section className="seller-overview-hero">
   <div className={`seller-cover ${business?.media.hero?'':'seller-cover-empty'}`}>{business?.media.hero&&<SellerMediaImage src={business.media.hero} alt="Business hero cover"/>}<button className="btn seller-cover-edit" onClick={()=>setPhotoSlot('hero')}><Camera size={17} aria-hidden="true"/>Change Cover Photo</button></div>
   <div className="seller-hero-identity"><div className="seller-profile-photo-control">{business?.media.profile?<SellerMediaImage className="business-avatar" src={business.media.profile} alt="Seller profile"/>:<div className="business-avatar" aria-hidden="true">{user?.name?.slice(0,1)}</div>}<button className="btn seller-avatar-edit" aria-label="Change profile photo" onClick={()=>setPhotoSlot('profile')}><Camera size={15} aria-hidden="true"/></button></div><div className="seller-identity-copy"><div className="seller-identity-heading"><h2>{business?.details.business_name||user?.name}</h2><SellerStatus status={business?.is_verified?'VERIFIED':'UNVERIFIED'}/></div><p className="seller-review-line">{hasRating?<><span className="seller-stars" aria-hidden="true">{[1,2,3,4,5].map(n=><Star key={n} size={15} fill={n<=Math.round(Number(rating!.average))?'currentColor':'none'}/>)}</span><span>{rating!.average} · {rating!.count} customer reviews</span></>:'No customer ratings yet'}</p></div></div>
  </section><div className="seller-overview-tools"><button className="btn btn-outline" onClick={()=>setPhotoSlot('logo')}><Camera size={17} aria-hidden="true"/>Manage business logo</button><Link className="btn btn-outline" to="/seller/orders">Monthly and lifetime order counts</Link><Link className="btn btn-outline" to="/seller/payments">Monthly and lifetime collections</Link></div>{photoSlot&&<section className="seller-overview-photo-editor" aria-label="Overview photo management"><div className="seller-section-heading"><h2>Manage business photo</h2><button className="btn btn-outline" onClick={()=>setPhotoSlot(null)}>Close photo controls</button></div><SellerBusinessMedia key={photoSlot} slots={[photoSlot]}/></section>}<SellerSetupChecklist/>
  {context.error&&<ErrorNotice message={context.error} retry={()=>void context.reload()}/>}{business&&!business.onboarding_complete&&<p className="seller-setup-note">Finish your <Link to="/seller/profile">business setup</Link> to complete your profile.</p>}
  {summary.loading?<Loading/>:summary.error?<ErrorNotice message={summary.error} retry={()=>void summary.reload()}/>:summary.data&&<div className="seller-stats-grid"><SellerStat label="Total orders" value={summary.data.total} icon={ShoppingBag}/><SellerStat label="Active orders" value={summary.data.active} icon={Clock3}/><SellerStat label="Delivered orders" value={summary.data.delivered} icon={CheckCircle2}/><SellerStat label="Products" value={summary.data.product_count} icon={Package}/></div>}
  <SellerSection title="Quick actions"><nav className="seller-action-grid" aria-label="Seller quick actions">{(!business||business.capabilities.includes('PRODUCT'))&&<Link to="/seller/products"><Package size={20}/><span>Manage products</span><ArrowUpRight size={16}/></Link>}{(!business||business.capabilities.includes('SERVICE'))&&<Link to="/seller/services"><Palette size={20}/><span>Manage services</span><ArrowUpRight size={16}/></Link>}<Link to="/seller/profile"><Store size={20}/><span>Business profile</span><ArrowUpRight size={16}/></Link><Link to="/seller/payments"><Wallet size={20}/><span>Payments</span><ArrowUpRight size={16}/></Link><Link to="/support"><Store size={20}/><span>Help and support</span><ArrowUpRight size={16}/></Link></nav></SellerSection>
 <SellerPlatformFeedback/><SellerWallpaperSettings key={user?.id}/></DashboardShell>;
}

export function SellerPendingPage({kind}:{kind:'bookings'|'availability'|'delivery'|'reviews'|'messages'}){
 const titles={bookings:'Bookings',availability:'Availability',delivery:'Delivery Area',reviews:'Ratings and Reviews',messages:'Messages'};
 return <DashboardShell role="seller"><PageTop eyebrow="Your business" title={titles[kind]}/><section className="panel">
  <p>{kind==='availability'?'Scheduled availability is not configured. Service quotations do not reserve a time slot.':kind==='delivery'?'Delivery remains subject to your saved dispatch location and each product’s configured coverage.':kind==='reviews'?'Customer reviews are available for completed service engagements.':'Your existing private service enquiries, quotations and engagements remain available.'}</p>
  <Link className="btn btn-outline" to={kind==='delivery'?'/seller/profile':'/seller/services'}>{kind==='delivery'?'Manage shop location':'Open service management'}</Link>
 </section></DashboardShell>;
}
