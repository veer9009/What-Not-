import { Bell, CalendarDays, Clock, HousePlus, LayoutDashboard, MapPin, MessageSquare, Package, Palette, ShoppingBag, Star, Store, Wallet } from 'lucide-react';
import type { NavigationItem } from './Shared';
export type BusinessType='PRODUCT'|'SERVICE';
export function sellerNavigation(types:BusinessType[]=['PRODUCT','SERVICE']):NavigationItem[]{
 return [
  {href:'/seller',label:'Overview',icon:LayoutDashboard},
  ...(types.includes('PRODUCT')?[{href:'/seller/products',label:'Product Business',icon:Package}]:[]),
  ...(types.includes('SERVICE')?[{href:'/seller/services',label:'Service Business',icon:Palette}]:[]),
  {href:'/seller/orders',label:'Orders',icon:ShoppingBag},
  ...(types.includes('SERVICE')?[{href:'/seller/bookings',label:'Bookings',icon:CalendarDays},{href:'/seller/availability',label:'Availability',icon:Clock}]:[]),
  {href:'/seller/payments',label:'Payments',icon:Wallet},
  {href:'/seller/reviews',label:'Ratings and Reviews',icon:Star},
  {href:'/seller/delivery',label:'Delivery Area',icon:MapPin},
  {href:'/seller/messages',label:'Messages',icon:MessageSquare},
  {href:'/seller/notifications',label:'Notifications',icon:Bell},
  {href:'/seller/profile',label:'Business Profile',icon:Store},
  {href:'/seller/properties',label:'Manage properties',icon:HousePlus},
 ].map(item=>({...item,group:item.href==='/seller/profile'||item.href==='/seller/notifications'?'Account':'Business'}));
}
