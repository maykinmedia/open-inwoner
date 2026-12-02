import { WebComponentDefinition } from '@react/lib/web-component';
import { createStyleSheets } from '@react/lib/css';
import type { IHeadingProps } from './Heading';
import style from './Heading.scss?inline';

export const HEADING_DEFINITION: WebComponentDefinition<
  'nl-heading',
  IHeadingProps
> = {
  tagName: 'nl-heading',
  propNames: ['level', 'appearance', 'className'],
  options: { shadow: true, adoptedStyleSheets: createStyleSheets(style) },
  importer: () => import('./Heading'),
};
