import {expect,it} from 'vitest';
import {parseJson} from './client';
it('accepts bounded document and category IDs only in document responses',()=>{
 const raw='{"id":"abcdef0123456789abcdef0123456789","seller_id":9007199254740993,"categories":[{"id":"synthetic-registration"}]}';
 expect(()=>parseJson(raw)).toThrow();
 expect(parseJson(raw,true)).toEqual({id:'abcdef0123456789abcdef0123456789',seller_id:'9007199254740993',categories:[{id:'synthetic-registration'}]});
});
it('retains strict numeric owner IDs and rejects unsafe opaque identifiers',()=>{
 expect(()=>parseJson('{"id":"../../private"}',true)).toThrow();
 expect(()=>parseJson('{"seller_id":"abcdef0123456789abcdef0123456789"}',true)).toThrow();
});
