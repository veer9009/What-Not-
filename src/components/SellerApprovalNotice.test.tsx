import { beforeEach, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SellerApprovalNotice } from './SellerApprovalNotice';
const state=vi.hoisted(()=>({business:{review:{status:'PENDING_REVIEW',reason:null as string|null},seller_only_beta:true}}));
vi.mock('../state/SellerBusinessContext',()=>({useSellerBusiness:()=>state}));
beforeEach(()=>{state.business.review={status:'PENDING_REVIEW',reason:null};state.business.seller_only_beta=true;});
it('separates pending business approval from identity and listing checks',()=>{
 render(<MemoryRouter><SellerApprovalNotice/></MemoryRouter>);
 expect(screen.getByText(/Business approval: Pending review/)).toBeInTheDocument();
 expect(screen.getByText(/does not verify identity, GST or individual listings/)).toBeInTheDocument();
 expect(screen.getByText(/New buyer transactions are disabled/)).toBeInTheDocument();
});
it('shows a rejection reason and correction destination',()=>{
 state.business.review={status:'REJECTED',reason:'Synthetic address correction'};
 render(<MemoryRouter><SellerApprovalNotice/></MemoryRouter>);
 expect(screen.getByText('Synthetic address correction')).toBeInTheDocument();
 expect(screen.getByRole('link',{name:'Correct and resubmit'})).toHaveAttribute('href','/seller/profile');
});
it('explains suspension without claiming historical orders are inaccessible',()=>{
 state.business.review={status:'SUSPENDED',reason:'Synthetic suspension'};
 render(<MemoryRouter><SellerApprovalNotice/></MemoryRouter>);
 expect(screen.getByText(/Historical orders and accepted work remain available/)).toBeInTheDocument();
 expect(screen.queryByRole('link',{name:'Correct and resubmit'})).not.toBeInTheDocument();
});
