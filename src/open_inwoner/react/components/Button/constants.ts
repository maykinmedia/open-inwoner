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
    'type',
    'name',
    'value',
    'form',
    'disabled',
    'iconOnly',
    'iconStart',
    'iconEnd',
    'fullWidth',
    'title',
    'className',
    'aria-expanded',
    'aria-controls',
  ],
  options: { shadow: false },
  importer: () => import('./Button'),
};
