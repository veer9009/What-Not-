import { api, uploadBinary } from './client';
import type { BusinessType } from '../components/SellerNavigation';
export const productBusinessCategories=['Handmade Crafts','Home Decor','Fashion and Accessories','Stationery and Gifts','Other Products'];
export const serviceBusinessCategories=['Photography and Videography','Video Editing','Photo Editing','Animation and VFX','Custom Application Development','Portfolio Website Development','Decor Services','Other Services'];
export interface BusinessDetails {
 owner_name:string;business_name:string;description:string;phone:string;contact_email:string;
 address_line1:string;street:string;landmark:string;city:string;district:string;state:string;pincode:string;address_public:boolean;
 latitude:string|null;longitude:string|null;location_confirmed:boolean;public_discovery_opt_in:boolean;
 business_types:BusinessType[];categories:string[];category_description:string;delivery_radius_km:number;visibility:'LOCAL'|'NATIONWIDE';onboarding_step:number;submit_for_review:boolean;
}
export interface GstResult {gstin?:string;status?:string;source?:string;registered_name?:string;registered_state?:string;verified_at?:string;ownership_status?:string;eligibility_status?:string;message?:string}
export interface BusinessReview {status:'DRAFT'|'PENDING_REVIEW'|'APPROVED'|'REJECTED'|'SUSPENDED';version:number;reason:string|null;submitted_at:string|null;reviewed_at:string|null;reviewer_id:string|null}
export interface BusinessView {review?:BusinessReview;paused?:boolean;commercial_actions_allowed?:boolean;seller_only_beta?:boolean;details:BusinessDetails;capabilities:BusinessType[];is_verified:boolean;nationwide_eligible?:boolean;onboarding_complete:boolean;gst:GstResult;media:Record<string,string>;updated_at:string|null}
export interface SellerReviews {items:{id:string;kind:'PRODUCT'|'SERVICE';title:string;rating:number;text:string;created_at:string}[];count:number;average:string|null}
export interface SellerSummary {period:string;total:number;active:number;delivered:number;cancelled:number;product_count:number;reviews:SellerReviews}
export const sellerBusinessApi={
 setPaused:(paused:boolean,expected_version:number)=>api<BusinessView>('/sellers/me/business/state',{method:'PUT',body:{paused,expected_version}}),
 reach:(delivery_radius_km:number,visibility:'LOCAL'|'NATIONWIDE')=>api<BusinessView>('/sellers/me/business/reach',{method:'PUT',body:{delivery_radius_km,visibility}}),
 verifyGst:(gstin:string,signal?:AbortSignal)=>api<GstResult>('/sellers/me/business/gst/verify',{method:'POST',body:{gstin},signal}),
 uploadMedia:(slot:string,file:File)=>uploadBinary<BusinessView>(`/sellers/me/business/media/${slot}`,file),
 removeMedia:(slot:string)=>api<BusinessView>(`/sellers/me/business/media/${slot}/remove`,{method:'POST'}),
 get:async()=>{const value=await api<BusinessView>('/sellers/me/business');if(!value||!value.details||!Array.isArray(value.capabilities))throw new Error('Business profile response is unavailable. Please retry.');return value;},
 save:(body:BusinessDetails)=>api<BusinessView>('/sellers/me/business',{method:'PUT',body}),
 summary:(period='lifetime')=>api<SellerSummary>(`/sellers/me/business/summary?period=${period}`),
 reviews:()=>api<SellerReviews>('/sellers/me/business/reviews'),
};
