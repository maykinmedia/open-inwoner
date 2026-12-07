import {
  TableContainer,
  Table as UtrechtTable,
  TableCaption,
  TableHeader,
  TableHeaderCell,
  TableBody,
  TableRow,
  TableCell,
  TableFooter,
} from '@utrecht/component-library-react/dist';
import { usePropsOrScriptData } from '@react/lib/json';
import { AnyComponent as AC } from 'preact';
import type { TableComponentProps } from './constants';
import { TableDataSchema } from './schema';
import './Table.scss';

const Table: AC<TableComponentProps> = ({
  jsonScriptId,
  caption,
  columns,
  rows,
  footerRow,
  footerColSpan,
  emptyStateMessage,
}) => {
  if (!jsonScriptId && !rows) return <></>;

  const data = usePropsOrScriptData(
    { caption, columns, rows, footerRow, footerColSpan, emptyStateMessage },
    jsonScriptId,
    { schema: TableDataSchema, componentName: 'oip-table' }
  );
  if (!data) return <></>;

  // Not strict, invalid data arrives unparsed: keep the fallbacks
  if (!data.columns) return <></>;
  const colSpanValue = data.footerColSpan ?? 1;

  const isEmpty = !data.rows || data.rows.length === 0;

  const getFormattedValue = (value: string = '', columnLabel?: string) => {
    if (!columnLabel) return value;

    // Haalt de tekst tussen de haakjes uit de titel, bv. '€' uit 'Bedrag (€)'
    const unit = columnLabel.match(/\(([^)])\)/)?.[1] ?? '';
    return unit === '€' ? `${unit} ${value}` : `${value} ${unit}`;
  };

  return (
    <TableContainer>
      <UtrechtTable>
        <TableCaption>{data.caption}</TableCaption>

        <TableHeader>
          <TableRow>
            {/* LOOP 1: Iterate over each column to render table headers */}
            {data.columns?.map(({ header, scope = 'col' }, index) => (
              <TableHeaderCell
                key={index}
                scope={scope}
                className={index === 0 ? undefined : 'right'}
              >
                {header}
              </TableHeaderCell>
            ))}
          </TableRow>
        </TableHeader>

        <TableBody>
          {/* If empty, show a single row with the empty state message */}
          {isEmpty ? (
            <TableRow>
              <TableCell colSpan={data.columns?.length || 1}>
                {data.emptyStateMessage}
              </TableCell>
            </TableRow>
          ) : (
            /* LOOP 2 (OUTER): Iterate over each row of data */
            data.rows!.map((row, rowIndex) => (
              <TableRow key={rowIndex}>
                {/* LOOP 3 (INNER): For each row, iterate over each column to render cells */}
                {data.columns?.map(({ header, key }, colIndex) => (
                  <TableCell
                    key={`${rowIndex}-${colIndex}`}
                    className={colIndex === 0 ? undefined : 'right'}
                  >
                    {/* Extract the value for this cell using the column key */}
                    {getFormattedValue(row[key], header)}
                  </TableCell>
                ))}
              </TableRow>
            ))
          )}
        </TableBody>

        {/* FOOTER: Optional footer row (totals, summary, etc.) with colspan support */}
        {data.footerRow && (
          <TableFooter>
            <TableRow>
              {/* LOOP 4: Iterate over columns for footer cells */}
              {data.columns?.map(({ header, key }, colIndex) => {
                // Skip cells that are covered by the colspan
                if (colIndex > 0 && colIndex < colSpanValue) {
                  return null;
                }
                return (
                  <TableCell
                    key={`footer-${colIndex}`}
                    colSpan={colIndex === 0 ? colSpanValue : undefined}
                    className={colIndex === 0 ? undefined : 'right'}
                  >
                    {getFormattedValue(data.footerRow?.[key], header)}
                  </TableCell>
                );
              })}
            </TableRow>
          </TableFooter>
        )}
      </UtrechtTable>
    </TableContainer>
  );
};

export default Table;
