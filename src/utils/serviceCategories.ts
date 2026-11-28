import { serviceBusinessCategories } from '../api/sellerBusiness';
import type { ServiceDomain } from '../api/creative';
export const professionalSellerCategories=new Set(['Custom Application Development','Portfolio Website Development']);
export function serviceCategoriesFor(domain?:ServiceDomain,legacy?:string){
 const values=serviceBusinessCategories.filter(c=>!domain||(domain==='PROFESSIONAL')===professionalSellerCategories.has(c));
 return [...new Set([...values,...(legacy?[legacy]:[])])];
}
