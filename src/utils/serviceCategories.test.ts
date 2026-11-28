import { expect,it } from 'vitest';
import { serviceCategoriesFor } from './serviceCategories';
it('restricts edits to the immutable domain while retaining legacy categories',()=>{
 expect(serviceCategoriesFor('PROFESSIONAL','Website Development')).toContain('Website Development');
 expect(serviceCategoriesFor('PROFESSIONAL')).not.toContain('Video Editing');
 expect(serviceCategoriesFor('CREATIVE')).not.toContain('Custom Application Development');
 expect(serviceCategoriesFor()).toContain('Custom Application Development');
});
