import { render, screen } from '@testing-library/preact';
import { afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import {
  collectWebComponentPropsErrors,
  type WebComponentPropsErrors,
} from '@react/lib/testing';
import { WebComponentLoader } from '@react/lib/web-component';
import { factoryTableData, Table, TABLE_DEFINITION, TablePropsSchema } from '.';

// Helper: Mount table data in script tag
function mountTableData(id: string, data: unknown): () => void {
  const script = document.createElement('script');
  script.type = 'application/json';
  script.id = id;
  script.textContent = JSON.stringify(data);
  document.body.appendChild(script);
  return () => document.body.removeChild(script);
}

const mockTableData = factoryTableData();
const mockTableDataEmpty = factoryTableData({ rows: [] });

describe('Table', () => {
  it('renders without crashing with valid data via script tag', () => {
    const jsonScriptId = 'test-table-1';
    const cleanup = mountTableData(jsonScriptId, mockTableData);

    render(<Table jsonScriptId={jsonScriptId} />);
    expect(screen.getByText('Test Container')).toBeInTheDocument();

    cleanup();
  });

  it('renders all column headers', () => {
    const jsonScriptId = 'test-table-2';
    const cleanup = mountTableData(jsonScriptId, mockTableData);

    render(<Table jsonScriptId={jsonScriptId} />);
    expect(screen.getByText('Datum ophalen')).toBeInTheDocument();
    expect(screen.getByText('Tijd ophalen')).toBeInTheDocument();
    expect(screen.getByText('Gewicht (kg)')).toBeInTheDocument();

    cleanup();
  });

  it('renders all data rows with correct values', () => {
    const jsonScriptId = 'test-table-3';
    const cleanup = mountTableData(jsonScriptId, mockTableData);

    render(<Table jsonScriptId={jsonScriptId} />);
    expect(screen.getByText('vrijdag 14-11-2025')).toBeInTheDocument();
    expect(screen.getAllByText('11:07')).toHaveLength(3);
    expect(screen.getByText('vrijdag 17-10-2025')).toBeInTheDocument();
    expect(screen.getByText(/20,0/)).toBeInTheDocument();

    cleanup();
  });

  it('renders footer row when provided', () => {
    const jsonScriptId = 'test-table-4';
    const cleanup = mountTableData(jsonScriptId, mockTableData);

    render(<Table jsonScriptId={jsonScriptId} />);
    expect(screen.getByText('Totaal gewicht')).toBeInTheDocument();
    expect(screen.getByText(/51,5/)).toBeInTheDocument();

    cleanup();
  });

  it('applies colspan attribute to footer cell', () => {
    const jsonScriptId = 'test-table-colspan';
    const dataWithColSpan = factoryTableData({ footerColSpan: 2 });

    const cleanup = mountTableData(jsonScriptId, dataWithColSpan);

    render(<Table jsonScriptId={jsonScriptId} />);
    const cell = screen.getByText('Totaal gewicht').closest('td');
    expect(cell).toHaveAttribute('colspan', '2');

    cleanup();
  });

  it('handles undefined footerColSpan by defaulting to 1', () => {
    const jsonScriptId = 'test-table-undefined-colspan';
    const dataWithUndefinedColSpan = factoryTableData({
      // footerColSpan is undefined, should default to 1
      footerColSpan: undefined,
    });

    const cleanup = mountTableData(jsonScriptId, dataWithUndefinedColSpan);

    render(<Table jsonScriptId={jsonScriptId} />);
    const cell = screen.getByText('Totaal gewicht').closest('td');
    // Should have no colspan attribute (or colspan="1" which is default)
    expect(cell?.getAttribute('colspan')).not.toBe('2');

    cleanup();
  });

  it('renders empty state message when rows array is empty', () => {
    const jsonScriptId = 'test-table-empty';
    const cleanup = mountTableData(jsonScriptId, mockTableDataEmpty);

    const { container } = render(<Table jsonScriptId={jsonScriptId} />);

    // Table should render (not be null)
    expect(container.firstChild).not.toBeNull();

    // Always show caption, headers and footer, even if there are no ledigingen
    expect(screen.getByText('Test Container')).toBeInTheDocument();
    expect(screen.getByText('Datum ophalen')).toBeInTheDocument();
    expect(screen.getByText('Totaal gewicht')).toBeInTheDocument();
    // Should show empty state message
    expect(
      screen.getByText(
        'Voor deze container zijn in deze periode geen gegevens.'
      )
    ).toBeInTheDocument();

    cleanup();
  });

  it('renders nothing when no props provided', () => {
    const { container } = render(<Table />);
    expect(container.firstChild).toBeNull();
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(TABLE_DEFINITION.tagName);
    });

    let propsErrors: WebComponentPropsErrors;

    beforeEach(() => {
      propsErrors = collectWebComponentPropsErrors();
    });

    afterEach(() => {
      propsErrors.stop();
      document.body.innerHTML = '';
    });

    it('derives the prop names from the schema', () => {
      expect(TABLE_DEFINITION.schema).toBe(TablePropsSchema);
      expect(TABLE_DEFINITION.propNames).toContain('jsonScriptId');
    });

    it('renders the table data of its JSON script', () => {
      mountTableData('table-data', mockTableData);

      // Set the attributes before adding the element: the component reads them
      // when it is connected, like it does for HTML rendered by Django.
      const table = document.createElement('oip-table');
      table.setAttribute('json-script-id', 'table-data');
      document.body.appendChild(table);

      expect(table.querySelector('caption')).toHaveTextContent(
        'Test Container'
      );
      expect(table.querySelectorAll('tbody tr')).toHaveLength(3);
      expect(propsErrors.thrown).toEqual([]);
    });

    it('throws for invalid table data in its JSON script', () => {
      // e.g. Django renamed `columns`
      const { columns, ...data } = mockTableData;
      mountTableData('table-data', { ...data, cols: columns });

      const table = document.createElement('oip-table');
      table.setAttribute('json-script-id', 'table-data');
      document.body.appendChild(table);

      expect(propsErrors.thrown).toHaveLength(1);
      expect(propsErrors.thrown[0].componentName).toBe('oip-table');
      expect(propsErrors.thrown[0].issues[0].path).toEqual(['columns']);
    });

    it('throws without a JSON script id or table data', () => {
      // e.g. a template that forgot `json-script-id`
      const table = document.createElement('oip-table');
      document.body.appendChild(table);

      expect(propsErrors.thrown).toHaveLength(1);
      expect(propsErrors.thrown[0].componentName).toBe('oip-table');
      expect(table.querySelector('table')).toBeNull();
    });
  });
});
