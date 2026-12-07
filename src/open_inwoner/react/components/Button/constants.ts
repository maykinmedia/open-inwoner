import { WebComponentDefinition } from '@react/lib/web-component';
import type { ButtonProps } from './Button';

export const BUTTON_DEFINITION: WebComponentDefinition<
  'nl-button',
  ButtonProps
> = {
  tagName: 'nl-button',
  propNames: [
    'label',
    'purpose',
    'hint',
    'disabled',
    'iconOnly',
    'fullWidth',
    'title',
  ],
  options: { shadow: false },
  importer: () => import('./Button'),
};
