import { z } from '@react/lib/zod/zod';
import { booleanAttribute } from '@react/lib/zod/schemas';

export const HomePluginSectionPropsSchema = z.object({
  title: z.string().optional(),
  nextUrl: z.string().optional(),
  nextUrlLabel: z.string().optional(),
  showIndicator: booleanAttribute().default(false),
  columns: z.coerce.number().int().min(1),
});
