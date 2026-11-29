import {fireEvent,render,screen,waitFor} from '@testing-library/react';
import {beforeEach,expect,it,vi} from 'vitest';
import {SellerBusinessState} from './SellerBusinessState';
import {sellerBusinessApi} from '../api/sellerBusiness';
const state=vi.hoisted(()=>({business:{paused:false,review:{status:'APPROVED',version:4}},accept:vi.fn()}));
vi.mock('../state/SellerBusinessContext',()=>({useSellerBusiness:()=>state}));
vi.mock('../api/sellerBusiness',()=>({sellerBusinessApi:{setPaused:vi.fn()}}));
beforeEach(()=>{vi.clearAllMocks();state.business={paused:false,review:{status:'APPROVED',version:4}};});
it('pauses with the current review version and accepts the server state',async()=>{
 const next={paused:true,review:{status:'APPROVED',version:5}};vi.mocked(sellerBusinessApi.setPaused).mockResolvedValue(next as never);
 render(<SellerBusinessState/>);fireEvent.click(screen.getByRole('button',{name:'Pause business'}));
 await waitFor(()=>expect(sellerBusinessApi.setPaused).toHaveBeenCalledWith(true,4));
 await waitFor(()=>expect(state.accept).toHaveBeenCalledWith(next));
 expect(screen.getByText(/Existing orders and accepted work remain available/)).toBeInTheDocument();
});
it('blocks reactivation until the business is currently approved',()=>{
 state.business={paused:true,review:{status:'SUSPENDED',version:7}};render(<SellerBusinessState/>);
 expect(screen.getByRole('button',{name:'Reactivate business'})).toBeDisabled();
 expect(sellerBusinessApi.setPaused).not.toHaveBeenCalled();
});
it('shows a failed state update without claiming success',async()=>{
 vi.mocked(sellerBusinessApi.setPaused).mockRejectedValue(new Error('Synthetic network failure'));render(<SellerBusinessState/>);
 fireEvent.click(screen.getByRole('button',{name:'Pause business'}));await screen.findByRole('alert');expect(state.accept).not.toHaveBeenCalled();
});
