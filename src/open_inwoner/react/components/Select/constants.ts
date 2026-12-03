import { WebComponentDefinition } from '@react/lib/web-component';
import type { ISelectProps } from './Select';

export const SELECT_DEFINITION: WebComponentDefinition<
  'oip-select',
  ISelectProps
> = {
  tagName: 'oip-select',
  propNames: ['options', 'optionsId', 'name'],
  options: { shadow: false },
  importer: () => import('./Select'),
};
