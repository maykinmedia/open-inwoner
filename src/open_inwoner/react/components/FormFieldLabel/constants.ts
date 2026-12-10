import { WebComponentDefinition } from '@react/lib/web-component';
import type { IFormFieldLabelProps } from './FormFieldLabel';

export const FORMFIELDLABEL_DEFINITION: WebComponentDefinition<
  'oip-form-field-label',
  IFormFieldLabelProps
> = {
  tagName: 'oip-form-field-label',
  propNames: [],
  options: { shadow: false },
  importer: () => import('./FormFieldLabel'),
};
