import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { createStyleSheets } from '@react/lib/css';
import style from './Paragraph.scss?inline';
import { HTMLAttributes } from 'preact/compat';
import { ParagraphPropsSchema } from './schema';

export type IParagraphProps = z.input<typeof ParagraphPropsSchema>;

/** Combine both validated props and default HTMLProps */
export type ParagraphComponentProps = IParagraphProps &
  HTMLAttributes<HTMLParagraphElement>;

export const PARAGRAPH_DEFINITION = defineWebComponent({
  tagName: 'nl-paragraph',
  schema: ParagraphPropsSchema,
  options: { shadow: true, adoptedStyleSheets: createStyleSheets(style) },
  importer: () => import('./Paragraph'),
});
