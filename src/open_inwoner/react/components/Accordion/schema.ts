import { z } from '@react/lib/zod/zod';
import { booleanAttribute } from '@react/lib/zod/schemas';

export const AccordionPropsSchema = z.object({
  /** Whether the accordion is open on initial render */
  initialOpen: booleanAttribute().default(false),
});
