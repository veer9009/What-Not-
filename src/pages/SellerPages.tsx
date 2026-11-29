import { SellerStatus, SellerStat, SellerSection } from '../components/SellerUI';
import { Package, CheckCircle2, Clock3 } from 'lucide-react';
import { useSellerBusiness } from '../state/SellerBusinessContext';
import { PlusCircle, Store, ShoppingBag, Wallet } from 'lucide-react';
import { ListingImage } from '../components/ListingImage';
import { ProductImages, useProductImages } from '../components/ProductImages';
import { CollectionNotice } from '../components/LegalNavigation';
import { PublicDiscoveryLocation } from '../components/PublicDiscoveryLocation';
import { useCallback, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { DashboardShell, EmptyState, Metric, PageTop, RadiusSelector, StatusBadge } from '../components/Shared';
import { ErrorNotice, Field, Loading } from '../components/ApiStates';
import { ApiError, errorMessage } from '../api/client';
import { productsApi } from '../api/products';
import { sellersApi } from '../api/sellers';
import type { Category, Product, ProductInput, Shop } from '../api/types';
import { useResource } from '../state/useResource';
import { useMounted } from '../state/useMounted';
import { ShopProfileForm } from '../components/ShopProfileForm';
import { shopDiscoveryIssues } from '../location/shopReadiness';
async function ownShop() { try{return await sellersApi.me();}catch(error){if(error instanceof ApiError&&error.status===404)return null;throw error;} }
async function storefront(){const shop=await ownShop();return {shop,products:shop?await productsApi.own():[]};}
function SetupNotice(){return <section className="panel"><h2>Set up your seller profile</h2><p>Complete your shop profile to add products.</p><Link className="btn btn-primary" to="/seller/profile"><Store size={18} aria-hidden="true"/>Create seller profile</Link></section>;}
export function SellerDashboard(){
  const business=useSellerBusiness().business;
  const resource=useResource(storefront);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [notice,setNotice]=useState('');
  async function mutate(action:()=>Promise<Product>){if(busy)return;setBusy(true);setError('');setNotice('');try{await action();const refreshed=await resource.reload();setNotice(refreshed?'Listing updated.':'Change saved. Refresh the listing to see the current state.');}catch(reason){setError(errorMessage(reason));}finally{setBusy(false);}}
  const own=resource.data?.products??[];
  const locationIssues=resource.data?.shop?shopDiscoveryIssues(resource.data.shop):[];
  const ready=locationIssues.length===0?own.filter(p=>p.status==='APPROVED'&&p.is_active&&p.stock_quantity>0).length:0;
  return <DashboardShell role="seller" sectionsReady={!resource.loading&&!resource.error}><PageTop eyebrow={resource.data?.shop?.shop_name??'Your catalogue'} title="Product Business" action={resource.data?.shop&&<Link className="btn btn-primary" to="/seller/products/new"><PlusCircle size={18} aria-hidden="true"/>Add New Product</Link>}/>{notice&&<p className="success-note" role="status">{notice}</p>}{error&&<ErrorNotice message={error}/>}
  {resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:!resource.data?.shop?<div id="products"><SetupNotice/></div>:<>
  <div className="seller-stats-grid seller-stats-three"><SellerStat label="Products shown" value={own.length} icon={Package}/><SellerStat label="Discovery ready" value={ready} icon={CheckCircle2}/><SellerStat label="Pending review" value={own.filter(p=>p.status==='PENDING').length} icon={Clock3}/></div>
  {locationIssues.length>0&&<details className="seller-location-note" aria-label="Nearby discovery readiness"><summary>Complete your location for nearby discovery</summary><ul>{locationIssues.map(issue=><li key={issue}>{issue}</li>)}</ul><Link className="text-link" to="/seller/profile">Complete shop location</Link></details>}
  <SellerSection title="Your products" action={<span className="seller-muted">Up to 100 listings</span>}><section id="products" aria-label="Your product listings">{own.length?<div className="seller-catalogue-grid">{own.map(product=><article className="seller-product-card" key={product.id}><div className="seller-product-photo"><ListingImage src={product.image_url} alt={product.name}/></div><div className="seller-card-body"><div className="seller-card-statuses"><SellerStatus status={product.status}/>{!product.is_active&&<SellerStatus status="INACTIVE"/>}{product.stock_quantity===0&&<SellerStatus status="OUT_OF_STOCK"/>}</div><p className="seller-card-category">{product.category}</p><h3>{product.name}</h3><p className="seller-card-description">{product.description}</p><div className="seller-product-facts"><strong>₹{product.price}</strong><span>{product.stock_quantity} in stock</span></div>{product.status==='REJECTED'&&<div className="rejection-note"><b>Changes requested</b><p>{product.rejection_reason}</p><button className="btn btn-outline btn-sm" disabled={busy} onClick={()=>void mutate(()=>productsApi.resubmit(product.id))}>Resubmit for Review</button></div>}<div className="seller-card-actions"><Link className="btn btn-outline btn-sm" to={`/seller/products/${product.id}/edit`}>Edit product</Link><button disabled={busy||(!product.is_active&&business?.commercial_actions_allowed===false)} title={!product.is_active&&business?.commercial_actions_allowed===false?'Business approval is required to activate listings':undefined} onClick={()=>void mutate(()=>productsApi.activate(product.id,!product.is_active))}>{product.is_active?'Deactivate':'Reactivate'}</button><button className="seller-destructive" disabled={busy} onClick={()=>{if(window.confirm('Delete this listing? Transaction history is retained.'))void mutate(()=>productsApi.archive(product.id));}}>Delete listing</button></div></div></article>)}</div>:<EmptyState title="Your business has no products yet" description="Add a product to submit it for review."/>}</section></SellerSection>
  <p className="seller-muted seller-catalogue-note">Buyers must be within range. Delivery is confirmed at checkout.</p>
  </>}</DashboardShell>;
}

export function SellerProfilePage(){
  const resource=useResource(ownShop);const [notice,setNotice]=useState('');const [partialShop,setPartialShop]=useState<Shop|null>(null);
  const reload=useCallback(async()=>{const refreshed=await resource.reload();if(refreshed)setPartialShop(null);return refreshed;},[resource.reload]);
  const publicShop=partialShop??resource.data;
  return <DashboardShell role="seller">
    {notice&&<p className="success-note" role="status">{notice}</p>}
    {resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void reload()}/>:<ShopProfileForm key={resource.data?.id??'new'} shop={resource.data} reload={reload} onPartialSave={setPartialShop} saved={()=>setNotice('Shop location saved. It is reused for every product. Public discovery still needs your permission and eligible products.')}/>}
    {!resource.loading&&publicShop&&<PublicDiscoveryLocation key={[publicShop.id,publicShop.public_discovery_confirmed_at].join(':')} shop={publicShop} reload={reload}/>}
  </DashboardShell>;
}
const categories:Category[]=['Handmade Crafts','Home Decor','Fashion and Accessories','Stationery and Gifts','Other Products','Handmade','Gifts','Fashion','Jewellery','Crafts'];
export function ProductFormPage(){
  const {id}=useParams();
  const loader=useCallback(async()=>{const shop=await ownShop();return {shop,products:shop&&id?await productsApi.own():[]};},[id]);const resource=useResource(loader);
  const product=resource.data?.products.find(item=>item.id===id);
  return <DashboardShell role="seller">{resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:!resource.data?.shop?<SetupNotice/>:id&&!product?<><EmptyState title="That listing was not found" description="This listing is absent from your owned products (up to 100)."/><Link className="btn btn-primary" to="/seller">Return to seller dashboard</Link></>:<ProductForm key={id??'new'} product={product}/>}</DashboardShell>;
}
export function ProductForm({product}:{product?:Product}){
  const business=useSellerBusiness().business;const nav=useNavigate();const mounted=useMounted();const [notice,setNotice]=useState('');const [form,setForm]=useState({name:product?.name??'',description:product?.description??'',price:product?.price??'',stock_quantity:String(product?.stock_quantity??''),category:product?.category??'Handmade' as Category,delivery_radius_km:product?.delivery_radius_km??business?.details?.delivery_radius_km??2,image_url:product?.image_url??''});const [categoryDescription,setCategoryDescription]=useState(product?.category_description??'');const [error,setError]=useState('');const [fields,setFields]=useState<Record<string,string>>({});const [busy,setBusy]=useState(false);
  const images=useProductImages(product);const savedProduct=useRef<Product|undefined>(product);
  const set=(key:keyof typeof form,value:string|number)=>setForm(current=>({...current,[key]:value}));
  async function submit(event:FormEvent){
    event.preventDefault();if(busy)return;setBusy(true);setError('');setFields({});
    try{
      const previous=savedProduct.current;
      const body:ProductInput={...form,...(categoryDescription.trim()?{category_description:categoryDescription.trim()}:{}),stock_quantity:Number(form.stock_quantity),image_url:images.legacyRemoved?null:form.image_url.trim()||null};
      if(previous){
        const changed=Object.fromEntries(Object.entries(body).filter(([key,value])=>value!==previous[key as keyof ProductInput]));
        if(!Object.keys(changed).length&&!images.changed){setNotice('No product changes to save.');return;}
        if(Object.keys(changed).length){const result=await productsApi.update(previous.id,changed);savedProduct.current={...previous,...result,...body};}
      }else savedProduct.current=await productsApi.create(body);
      if(!mounted.current)return;
      await images.save(savedProduct.current!.id);
      if(mounted.current)nav('/seller/products');
    }catch(reason){if(mounted.current){setError((savedProduct.current&&!product?'Your product was saved. Retry this form to upload the remaining images without creating another product. ':'')+errorMessage(reason));if(reason instanceof ApiError)setFields(reason.fields);}}
    finally{if(mounted.current)setBusy(false);}
  }
  return <><PageTop eyebrow={product?'Update listing':'Create a listing'} title={product?'Edit Product':'Add New Product'}/><p className="approval-help">This form supports handmade product listings with the existing categories. Food-specific listing and compliance tools are not available. Use the property and Creative Services workspaces for those listings.</p><p className="approval-help">Approved edits return to PENDING. Rejected edits keep the reason until explicit resubmission.</p>{product?.status==='REJECTED'&&<div className="rejection-note"><b>Changes requested</b><p>{product.rejection_reason}</p></div>}<form className="product-form" onSubmit={submit}><section><h2>Product details</h2><CollectionNotice label="Product">Approved product text and images are shown to buyers. Submit only material you have rights to use. Hosted image URLs load from external servers; keep personal details out of public text.</CollectionNotice><div className="form-grid"><Field label="Product Name" name="name" value={form.name} onChange={value=>set('name',value)} required maxLength={120} error={fields.name}/><label>Category<select value={form.category} onChange={event=>set('category',event.target.value)}>{categories.map(category=><option key={category}>{category}</option>)}</select></label>{form.category==='Other Products'&&<label>Custom category description<textarea required maxLength={1000} value={categoryDescription} onChange={e=>setCategoryDescription(e.target.value)}/></label>}<label className="full">Description<textarea required maxLength={5000} value={form.description} onChange={event=>set('description',event.target.value)} aria-invalid={Boolean(fields.description)}/>{fields.description&&<small>{fields.description}</small>}</label><Field label="Price (₹)" name="price" type="number" step="0.01" min={0.01} max={9999999999.99} value={form.price} onChange={value=>set('price',value)} required error={fields.price}/><Field label="Available Quantity" name="stock_quantity" type="number" step="1" min={0} max={2147483647} value={form.stock_quantity} onChange={value=>set('stock_quantity',value)} required error={fields.stock_quantity}/></div></section><ProductImages draft={images} busy={busy}/><section><h2>Selling radius</h2><label>Delivery radius: {form.delivery_radius_km} km<input type="range" min={1} max={50} value={form.delivery_radius_km} onChange={e=>set('delivery_radius_km',Number(e.target.value))}/></label><div className="radius-note">The backend enforces this radius for nearby discovery after dispatch confirmation.</div></section>{error&&<ErrorNotice message={error}/>} {notice&&<p className="success-note" role="status">{notice}</p>}<div className="form-actions"><Link className="btn btn-outline" to="/seller" aria-disabled={busy} tabIndex={busy?-1:undefined} onClick={event=>{if(busy)event.preventDefault();}}>Cancel</Link><button className="btn btn-primary" disabled={busy}>{product?.status==='REJECTED'?'Save Changes':'Submit for Admin Approval'}</button></div></form></>;
}
