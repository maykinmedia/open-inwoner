import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { TableColumnSchema, TableDataSchema, TablePropsSchema } from './schema';

export type ITableColumn = z.input<typeof TableColumnSchema>;

/** The table data, as Django renders it (input) and the component uses it (output). */
export type ITableData = z.input<typeof TableDataSchema>;
export type TableData = z.output<typeof TableDataSchema>;

export type ITableProps = z.input<typeof TablePropsSchema>;
export type TableComponentProps = z.output<typeof TablePropsSchema>;

export const TABLE_DEFINITION = defineWebComponent({
  tagName: 'oip-table',
  schema: TablePropsSchema,
  options: { shadow: false },
  importer: () => import('./Table'),
});
