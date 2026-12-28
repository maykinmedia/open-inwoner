import { z } from '@react/lib/zod/zod';
import { booleanAttribute } from '@react/lib/zod/schemas';

export const HomePluginCardPropsSchema = z.object({
  title: z.string(),
  description: z.string().optional(),
  identificatie: z.string(),
  detailUrl: z.string().optional(),
  date: z.string().optional(),
  address: z.string().optional(),
  renderAsHeading: booleanAttribute().default(false),
});
