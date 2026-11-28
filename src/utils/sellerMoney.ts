/** Format exact INR strings without floating-point rounding. */
export function sellerMoney(value:string){
 const m=/^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(value);if(!m)return '₹—';
 return `${m[1]}₹${BigInt(m[2]).toLocaleString('en-IN')}.${(m[3]??'').padEnd(2,'0')}`;
}
