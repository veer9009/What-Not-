import { beforeEach,expect,it,vi } from 'vitest';
import { fireEvent,render,screen,within,waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SellerOrderList } from '../components/SellerOrderList';
import { SellerOrderStats } from '../components/SellerOrderStats';
import { SellerReviews } from './SellerReviews';
import { SellerAvailability,BookingSchedulePanel } from './SellerAvailability';
import { sellerBusinessApi } from '../api/sellerBusiness';
import { api } from '../api/client';
import { sellerMoney } from '../utils/sellerMoney';
import type { Order } from '../api/types';
vi.mock('../state/AuthContext',()=>({useAuth:()=>({user:{id:'1',role:'SELLER',name:'Test seller'},logout:vi.fn()})}));
vi.mock('../api/client',async original=>({...await original<typeof import('../api/client')>(),api:vi.fn()}));
vi.mock('../api/sellerBusiness',async original=>({...await original<typeof import('../api/sellerBusiness')>(),sellerBusinessApi:{summary:vi.fn(),reviews:vi.fn()}}));
const settings={days:Array.from({length:7},(_,day)=>({day,enabled:true,start:'09:00',end:'17:00'})),blocked_dates:[] as string[]};
beforeEach(()=>{
 vi.clearAllMocks();
 vi.mocked(api).mockImplementation((async(path:string)=>path.includes('unread-count')?{count:0}:path.includes('availability')?{settings,date:'2026-11-30',available_slots:[],bookings:[]}:[]) as typeof api);
 vi.mocked(sellerBusinessApi.summary).mockResolvedValue({period:'week',total:3,active:1,delivered:1,cancelled:1,product_count:1,reviews:{items:[],count:0,average:null}});
 vi.mocked(sellerBusinessApi.reviews).mockResolvedValue({average:'4.50',count:2,items:[{id:'1',kind:'PRODUCT',title:'Craft review',rating:5,text:'Product feedback',created_at:'2026-11-28T00:00:00Z'},{id:'2',kind:'SERVICE',title:'Editing review',rating:4,text:'Service feedback',created_at:'2026-11-28T00:00:00Z'}]});
});
it('formats Indian rupees without losing decimal precision',()=>{
 expect(sellerMoney('1234567.89')).toBe('₹12,34,567.89');expect(sellerMoney('9007199254740993.01')).toBe('₹9,00,71,99,25,47,40,993.01');expect(sellerMoney('0')).toBe('₹0.00');
});
it('filters only loaded orders and keeps actual order destinations',()=>{
 const base:Order={id:'1',buyer_id:'1',seller_id:'2',status:'ACCEPTED',subtotal:'10.00',delivery_fee:'0.00',total:'10.00',items:[]};
 render(<MemoryRouter><SellerOrderList rows={[base,{...base,id:'2',status:'COMPLETED'},{...base,id:'3',status:'REJECTED'}]}/></MemoryRouter>);
 fireEvent.click(screen.getByRole('button',{name:'Delivered'}));expect(screen.getByRole('heading',{name:'Order #2'})).toBeInTheDocument();expect(screen.queryByRole('heading',{name:'Order #1'})).not.toBeInTheDocument();
 expect(screen.getByRole('link',{name:'View order 2'})).toHaveAttribute('href','/seller/orders/2');fireEvent.click(screen.getByRole('button',{name:'Cancelled'}));expect(screen.getByRole('heading',{name:'Order #3'})).toBeInTheDocument();
});
it('keeps period statistics wired to the existing summary endpoint',async()=>{
 render(<MemoryRouter><SellerOrderStats/></MemoryRouter>);await screen.findByText('Total orders');fireEvent.click(screen.getByRole('button',{name:'Weekly'}));await waitFor(()=>expect(sellerBusinessApi.summary).toHaveBeenLastCalledWith('week'));
});
it('shows the real rating and filters product and service review cards',async()=>{
 render(<MemoryRouter><SellerReviews/></MemoryRouter>);await screen.findByText('4.50 / 5');expect(screen.getByRole('img',{name:'4.5 out of 5 stars'})).toBeInTheDocument();fireEvent.click(screen.getByRole('button',{name:'Services'}));expect(screen.getByText('Service feedback')).toBeInTheDocument();expect(screen.queryByText('Product feedback')).not.toBeInTheDocument();
});
it('keeps weekly toggles, blocked days and the original save action',async()=>{
 render(<MemoryRouter><SellerAvailability/></MemoryRouter>);await screen.findByRole('heading',{name:'Working hours (IST)'});const form=screen.getByRole('button',{name:'Save availability'}).closest('form')!;const monday=within(form).getByRole('checkbox',{name:/Monday/});fireEvent.click(monday);expect(monday).not.toBeChecked();fireEvent.click(screen.getByRole('button',{name:'Save availability'}));await waitFor(()=>expect(api).toHaveBeenCalledWith('/sellers/me/business/availability',expect.objectContaining({method:'PUT'})));
});
it('shows existing bookings before the compact scheduling disclosure',async()=>{
 render(<MemoryRouter><BookingSchedulePanel engagements={[]}/></MemoryRouter>);await screen.findByRole('heading',{name:'No scheduled bookings'});const disclosure=document.querySelector('details')!;expect(disclosure.open).toBe(false);expect(disclosure.previousElementSibling?.textContent).toContain('No scheduled bookings');expect(screen.getByRole('button',{name:'Schedule booking',hidden:true})).toBeDisabled();
});
it('reschedules the existing booking with its expected timestamps',async()=>{
 const booking={id:'9',engagement_id:'3',title:'Synthetic work',status:'SCHEDULED',starts_at:'2026-12-02T04:30:00Z',ends_at:'2026-12-02T05:30:00Z'};
 vi.mocked(api).mockImplementation((async(path:string,options?:{method?:string})=>path.includes('/bookings')?(options?.method?[]:[booking]):[]) as typeof api);
 render(<MemoryRouter><BookingSchedulePanel engagements={[]}/></MemoryRouter>);
 fireEvent.click(await screen.findByRole('button',{name:'Reschedule booking 9'}));
 fireEvent.change(screen.getByLabelText('New start (IST)'),{target:{value:'2026-12-02T12:00'}});
 fireEvent.change(screen.getByLabelText('New end (IST)'),{target:{value:'2026-12-02T13:00'}});
 fireEvent.click(screen.getByRole('button',{name:'Save rescheduled time'}));
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/sellers/me/business/bookings/9',expect.objectContaining({method:'PUT',body:expect.objectContaining({starts_at:'2026-12-02T06:30:00.000Z',ends_at:'2026-12-02T07:30:00.000Z',expected_starts_at:booking.starts_at,expected_ends_at:booking.ends_at})})));
});
it('cancels only the schedule generation shown in the booking card',async()=>{
 const booking={id:'9',engagement_id:'3',schedule_key:'a8ed2343-8e86-4f48-938e-5de88dd863cb',title:'Synthetic work',status:'SCHEDULED',starts_at:'2026-12-02T04:30:00Z',ends_at:'2026-12-02T05:30:00Z'};
 vi.mocked(api).mockImplementation((async(path:string)=>path.includes('/bookings')?[booking]:[]) as typeof api);
 render(<MemoryRouter><BookingSchedulePanel engagements={[]}/></MemoryRouter>);
 fireEvent.click(await screen.findByRole('button',{name:'Cancel scheduled time'}));
 await waitFor(()=>expect(api).toHaveBeenCalledWith('/sellers/me/business/bookings/9/cancel',{method:'POST',body:{expected_schedule_key:booking.schedule_key}}));
});
