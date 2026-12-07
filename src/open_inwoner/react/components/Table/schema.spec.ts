import { describe, expect, it } from 'vitest';
import { TableDataSchema, TablePropsSchema } from './schema';
import { factoryTableData } from './table-factory';

const TABLE_DATA = factoryTableData();

const LOOKUP = {
  // Django changed or dropped a key, or sent the wrong type
  invalid: [
    { caption: undefined },
    { columns: undefined },
    { rows: undefined },
    { columns: [{ header: 'Datum ophalen' }] },
    { columns: [{ header: 'Datum', key: 'date', scope: 'cell' }] },
    { rows: [{ date: 15 }] },
    { footerRow: { weight: 10 } },
    { footerColSpan: '2' },
    { footerColSpan: 0 },
    { footerColSpan: 1.5 },
  ],
} as const;

describe('test Table zod schema', () => {
  describe('TableDataSchema', () => {
    it('accepts the table data Django renders', () => {
      expect(TableDataSchema.parse(TABLE_DATA)).toEqual(TABLE_DATA);
    });

    it('defaults footerColSpan to 1', () => {
      const { footerColSpan: _, ...data } = TABLE_DATA;
      expect(TableDataSchema.parse(data).footerColSpan).toBe(1);
    });

    it('accepts a table without rows, footer or empty state message', () => {
      const { caption, columns } = TABLE_DATA;
      expect(
        TableDataSchema.safeParse({ caption, columns, rows: [] }).success
      ).toBe(true);
    });

    it('rejects invalid table data', () => {
      LOOKUP.invalid.forEach((change) => {
        expect(
          TableDataSchema.safeParse({ ...TABLE_DATA, ...change }).success,
          JSON.stringify(change)
        ).toBe(false);
      });
    });
  });

  describe('TablePropsSchema', () => {
    it('accepts only a JSON script id', () => {
      expect(
        TablePropsSchema.safeParse({ jsonScriptId: 'table-1' }).success
      ).toBe(true);
    });

    it('rejects props without a JSON script id or table data', () => {
      expect(TablePropsSchema.safeParse({}).success).toBe(false);
    });

    it('accepts the table data as props', () => {
      expect(TablePropsSchema.safeParse(TABLE_DATA).success).toBe(true);
    });
  });
});
