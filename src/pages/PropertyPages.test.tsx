import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { propertyDraft, reportReasons, PropertyDetailPage, PropertyRequestsPage, PropertyModerationPage, PropertyManagePage } from './PropertyPages';
import { propertiesApi, type PropertyProfile } from '../api/properties';
vi.mock('../state/AuthContext',()=>({useAuth:()=>({user:{role:'BUYER',name:'Buyer'},logout:vi.fn()})}));
afterEach(()=>vi.restoreAllMocks());
it('uses accessible grouped property forms and readable public/private guidance',async()=>{
  vi.spyOn(propertiesApi,'mine').mockResolvedValue([]);
  vi.spyOn(propertiesApi,'profile').mockResolvedValue({display_name:'Owner',capacity:'OWNER',share_contact:false});
  const {container}=render(<MemoryRouter><PropertyManagePage/></MemoryRouter>);
  await screen.findByLabelText('Public display name');
  await userEvent.click(screen.getByText('Property profile',{selector:'summary'}));
  await userEvent.click(screen.getByText('Add Property',{selector:'summary'}));
  expect(screen.getByRole('form',{name:'Property profile'})).toHaveClass('product-form');
  expect(screen.getByRole('form',{name:'Create sale listing'}).querySelector('.form-grid')).toBeInTheDocument();
  expect(screen.getByLabelText('Description').tagName).toBe('TEXTAREA');
  expect(screen.getByLabelText('Private postal address').tagName).toBe('TEXTAREA');
  expect(screen.getByLabelText('Approximate public locality')).toHaveAttribute('aria-describedby','property-locality-help');
  expect(container.textContent).not.toMatch(/[ÂÃâ]/);
});
it('submits public listing fields and the separate private address for moderation',async()=>{
  // Exercise normal user entry without rendering the entire page once per
  // character; this test checks submission fields rather than keyboard handling.
  const user=userEvent.setup({delay:null});
  vi.spyOn(propertiesApi,'mine').mockResolvedValue([]);
  vi.spyOn(propertiesApi,'profile').mockResolvedValue({display_name:'Owner',capacity:'OWNER',share_contact:false});
  const create=vi.spyOn(propertiesApi,'create').mockResolvedValue({} as never);
  render(<MemoryRouter><PropertyManagePage/></MemoryRouter>);
  await screen.findByText('Add Property',{selector:'summary'});
  await user.click(screen.getByText('Add Property',{selector:'summary'}));
  const title=await screen.findByLabelText('Title');
  const form=title.closest('form')!;
  expect(form).toHaveAccessibleName('Create sale listing');
  const listing=within(form);
  for(const [label,value] of [['Title','Sale home'],['Description','A quiet home'],['Price (₹)','100'],['Approximate public locality','Pune'],['Private postal address','123 Private Lane']]){
    await user.click(listing.getByLabelText(label));
    await user.paste(value);
  }
  await user.click(listing.getByRole('button',{name:'Submit for moderation'}));
  await waitFor(()=>expect(create).toHaveBeenCalledWith({title:'Sale home',description:'A quiet home',category:'Residential',price:'100',locality:'Pune',private_address:'123 Private Lane'}));
  await screen.findByText('Saved.');
  expect(screen.getByLabelText('Private postal address')).toHaveValue('');
});
it('shows the saved phone-sharing preference and lets its owner withdraw it',async()=>{
  vi.spyOn(propertiesApi,'mine').mockResolvedValue([]);
  let saved:PropertyProfile={display_name:'Owner',capacity:'OWNER',share_contact:true};
  vi.spyOn(propertiesApi,'profile').mockImplementation(async()=>({id:'7',user_id:'2',...saved}));
  const save=vi.spyOn(propertiesApi,'saveProfile').mockImplementation(async value=>{saved={...saved,...value};return saved;});
  render(<MemoryRouter><PropertyManagePage/></MemoryRouter>);
  await screen.findByText('Property profile',{selector:'summary'});
  await userEvent.click(screen.getByText('Property profile',{selector:'summary'}));
  const sharing=await screen.findByRole('checkbox',{name:/Share account phone/});
  await waitFor(()=>expect(sharing).toBeChecked());
  expect(screen.getByLabelText('Public display name')).toHaveValue('Owner');
  await userEvent.click(sharing);
  await userEvent.click(screen.getByRole('button',{name:'Save property profile'}));
  await waitFor(()=>expect(save).toHaveBeenCalledWith({display_name:'Owner',capacity:'OWNER',share_contact:false}));
  await screen.findByText('Saved.');
  expect(screen.getByRole('checkbox',{name:/Share account phone/})).not.toBeChecked();
});
describe('property form contracts',()=>{
  it('keeps sale inputs separate from moderation and proof upload',()=>{
    expect(propertyDraft.category).toBe('Residential');
    expect(propertyDraft).not.toHaveProperty('status');
    expect(propertyDraft).not.toHaveProperty('proof_url');
  });
  it('offers the approved report reasons',()=>{
    expect(reportReasons).toEqual(['fake/misleading','wrong information','already sold','suspicious owner/agent','inappropriate content','other']);
  });
});

it('sends a private enquiry and keeps private address absent from public details',async()=>{
  vi.spyOn(propertiesApi,'detail').mockResolvedValue({id:'9',creator_id:'2',title:'Sale home',description:'Quiet house',category:'Residential',price:'100',locality:'Pune',status:'APPROVED',expires_at:'2040-01-01T00:00:00Z',updated_at:'2030-01-01T00:00:00Z',capacity:'OWNER',display_name:'Owner',rejection_reason:null});
  const command=vi.spyOn(propertiesApi,'command').mockResolvedValue({});
  render(<MemoryRouter initialEntries={['/buyer/properties/9']}><Routes><Route path="/buyer/properties/:id" element={<PropertyDetailPage/>}/></Routes></MemoryRouter>);
  await screen.findByText('Sale home');
  expect(screen.queryByText('Private postal address')).not.toBeInTheDocument();
  const user=userEvent.setup({delay:null});
  await user.click(screen.getByLabelText('Enquiry'));
  await user.paste('Is this available?');
  await userEvent.click(screen.getByRole('button',{name:'Send enquiry'}));
  await waitFor(()=>expect(command).toHaveBeenCalledWith('9','enquiries',{message:'Is this available?'}));
  expect(await screen.findByText('Saved.')).toBeInTheDocument();
});

it('shows a request failure and recovers on reload without revealing an address',async()=>{
  const requests=vi.spyOn(propertiesApi,'requests').mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValue({enquiries:[],visits:[]});
  render(<MemoryRouter><PropertyRequestsPage/></MemoryRouter>);
  expect(await screen.findByRole('alert')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button',{name:'Reload requests'}));
  expect(await screen.findByText('No visits yet.')).toBeInTheDocument();
  expect(requests).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole('button',{name:'View appointment address'})).not.toBeInTheDocument();
});

it('keeps an explicitly fetched appointment address visible until a visit state mutation',async()=>{
  const visit={id:'7',property_id:'9',scheduled_at:'2040-01-01T00:00:00Z',status:'CONFIRMED',reason:null};
  const requests=vi.spyOn(propertiesApi,'requests').mockResolvedValue({enquiries:[],visits:[visit]});
  vi.spyOn(propertiesApi,'visitLocation').mockResolvedValue({address:'123 Private appointment lane'});
  vi.spyOn(propertiesApi,'visitAction').mockImplementation(async()=>{requests.mockResolvedValue({enquiries:[],visits:[{...visit,status:'CANCELLED'}]});});
  render(<MemoryRouter><PropertyRequestsPage/></MemoryRouter>);
  await userEvent.click(await screen.findByRole('button',{name:'View appointment address'}));
  expect(await screen.findByText('Appointment address: 123 Private appointment lane')).toBeInTheDocument();
  expect(requests).toHaveBeenCalledTimes(1);
  await userEvent.click(screen.getByRole('button',{name:'Cancel visit'}));
  await waitFor(()=>expect(screen.queryByText(/Appointment address:/)).not.toBeInTheDocument());
});

it('approves only the exact property version shown in the moderation queue',async()=>{
  const updated_at='2030-01-01T00:00:00Z';
  vi.spyOn(propertiesApi,'queue').mockResolvedValue([{id:'9',creator_id:'2',title:'Pending home',description:'House',category:'Residential',price:'100',locality:'Pune',status:'PENDING',expires_at:'2040-01-01T00:00:00Z',updated_at,capacity:'AGENT',display_name:'Agent',rejection_reason:null}]);
  vi.spyOn(propertiesApi,'reports').mockResolvedValue([]);
  const command=vi.spyOn(propertiesApi,'command').mockResolvedValue({});
  render(<MemoryRouter><PropertyModerationPage/></MemoryRouter>);
  await userEvent.click(await screen.findByRole('button',{name:'APPROVED'}));
  await waitFor(()=>expect(command).toHaveBeenCalledWith('9','moderation',{status:'APPROVED',reason:null,expected_updated_at:updated_at}));
});
