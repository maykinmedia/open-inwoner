import type { ITableData } from './constants';

/** Table data like Django renders it: three rows and a totals row */
export const factoryTableData = (
  overrides: Partial<ITableData> = {}
): ITableData => ({
  caption: 'Test Container',
  columns: [
    { header: 'Datum ophalen', key: 'date' },
    { header: 'Tijd ophalen', key: 'time' },
    { header: 'Gewicht (kg)', key: 'weight' },
  ],
  rows: [
    { date: 'vrijdag 14-11-2025', time: '11:07', weight: '17,0' },
    { date: 'vrijdag 31-10-2025', time: '11:07', weight: '14,5' },
    { date: 'vrijdag 17-10-2025', time: '11:07', weight: '20,0' },
  ],
  footerRow: { date: 'Totaal gewicht', time: '', weight: '51,5' },
  footerColSpan: 2,
  emptyStateMessage: 'Voor deze container zijn in deze periode geen gegevens.',
  ...overrides,
});
