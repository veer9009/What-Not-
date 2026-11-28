import { expect, it } from 'vitest';
import { validGstin } from './gstin';
it('validates structure and checksum without treating format as registry verification',()=>{
 expect(validGstin('27AAPFU0939F1ZV')).toBe(true);
 expect(validGstin('27AAPFU0939F1Z0')).toBe(false);
 expect(validGstin('27AAPFU')).toBe(false);
});
