import { beforeEach,expect,it,vi } from 'vitest';
import { fireEvent,render,screen,waitFor,within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SellerBusinessProfile } from './SellerBusinessProfile';
import { SellerGst } from '../components/SellerGst';
import { SellerDelivery } from './SellerDelivery';
import { SellerReviews } from './SellerReviews';
import { ProductForm } from './SellerPages';
import { sellerBusinessApi,type BusinessView } from '../api/sellerBusiness';

vi.mock('../components/SellerAccountInfo',()=>({SellerAccountInfo:()=>null}));
const state=vi.hoisted(()=>({business:null as BusinessView|null,loading:false,error:'',accept:vi.fn(),reload:vi.fn()}));
vi.mock('../state/SellerBusinessContext',()=>({useSellerBusiness:()=>state}));
vi.mock('../state/AuthContext',()=>({useAuth:()=>({user:{id:'1',name:'Synthetic seller',role:'SELLER'},logout:vi.fn()})}));
vi.mock('../api/sellerBusiness',async original=>({...await original<typeof import('../api/sellerBusiness')>(),sellerBusinessApi:{get:vi.fn(),save:vi.fn(),reach:vi.fn(),verifyGst:vi.fn(),reviews:vi.fn()}}));
beforeEach(()=>{vi.clearAllMocks();state.business={details:{owner_name:'Owner',business_name:'Synthetic',description:'',phone:'100',contact_email:'test@example.test',address_line1:'1 Test',street:'',landmark:'',city:'Test',district:'Test',state:'Test',pincode:'123456',address_public:false,latitude:'19',longitude:'72',location_confirmed:true,public_discovery_opt_in:false,business_types:['SERVICE'],categories:[],category_description:'',delivery_radius_km:3,visibility:'LOCAL',onboarding_step:3,submit_for_review:false},capabilities:['SERVICE'],is_verified:false,onboarding_complete:false,gst:{},media:{},updated_at:'2026-11-28T00:00:00Z'};});

it('resumes onboarding with conditional categories and requires an Other description',async()=>{
 vi.mocked(sellerBusinessApi.save).mockImplementation(async details=>({...state.business!,details}));
 render(<MemoryRouter><SellerBusinessProfile/></MemoryRouter>);
 expect(screen.getByRole('checkbox',{name:'Photo Editing'})).toBeInTheDocument();
 expect(screen.queryByRole('checkbox',{name:'Handmade Crafts'})).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('checkbox',{name:'Other Services'}));
 expect(screen.getByLabelText('Custom category description')).toBeRequired();
 fireEvent.change(screen.getByLabelText('Custom category description'),{target:{value:'Synthetic custom service'}});
 fireEvent.click(screen.getByRole('button',{name:'Save and resume later'}));
 await waitFor(()=>expect(sellerBusinessApi.save).toHaveBeenCalledWith(expect.objectContaining({onboarding_step:3,categories:['Other Services'],category_description:'Synthetic custom service'})));
 expect(screen.queryByLabelText(/^latitude$/i)).not.toBeInTheDocument();
});

it('never verifies an invalid checksum',()=>{
 render(<SellerGst/>);fireEvent.change(screen.getByLabelText('GSTIN'),{target:{value:'27AAPFU0939F1Z0'}});
 expect(screen.getByRole('status')).toHaveTextContent('Invalid GSTIN');
 expect(sellerBusinessApi.verifyGst).not.toHaveBeenCalled();
});

it('keeps nationwide locked and saves the chosen local radius without changing visibility',async()=>{
 vi.mocked(sellerBusinessApi.reach).mockResolvedValue(state.business!);
 render(<MemoryRouter><SellerDelivery/></MemoryRouter>);
 expect(screen.getByRole('slider',{name:'Delivery radius'})).toHaveAttribute('min','1');
 expect(screen.getByRole('slider',{name:'Delivery radius'})).toHaveAttribute('max','50');
 expect(screen.getByRole('option',{name:/Nationwide/})).toBeDisabled();
 fireEvent.click(screen.getByRole('button',{name:'50 km'}));
 expect(screen.getByRole('slider')).toHaveValue('50');
 fireEvent.click(screen.getByRole('button',{name:'Save coverage'}));
 await waitFor(()=>expect(sellerBusinessApi.reach).toHaveBeenCalledWith(50,'LOCAL'));
});

it('debounces normalized GST verification and keeps provider failure distinct',async()=>{
 vi.mocked(sellerBusinessApi.verifyGst).mockResolvedValue({gstin:'27AAPFU0939F1ZV',status:'UNAVAILABLE',message:'Provider credentials unavailable'});
 render(<SellerGst/>);fireEvent.change(screen.getByLabelText('GSTIN'),{target:{value:'27aapfu0939f1zv'}});
 expect(sellerBusinessApi.verifyGst).not.toHaveBeenCalled();
 await waitFor(()=>expect(sellerBusinessApi.verifyGst).toHaveBeenCalledWith('27AAPFU0939F1ZV',expect.any(AbortSignal)),{timeout:3000});
 await screen.findByText(/Verification unavailable/);
 expect(screen.queryByText('Active GST registration verified by live provider')).not.toBeInTheDocument();
});

it('shows a genuine live result only when it matches the current GSTIN',async()=>{
 vi.mocked(sellerBusinessApi.verifyGst).mockResolvedValue({gstin:'27AAPFU0939F1ZV',status:'ACTIVE',source:'LIVE',registered_name:'Synthetic registry',ownership_status:'PENDING',eligibility_status:'PENDING'});
 render(<SellerGst/>);fireEvent.change(screen.getByLabelText('GSTIN'),{target:{value:'27AAPFU0939F1ZV'}});
 await screen.findByText('Active GST registration verified by live provider');
 fireEvent.change(screen.getByLabelText('GSTIN'),{target:{value:'27AAPFU0939F1Z0'}});
 expect(screen.queryByText('Active GST registration verified by live provider')).not.toBeInTheDocument();
});

it('does not fabricate a rating when no completed customer reviews exist',async()=>{
 vi.mocked(sellerBusinessApi.reviews).mockResolvedValue({items:[],count:0,average:null});
 render(<MemoryRouter><SellerReviews/></MemoryRouter>);
 await screen.findByText('No ratings yet');expect(screen.getByText('0 verified completed-transaction reviews')).toBeInTheDocument();
});

it('does not reverify GST when unrelated profile or media timestamps change',async()=>{
 vi.mocked(sellerBusinessApi.verifyGst).mockResolvedValue({gstin:'27AAPFU0939F1ZV',status:'ACTIVE',source:'LIVE'});
 const view=render(<SellerGst/>);fireEvent.change(screen.getByLabelText('GSTIN'),{target:{value:'27AAPFU0939F1ZV'}});
 await screen.findByText('Active GST registration verified by live provider');
 state.business={...state.business!,updated_at:'2026-11-28T01:00:00Z'};view.rerender(<SellerGst/>);
 await new Promise(resolve=>setTimeout(resolve,850));
 expect(sellerBusinessApi.verifyGst).toHaveBeenCalledTimes(1);
});

it('defaults new product coverage from the persisted business setting',()=>{
 state.business!.details.delivery_radius_km=50;
 render(<MemoryRouter><ProductForm/></MemoryRouter>);
 expect(screen.getByRole('slider')).toHaveValue('50');
});


it('manages submitted profiles without the wizard and preserves edits after a save error',async()=>{
 state.business!.onboarding_complete=true;
 state.business!.details={...state.business!.details,onboarding_step:5,submit_for_review:true};
 vi.mocked(sellerBusinessApi.save).mockRejectedValue(new Error('Temporary storage failure'));
 render(<MemoryRouter><SellerBusinessProfile/></MemoryRouter>);
 expect(screen.queryByRole('list',{name:'Seller registration steps'})).not.toBeInTheDocument();
 const name=screen.getByLabelText('Business name');
 fireEvent.change(name,{target:{value:'Preserve this business name'}});
 fireEvent.submit(screen.getByRole('button',{name:'Save business profile'}).closest('form')!);
 await within(name.closest('form')!).findByRole('alert');
 expect(name).toHaveValue('Preserve this business name');
 expect(sellerBusinessApi.save).toHaveBeenCalledWith(expect.objectContaining({business_name:'Preserve this business name',onboarding_step:5,submit_for_review:true}));
});
