import { WebComponentDefinition } from '@react/lib/web-component';
import type { ITextAreaProps } from './TextArea';

export const TEXTAREA_DEFINITION: WebComponentDefinition<
  'oip-textarea',
  ITextAreaProps
> = {
  tagName: 'oip-textarea',
  propNames: [
    'name',
    'rows',
    'maxLength',
    'placeholder',
    'spellcheck',
    'required',
    'disabled',
    'invalid',
  ],
  options: { shadow: false },
  importer: () => import('./TextArea'),
};
