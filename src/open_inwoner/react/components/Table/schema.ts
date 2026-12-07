import { z } from '@react/lib/zod/zod';
import { jsonScriptProps } from '@react/lib/zod/schemas';

export const TableColumnSchema = z.object({
  /** A unit in brackets, as in `Gewicht (kg)`, is added to the values */
  header: z.string(),
  key: z.string(),
  scope: z.enum(['col', 'colgroup', 'row', 'rowgroup']).optional(),
});

/** Matches `_TableData` in `mijn_afval/views.py` */
export const TableDataSchema = z.object({
  caption: z.string(),
  columns: z.array(TableColumnSchema),
  rows: z.array(z.record(z.string(), z.string())),
  footerRow: z.record(z.string(), z.string()).optional(),
  /** The number of columns the first footer cell spans */
  footerColSpan: z.number().int().min(1).default(1),
  emptyStateMessage: z.string().optional(),
});

export const TablePropsSchema = jsonScriptProps(
  TableDataSchema,
  'jsonScriptId'
);
