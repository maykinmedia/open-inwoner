import type {
  ParagraphProps,
  ParagraphPurpose,
} from '@nl-design-system-candidate/paragraph-react';
import type { Merge } from 'type-fest';
import { z } from 'zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { createStyleSheets } from '@react/lib/css';
import style from './Paragraph.scss?inline';

/**
 * All NLDS paragraph purposes. The mapped type makes the type check fail when
 * NLDS adds or removes a purpose, so this list can't drift from the library.
 */
const PARAGRAPH_PURPOSES = { lead: 'lead' } as const satisfies {
  [Purpose in ParagraphPurpose]: Purpose;
};

/**
 * Props of `<nl-paragraph>`.
 *
 * This schema is the single source of truth: the props type and the
 * observed attributes are derived from it, and the loader validates the
 * props against it before every render. `satisfies` checks that the props
 * are compatible with the NLDS `ParagraphProps` they are passed to.
 */
export const ParagraphPropsSchema = z.object({
  /** `lead` renders an introductory paragraph with more emphasis. */
  purpose: z.enum(PARAGRAPH_PURPOSES).optional(),
  /** Extra CSS classes, e.g. `nl-paragraph--oip-muted`. */
  className: z.string().optional(),
}) satisfies z.ZodType<Pick<ParagraphProps, 'purpose' | 'className'>>;

/** Props of the `<nl-paragraph>` web component. */
export type IParagraphProps = z.input<typeof ParagraphPropsSchema>;

/**
 * Props of the Preact component: the schema props merged over the NLDS
 * paragraph props, so native `<p>` attributes (`id`, `style`, ...) work when
 * the component is used directly in Preact.
 */
export type ParagraphComponentProps = Merge<ParagraphProps, IParagraphProps>;

export const PARAGRAPH_DEFINITION = defineWebComponent({
  tagName: 'nl-paragraph',
  schema: ParagraphPropsSchema,
  options: { shadow: true, adoptedStyleSheets: createStyleSheets(style) },
  importer: () => import('./Paragraph'),
});
