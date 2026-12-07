import type {
  ParagraphProps,
  ParagraphPurpose,
} from '@nl-design-system-candidate/paragraph-react';
import { z } from '@react/lib/zod/zod';

/** The type check fails when NLDS adds or removes a purpose */
const PARAGRAPH_PURPOSES = { lead: 'lead' } as const satisfies {
  [Purpose in ParagraphPurpose]: Purpose;
};

export const ParagraphPropsSchema = z.object({
  purpose: z.enum(PARAGRAPH_PURPOSES).optional(),
  className: z.string().optional(),
}) satisfies z.ZodType<Pick<ParagraphProps, 'purpose' | 'className'>>;
