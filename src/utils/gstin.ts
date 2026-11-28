/** Syntactic check only; registry status always comes from the backend. */
export function validGstin(value:string):boolean{
 const number=value.trim().toUpperCase();
 if(!/^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(number))return false;
 const state=Number(number.slice(0,2));
 if(!((state>=1&&state<=38)||state===97||state===99))return false;
 const alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';let factor=2,total=0;
 for(const char of number.slice(0,14).split('').reverse()){const code=alphabet.indexOf(char)*factor;total+=Math.floor(code/36)+code%36;factor=factor===2?1:2;}
 return alphabet[(36-total%36)%36]===number[14];
}
