import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { createStyleSheets } from '@react/lib/css';
import style from './Accordion.scss?inline';
import { AccordionPropsSchema } from './schema';

export type IAccordionProps = z.input<typeof AccordionPropsSchema>;
export type AccordionComponentProps = z.output<typeof AccordionPropsSchema>;

export const ACCORDION_DEFINITION = defineWebComponent({
  tagName: 'oip-accordion',
  schema: AccordionPropsSchema,
  options: { shadow: true, adoptedStyleSheets: createStyleSheets(style) },
  importer: () => import('./Accordion'),
});
