import { beforeEach,expect,it,vi } from 'vitest';
import { fireEvent,render,screen,within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SellerServices } from './SellerServices';
import { SellerOverview } from './SellerWorkspace';
import { DashboardShell } from '../components/Shared';
import { creativeApi } from '../api/creative';
import { sellerBusinessApi } from '../api/sellerBusiness';
vi.mock('../components/SellerPlatformFeedback',()=>({SellerPlatformFeedback:()=>null}));
vi.mock('../components/SellerSetupChecklist',()=>({SellerSetupChecklist:()=>null}));
vi.mock('../state/AuthContext',()=>({useAuth:()=>({user:{id:'1',name:'Test seller',role:'SELLER'},logout:vi.fn()})}));
const policy=vi.hoisted(()=>({seller_only_beta:false,commercial_actions_allowed:true}));
vi.mock('../state/SellerBusinessContext',()=>({useSellerBusiness:()=>({business:{...policy,details:{business_name:'Test business'},media:{},capabilities:['PRODUCT','SERVICE'],is_verified:false,onboarding_complete:true},loading:false,error:'',reload:vi.fn()})}));
vi.mock('../api/client',async original=>({...await original<typeof import('../api/client')>(),api:vi.fn().mockResolvedValue({count:0})}));
vi.mock('../api/creative',()=>({creativeApi:{own:vi.fn(),provider:vi.fn(),rfqs:vi.fn(),engagements:vi.fn(),responses:vi.fn()}}));
vi.mock('../api/sellerBusiness',async original=>({...await original<typeof import('../api/sellerBusiness')>(),sellerBusinessApi:{summary:vi.fn()}}));
beforeEach(()=>{
 vi.clearAllMocks();policy.seller_only_beta=false;policy.commercial_actions_allowed=true;
 vi.mocked(creativeApi.responses).mockResolvedValue([]);
 vi.mocked(creativeApi.own).mockImplementation(async(_offset,domain)=>domain==='CREATIVE'?[{id:'2',provider_id:'1',title:'Existing editing service',description:'Existing description',category:'Video Editing',pricing:'STARTING',amount:'500.00',currency:'INR',remote:true,locality:null,portfolio:[],is_active:true,status:'PENDING',rejection_reason:null,domain:'CREATIVE'}]:[]);
 vi.mocked(creativeApi.provider).mockResolvedValue({id:'1',user_id:'1',display_name:'Test provider',bio:'Existing profile'});
 vi.mocked(creativeApi.rfqs).mockResolvedValue([]);vi.mocked(creativeApi.engagements).mockResolvedValue([]);
 vi.mocked(sellerBusinessApi.summary).mockResolvedValue({period:'lifetime',total:12,active:2,delivered:9,cancelled:1,product_count:3,reviews:{items:[],count:0,average:null}});
});
it('shows existing services before an explicitly opened creation panel',async()=>{
 render(<MemoryRouter><SellerServices/></MemoryRouter>);
 expect(await screen.findByRole('heading',{name:'Existing editing service'})).toBeInTheDocument();
 expect(screen.queryByLabelText('Service name')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'Add Service'}));
 expect(screen.getByRole('region',{name:'Add service panel'})).toBeInTheDocument();
 expect(screen.getByLabelText('Service name')).toHaveValue('');
 fireEvent.click(screen.getByRole('button',{name:'Close panel'}));
 expect(screen.queryByLabelText('Service name')).not.toBeInTheDocument();
});
it('opens the existing listing in the service edit panel',async()=>{
 render(<MemoryRouter><SellerServices/></MemoryRouter>);
 fireEvent.click(await screen.findByRole('button',{name:'Edit service'}));
 expect(screen.getByLabelText('Service name')).toHaveValue('Existing editing service');
 expect(screen.getByRole('region',{name:'Edit service panel'})).toBeInTheDocument();
});
it('uses actual summary values without inventing verification or customer ratings',async()=>{
 render(<MemoryRouter><SellerOverview/></MemoryRouter>);
 expect(await screen.findByText('12')).toBeInTheDocument();
 expect(screen.getByText('Verification pending')).toBeInTheDocument();
 expect(screen.getByText('No customer ratings yet')).toBeInTheDocument();
 expect(screen.queryByText('Verified seller')).not.toBeInTheDocument();
});
it('keeps one seller Notifications destination and the logout control',async()=>{
 render(<MemoryRouter><DashboardShell role="seller"><h1>Test</h1></DashboardShell></MemoryRouter>);
 expect(await screen.findAllByRole('link',{name:/Notifications/})).toHaveLength(1);
 expect(screen.getByRole('button',{name:'Log out'})).toBeInTheDocument();
 expect(within(screen.getByRole('navigation',{name:'Workspace navigation'})).getByRole('link',{name:'Product Business'})).toHaveAttribute('href','/seller/products');
});

it('keeps seller-only navigation inside the seller workspace',()=>{
 policy.seller_only_beta=true;
 render(<MemoryRouter><DashboardShell role="seller"><h1>Seller</h1></DashboardShell></MemoryRouter>);
 expect(screen.getByRole('link',{name:'Back to seller dashboard'})).toHaveAttribute('href','/seller');
 expect(screen.queryByRole('link',{name:'Back to marketplace'})).not.toBeInTheDocument();
});
it('disables new quotation submission for an unapproved business',async()=>{
 policy.commercial_actions_allowed=false;
 vi.mocked(creativeApi.rfqs).mockImplementation(async(_offset,domain)=>domain==='CREATIVE'?[{id:'8',listing_id:'2',buyer_id:'3',brief:'Synthetic enquiry'}]:[]);
 render(<MemoryRouter><SellerServices mode="messages"/></MemoryRouter>);
 expect(await screen.findByRole('button',{name:'Send quote'})).toBeDisabled();
 expect(screen.getByText('Business approval is required to send new quotations.')).toBeInTheDocument();
});
