import { SellerMediaImage } from '../components/SellerMediaImage';
import { beforeEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { SellerAccountInfo } from '../components/SellerAccountInfo';
import { SellerBusinessMedia } from '../components/SellerBusinessMedia';
import { SellerPlatformFeedback } from '../components/SellerPlatformFeedback';
import { DashboardShell } from '../components/Shared';
import { validWallpaper, wallpaperStore } from '../utils/sellerWallpaper';
import { api } from '../api/client';
import { sellerBusinessApi } from '../api/sellerBusiness';
vi.mock('../state/AuthContext',()=>({useAuth:()=>({user:{id:'1',role:'SELLER',name:'Synthetic owner'},logout:vi.fn()})}));
vi.mock('../state/SellerBusinessContext',()=>({useSellerBusiness:()=>({business:{details:{contact_email:'business@example.com'},media:{},updated_at:'2026-11-29',is_verified:false},accept:vi.fn()})}));
vi.mock('../api/client',async original=>({...await original<typeof import('../api/client')>(),api:vi.fn()}));
vi.mock('../api/sellerBusiness',async original=>({...await original<typeof import('../api/sellerBusiness')>(),sellerBusinessApi:{uploadMedia:vi.fn(),removeMedia:vi.fn(),get:vi.fn()}}));
beforeEach(()=>{vi.clearAllMocks();URL.createObjectURL=vi.fn(()=> 'blob:synthetic-preview');URL.revokeObjectURL=vi.fn();vi.mocked(api).mockResolvedValue({count:3});});
it('shows private registered details without editable identifiers or invented verification',async()=>{
 vi.mocked(api).mockResolvedValue({name:'Account holder',email:'registered@example.com',phone:null,email_verified:false,phone_verified:false});
 render(<SellerAccountInfo/>);await screen.findByText('registered@example.com');expect(screen.getByText('Not provided')).toBeInTheDocument();expect(screen.getAllByText('Not verified')).toHaveLength(2);expect(screen.queryByText('business@example.com')).not.toBeInTheDocument();expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
});
it('previews before upload and retains the selected photo after a recoverable failure',async()=>{
 vi.mocked(sellerBusinessApi.uploadMedia).mockRejectedValue(new Error('Storage unavailable'));
 render(<SellerBusinessMedia slots={['hero']}/>);const file=new File(['synthetic'], 'sample.png',{type:'image/png'});
 fireEvent.change(screen.getByLabelText('Upload or change hero'),{target:{files:[file]}});
 expect(screen.getByAltText('Selected photo preview')).toBeInTheDocument();expect(sellerBusinessApi.uploadMedia).not.toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Save photo'}));await screen.findByRole('alert');expect(screen.getByAltText('Selected photo preview')).toBeInTheDocument();expect(sellerBusinessApi.uploadMedia).toHaveBeenCalledWith('hero',file);
});
it('rejects unsupported photo types before the upload API',()=>{
 render(<SellerBusinessMedia slots={['profile']}/>);fireEvent.change(screen.getByLabelText('Upload or change profile'),{target:{files:[new File(['bad'],'bad.svg',{type:'image/svg+xml'})]}});expect(screen.getByRole('alert')).toHaveTextContent('JPG, PNG or WebP');expect(sellerBusinessApi.uploadMedia).not.toHaveBeenCalled();
});
it('submits platform feedback independently of customer reviews',async()=>{
 vi.mocked(api).mockResolvedValueOnce(null).mockResolvedValueOnce({rating:4,comment:'Useful controls'});
 render(<SellerPlatformFeedback/>);fireEvent.click(await screen.findByRole('radio',{name:'4 stars'}));fireEvent.change(screen.getByLabelText('Feedback (optional)'),{target:{value:'Useful controls'}});fireEvent.click(screen.getByRole('button',{name:'Submit feedback'}));await screen.findByText(/Your private platform feedback is saved/);expect(api).toHaveBeenCalledWith('/sellers/me/business/platform-feedback',{method:'PUT',body:{rating:4,comment:'Useful controls'}});
});
it('highlights only Notifications and preserves its actual unread count',async()=>{
 render(<MemoryRouter initialEntries={['/seller/notifications']}><DashboardShell role="seller"><h1>Updates</h1></DashboardShell></MemoryRouter>);expect(await screen.findByRole('link',{name:'Notifications, 3 unread'})).toHaveAttribute('aria-current','page');expect(screen.getByRole('link',{name:'Overview'})).not.toHaveAttribute('aria-current');
});
it('validates personal wallpaper and rejects anonymous persistence',async()=>{
 expect(validWallpaper(new File(['safe'],'photo.png',{type:'image/png'}))).toBe(true);expect(validWallpaper(new File(['unsafe'],'photo.svg',{type:'image/svg+xml'}))).toBe(false);await expect(wallpaperStore('',null)).rejects.toThrow('Sign in');
});

it('refreshes a failed signed photo only once and offers a safe fallback',async()=>{
 vi.mocked(sellerBusinessApi.get).mockResolvedValue({} as never);
 render(<SellerMediaImage src="/expired-synthetic-photo" alt="Signed business photo"/>);
 fireEvent.error(screen.getByAltText('Signed business photo'));
 await waitFor(()=>expect(sellerBusinessApi.get).toHaveBeenCalledTimes(1));
 fireEvent.error(screen.getByAltText('Signed business photo'));
 expect(screen.getByRole('status')).toHaveTextContent('unavailable');
 expect(sellerBusinessApi.get).toHaveBeenCalledTimes(1);
});
