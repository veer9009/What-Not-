import { expect, it } from 'vitest';
import { sellerNavigation } from './SellerNavigation';

it('gives every seller section its own page and one Payments entry',()=>{
 const links=sellerNavigation();
 expect(links.map(x=>x.href)).toEqual(expect.arrayContaining(['/seller','/seller/products','/seller/services','/seller/orders','/seller/bookings','/seller/payments','/seller/reviews','/seller/availability','/seller/delivery','/seller/messages','/seller/notifications','/seller/profile']));
 expect(links.every(x=>!x.href.includes('#'))).toBe(true);
 expect(links.filter(x=>x.label==='Payments')).toHaveLength(1);
 expect(links.some(x=>x.href==='/seller/payment-settings')).toBe(false);
});
it('adapts explicit capabilities while preserving legacy access',()=>{
 expect(sellerNavigation(['PRODUCT']).some(x=>x.href==='/seller/services')).toBe(false);
 expect(sellerNavigation(['SERVICE']).some(x=>x.href==='/seller/products')).toBe(false);
 expect(sellerNavigation().some(x=>x.href==='/seller/services')).toBe(true);
});
